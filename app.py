
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, session, url_for

from db import get_db_connection
from routes import register_routes

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("SECRET_KEY is missing from .env")


@app.route("/")
def home():
    return redirect(url_for("dashboard"))


@app.route("/test-db")
def test_database():
    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute("SHOW TABLES")

        tables = [row[0] for row in cursor.fetchall()]

        return jsonify({
            "status": "success",
            "message": "Connected to SaBroso database!",
            "total_tables": len(tables),
            "tables": tables
        })

    except Exception:
        app.logger.exception("Database connection error")
        return jsonify({
            "status": "error",
            "message": "Database connection failed."
        }), 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# Register all module routes.
register_routes(app)


if __name__ == "__main__":
    # APP_HOST=0.0.0.0 in .env lets phones on the same Wi-Fi open the
    # system (http://<this-PC's-IP>:5001). Default: this PC only.
    host = os.getenv("APP_HOST", "127.0.0.1")

    # The debug tool must never be reachable from other devices,
    # so debug mode is only on when the app is local-only.
    debug = host in ("127.0.0.1", "localhost")

    app.run(debug=debug, host=host, port=5001)
