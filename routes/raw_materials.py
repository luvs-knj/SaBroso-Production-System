
import secrets
import uuid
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


# ==========================================
# HELPERS
# ==========================================

def logged_in():
    return "user_id" in session


def can_manage_materials():
    return session.get("role") in ("ADMIN", "INVENTORY")


def get_csrf_token():
    if not session.get("csrf_token"):
        session["csrf_token"] = secrets.token_hex(32)

    return session["csrf_token"]


def valid_csrf():
    submitted = request.form.get("csrf_token", "")
    expected = session.get("csrf_token", "")

    return bool(
        submitted
        and expected
        and secrets.compare_digest(submitted, expected)
    )


def validate_material_form():

    data = {
        "material_name": request.form.get(
            "material_name", ""
        ).strip(),

        "description": request.form.get(
            "description", ""
        ).strip(),

        "unit": request.form.get(
            "unit", ""
        ).strip(),

        "minimum_stock": request.form.get(
            "minimum_stock", ""
        ).strip(),

        "status": request.form.get(
            "status", ""
        ).strip()
    }

    if not data["material_name"]:
        return data, None, "Material name is required."

    if len(data["material_name"]) > 150:
        return data, None, "Material name is too long."

    if data["unit"] not in ("kg", "g", "pcs", "pack", "L"):
        return data, None, "Choose a valid unit."

    if data["status"] not in ("ACTIVE", "INACTIVE"):
        return data, None, "Choose a valid status."

    try:
        minimum = Decimal(data["minimum_stock"])

    except (InvalidOperation, ValueError):
        return data, None, "Enter a valid minimum stock."

    if (
        not minimum.is_finite()
        or minimum < 0
        or minimum > Decimal("99999999999.999")
        or minimum.as_tuple().exponent < -3
    ):
        return (
            data,
            None,
            "Minimum stock must be non-negative "
            "with at most three decimal places."
        )

    return data, minimum, None


# ==========================================
# LIST AND ADD RAW MATERIALS
# ==========================================

def raw_materials():

    if not logged_in():
        return redirect(url_for("login"))

    can_manage = can_manage_materials()
    csrf_token = get_csrf_token()

    error = None
    form_data = {}
    open_modal = False

    if request.method == "POST":

        if not can_manage:
            return "Access denied.", 403

        if not valid_csrf():
            return (
                "Invalid form session. Refresh and try again.",
                400
            )

        form_data, minimum, error = validate_material_form()
        open_modal = True

        if not error:

            connection = None
            cursor = None

            try:
                connection = get_db_connection()
                cursor = connection.cursor()

                temporary_code = (
                    "TMP-" + uuid.uuid4().hex
                )

                cursor.execute(
                    """
                    INSERT INTO raw_materials (
                        material_code,
                        material_name,
                        description,
                        unit,
                        minimum_stock,
                        status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        temporary_code,
                        form_data["material_name"],
                        form_data["description"] or None,
                        form_data["unit"],
                        minimum,
                        form_data["status"]
                    )
                )

                material_id = cursor.lastrowid

                material_code = f"RM-{material_id:03d}"

                cursor.execute(
                    """
                    UPDATE raw_materials
                    SET material_code = %s
                    WHERE material_id = %s
                    """,
                    (material_code, material_id)
                )

                connection.commit()

                return redirect(
                    url_for(
                        "raw_materials",
                        message="added"
                    )
                )

            except Exception:
                if connection:
                    connection.rollback()

                current_app.logger.exception(
                    "Failed to add raw material"
                )

                error = (
                    "Unable to add material. "
                    "Please try again."
                )

            finally:
                if cursor:
                    cursor.close()

                if connection:
                    connection.close()

    # Load all materials
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                material_id,
                material_code,
                material_name,
                description,
                unit,
                minimum_stock,
                status
            FROM raw_materials
            ORDER BY material_id DESC
            """
        )

        materials = cursor.fetchall()

    except Exception:
        current_app.logger.exception(
            "Failed to load raw materials"
        )
        return "Unable to load raw materials.", 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return render_template(
        "raw_materials.html",
        materials=materials,
        can_manage=can_manage,
        csrf_token=csrf_token,
        error=error,
        form_data=form_data,
        open_modal=open_modal,
        message=request.args.get("message", "")
    )


# ==========================================
# EDIT RAW MATERIAL
# ==========================================

def edit_raw_material(material_id):

    if not logged_in():
        return redirect(url_for("login"))

    if not can_manage_materials():
        return "Access denied.", 403

    if not valid_csrf():
        return (
            "Invalid form session. Refresh and try again.",
            400
        )

    data, minimum, error = validate_material_form()

    if error:
        return error, 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE raw_materials
            SET
                material_name = %s,
                description = %s,
                unit = %s,
                minimum_stock = %s,
                status = %s
            WHERE material_id = %s
            """,
            (
                data["material_name"],
                data["description"] or None,
                data["unit"],
                minimum,
                data["status"],
                material_id
            )
        )

        # Check whether the record exists.
        cursor.execute(
            """
            SELECT material_id
            FROM raw_materials
            WHERE material_id = %s
            """,
            (material_id,)
        )

        if cursor.fetchone() is None:
            connection.rollback()
            return "Material not found.", 404

        connection.commit()

        return redirect(
            url_for(
                "raw_materials",
                message="updated"
            )
        )

    except Exception:
        if connection:
            connection.rollback()

        current_app.logger.exception(
            "Failed to update raw material"
        )

        return "Unable to update material.", 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ==========================================
# DELETE / DEACTIVATE RAW MATERIAL
# ==========================================

def delete_raw_material(material_id):

    if not logged_in():
        return redirect(url_for("login"))

    if not can_manage_materials():
        return "Access denied.", 403

    if not valid_csrf():
        return (
            "Invalid form session. Refresh and try again.",
            400
        )

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        # Soft delete:
        # Keep historical production records.
        cursor.execute(
            """
            UPDATE raw_materials
            SET status = 'INACTIVE'
            WHERE material_id = %s
            """,
            (material_id,)
        )

        cursor.execute(
            """
            SELECT material_id
            FROM raw_materials
            WHERE material_id = %s
            """,
            (material_id,)
        )

        if cursor.fetchone() is None:
            connection.rollback()
            return "Material not found.", 404

        connection.commit()

        return redirect(
            url_for(
                "raw_materials",
                message="deleted"
            )
        )

    except Exception:
        if connection:
            connection.rollback()

        current_app.logger.exception(
            "Failed to deactivate raw material"
        )

        return "Unable to deactivate material.", 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()
