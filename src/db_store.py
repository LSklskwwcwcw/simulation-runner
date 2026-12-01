import sqlite3
from pathlib import Path
sql = '''CREATE TABLE IF NOT EXISTS job (
    job_id TEXT PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('success', 'failed', 'timeout')),
    returncode INTEGER,
    duration REAL NOT NULL CHECK (duration >= 0)
); '''

insertaql = 'INSERT OR REPLACE INTO job (job_id, status, returncode, duration) VALUES (?, ?, ?, ?)'

searchsql ='SELECT job_id, status, returncode, duration FROM job WHERE status = ?'
def init_db(db_path):
    conn = None
    try:
        with sqlite3.connect(db_path) as conn:
            conn.execute(sql)
            conn.commit()
    finally:
        if conn is not None:
            conn.close()

def save_job_result(db_path, job_id, status, returncode, duration):
    conn = None
    try:
        with sqlite3.connect(db_path) as conn:
            conn.execute(insertaql,(job_id, status, returncode, duration))
            conn.commit()
    finally:
        if conn is not None:
            conn.close()

def get_jobs_by_status(db_path, status):
    conn = None
    try:
        with sqlite3.connect(db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor  = conn.execute(searchsql,(status,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    finally:
        if conn is not None:
            conn.close()

def save_job_results_batch(db_path, results):
    if not results:
        return
    conn = None
    try:
        init_db(db_path)
        with sqlite3.connect(db_path) as conn:
            conn.executemany(insertaql, results)
        return len(results)
    except sqlite3.IntegrityError as e:
        print(f"IntegrityError: {e}")
        raise
    finally:
        if conn is not None:
            conn.close()