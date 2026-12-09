
"""
Finished Lots

A finished lot groups one or more COMPLETED production batches
(batches that finished Packing) into a product lot.

  - contributed_quantity per batch = that batch's actual Packing output (kg)
  - quantity_produced = the actual finished quantity counted by the
    operator, in the product's unit (pcs, packs, boxes or kg)
  - a batch can belong to only one active (non-cancelled) lot
  - cancelling a lot requires a reason and frees its batches again
"""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import secrets

from flask import (
    current_app, redirect, render_template,
    request, session, url_for
)

from db import get_db_connection


PRODUCT_UNITS = ["pcs", "pack", "box", "kg"]
LOT_LOCK = "sabroso_finished_lot_creation"


def can_manage_lots():
    return session.get("role") in ("ADMIN", "PRODUCTION")


def valid_csrf():
    expected = session.get("csrf_token", "")
    supplied = request.form.get("csrf_token", "")
    return bool(
        expected and supplied
        and secrets.compare_digest(expected, supplied)
    )


def back(message="", error=""):
    params = {}
    if message:
        params["message"] = message
    if error:
        params["error"] = error
    return redirect(url_for("finished_lots", **params))


# Completed batches that are not part of any active lot,
# with their actual Packing output.
READY_BATCHES_SQL = """
    SELECT
        pb.batch_id,
        pb.batch_code,
        pb.initial_weight_kg,
        pb.completed_at,
        sc.cycle_code,
        (
            SELECT psr.output_weight_kg
            FROM production_stage_records psr
            JOIN production_stages ps ON ps.stage_id = psr.stage_id
            WHERE psr.batch_id = pb.batch_id
              AND ps.stage_code = 'PACKING'
              AND psr.status = 'COMPLETED'
            ORDER BY psr.stage_record_id DESC
            LIMIT 1
        ) AS packed_kg
    FROM production_batches pb
    JOIN sorting_cycles sc ON sc.cycle_id = pb.cycle_id
    WHERE pb.status = 'COMPLETED'
      AND NOT EXISTS (
          SELECT 1
          FROM finished_lot_batches flb
          JOIN finished_lots fl ON fl.lot_id = flb.lot_id
          WHERE flb.batch_id = pb.batch_id
            AND fl.status <> 'CANCELLED'
      )
"""


# ============================================================
# PAGE
# ============================================================

