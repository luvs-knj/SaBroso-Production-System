
import secrets

from flask import (
    current_app,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from db import get_db_connection


def login():

    if request.method == "GET":
        if "user_id" in session:
            return redirect(url_for("dashboard"))

        return render_template("login.html")

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT user_id, full_name, username,
                   password_hash, role, status
            FROM users
            WHERE username = %s
            LIMIT 1
            """,
            (username,)
        )

        user = cursor.fetchone()

        if (
            user
            and user["status"] == "ACTIVE"
            and check_password_hash(
                user["password_hash"],
                password
            )
        ):
            session.clear()

            session["user_id"] = user["user_id"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]
            session["csrf_token"] = secrets.token_hex(32)

            return redirect(url_for("dashboard"))

        return render_template(
            "login.html",
            error="Invalid username or password."
        ), 401

    except Exception:
        current_app.logger.exception("Login error")

        return render_template(
            "login.html",
            error="Unable to sign in right now."
        ), 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


def logout():
    session.clear()
    return redirect(url_for("login"))
