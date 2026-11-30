CREATE TABLE IF NOT EXISTS job (
    job_id TEXT PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('success', 'failed', 'timeout')),
    returncode INTEGER,
    duration REAL NOT NULL CHECK (duration >= 0),
);