def finished_lots():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if not session.get("csrf_token"):
        session["csrf_token"] = secrets.token_hex(32)

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)

        cursor.execute(
            READY_BATCHES_SQL + " ORDER BY pb.completed_at, pb.batch_number"
        )
        ready_batches = cursor.fetchall()

        cursor.execute(
            """
            SELECT product_id, product_code, product_name,
                   description, unit, status
            FROM products
            ORDER BY status, product_name
            """
        )
        products = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                fl.lot_id, fl.lot_code, fl.production_date,
                fl.quantity_produced, fl.unit, fl.status, fl.notes,
                p.product_name, p.product_code,
                u.full_name AS recorded_by_name,
                COUNT(flb.lot_batch_id) AS batch_count,
                COALESCE(SUM(flb.contributed_quantity), 0) AS packed_kg
            FROM finished_lots fl
            JOIN products p ON p.product_id = fl.product_id
            LEFT JOIN users u ON u.user_id = fl.recorded_by
            LEFT JOIN finished_lot_batches flb ON flb.lot_id = fl.lot_id
            GROUP BY fl.lot_id, fl.lot_code, fl.production_date,
                     fl.quantity_produced, fl.unit, fl.status, fl.notes,
                     p.product_name, p.product_code, u.full_name
            ORDER BY fl.production_date DESC, fl.lot_id DESC
            """
        )
        lots = cursor.fetchall()

        cursor.execute(
            """
            SELECT flb.lot_id, flb.contributed_quantity,
                   pb.batch_id, pb.batch_code, sc.cycle_code
            FROM finished_lot_batches flb
            JOIN production_batches pb ON pb.batch_id = flb.batch_id
            JOIN sorting_cycles sc ON sc.cycle_id = pb.cycle_id
            ORDER BY pb.batch_number
            """
        )
        lot_batches = cursor.fetchall()

        for lot in lots:
            # Plain YYYY-MM-DD for both the page and the JSON data.
            lot["production_date"] = lot["production_date"].isoformat()
            lot["batches"] = [
                b for b in lot_batches if b["lot_id"] == lot["lot_id"]
            ]

        active_lots = [l for l in lots if l["status"] == "COMPLETED"]

        stats = {
            "ready_count": len(ready_batches),
            "ready_kg": sum(
                (Decimal(str(b["packed_kg"] or 0)) for b in ready_batches),
                Decimal("0")
            ),
            "lot_count": len(active_lots),
            "lot_packed_kg": sum(
                (Decimal(str(l["packed_kg"])) for l in active_lots),
                Decimal("0")
            ),
        }

        return render_template(
            "finished_lots.html",
            ready_batches=ready_batches,
            products=products,
            active_products=[p for p in products if p["status"] == "ACTIVE"],
            lots=lots,
            stats=stats,
            units=PRODUCT_UNITS,
            can_manage=can_manage_lots(),
            csrf_token=session["csrf_token"],
            today=date.today().isoformat(),
            message=request.args.get("message", ""),
            error=request.args.get("error", "")
        )

    except Exception:
        current_app.logger.exception("Unable to load finished lots")
        return "Unable to load finished lots.", 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# ============================================================
# PRODUCTS
# ============================================================

def create_product():
    if "user_id" not in session:
        return redirect(url_for("login"))
    if not can_manage_lots():
        return "Access denied.", 403
    if not valid_csrf():
        return "Invalid form session. Refresh the page.", 400

    name = request.form.get("product_name", "").strip()
    unit = request.form.get("unit", "").strip()
    description = request.form.get("description", "").strip()

    if not name or len(name) > 150:
        return back(error="Enter a product name (up to 150 characters).")
    if unit not in PRODUCT_UNITS:
        return back(error="Choose a valid unit.")
    if len(description) > 2000:
        return back(error="The description is too long.")

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)

        cursor.execute(
            "SELECT product_id FROM products WHERE LOWER(product_name) = LOWER(%s)",
            (name,)
        )
        if cursor.fetchone():
            connection.rollback()
            return back(error=f"A product named '{name}' already exists.")

        cursor.execute(
            """
            SELECT COALESCE(MAX(CAST(SUBSTRING(product_code, 5) AS UNSIGNED)), 0)
                   AS last_number
            FROM products
            WHERE product_code LIKE 'PRD-%'
            """
        )
        next_number = int(cursor.fetchone()["last_number"]) + 1

        cursor.execute(
            """
            INSERT INTO products (product_code, product_name, description, unit)
            VALUES (%s, %s, %s, %s)
            """,
            (f"PRD-{next_number:03d}", name, description or None, unit)
        )
        connection.commit()
        return back(message="product_added")

    except Exception:
        if connection:
            connection.rollback()
        current_app.logger.exception("Unable to add product")
        return "Unable to add the product. Check the VS Code terminal.", 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def toggle_product(product_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    if not can_manage_lots():
        return "Access denied.", 403
    if not valid_csrf():
        return "Invalid form session. Refresh the page.", 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE products
            SET status = IF(status = 'ACTIVE', 'INACTIVE', 'ACTIVE')
            WHERE product_id = %s
            """,
            (product_id,)
        )
        connection.commit()
        return back(message="product_updated")

    except Exception:
        if connection:
            connection.rollback()
        current_app.logger.exception("Unable to update product")
        return "Unable to update the product.", 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# ============================================================
# CREATE A FINISHED LOT
# ============================================================

