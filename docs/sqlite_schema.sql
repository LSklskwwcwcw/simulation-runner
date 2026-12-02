CREATE TABLE IF NOT EXISTS job (
    job_id     TEXT    PRIMARY KEY,
    action     TEXT    NOT NULL,
    status     TEXT    NOT NULL CHECK (status IN ('success', 'failed', 'timeout')),
    attempts   INTEGER NOT NULL CHECK (attempts >= 1),
    exit_code  INTEGER CHECK (exit_code IS NULL OR exit_code >= 0),
    timed_out  INTEGER NOT NULL CHECK (timed_out IN (0, 1)),
    duration   REAL    NOT NULL CHECK (duration >= 0)
);


