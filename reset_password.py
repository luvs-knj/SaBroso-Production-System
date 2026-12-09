
from getpass import getpass
from werkzeug.security import generate_password_hash
from db import get_db_connection

# Resets the password of an existing user account.
# Run from the project folder:  python reset_password.py

connection = None
cursor = None

try:
    print("=== SaBroso Password Reset ===")

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT user_id, username, full_name, role, status
        FROM users
        ORDER BY user_id
        """
    )
    users = cursor.fetchall()

    if not users:
        raise ValueError(
            "No user accounts exist. Run create_admin.py instead."
        )

    print("\nExisting accounts:")
    for user in users:
        print(
            f"  {user['username']:<20} {user['full_name']:<25} "
            f"{user['role']:<12} {user['status']}"
        )

    username = input("\nUsername to reset: ").strip()

    account = next(
        (u for u in users if u["username"] == username),
        None
    )

    if not account:
        raise ValueError("That username does not exist.")

    password = getpass("New password: ")
    confirm_password = getpass("Confirm new password: ")

    if len(password) < 4:
        raise ValueError("Password must have at least 4 characters.")

    if password != confirm_password:
        raise ValueError("Passwords do not match.")

    cursor.execute(
        """
        UPDATE users
        SET password_hash = %s
        WHERE user_id = %s
        """,
        (generate_password_hash(password), account["user_id"])
    )

    connection.commit()

    print(f"\nPassword updated for '{username}'.")

    if account["status"] != "ACTIVE":
        print(
            "Note: this account's status is "
            f"{account['status']}, so it still cannot log in "
            "until its status is ACTIVE."
        )

except Exception as error:
    if connection:
        connection.rollback()
    print(f"\nReset failed: {error}")

finally:
    if cursor:
        cursor.close()
    if connection:
        connection.close()
