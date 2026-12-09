
import sqlite3
from pathlib import Path

# Connect to your existing library database
db_path = Path(__file__).resolve().parent / "library.db"

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Check whether fine_amount already exists
cursor.execute("PRAGMA table_info(borrowings)")
columns = [column[1] for column in cursor.fetchall()]

if "fine_amount" not in columns:
    cursor.execute("""
        ALTER TABLE borrowings
        ADD COLUMN fine_amount INTEGER NOT NULL DEFAULT 0
    """)
    conn.commit()
    print("fine_amount column added successfully!")
else:
    print("fine_amount column already exists!")

conn.close()
