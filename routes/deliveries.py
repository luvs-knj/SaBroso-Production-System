
import secrets
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import (
    current_app,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from db import get_db_connection


MAX_QTY = Decimal("99999999999.999")
MAX_COST = Decimal("999999999999.99")


def can_manage():
    return session.get("role") in ("ADMIN", "INVENTORY")


def csrf_token():
    if not session.get("csrf_token"):
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def valid_csrf():
    expected = session.get("csrf_token", "")
    supplied = request.form.get("csrf_token", "")
    return bool(
        expected and supplied
        and secrets.compare_digest(expected, supplied)
    )


def parse_decimal(value, maximum, places, allow_zero=False):
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError("Invalid numeric value.")

    if not number.is_finite():
        raise ValueError("Invalid numeric value.")

    if number < 0 or (number == 0 and not allow_zero):
        raise ValueError("Quantity or cost is out of range.")

    if number > maximum:
        raise ValueError("Quantity or cost is too large.")

    if number.as_tuple().exponent < -places:
        raise ValueError("Too many decimal places.")

    return number


def deliveries():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                d.delivery_id,
                d.delivery_number,
                d.supplier_name,
                d.delivery_date,
                d.reference_number,
                d.status,
                d.notes,
                d.created_at,
                COUNT(i.delivery_item_id) AS item_count,
                COALESCE(SUM(i.quantity_received), 0)
                    AS total_quantity
            FROM raw_material_deliveries d
            LEFT JOIN delivery_items i
                ON d.delivery_id = i.delivery_id
            GROUP BY
                d.delivery_id,
                d.delivery_number,
                d.supplier_name,
                d.delivery_date,
                d.reference_number,
                d.status,
                d.notes,
                d.created_at
            ORDER BY d.delivery_id DESC
            """
        )
        records = cursor.fetchall()

        cursor.execute(
            """
            SELECT material_id, material_code,
                   material_name, unit
            FROM raw_materials
            WHERE status = 'ACTIVE'
            ORDER BY material_name
            """
        )
        materials = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                i.delivery_item_id,
                i.delivery_id,
                i.quantity_received,
                i.unit_cost,
                i.notes,
                m.material_code,
                m.material_name,
                m.unit
            FROM delivery_items i
            JOIN raw_materials m
                ON i.material_id = m.material_id
            ORDER BY i.delivery_item_id
            """
        )
        items = cursor.fetchall()

        for record in records:
            record["items"] = [
                item for item in items
                if item["delivery_id"] == record["delivery_id"]
            ]

    except Exception:
        current_app.logger.exception("Load deliveries error")
        return "Unable to load deliveries.", 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()

    return render_template(
        "deliveries.html",
        deliveries=records,
        materials=materials,
        can_manage=can_manage(),
        csrf_token=csrf_token(),
        today=date.today().isoformat(),
        message=request.args.get("message", ""),
    )


