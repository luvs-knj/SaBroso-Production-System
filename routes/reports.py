
"""
Production Reports

All figures come from recorded data only (no assumed waste or yields).
The date range filters:
  - deliveries by delivery_date
  - stock usage by movement_date
  - stage processing by processing_date
  - waste by waste_date
  - completed batches by completed_at
  - sorting cycles by sorting_date
  - finished lots by production_date
Raw material stock is always the current balance.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal

from flask import (
    current_app, redirect, render_template, request, session, url_for
)

from db import get_db_connection


CACAO_FILTER = """
    rm.status = 'ACTIVE'
    AND LOWER(rm.unit) = 'kg'
    AND (LOWER(rm.material_name) LIKE '%cacao%'
         OR LOWER(rm.material_name) LIKE '%cocoa%')
"""


def D(value):
    """Database number -> Decimal (None becomes 0)."""
    return Decimal(str(value)) if value is not None else Decimal("0")


def percent(part, whole):
    part, whole = D(part), D(whole)
    return (part / whole * 100) if whole > 0 else None


def date_presets(today):
    first_this_month = today.replace(day=1)
    last_month_end = first_this_month - timedelta(days=1)
    return [
        ("This month", first_this_month, today),
        ("Last month", last_month_end.replace(day=1), last_month_end),
        ("Last 30 days", today - timedelta(days=29), today),
        ("This year", today.replace(month=1, day=1), today),
    ]


def reports():
    if "user_id" not in session:
        return redirect(url_for("login"))

    today = date.today()

    try:
        start = date.fromisoformat(request.args.get("start", ""))
    except ValueError:
        start = today.replace(day=1)

    try:
        end = date.fromisoformat(request.args.get("end", ""))
    except ValueError:
        end = today

    if start > end:
        start, end = end, start

    # Inclusive range on DATETIME columns: [start 00:00, end+1 00:00)
    start_dt = datetime.combine(start, datetime.min.time())
    end_dt = datetime.combine(end + timedelta(days=1), datetime.min.time())

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)

        # ---------- Summary ----------

        cursor.execute(
            f"""
            SELECT COALESCE(SUM(di.quantity_received), 0) AS kg,
                   COUNT(DISTINCT rmd.delivery_id) AS deliveries
            FROM delivery_items di
            JOIN raw_material_deliveries rmd ON rmd.delivery_id = di.delivery_id
            JOIN raw_materials rm ON rm.material_id = di.material_id
            WHERE rmd.status = 'RECEIVED'
              AND rmd.delivery_date BETWEEN %s AND %s
              AND {CACAO_FILTER}
            """,
            (start, end)
        )
        received = cursor.fetchone()

        cursor.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN movement_type = 'PRODUCTION_OUT'
                                  THEN quantity END), 0) AS allocated,
                COALESCE(SUM(CASE WHEN movement_type = 'RETURN'
                                  THEN quantity END), 0) AS returned
            FROM material_stock_movements
            WHERE movement_date >= %s AND movement_date < %s
            """,
            (start_dt, end_dt)
        )
        usage = cursor.fetchone()

        # Batches completed in range, with their packed output.
        cursor.execute(
            """
            SELECT
                COUNT(*) AS batches,
                COALESCE(SUM(pb.initial_weight_kg), 0) AS initial_kg,
                COALESCE(SUM(packed.output_weight_kg), 0) AS packed_kg
            FROM production_batches pb
            LEFT JOIN (
                SELECT psr.batch_id, psr.output_weight_kg
                FROM production_stage_records psr
                JOIN production_stages ps ON ps.stage_id = psr.stage_id
                WHERE ps.stage_code = 'PACKING' AND psr.status = 'COMPLETED'
            ) packed ON packed.batch_id = pb.batch_id
            WHERE pb.status = 'COMPLETED'
              AND pb.completed_at >= %s AND pb.completed_at < %s
            """,
            (start_dt, end_dt)
        )
        completed = cursor.fetchone()

        cursor.execute(
            """
            SELECT COUNT(*) AS records
            FROM production_stage_records
            WHERE status = 'COMPLETED'
              AND processing_date BETWEEN %s AND %s
            """,
            (start, end)
        )
        stage_record_count = cursor.fetchone()["records"]

        cursor.execute(
            """
            SELECT COALESCE(SUM(waste_quantity), 0) AS kg, COUNT(*) AS entries
            FROM production_waste_records
            WHERE waste_date BETWEEN %s AND %s
            """,
            (start, end)
        )
        waste_total = cursor.fetchone()

        cursor.execute(
            """
            SELECT COUNT(*) AS lots
            FROM finished_lots
            WHERE status = 'COMPLETED'
              AND production_date BETWEEN %s AND %s
            """,
            (start, end)
        )
        lot_count = cursor.fetchone()["lots"]

        summary = {
            "received_kg": D(received["kg"]),
            "deliveries": received["deliveries"],
            "allocated_kg": D(usage["allocated"]),
            "returned_kg": D(usage["returned"]),
            "net_used_kg": D(usage["allocated"]) - D(usage["returned"]),
            "batches_completed": completed["batches"],
            "completed_initial_kg": D(completed["initial_kg"]),
            "completed_packed_kg": D(completed["packed_kg"]),
            "overall_yield": percent(completed["packed_kg"], completed["initial_kg"]),
            "stage_records": stage_record_count,
            "waste_kg": D(waste_total["kg"]),
            "waste_entries": waste_total["entries"],
            "lots": lot_count,
        }

        # ---------- Stage performance ----------

        cursor.execute(
            """
            SELECT
                ps.stage_code, ps.stage_name, ps.stage_order,
                COUNT(psr.stage_record_id) AS records,
                COALESCE(SUM(psr.input_weight_kg), 0) AS input_kg,
                COALESCE(SUM(psr.output_weight_kg), 0) AS output_kg,
                COALESCE(SUM(w.waste_kg), 0) AS waste_kg
            FROM production_stages ps
            LEFT JOIN production_stage_records psr
                ON psr.stage_id = ps.stage_id
               AND psr.status = 'COMPLETED'
               AND psr.processing_date BETWEEN %s AND %s
            LEFT JOIN (
                SELECT stage_record_id, SUM(waste_quantity) AS waste_kg
                FROM production_waste_records
                GROUP BY stage_record_id
            ) w ON w.stage_record_id = psr.stage_record_id
            GROUP BY ps.stage_id, ps.stage_code, ps.stage_name, ps.stage_order
            ORDER BY ps.stage_order
            """,
            (start, end)
        )
        stages = cursor.fetchall()

        for stage in stages:
            stage["input_kg"] = D(stage["input_kg"])
            stage["output_kg"] = D(stage["output_kg"])
            stage["waste_kg"] = D(stage["waste_kg"])
            stage["unaccounted_kg"] = (
                stage["input_kg"] - stage["output_kg"] - stage["waste_kg"]
            )
            stage["yield"] = percent(stage["output_kg"], stage["input_kg"])
            stage["waste_pct"] = percent(stage["waste_kg"], stage["input_kg"])

        # ---------- Waste by type ----------

        cursor.execute(
            """
            SELECT
                pwr.waste_type,
                GROUP_CONCAT(DISTINCT ps.stage_name
                             ORDER BY ps.stage_order SEPARATOR ', ') AS stages,
                COUNT(*) AS entries,
                COALESCE(SUM(pwr.waste_quantity), 0) AS kg
            FROM production_waste_records pwr
            JOIN production_stage_records psr
                ON psr.stage_record_id = pwr.stage_record_id
            JOIN production_stages ps ON ps.stage_id = psr.stage_id
            WHERE pwr.waste_date BETWEEN %s AND %s
            GROUP BY pwr.waste_type
            ORDER BY kg DESC
            """,
            (start, end)
        )
        waste_types = cursor.fetchall()
        max_waste = max((D(w["kg"]) for w in waste_types), default=Decimal("0"))

        for row in waste_types:
            row["kg"] = D(row["kg"])
            row["share"] = percent(row["kg"], summary["waste_kg"])
            row["bar"] = float(row["kg"] / max_waste * 100) if max_waste > 0 else 0

        # ---------- Sorting cycles ----------

        cursor.execute(
            """
            SELECT
                sc.cycle_id, sc.cycle_code, sc.sorting_date, sc.status,
                COUNT(pb.batch_id) AS total_batches,
                SUM(pb.status = 'COMPLETED') AS completed_batches,
                SUM(pb.status IN ('PENDING', 'IN_PROGRESS')) AS active_batches,
                SUM(pb.status = 'CANCELLED') AS cancelled_batches,
                COALESCE(SUM(CASE WHEN pb.status = 'COMPLETED'
                                  THEN pb.initial_weight_kg END), 0) AS completed_initial_kg
            FROM sorting_cycles sc
            LEFT JOIN production_batches pb ON pb.cycle_id = sc.cycle_id
            WHERE sc.sorting_date BETWEEN %s AND %s
            GROUP BY sc.cycle_id, sc.cycle_code, sc.sorting_date, sc.status
            ORDER BY sc.sorting_date DESC, sc.cycle_id DESC
            """,
            (start, end)
        )
        cycles = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                pb.cycle_id,
                COALESCE(SUM(CASE WHEN ps.stage_code = 'PACKING'
                                   AND pb.status = 'COMPLETED'
                                  THEN psr.output_weight_kg END), 0) AS packed_kg,
                COALESCE(SUM(w.waste_kg), 0) AS waste_kg
            FROM production_batches pb
            JOIN production_stage_records psr ON psr.batch_id = pb.batch_id
            JOIN production_stages ps ON ps.stage_id = psr.stage_id
            LEFT JOIN (
                SELECT stage_record_id, SUM(waste_quantity) AS waste_kg
                FROM production_waste_records
                GROUP BY stage_record_id
            ) w ON w.stage_record_id = psr.stage_record_id
            WHERE psr.status = 'COMPLETED'
            GROUP BY pb.cycle_id
            """
        )
        cycle_totals = {row["cycle_id"]: row for row in cursor.fetchall()}

        for cycle in cycles:
            totals = cycle_totals.get(cycle["cycle_id"], {})
            cycle["packed_kg"] = D(totals.get("packed_kg"))
            cycle["waste_kg"] = D(totals.get("waste_kg"))
            cycle["yield"] = percent(cycle["packed_kg"], cycle["completed_initial_kg"])
            for key in ("completed_batches", "active_batches", "cancelled_batches"):
                cycle[key] = int(cycle[key] or 0)

        # ---------- Finished lots by product ----------

        cursor.execute(
            """
            SELECT
                p.product_name, fl.unit,
                COUNT(DISTINCT fl.lot_id) AS lots,
                COALESCE(SUM(fl.quantity_produced), 0) AS quantity,
                COALESCE(SUM(lb.packed_kg), 0) AS packed_kg
            FROM finished_lots fl
            JOIN products p ON p.product_id = fl.product_id
            LEFT JOIN (
                SELECT lot_id, SUM(contributed_quantity) AS packed_kg
                FROM finished_lot_batches
                GROUP BY lot_id
            ) lb ON lb.lot_id = fl.lot_id
            WHERE fl.status = 'COMPLETED'
              AND fl.production_date BETWEEN %s AND %s
            GROUP BY p.product_id, p.product_name, fl.unit
            ORDER BY p.product_name
            """,
            (start, end)
        )
        lot_products = cursor.fetchall()

        # ---------- Raw material stock (current) ----------

        cursor.execute(
            """
            SELECT
                rm.material_code, rm.material_name, rm.unit,
                rm.minimum_stock, rm.status,
                COALESCE(SUM(CASE WHEN msm.movement_type IN
                        ('RECEIPT', 'ADJUSTMENT_IN') THEN msm.quantity END), 0) AS received,
                COALESCE(SUM(CASE WHEN msm.movement_type IN
                        ('PRODUCTION_OUT', 'ADJUSTMENT_OUT') THEN msm.quantity END), 0) AS used,
                COALESCE(SUM(CASE WHEN msm.movement_type = 'RETURN'
                        THEN msm.quantity END), 0) AS returned
            FROM raw_materials rm
            LEFT JOIN delivery_items di ON di.material_id = rm.material_id
            LEFT JOIN raw_material_deliveries rmd
                ON rmd.delivery_id = di.delivery_id AND rmd.status = 'RECEIVED'
            LEFT JOIN material_stock_movements msm
                ON msm.delivery_item_id = di.delivery_item_id
               AND rmd.delivery_id IS NOT NULL
            GROUP BY rm.material_id, rm.material_code, rm.material_name,
                     rm.unit, rm.minimum_stock, rm.status
            ORDER BY rm.status, rm.material_name
            """
        )
        materials = cursor.fetchall()

        for material in materials:
            material["balance"] = (
                D(material["received"]) + D(material["returned"]) - D(material["used"])
            )
            material["low"] = (
                material["status"] == "ACTIVE"
                and material["balance"] < D(material["minimum_stock"])
            )

        max_stage_input = max(
            (s["input_kg"] for s in stages), default=Decimal("0")
        )

        return render_template(
            "reports.html",
            start=start,
            end=end,
            presets=date_presets(today),
            summary=summary,
            stages=stages,
            max_stage_input=max_stage_input,
            waste_types=waste_types,
            cycles=cycles,
            lot_products=lot_products,
            materials=materials,
            generated_at=datetime.now(),
            generated_by=session.get("full_name", ""),
        )

    except Exception:
        current_app.logger.exception("Unable to load reports")
        return "Unable to load reports. Check the VS Code terminal.", 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()
