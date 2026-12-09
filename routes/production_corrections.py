
"""
Production corrections:
  - Undo the latest completed stage of a batch
  - Cancel a batch (returns stock if no stage was processed)
  - Cancel a whole sorting cycle (only while all batches are pending)

Records are never silently deleted without a trace: every correction
requires a reason, which is appended to the batch / cycle notes.
"""

from datetime import datetime
import secrets

from flask import (
    current_app, redirect, request, session, url_for
)

from db import get_db_connection


MAX_REASON_LENGTH = 255


# ============================================================
# SHARED HELPERS
# ============================================================

def can_correct_production():
    return session.get("role") in ("ADMIN", "PRODUCTION")


def valid_csrf():
    expected = session.get("csrf_token", "")
    supplied = request.form.get("csrf_token", "")

    return bool(
        expected
        and supplied
        and secrets.compare_digest(expected, supplied)
    )


def read_reason():
    """Return the cleaned reason, or None if it is invalid."""
    reason = request.form.get("reason", "").strip()

    if not reason or len(reason) > MAX_REASON_LENGTH:
        return None

    return reason


def log_line(action, reason):
    """Build one line of the correction log stored in notes."""
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    user = session.get("full_name") or f"User {session.get('user_id')}"

    return f"[{stamp}] {action} by {user}. Reason: {reason}"


def return_batch_stock(cursor, batch_id, batch_code, reason):
    """
    Give back the cacao allocated to a batch by creating a RETURN
    movement for each delivery item it was taken from.
    Returns the total kilograms returned.
    """
    cursor.execute(
        """
        SELECT delivery_item_id,
               SUM(allocated_quantity) AS quantity
        FROM material_allocations
        WHERE batch_id = %s
        GROUP BY delivery_item_id
        """,
        (batch_id,)
    )
    allocations = cursor.fetchall()

    total_returned = 0

    for allocation in allocations:
        cursor.execute(
            """
            INSERT INTO material_stock_movements (
                delivery_item_id,
                movement_type,
                quantity,
                reference_number,
                notes,
                recorded_by
            )
            VALUES (%s, 'RETURN', %s, %s, %s, %s)
            """,
            (
                allocation["delivery_item_id"],
                allocation["quantity"],
                batch_code,
                f"Returned from cancelled batch. Reason: {reason}",
                session["user_id"]
            )
        )
        total_returned += allocation["quantity"]

    return total_returned


def refresh_cycle_status(cursor, cycle_id):
    """
    Recalculate a sorting cycle's status from its batches.
    Cancelled batches are ignored when deciding completion.
    """
    cursor.execute(
        """
        SELECT
            COUNT(*) AS total,
            SUM(status = 'CANCELLED') AS cancelled,
            SUM(status = 'COMPLETED') AS completed,
            SUM(status = 'PENDING') AS pending
        FROM production_batches
        WHERE cycle_id = %s
        """,
        (cycle_id,)
    )
    counts = cursor.fetchone()

    total = int(counts["total"] or 0)
    cancelled = int(counts["cancelled"] or 0)
    completed = int(counts["completed"] or 0)
    pending = int(counts["pending"] or 0)
    active = total - cancelled

    if total == 0 or active == 0:
        status = "CANCELLED"
    elif completed == active:
        status = "COMPLETED"
    elif pending == active:
        status = "PLANNED"
    else:
        status = "IN_PROGRESS"

    cursor.execute(
        "UPDATE sorting_cycles SET status = %s WHERE cycle_id = %s",
        (status, cycle_id)
    )

    return status


def back_to_batch(batch_id, message="", error=""):
    params = {"batch_id": batch_id}
    if message:
        params["message"] = message
    if error:
        params["error"] = error
    return redirect(url_for("batch_stage", **params))


def back_to_production(message="", error=""):
    params = {}
    if message:
        params["message"] = message
    if error:
        params["error"] = error
    return redirect(url_for("production", **params))


# ============================================================
# UNDO LATEST STAGE
# ============================================================

