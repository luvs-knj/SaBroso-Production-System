
from datetime import date
from decimal import Decimal, InvalidOperation
import secrets

from flask import (
    current_app, redirect, render_template,
    request, session, url_for
)

from db import get_db_connection
from .production_corrections import refresh_cycle_status


STAGE_CODES = [
    "SORTING",
    "ROASTING",
    "PEELING",
    "GRINDING",
    "MOLDING",
    "PACKING",
]


def find_blocking_batch(cursor, cycle_id, batch_number):
    """
    Batches open one at a time: a pending batch is WAITING while
    an earlier batch of the same cycle has not finished Sorting
    (that earlier batch is still PENDING).
    Returns the batch_code being waited on, or None if open.
    """
    cursor.execute(
        """
        SELECT batch_code
        FROM production_batches
        WHERE cycle_id = %s
          AND batch_number < %s
          AND status = 'PENDING'
        ORDER BY batch_number
        LIMIT 1
        """,
        (cycle_id, batch_number)
    )
    row = cursor.fetchone()
    return row["batch_code"] if row else None


def batch_stage(batch_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if not session.get("csrf_token"):
        session["csrf_token"] = secrets.token_hex(32)

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(
            dictionary=True, buffered=True
        )

        # Load the batch together with its sorting cycle.
        cursor.execute(
            """
            SELECT
                pb.*,
                sc.cycle_code,
                sc.status AS cycle_status
            FROM production_batches pb
            JOIN sorting_cycles sc
                ON sc.cycle_id = pb.cycle_id
            WHERE pb.batch_id = %s
            """,
            (batch_id,)
        )

        batch = cursor.fetchone()

        if not batch:
            return "Production batch not found.", 404

        # production_stages has no status column.
        cursor.execute(
            """
            SELECT stage_id, stage_code, stage_name, stage_order
            FROM production_stages
            ORDER BY stage_order
            """
        )
        stages = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                psr.stage_record_id,
                psr.processing_date,
                psr.input_weight_kg,
                psr.output_weight_kg,
                psr.status,
                psr.notes,
                ps.stage_code,
                ps.stage_name,
                ps.stage_order
            FROM production_stage_records psr
            JOIN production_stages ps
                ON ps.stage_id = psr.stage_id
            WHERE psr.batch_id = %s
            ORDER BY ps.stage_order, psr.stage_record_id
            """,
            (batch_id,)
        )
        records = cursor.fetchall()

        for record in records:
            cursor.execute(
                """
                SELECT waste_type, waste_quantity,
                       unit, waste_reason, notes
                FROM production_waste_records
                WHERE stage_record_id = %s
                ORDER BY waste_id
                """,
                (record["stage_record_id"],)
            )
            record["waste"] = cursor.fetchall()

        completed = {
            r["stage_code"]
            for r in records
            if r["status"] == "COMPLETED"
        }

        current_stage = next(
            (
                stage for stage in stages
                if stage["stage_code"] == batch["current_stage"]
            ),
            None
        )

        previous_output = Decimal(
            str(batch["initial_weight_kg"])
        )

        if current_stage:
            earlier = [
                r for r in records
                if r["stage_order"] < current_stage["stage_order"]
                and r["status"] == "COMPLETED"
            ]
            if earlier:
                previous_output = Decimal(
                    str(earlier[-1]["output_weight_kg"])
                )

        can_manage = session.get("role") in (
            "ADMIN", "PRODUCTION"
        )

        # The latest completed stage is the only one
        # that can be undone.
        completed_records = [
            r for r in records if r["status"] == "COMPLETED"
        ]
        last_record = (
            completed_records[-1] if completed_records else None
        )

        waiting_for = None
        if batch["status"] == "PENDING":
            waiting_for = find_blocking_batch(
                cursor, batch["cycle_id"], batch["batch_number"]
            )

        return render_template(
            "batch_stage.html",
            batch=batch,
            stages=stages,
            records=records,
            completed=completed,
            current_stage=current_stage,
            expected_input=previous_output,
            last_record=last_record,
            waiting_for=waiting_for,
            can_manage=can_manage,
            csrf_token=session["csrf_token"],
            today=date.today().isoformat(),
            message=request.args.get("message", ""),
            error=request.args.get("error", "")
        )

    except Exception:
        current_app.logger.exception(
            "Unable to load batch stage"
        )
        return "Unable to load batch processing.", 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def complete_batch_stage(batch_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if session.get("role") not in ("ADMIN", "PRODUCTION"):
        return "Access denied.", 403

    expected_token = session.get("csrf_token", "")
    supplied_token = request.form.get("csrf_token", "")

    if not (
        expected_token
        and supplied_token
        and secrets.compare_digest(
            expected_token, supplied_token
        )
    ):
        return "Invalid form session. Refresh the page.", 400

    try:
        processing_date = date.fromisoformat(
            request.form.get("processing_date", "")
        )

        output_weight = Decimal(
            request.form.get("output_weight_kg", "")
        )

        waste_weight = Decimal(
            request.form.get("waste_quantity", "0") or "0"
        )

    except (ValueError, InvalidOperation, TypeError):
        return "Enter valid processing details.", 400

    if not (
        output_weight.is_finite()
        and waste_weight.is_finite()
    ):
        return "Weights must be finite numbers.", 400

    if output_weight < 0 or waste_weight < 0:
        return "Weights cannot be negative.", 400

    if (
        output_weight.as_tuple().exponent < -3
        or waste_weight.as_tuple().exponent < -3
    ):
        return "Use no more than 3 decimal places.", 400

    waste_type = request.form.get(
        "waste_type", ""
    ).strip()

    waste_reason = request.form.get(
        "waste_reason", ""
    ).strip()

    notes = request.form.get("notes", "").strip()

    if (
        len(waste_type) > 100
        or len(waste_reason) > 255
        or len(notes) > 10000
    ):
        return "One or more text fields are too long.", 400

    if waste_weight > 0 and not waste_type:
        return "Specify the type of recorded waste.", 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(
            dictionary=True, buffered=True
        )

        # Lock the batch to prevent duplicate completion.
        cursor.execute(
            """
            SELECT pb.*, sc.status AS cycle_status
            FROM production_batches pb
            JOIN sorting_cycles sc ON sc.cycle_id = pb.cycle_id
            WHERE pb.batch_id = %s
            FOR UPDATE
            """,
            (batch_id,)
        )
        batch = cursor.fetchone()

        if not batch:
            connection.rollback()
            return "Batch not found.", 404

        if (
            batch["status"] in ("COMPLETED", "CANCELLED")
            or batch["cycle_status"] == "CANCELLED"
        ):
            connection.rollback()
            return "This batch cannot be processed.", 400

        current_code = batch["current_stage"]

        if current_code not in STAGE_CODES:
            connection.rollback()
            return "Unknown production stage.", 400

        stage_index = STAGE_CODES.index(current_code)

        # Batches open one at a time within a cycle.
        if batch["status"] == "PENDING":
            blocking = find_blocking_batch(
                cursor, batch["cycle_id"], batch["batch_number"]
            )
            if blocking:
                connection.rollback()
                return (
                    f"This batch is waiting. Finish Sorting "
                    f"for {blocking} first.",
                    400
                )

        cursor.execute(
            """
            SELECT stage_id, stage_code
            FROM production_stages
            WHERE stage_code = %s
            """,
            (current_code,)
        )
        stage = cursor.fetchone()

        if not stage:
            connection.rollback()
            return "Current stage is not registered.", 400

        # Reject a stage that has already been completed.
        cursor.execute(
            """
            SELECT stage_record_id
            FROM production_stage_records
            WHERE batch_id = %s
              AND stage_id = %s
              AND status = 'COMPLETED'
            LIMIT 1
            """,
            (batch_id, stage["stage_id"])
        )

        if cursor.fetchone():
            connection.rollback()
            return "This stage is already completed.", 400

        # The input for Sorting is the allocated batch weight.
        # Other stages receive the previous stage's output.
        if stage_index == 0:
            input_weight = Decimal(
                str(batch["initial_weight_kg"])
            )
        else:
            previous_code = STAGE_CODES[stage_index - 1]

            cursor.execute(
                """
                SELECT psr.output_weight_kg
                FROM production_stage_records psr
                JOIN production_stages ps
                    ON ps.stage_id = psr.stage_id
                WHERE psr.batch_id = %s
                  AND ps.stage_code = %s
                  AND psr.status = 'COMPLETED'
                ORDER BY psr.stage_record_id DESC
                LIMIT 1
                """,
                (batch_id, previous_code)
            )
            previous = cursor.fetchone()

            if not previous:
                connection.rollback()
                return "Complete the previous stage first.", 400

            input_weight = Decimal(
                str(previous["output_weight_kg"])
            )

        if output_weight + waste_weight > input_weight:
            connection.rollback()
            return (
                "Output plus waste cannot exceed "
                f"the input of {input_weight:.3f} kg.",
                400
            )

        if output_weight == 0 and stage_index < 5:
            connection.rollback()
            return (
                "Output must be greater than zero "
                "to continue to the next stage.",
                400
            )

        # The current workflow uses one completed record
        # per batch per stage.
        cursor.execute(
            """
            SELECT stage_record_id
            FROM production_stage_records
            WHERE batch_id = %s AND stage_id = %s
            """,
            (batch_id, stage["stage_id"])
        )

        if cursor.fetchone():
            connection.rollback()
            return (
                "A record already exists for this stage. "
                "Review it before completing the stage.",
                400
            )

        cursor.execute(
            """
            INSERT INTO production_stage_records (
                batch_id,
                stage_id,
                processing_date,
                input_weight_kg,
                output_weight_kg,
                status,
                started_at,
                completed_at,
                notes,
                recorded_by
            )
            VALUES (
                %s, %s, %s, %s, %s,
                'COMPLETED', NOW(), NOW(), %s, %s
            )
            """,
            (
                batch_id,
                stage["stage_id"],
                processing_date,
                input_weight,
                output_weight,
                notes or None,
                session["user_id"]
            )
        )

        stage_record_id = cursor.lastrowid

        if waste_weight > 0:
            cursor.execute(
                """
                INSERT INTO production_waste_records (
                    stage_record_id,
                    waste_date,
                    waste_type,
                    waste_quantity,
                    unit,
                    waste_reason,
                    notes,
                    recorded_by
                )
                VALUES (
                    %s, %s, %s, %s, 'kg', %s, %s, %s
                )
                """,
                (
                    stage_record_id,
                    processing_date,
                    waste_type,
                    waste_weight,
                    waste_reason or None,
                    notes or None,
                    session["user_id"]
                )
            )

        if stage_index == len(STAGE_CODES) - 1:
            # Packing is the final stage.
            cursor.execute(
                """
                UPDATE production_batches
                SET status = 'COMPLETED',
                    completed_at = NOW()
                WHERE batch_id = %s
                """,
                (batch_id,)
            )
        else:
            next_stage = STAGE_CODES[stage_index + 1]

            cursor.execute(
                """
                UPDATE production_batches
                SET current_stage = %s,
                    status = 'IN_PROGRESS',
                    started_at = COALESCE(started_at, NOW())
                WHERE batch_id = %s
                """,
                (next_stage, batch_id)
            )

        # Update overall cycle progress
        # (cancelled batches are ignored).
        refresh_cycle_status(cursor, batch["cycle_id"])

        connection.commit()

        return redirect(
            url_for(
                "batch_stage",
                batch_id=batch_id,
                message="completed"
            )
        )

    except Exception:
        if connection:
            connection.rollback()

        current_app.logger.exception(
            "Unable to complete production stage"
        )

        return (
            "Unable to save stage processing. "
            "Check the VS Code terminal.",
            500
        )

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()
