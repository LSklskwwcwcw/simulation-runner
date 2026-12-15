import sqlite3
from pathlib import Path
sql1 = '''CREATE TABLE IF NOT EXISTS job (
    job_id TEXT PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('success', 'failed', 'timeout')),
    returncode INTEGER,
    duration REAL NOT NULL CHECK (duration >= 0)
); '''

ALLOWED_TRANSITIONS = {
    "pending": {"running"},
    "running": {"success", "failed", "timeout"},
    "success": set(),
    "failed": set(),
    "timeout": set(),
}

insertaql = 'INSERT OR REPLACE INTO job (job_id, status, returncode, duration) VALUES (?, ?, ?, ?)'

searchsql ='SELECT job_id, status, returncode, duration FROM job WHERE status = ?'
def init_db(db_path):
    conn = None
    try:
        with sqlite3.connect(db_path) as conn:
            conn.execute(sql1)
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

sql = '''CREATE TABLE IF NOT EXISTS job_states (
    job_id TEXT PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('pending', 'running', 'success', 'failed', 'timeout')),
    returncode INTEGER,
    duration REAL CHECK (duration IS NULL OR duration >= 0)
);'''


def init_state_db(db_path):
    conn = None
    try:
        with sqlite3.connect(db_path) as conn:
            conn.execute(sql)
            conn.commit()
    finally:
        if conn is not None:
            conn.close()

def register_job(db_path, job_id):
    conn = None
    try:
        with sqlite3.connect(db_path) as conn:
            conn.execute("INSERT INTO job_states (job_id, status, returncode, duration) VALUES (?, 'pending', NULL, NULL)", (job_id,))
            conn.commit()
    except sqlite3.IntegrityError as e:
        print(f"IntegrityError: {e}")
        raise
    finally:
        if conn is not None:
            conn.close()

def transition_job(db_path, job_id, to_status, returncode=None, duration=None):
    conn = None
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.execute("SELECT status FROM job_states WHERE job_id = ?", (job_id,))
            row = cursor.fetchone()
            if row is None:
                raise ValueError(f"Job ID {job_id} not found in the database.")
            current_status = row[0]
            if to_status  not in ALLOWED_TRANSITIONS.get(current_status, set()):
                raise ValueError(f"Invalid transition from {current_status} to {to_status} for job ID {job_id}.")
            update_cursor = conn.execute(
                """
                UPDATE job_states SET status = ?, returncode = ?, duration = ? WHERE job_id = ? AND status = ?""",
                (to_status, returncode, duration, job_id, current_status),)
            if update_cursor.rowcount != 1:
                raise ValueError(f"Failed to update job ID {job_id}. It may have been modified concurrently.")
            return True
    finally:
        if conn is not None:
            conn.close()


def get_job_state(db_path, job_id):
    conn = None
    try:
        with sqlite3.connect(db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("SELECT job_id, status, returncode, duration FROM job_states WHERE job_id = ?", (job_id,))
            row = cursor.fetchone()
            if row is None:
                raise ValueError(f"Job ID {job_id} not found in the database.")
            return dict(row)
    finally:
        if conn is not None:
            conn.close()

def get_jobs_by_state(db_path, status):
    conn = None
    try:
        with sqlite3.connect(db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute("SELECT job_id, status, returncode, duration FROM job_states WHERE status = ?", (status,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    finally:
        if conn is not None:
            conn.close()