def undo_batch_stage(batch_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if not can_correct_production():
        return "Access denied.", 403

    if not valid_csrf():
        return "Invalid form session. Refresh the page.", 400

    reason = read_reason()
    if not reason:
        return back_to_batch(
            batch_id,
            error="Enter a reason (up to 255 characters) "
                  "for undoing the stage."
        )

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)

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
            batch["status"] == "CANCELLED"
            or batch["cycle_status"] == "CANCELLED"
        ):
            connection.rollback()
            return back_to_batch(
                batch_id,
                error="A cancelled batch cannot be changed."
            )

        # Latest completed stage of this batch.
        cursor.execute(
            """
            SELECT psr.stage_record_id, psr.input_weight_kg,
                   psr.output_weight_kg, ps.stage_code,
                   ps.stage_name, ps.stage_order
            FROM production_stage_records psr
            JOIN production_stages ps ON ps.stage_id = psr.stage_id
            WHERE psr.batch_id = %s
              AND psr.status = 'COMPLETED'
            ORDER BY ps.stage_order DESC, psr.stage_record_id DESC
            LIMIT 1
            FOR UPDATE
            """,
            (batch_id,)
        )
        record = cursor.fetchone()

        if not record:
            connection.rollback()
            return back_to_batch(
                batch_id,
                error="There is no completed stage to undo."
            )

        cursor.execute(
            """
            SELECT COALESCE(SUM(waste_quantity), 0) AS waste
            FROM production_waste_records
            WHERE stage_record_id = %s
            """,
            (record["stage_record_id"],)
        )
        waste = cursor.fetchone()["waste"]

        cursor.execute(
            "DELETE FROM production_waste_records "
            "WHERE stage_record_id = %s",
            (record["stage_record_id"],)
        )

        cursor.execute(
            "DELETE FROM production_stage_records "
            "WHERE stage_record_id = %s",
            (record["stage_record_id"],)
        )

        # Any stage records left after the undo?
        cursor.execute(
            """
            SELECT COUNT(*) AS remaining
            FROM production_stage_records
            WHERE batch_id = %s AND status = 'COMPLETED'
            """,
            (batch_id,)
        )
        remaining = int(cursor.fetchone()["remaining"])

        new_status = "IN_PROGRESS" if remaining else "PENDING"

        note = log_line(
            f"Undid {record['stage_name']} "
            f"(input {record['input_weight_kg']} kg, "
            f"output {record['output_weight_kg']} kg, "
            f"waste {waste} kg)",
            reason
        )

        cursor.execute(
            """
            UPDATE production_batches
            SET current_stage = %s,
                status = %s,
                completed_at = NULL,
                started_at = CASE WHEN %s = 'PENDING'
                                  THEN NULL ELSE started_at END,
                notes = CONCAT_WS('\n', notes, %s)
            WHERE batch_id = %s
            """,
            (
                record["stage_code"],
                new_status,
                new_status,
                note,
                batch_id
            )
        )

        refresh_cycle_status(cursor, batch["cycle_id"])

        connection.commit()

        return back_to_batch(batch_id, message="undone")

    except Exception:
        if connection:
            connection.rollback()
        current_app.logger.exception("Unable to undo batch stage")
        return (
            "Unable to undo the stage. Check the VS Code terminal.",
            500
        )

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# ============================================================
# CANCEL A BATCH
# ============================================================