def create_lot():
    if "user_id" not in session:
        return redirect(url_for("login"))
    if not can_manage_lots():
        return "Access denied.", 403
    if not valid_csrf():
        return "Invalid form session. Refresh the page.", 400

    try:
        product_id = int(request.form.get("product_id", ""))
        production_date = date.fromisoformat(
            request.form.get("production_date", "")
        )
        quantity = Decimal(request.form.get("quantity_produced", ""))
        batch_ids = sorted({
            int(value) for value in request.form.getlist("batch_ids")
        })
    except (ValueError, InvalidOperation, TypeError):
        return back(error="Enter valid lot details.")

    notes = request.form.get("notes", "").strip()

    if not batch_ids:
        return back(error="Select at least one completed batch.")
    if len(batch_ids) > 200:
        return back(error="Too many batches selected.")
    if not quantity.is_finite() or quantity <= 0:
        return back(error="Quantity produced must be greater than zero.")
    if quantity.as_tuple().exponent < -3:
        return back(error="Use no more than 3 decimal places.")
    if production_date > date.today():
        return back(error="The production date cannot be in the future.")
    if len(notes) > 10000:
        return back(error="Notes are too long.")

    connection = None
    cursor = None
    lock_acquired = False

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)

        cursor.execute("SELECT GET_LOCK(%s, 15) AS acquired", (LOT_LOCK,))
        if cursor.fetchone()["acquired"] != 1:
            return back(error="The system is busy. Please try again.")
        lock_acquired = True

        cursor.execute(
            "SELECT product_id, unit, status FROM products WHERE product_id = %s",
            (product_id,)
        )
        product = cursor.fetchone()

        if not product or product["status"] != "ACTIVE":
            connection.rollback()
            return back(error="Choose an active product.")

        # Lock the selected batches, then confirm each one is still ready.
        placeholders = ",".join(["%s"] * len(batch_ids))
        cursor.execute(
            f"SELECT batch_id FROM production_batches "
            f"WHERE batch_id IN ({placeholders}) FOR UPDATE",
            tuple(batch_ids)
        )
        cursor.fetchall()

        cursor.execute(
            READY_BATCHES_SQL + f" AND pb.batch_id IN ({placeholders})",
            tuple(batch_ids)
        )
        ready = {row["batch_id"]: row for row in cursor.fetchall()}

        missing = [b for b in batch_ids if b not in ready]
        if missing:
            connection.rollback()
            return back(
                error="Some selected batches are no longer available. "
                      "Refresh the page and try again."
            )

        if any(ready[b]["packed_kg"] is None for b in batch_ids):
            connection.rollback()
            return back(error="A selected batch has no Packing record.")

        year = production_date.year
        cursor.execute(
            """
            SELECT COALESCE(MAX(CAST(SUBSTRING_INDEX(lot_code, '-', -1)
                   AS UNSIGNED)), 0) AS last_number
            FROM finished_lots
            WHERE lot_code LIKE %s
            """,
            (f"FL-{year}-%",)
        )
        lot_code = f"FL-{year}-{int(cursor.fetchone()['last_number']) + 1:04d}"

        cursor.execute(
            """
            INSERT INTO finished_lots (
                lot_code, product_id, production_date,
                quantity_produced, unit, status, notes, recorded_by
            )
            VALUES (%s, %s, %s, %s, %s, 'COMPLETED', %s, %s)
            """,
            (
                lot_code, product_id, production_date, quantity,
                product["unit"], notes or None, session["user_id"]
            )
        )
        lot_id = cursor.lastrowid

        for batch_id in batch_ids:
            cursor.execute(
                """
                INSERT INTO finished_lot_batches
                    (lot_id, batch_id, contributed_quantity)
                VALUES (%s, %s, %s)
                """,
                (lot_id, batch_id, ready[batch_id]["packed_kg"])
            )

        connection.commit()
        return back(message="lot_created")

    except Exception:
        if connection:
            connection.rollback()
        current_app.logger.exception("Unable to create finished lot")
        return "Unable to create the finished lot. Check the VS Code terminal.", 500

    finally:
        if connection and lock_acquired:
            try:
                release = connection.cursor(buffered=True)
                release.execute("SELECT RELEASE_LOCK(%s)", (LOT_LOCK,))
                release.fetchall()
                release.close()
            except Exception:
                current_app.logger.exception("Could not release lot lock")
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# ============================================================
# CANCEL A FINISHED LOT
# ============================================================

def cancel_lot(lot_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    if not can_manage_lots():
        return "Access denied.", 403
    if not valid_csrf():
        return "Invalid form session. Refresh the page.", 400

    reason = request.form.get("reason", "").strip()
    if not reason or len(reason) > 255:
        return back(error="Enter a reason (up to 255 characters) for cancelling the lot.")

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)

        cursor.execute(
            "SELECT lot_code, status FROM finished_lots WHERE lot_id = %s FOR UPDATE",
            (lot_id,)
        )
        lot = cursor.fetchone()

        if not lot:
            connection.rollback()
            return "Finished lot not found.", 404

        if lot["status"] == "CANCELLED":
            connection.rollback()
            return back(error=f"{lot['lot_code']} is already cancelled.")

        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        user = session.get("full_name") or f"User {session.get('user_id')}"
        log = (
            f"[{stamp}] Cancelled by {user}; its batches are available "
            f"for a new lot. Reason: {reason}"
        )

        cursor.execute(
            """
            UPDATE finished_lots
            SET status = 'CANCELLED',
                notes = CONCAT_WS('\n', notes, %s)
            WHERE lot_id = %s
            """,
            (log, lot_id)
        )
        connection.commit()
        return back(message="lot_cancelled")

    except Exception:
        if connection:
            connection.rollback()
        current_app.logger.exception("Unable to cancel finished lot")
        return "Unable to cancel the lot.", 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()
