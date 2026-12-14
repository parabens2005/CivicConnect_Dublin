import os
import sqlite3
from pathlib import Path
from getpass import getpass
from werkzeug.security import generate_password_hash

instance = Path(os.environ.get("CIVIC_INSTANCE", "instance-demo"))
db_path = instance / "civic.sqlite3"

if not db_path.is_file():
    raise SystemExit("Database not found.")

print(f"Database: {db_path.resolve()}")
password = getpass("Enter new password: ")
confirm = getpass("Confirm new password: ")

if len(password) < 12:
    raise SystemExit("Password must contain at least 12 characters.")

if password != confirm:
    raise SystemExit("Passwords do not match.")

with sqlite3.connect(db_path) as conn:
    count = conn.execute("SELECT COUNT(*) FROM users WHERE email LIKE ?", ("%@demo.invalid",)).fetchone()[0]
    if not count:
        raise SystemExit("No demonstration accounts in this database. Check CIVIC_INSTANCE.")
    result = conn.execute(
        """
        UPDATE users
        SET password = ?,
            auth_version = auth_version + 1
        WHERE email LIKE ?
        """,
        (generate_password_hash(password), "%@demo.invalid")
    )

    print(f"{result.rowcount} account passwords reset successfully.")