def cancel_batch(batch_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if not can_correct_production():
        return "Access denied.", 403

    if not valid_csrf():
        return "Invalid form session. Refresh the page.", 400

    reason = read_reason()
    if not reason:
        return back_to_batch(
            batch_id,
            error="Enter a reason (up to 255 characters) "
                  "for cancelling the batch."
        )

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)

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

        if batch["status"] in ("COMPLETED", "CANCELLED"):
            connection.rollback()
            return back_to_batch(
                batch_id,
                error="Completed or cancelled batches "
                      "cannot be cancelled."
            )

        cursor.execute(
            """
            SELECT COUNT(*) AS processed
            FROM production_stage_records
            WHERE batch_id = %s
            """,
            (batch_id,)
        )
        processed = int(cursor.fetchone()["processed"])

        if processed == 0:
            # Nothing was processed: the cacao goes back to stock.
            returned = return_batch_stock(
                cursor, batch_id, batch["batch_code"], reason
            )
            action = f"Cancelled batch; {returned} kg returned to stock"
        else:
            action = (
                "Cancelled batch during "
                f"{batch['current_stage'].title()}; "
                "processed cacao treated as consumed"
            )

        cursor.execute(
            """
            UPDATE production_batches
            SET status = 'CANCELLED',
                notes = CONCAT_WS('\n', notes, %s)
            WHERE batch_id = %s
            """,
            (log_line(action, reason), batch_id)
        )

        refresh_cycle_status(cursor, batch["cycle_id"])

        connection.commit()

        return back_to_batch(batch_id, message="cancelled")

    except Exception:
        if connection:
            connection.rollback()
        current_app.logger.exception("Unable to cancel batch")
        return (
            "Unable to cancel the batch. Check the VS Code terminal.",
            500
        )

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# ============================================================
# CANCEL A WHOLE SORTING CYCLE
# ============================================================

def cancel_cycle(cycle_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    if not can_correct_production():
        return "Access denied.", 403

    if not valid_csrf():
        return "Invalid form session. Refresh the page.", 400

    reason = read_reason()
    if not reason:
        return back_to_production(
            error="Enter a reason (up to 255 characters) "
                  "for cancelling the cycle."
        )

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)

        cursor.execute(
            """
            SELECT cycle_id, cycle_code, status
            FROM sorting_cycles
            WHERE cycle_id = %s
            FOR UPDATE
            """,
            (cycle_id,)
        )
        cycle = cursor.fetchone()

        if not cycle:
            connection.rollback()
            return "Sorting cycle not found.", 404

        if cycle["status"] == "CANCELLED":
            connection.rollback()
            return back_to_production(
                error=f"{cycle['cycle_code']} is already cancelled."
            )

        cursor.execute(
            """
            SELECT batch_id, batch_code, status
            FROM production_batches
            WHERE cycle_id = %s
            FOR UPDATE
            """,
            (cycle_id,)
        )
        batches = cursor.fetchall()

        cursor.execute(
            """
            SELECT COUNT(*) AS processed
            FROM production_stage_records psr
            JOIN production_batches pb ON pb.batch_id = psr.batch_id
            WHERE pb.cycle_id = %s
            """,
            (cycle_id,)
        )
        processed = int(cursor.fetchone()["processed"])

        started = [
            b for b in batches
            if b["status"] not in ("PENDING", "CANCELLED")
        ]

        if started or processed:
            connection.rollback()
            return back_to_production(
                error=f"{cycle['cycle_code']} already has processed "
                      "batches. Cancel individual batches instead."
            )

        total_returned = 0

        for batch in batches:
            if batch["status"] != "PENDING":
                continue  # already cancelled and returned earlier

            returned = return_batch_stock(
                cursor, batch["batch_id"], batch["batch_code"], reason
            )
            total_returned += returned

            cursor.execute(
                """
                UPDATE production_batches
                SET status = 'CANCELLED',
                    notes = CONCAT_WS('\n', notes, %s)
                WHERE batch_id = %s
                """,
                (
                    log_line(
                        f"Cancelled with cycle {cycle['cycle_code']}; "
                        f"{returned} kg returned to stock",
                        reason
                    ),
                    batch["batch_id"]
                )
            )

        cursor.execute(
            """
            UPDATE sorting_cycles
            SET status = 'CANCELLED',
                notes = CONCAT_WS('\n', notes, %s)
            WHERE cycle_id = %s
            """,
            (
                log_line(
                    f"Cancelled cycle; {total_returned} kg "
                    "returned to stock",
                    reason
                ),
                cycle_id
            )
        )

        connection.commit()

        return back_to_production(message="cycle_cancelled")

    except Exception:
        if connection:
            connection.rollback()
        current_app.logger.exception("Unable to cancel sorting cycle")
        return (
            "Unable to cancel the cycle. Check the VS Code terminal.",
            500
        )

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()
