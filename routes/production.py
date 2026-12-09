
import secrets
from datetime import date
from decimal import Decimal

from flask import (
    current_app,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from db import get_db_connection


BATCH_WEIGHT = Decimal("15.000")
MAX_BATCHES = 24
PRODUCTION_LOCK = "sabroso_production_creation"


def can_manage_production():
    return session.get("role") in ("ADMIN", "PRODUCTION")


def valid_csrf():
    expected = session.get("csrf_token", "")
    submitted = request.form.get("csrf_token", "")

    return bool(
        expected
        and submitted
        and secrets.compare_digest(expected, submitted)
    )


# ============================================================
# PRODUCTION PAGE
# ============================================================

def production():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if not session.get("csrf_token"):
        session["csrf_token"] = secrets.token_hex(32)

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(
            dictionary=True,
            buffered=True
        )

        # Load sorting cycles
        cursor.execute(
            """
            SELECT
                sc.cycle_id,
                sc.cycle_code,
                sc.production_year,
                sc.cycle_sequence,
                sc.total_batches,
                sc.planned_weight_kg,
                sc.sorting_date,
                sc.status,
                sc.notes,
                COUNT(pb.batch_id) AS created_batches
            FROM sorting_cycles sc
            LEFT JOIN production_batches pb
                ON pb.cycle_id = sc.cycle_id
            GROUP BY
                sc.cycle_id,
                sc.cycle_code,
                sc.production_year,
                sc.cycle_sequence,
                sc.total_batches,
                sc.planned_weight_kg,
                sc.sorting_date,
                sc.status,
                sc.notes
            ORDER BY sc.cycle_id DESC
            """
        )

        cycles = cursor.fetchall()

        # Load batches with their progress.
        # current_weight_kg = output of the latest completed
        # stage, or the initial weight if nothing is recorded.
        cursor.execute(
            """
            SELECT
                pb.batch_id,
                pb.cycle_id,
                pb.batch_number,
                pb.batch_code,
                pb.initial_weight_kg,
                pb.current_stage,
                pb.status,
                sc.cycle_code,

                COALESCE(
                    (
                        SELECT psr.output_weight_kg
                        FROM production_stage_records psr
                        JOIN production_stages ps
                            ON ps.stage_id = psr.stage_id
                        WHERE psr.batch_id = pb.batch_id
                          AND psr.status = 'COMPLETED'
                        ORDER BY ps.stage_order DESC
                        LIMIT 1
                    ),
                    pb.initial_weight_kg
                ) AS current_weight_kg,

                (
                    SELECT COALESCE(SUM(pwr.waste_quantity), 0)
                    FROM production_waste_records pwr
                    JOIN production_stage_records psr
                        ON psr.stage_record_id = pwr.stage_record_id
                    WHERE psr.batch_id = pb.batch_id
                ) AS total_waste_kg,

                (
                    SELECT COUNT(*)
                    FROM production_stage_records psr
                    WHERE psr.batch_id = pb.batch_id
                      AND psr.status = 'COMPLETED'
                ) AS completed_stages,

                -- Waiting = pending while an earlier batch of the
                -- same cycle has not finished Sorting yet.
                (
                    pb.status = 'PENDING'
                    AND EXISTS (
                        SELECT 1
                        FROM production_batches earlier
                        WHERE earlier.cycle_id = pb.cycle_id
                          AND earlier.batch_number < pb.batch_number
                          AND earlier.status = 'PENDING'
                    )
                ) AS is_waiting

            FROM production_batches pb
            JOIN sorting_cycles sc
                ON sc.cycle_id = pb.cycle_id
            ORDER BY pb.cycle_id DESC, pb.batch_number
            """
        )

        batches = cursor.fetchall()

        for batch in batches:
            batch["is_waiting"] = bool(batch["is_waiting"])

        # Only open batches are listed in the batches table.
        open_batches = [b for b in batches if not b["is_waiting"]]
        waiting_count = len(batches) - len(open_batches)

        for cycle in cycles:
            cycle["batches"] = [
                batch
                for batch in batches
                if batch["cycle_id"] == cycle["cycle_id"]
            ]

        # Load available cacao from received deliveries
        cursor.execute(
            """
            SELECT
                di.delivery_item_id,
                rm.material_name,
                rm.material_code,
                rmd.delivery_number,
                rmd.delivery_date,
                di.quantity_received,
                COALESCE(
                    SUM(
                        CASE
                            WHEN msm.movement_type IN (
                                'RECEIPT',
                                'RETURN',
                                'ADJUSTMENT_IN'
                            )
                            THEN msm.quantity

                            WHEN msm.movement_type IN (
                                'PRODUCTION_OUT',
                                'ADJUSTMENT_OUT'
                            )
                            THEN -msm.quantity

                            ELSE 0
                        END
                    ),
                    0
                ) AS available_kg

            FROM delivery_items di

            JOIN raw_material_deliveries rmd
                ON di.delivery_id = rmd.delivery_id

            JOIN raw_materials rm
                ON di.material_id = rm.material_id

            LEFT JOIN material_stock_movements msm
                ON msm.delivery_item_id = di.delivery_item_id

            WHERE rmd.status = 'RECEIVED'
              AND rm.status = 'ACTIVE'
              AND LOWER(rm.unit) = 'kg'
              AND (
                  LOWER(rm.material_name) LIKE '%cacao%'
                  OR LOWER(rm.material_name) LIKE '%cocoa%'
              )

            GROUP BY
                di.delivery_item_id,
                rm.material_name,
                rm.material_code,
                rmd.delivery_number,
                rmd.delivery_date,
                di.quantity_received

            HAVING available_kg > 0

            ORDER BY
                rmd.delivery_date,
                di.delivery_item_id
            """
        )

        stock_sources = cursor.fetchall()

        total_available = sum(
            (
                Decimal(str(row["available_kg"]))
                for row in stock_sources
            ),
            Decimal("0")
        )

        return render_template(
            "production.html",
            cycles=cycles,
            batches=open_batches,
            waiting_count=waiting_count,
            stock_sources=stock_sources,
            total_available=total_available,
            batch_weight=BATCH_WEIGHT,
            max_batches=MAX_BATCHES,
            today=date.today().isoformat(),
            can_manage=can_manage_production(),
            csrf_token=session["csrf_token"],
            message=request.args.get("message", ""),
            error=request.args.get("error", "")
        )

    except Exception:
        current_app.logger.exception(
            "Unable to load production page"
        )
        return "Unable to load production records.", 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ============================================================
# CREATE SORTING CYCLE AND ALLOCATE CACAO
# ============================================================

def create_cycle():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if not can_manage_production():
        return "Access denied.", 403

    if not valid_csrf():
        return "Invalid form session. Refresh the page.", 400

    # Validate batch count
    try:
        total_batches = int(
            request.form.get("total_batches", "0")
        )
    except (ValueError, TypeError):
        return "Invalid number of batches.", 400

    if total_batches < 1 or total_batches > MAX_BATCHES:
        return "Choose between 1 and 24 batches.", 400

    # Validate sorting date
    sorting_date = request.form.get(
        "sorting_date", ""
    ).strip()

    notes = request.form.get(
        "notes", ""
    ).strip()

    try:
        selected_date = date.fromisoformat(sorting_date)
    except ValueError:
        return "Invalid sorting date.", 400

    if len(notes) > 10000:
        return "Notes are too long.", 400

    required_kg = BATCH_WEIGHT * total_batches
    production_year = selected_date.year

    connection = None
    cursor = None
    lock_acquired = False

    try:
        connection = get_db_connection()

        # Buffered cursor prevents unread-result errors.
        cursor = connection.cursor(
            dictionary=True,
            buffered=True
        )

        # Obtain a MySQL advisory lock to serialize
        # sorting-cycle creation and batch numbering.
        cursor.execute(
            "SELECT GET_LOCK(%s, 15) AS acquired",
            (PRODUCTION_LOCK,)
        )

        lock_result = cursor.fetchone()

        if (
            not lock_result
            or lock_result["acquired"] != 1
        ):
            return (
                "Production is busy. Please try again.",
                503
            )

        lock_acquired = True

        # Lock eligible received delivery items.
        cursor.execute(
            """
            SELECT
                di.delivery_item_id

            FROM delivery_items di

            JOIN raw_material_deliveries rmd
                ON di.delivery_id = rmd.delivery_id

            JOIN raw_materials rm
                ON di.material_id = rm.material_id

            WHERE rmd.status = 'RECEIVED'
              AND rm.status = 'ACTIVE'
              AND LOWER(rm.unit) = 'kg'
              AND (
                  LOWER(rm.material_name) LIKE '%cacao%'
                  OR LOWER(rm.material_name) LIKE '%cocoa%'
              )

            ORDER BY di.delivery_item_id

            FOR UPDATE
            """
        )

        source_ids = [
            row["delivery_item_id"]
            for row in cursor.fetchall()
        ]

        if not source_ids:
            connection.rollback()
            return (
                "No received cacao inventory is available.",
                400
            )

        placeholders = ",".join(
            ["%s"] * len(source_ids)
        )

        # Calculate current available inventory.
        cursor.execute(
            f"""
            SELECT
                delivery_item_id,

                COALESCE(
                    SUM(
                        CASE
                            WHEN movement_type IN (
                                'RECEIPT',
                                'RETURN',
                                'ADJUSTMENT_IN'
                            )
                            THEN quantity

                            WHEN movement_type IN (
                                'PRODUCTION_OUT',
                                'ADJUSTMENT_OUT'
                            )
                            THEN -quantity

                            ELSE 0
                        END
                    ),
                    0
                ) AS available_kg

            FROM material_stock_movements

            WHERE delivery_item_id IN ({placeholders})

            GROUP BY delivery_item_id
            """,
            tuple(source_ids)
        )

        balances = {
            row["delivery_item_id"]:
                Decimal(str(row["available_kg"]))
            for row in cursor.fetchall()
        }

        available_total = sum(
            (
                balances.get(
                    source_id,
                    Decimal("0")
                )
                for source_id in source_ids
            ),
            Decimal("0")
        )

        if available_total < required_kg:
            connection.rollback()

            return (
                f"Insufficient cacao inventory. "
                f"Required: {required_kg:.3f} kg. "
                f"Available: {available_total:.3f} kg.",
                400
            )

        # Get next cycle sequence for the selected year.
        cursor.execute(
            """
            SELECT
                COALESCE(
                    MAX(cycle_sequence),
                    0
                ) AS last_sequence

            FROM sorting_cycles

            WHERE production_year = %s
            """,
            (production_year,)
        )

        
        sequence = int(cursor.fetchone()["last_sequence"]) + 1


        # Get next batch number for the selected year.
        cursor.execute(
            """
            SELECT
                COALESCE(
                    MAX(pb.batch_number),
                    0
                ) AS last_batch

            FROM production_batches pb

            JOIN sorting_cycles sc
                ON pb.cycle_id = sc.cycle_id

            WHERE sc.production_year = %s
            """,
            (production_year,)
        )

        
        start_batch = int(cursor.fetchone()["last_batch"]) + 1


        end_batch = (
            start_batch + total_batches - 1
        )

        cycle_code = (
            f"SC-{production_year}-{sequence:04d}"
        )

        # Create the sorting cycle.
        cursor.execute(
            """
            INSERT INTO sorting_cycles (
                cycle_code,
                production_year,
                cycle_sequence,
                start_batch_number,
                end_batch_number,
                total_batches,
                planned_weight_kg,
                sorting_date,
                status,
                notes,
                created_by
            )

            VALUES (
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                %s,
                'PLANNED',
                %s,
                %s
            )
            """,
            (
                cycle_code,
                production_year,
                sequence,
                start_batch,
                end_batch,
                total_batches,
                required_kg,
                selected_date,
                notes or None,
                session["user_id"]
            )
        )

        cycle_id = cursor.lastrowid

        # Keep track of the available balance
        # while assigning cacao to individual batches.
        remaining_balances = balances.copy()

        for batch_number in range(
            start_batch,
            end_batch + 1
        ):

            batch_code = (
                f"PB-{production_year}-{batch_number:05d}"
            )

            # Create one 15 kg batch.
            cursor.execute(
                """
                INSERT INTO production_batches (
                    cycle_id,
                    batch_number,
                    batch_code,
                    initial_weight_kg,
                    current_stage,
                    status
                )

                VALUES (
                    %s,
                    %s,
                    %s,
                    %s,
                    'SORTING',
                    'PENDING'
                )
                """,
                (
                    cycle_id,
                    batch_number,
                    batch_code,
                    BATCH_WEIGHT
                )
            )

            batch_id = cursor.lastrowid

            remaining = BATCH_WEIGHT

            # Allocate stock from received delivery items.
            for source_id in source_ids:

                if remaining <= 0:
                    break

                available = remaining_balances.get(
                    source_id,
                    Decimal("0")
                )

                if available <= 0:
                    continue

                allocated = min(
                    available,
                    remaining
                )

                # Record which delivery item supplied
                # this production batch.
                cursor.execute(
                    """
                    INSERT INTO material_allocations (
                        batch_id,
                        delivery_item_id,
                        allocated_quantity,
                        notes,
                        recorded_by
                    )

                    VALUES (
                        %s,
                        %s,
                        %s,
                        %s,
                        %s
                    )
                    """,
                    (
                        batch_id,
                        source_id,
                        allocated,
                        "Initial cacao allocation",
                        session["user_id"]
                    )
                )

                # Deduct allocated cacao from
                # available raw-material inventory.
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

                    VALUES (
                        %s,
                        'PRODUCTION_OUT',
                        %s,
                        %s,
                        %s,
                        %s
                    )
                    """,
                    (
                        source_id,
                        allocated,
                        batch_code,
                        "Allocated to production batch",
                        session["user_id"]
                    )
                )

                remaining_balances[source_id] -= allocated
                remaining -= allocated

            # Never allow an incomplete allocation.
            if remaining != Decimal("0"):
                raise RuntimeError(
                    "Unable to complete batch allocation."
                )

        # Save cycle, batches, allocations,
        # and stock deductions together.
        connection.commit()

        return redirect(
            url_for(
                "production",
                message="created"
            )
        )

    except Exception:
        if connection:
            connection.rollback()

        current_app.logger.exception(
            "Unable to create sorting cycle"
        )

        return (
            "Unable to create production cycle. "
            "Check the VS Code terminal for details.",
            500
        )

    finally:
        # Release the advisory lock using
        # a separate buffered cursor.
        if connection and lock_acquired:
            try:
                release_cursor = connection.cursor(
                    buffered=True
                )

                try:
                    release_cursor.execute(
                        "SELECT RELEASE_LOCK(%s)",
                        (PRODUCTION_LOCK,)
                    )
                    release_cursor.fetchall()

                finally:
                    release_cursor.close()

            except Exception:
                current_app.logger.exception(
                    "Could not release production lock"
                )

        if cursor:
            cursor.close()

        if connection:
            connection.close()
