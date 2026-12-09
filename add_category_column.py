
import sqlite3

# Connect to your existing database
conn = sqlite3.connect("library.db")

cursor = conn.cursor()

# Check whether category column already exists
cursor.execute("PRAGMA table_info(books)")

columns = [column[1] for column in cursor.fetchall()]

if "category" not in columns:

    cursor.execute(
        "ALTER TABLE books ADD COLUMN category VARCHAR(100)"
    )

    conn.commit()

    print("Category column added successfully!")

else:

    print("Category column already exists!")

conn.close()
