records = [
    ("job_001", "success", 1.2),
    ("job_002", "failed", 0.8),
    ("job_003", "success", -5.0),  # 违反 CHECK(duration >= 0) 约束
]

import sqlite3

def init_db(conn):
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            job_id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            duration REAL CHECK(duration >= 0)
        );
    """)

def demo_commit_per_row():
    conn = sqlite3.connect(":memory:")
    init_db(conn)
    for rec in records:
        try:
            conn.execute("INSERT INTO jobs VALUES (?, ?, ?)", rec)
            conn.commit()
        except sqlite3.IntegrityError as e:
            print(f"Error inserting record {rec}: {e}")

    cursor = conn.cursor()
    cursor.execute("SELECT * FROM jobs")
    print(cursor.fetchall())
    conn.close()

def demo_atomic_transaction():
    conn = sqlite3.connect(":memory:")
    init_db(conn)
    try:
        with conn:
            for rec in records:
                conn.execute("INSERT INTO jobs VALUES (?, ?, ?)", rec)
    except sqlite3.IntegrityError as e:
        print(f"Transaction failed: {e}")

    cursor = conn.cursor()
    cursor.execute("SELECT * FROM jobs")
    print(cursor.fetchall())
    conn.close()


if __name__ == "__main__":
    print("Demo: Commit per row")
    demo_commit_per_row()
    print("\nDemo: Atomic transaction")
    demo_atomic_transaction()