def add_delivery():

    if "user_id" not in session:
        return redirect(url_for("login"))

    if not can_manage():
        return "Access denied.", 403

    if not valid_csrf():
        return "Invalid form session.", 400

    supplier = request.form.get("supplier_name", "").strip()
    delivery_date = request.form.get("delivery_date", "").strip()
    reference = request.form.get("reference_number", "").strip()
    notes = request.form.get("notes", "").strip()

    material_ids = request.form.getlist("material_id[]")
    quantities = request.form.getlist("quantity[]")
    costs = request.form.getlist("unit_cost[]")
    item_notes = request.form.getlist("item_notes[]")

    if len(supplier) > 150 or len(reference) > 100:
        return "Supplier or reference is too long.", 400

    if len(notes) > 10000:
        return "Notes are too long.", 400

    try:
        date.fromisoformat(delivery_date)
    except ValueError:
        return "Invalid delivery date.", 400

    count = len(material_ids)

    if not count or count > 100:
        return "Add between 1 and 100 material items.", 400

    if not (
        count == len(quantities)
        == len(costs)
        == len(item_notes)
    ):
        return "Incomplete delivery items.", 400

    parsed_items = []
    seen = set()

    try:
        for index in range(count):
            material_id = int(material_ids[index])

            if material_id <= 0 or material_id in seen:
                raise ValueError("Duplicate or invalid material.")

            seen.add(material_id)

            quantity = parse_decimal(
                quantities[index], MAX_QTY, 3
            )

            raw_cost = costs[index].strip()
            cost = (
                parse_decimal(raw_cost, MAX_COST, 2, True)
                if raw_cost else None
            )

            note = item_notes[index].strip()
            if len(note) > 10000:
                raise ValueError("Item notes are too long.")

            parsed_items.append(
                (material_id, quantity, cost, note or None)
            )

    except (ValueError, TypeError):
        return "Check material selections and quantities.", 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        placeholders = ",".join(["%s"] * len(seen))
        cursor.execute(
            f"""
            SELECT material_id
            FROM raw_materials
            WHERE status = 'ACTIVE'
              AND material_id IN ({placeholders})
            """,
            tuple(seen)
        )

        valid_ids = {row[0] for row in cursor.fetchall()}

        if valid_ids != seen:
            return "One or more materials are unavailable.", 400

        # UUID-based unique number, no duplicate numbering race.
        number = "DEL-" + uuid.uuid4().hex[:16].upper()

        cursor.execute(
            """
            INSERT INTO raw_material_deliveries (
                delivery_number,
                supplier_name,
                delivery_date,
                reference_number,
                status,
                notes,
                recorded_by
            )
            VALUES (%s, %s, %s, %s, 'DRAFT', %s, %s)
            """,
            (
                number,
                supplier or None,
                delivery_date,
                reference or None,
                notes or None,
                session["user_id"]
            )
        )

        delivery_id = cursor.lastrowid

        cursor.executemany(
            """
            INSERT INTO delivery_items (
                delivery_id,
                material_id,
                quantity_received,
                unit_cost,
                notes
            )
            VALUES (%s, %s, %s, %s, %s)
            """,
            [
                (delivery_id, *item)
                for item in parsed_items
            ]
        )

        connection.commit()

        return redirect(
            url_for("deliveries", message="added")
        )

    except Exception:
        if connection:
            connection.rollback()

        current_app.logger.exception("Create delivery error")
        return "Unable to save delivery.", 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def receive_delivery(delivery_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    if not can_manage():
        return "Access denied.", 403

    if not valid_csrf():
        return "Invalid form session.", 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Lock the delivery to prevent double receiving.
        cursor.execute(
            """
            SELECT delivery_id, status, reference_number
            FROM raw_material_deliveries
            WHERE delivery_id = %s
            FOR UPDATE
            """,
            (delivery_id,)
        )

        delivery = cursor.fetchone()

        if not delivery:
            connection.rollback()
            return "Delivery not found.", 404

        if delivery["status"] != "DRAFT":
            connection.rollback()
            return "Only draft deliveries can be received.", 409

        cursor.execute(
            """
            SELECT delivery_item_id, quantity_received
            FROM delivery_items
            WHERE delivery_id = %s
            """,
            (delivery_id,)
        )

        items = cursor.fetchall()

        if not items:
            connection.rollback()
            return "Delivery has no items.", 400

        for item in items:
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
                VALUES (%s, 'RECEIPT', %s, %s, %s, %s)
                """,
                (
                    item["delivery_item_id"],
                    item["quantity_received"],
                    delivery["reference_number"],
                    "Received through delivery confirmation",
                    session["user_id"]
                )
            )

        cursor.execute(
            """
            UPDATE raw_material_deliveries
            SET status = 'RECEIVED'
            WHERE delivery_id = %s
            """,
            (delivery_id,)
        )

        connection.commit()

        return redirect(
            url_for("deliveries", message="received")
        )

    except Exception:
        if connection:
            connection.rollback()

        current_app.logger.exception("Receive delivery error")
        return "Unable to receive delivery.", 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


def cancel_delivery(delivery_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    if not can_manage():
        return "Access denied.", 403

    if not valid_csrf():
        return "Invalid form session.", 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE raw_material_deliveries
            SET status = 'CANCELLED'
            WHERE delivery_id = %s
              AND status = 'DRAFT'
            """,
            (delivery_id,)
        )

        if cursor.rowcount != 1:
            connection.rollback()
            return "Only draft deliveries can be cancelled.", 409

        connection.commit()

        return redirect(
            url_for("deliveries", message="cancelled")
        )

    except Exception:
        if connection:
            connection.rollback()

        current_app.logger.exception("Cancel delivery error")
        return "Unable to cancel delivery.", 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()
