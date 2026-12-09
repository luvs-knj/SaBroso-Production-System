
from flask import (
    current_app,
    redirect,
    render_template,
    session,
    url_for,
)

from db import get_db_connection


def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    stats = {
        "raw_cacao_stock": 0.0,
        "active_cycles": 0,
        "production_batches": 0,
        "finished_lots": 0
    }

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        # Raw cacao stock
        cursor.execute(
            """
            SELECT COALESCE(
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
                ), 0
            )
            FROM material_stock_movements AS msm

            INNER JOIN delivery_items AS di
                ON msm.delivery_item_id = di.delivery_item_id

            INNER JOIN raw_materials AS rm
                ON di.material_id = rm.material_id

            INNER JOIN raw_material_deliveries AS rmd
                ON di.delivery_id = rmd.delivery_id

            WHERE rmd.status = 'RECEIVED'
              AND rm.status = 'ACTIVE'
              AND LOWER(rm.unit) = 'kg'
              AND (
                  LOWER(rm.material_name) LIKE '%cacao%'
                  OR LOWER(rm.material_name) LIKE '%cocoa%'
              )
            """
        )

        stats["raw_cacao_stock"] = float(
            cursor.fetchone()[0]
        )

        # Active sorting cycles
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM sorting_cycles
            WHERE status = 'IN_PROGRESS'
            """
        )
        stats["active_cycles"] = cursor.fetchone()[0]

        # Production batches
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM production_batches
            WHERE status != 'CANCELLED'
            """
        )
        stats["production_batches"] = cursor.fetchone()[0]

        # Completed finished lots
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM finished_lots
            WHERE status = 'COMPLETED'
            """
        )
        stats["finished_lots"] = cursor.fetchone()[0]

    except Exception:
        current_app.logger.exception(
            "Failed to load dashboard statistics"
        )
        return "Unable to load dashboard statistics.", 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return render_template(
        "dashboard.html",
        stats=stats
    )
