
from getpass import getpass
from werkzeug.security import generate_password_hash
from db import get_db_connection

connection = None
cursor = None

try:
    print("=== SaBroso Administrator Setup ===")

    full_name = input("Full name: ").strip()
    username = input("Username: ").strip()
    email = input("Email: ").strip()

    password = getpass("Password: ")
    confirm_password = getpass("Confirm password: ")

    if not full_name or not username or not email:
        raise ValueError("All account details are required.")

    if len(password) < 4:
        raise ValueError("Password must have at least 12 characters.")

    if password != confirm_password:
        raise ValueError("Passwords do not match.")

    connection = get_db_connection()
    cursor = connection.cursor()

    # Only allow initial setup when no users exist
    cursor.execute("SELECT COUNT(*) FROM users")
    user_count = cursor.fetchone()[0]

    if user_count != 0:
        raise ValueError(
            "Setup stopped: the users table is not empty."
        )

    password_hash = generate_password_hash(password)

    cursor.execute(
        """
        INSERT INTO users
        (full_name, username, email,
         password_hash, role, status)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            full_name,
            username,
            email,
            password_hash,
            "ADMIN",
            "ACTIVE"
        )
    )

    connection.commit()

    print("\nAdministrator account created successfully!")

except Exception as error:
    if connection:
        connection.rollback()
    print(f"\nSetup failed: {error}")

finally:
    if cursor:
        cursor.close()
    if connection:
        connection.close()
