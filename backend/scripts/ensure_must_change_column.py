"""Ensure `must_change_password` column exists on `users` table.

Run this script from the backend folder (within virtualenv):

python scripts/ensure_must_change_column.py

It will detect SQLite or Postgres from the configured DATABASE_URL and add
the column if it does not exist.
"""
import sys
from pathlib import Path

# Ensure the backend package directory is on sys.path so `import app` works
BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from sqlalchemy import create_engine, inspect, text
from app.config.settings import get_settings


def main():
    settings = get_settings()
    db_url = settings.resolved_database_url
    engine = create_engine(db_url)
    inspector = inspect(engine)

    if "users" not in inspector.get_table_names():
        print("'users' table not found — create tables via app.core.database.create_tables() or run your migrations.")
        return

    cols = [c["name"] for c in inspector.get_columns("users")]
    cols = [c["name"] for c in inspector.get_columns("users")]

    # Add must_change_password if missing
    if "must_change_password" not in cols:
        print("Adding 'must_change_password' column to 'users' table...")
        if db_url.startswith("sqlite"):
            with engine.connect() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT 0"))
        else:
            with engine.connect() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT FALSE"))
    else:
        print("Column 'must_change_password' already exists.")

    # Add is_admin if missing
    if "is_admin" not in cols:
        print("Adding 'is_admin' column to 'users' table...")
        if db_url.startswith("sqlite"):
            with engine.connect() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT 0"))
        else:
            with engine.connect() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT FALSE"))
    else:
        print("Column 'is_admin' already exists.")

    print("Done.")


if __name__ == "__main__":
    main()
