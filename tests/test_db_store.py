import pytest
import sqlite3
from pathlib import Path
from src.db_store import init_db,save_job_result,get_jobs_by_status,save_job_results_batch


def test_init_and_save_query(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(db_path)
    success_job = save_job_result(db_path=db_path,job_id="job_001",status='success',returncode=0,duration=0.8)
    failed_job = save_job_result(db_path=db_path,job_id="job_002",status='failed',returncode=1,duration=1.2)
    timeout_job = save_job_result(db_path=db_path,job_id="job_003",status='timeout',returncode=None,duration=0.8)

    success_jobs = get_jobs_by_status(db_path, "success")
    assert len(success_jobs) == 1
    assert success_jobs[0]["job_id"] == "job_001"
    timeout_jobs = get_jobs_by_status(db_path, "timeout")
    assert timeout_jobs[0]["returncode"] is None

def test_duplicate_job_id(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(db_path)
    save_job_result(db_path=db_path,job_id="job_001",status="failed",returncode=1,duration=1.0)
    save_job_result(db_path=db_path,job_id="job_001",status="success",returncode=0,duration=0.5)
    failed_jobs = get_jobs_by_status(db_path, "failed")
    assert len(failed_jobs) == 0
    success_jobs = get_jobs_by_status(db_path,"success")
    assert len(success_jobs) == 1
    assert success_jobs[0]["returncode"] == 0

def test_invalid_data_raises_error(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(db_path)
    with pytest.raises(sqlite3.IntegrityError):
        save_job_result(db_path=db_path,job_id="job_008",status="unknown",returncode=1,duration=1.0)

    with pytest.raises(sqlite3.IntegrityError):
        save_job_result(db_path=db_path,job_id="job_009",status="success",returncode=1,duration=-1.0)


def test_save_job_results_batch(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(db_path)
    results = [
        ("job_001", "success", 0, 0.5),
        ("job_002", "failed", 1, 1.2),
        ("job_003", "timeout", None, 0.8)
    ]
    saved_count = save_job_results_batch(db_path, results)
    assert saved_count == 3

    results_with_invalid_data = [
        ("job_004", "success", 0, 0.5),
        ("job_005", "failed", 1, -1.0),  # Invalid duration
        ("job_006", "timeout", None, 0.8)
    ]
    with pytest.raises(sqlite3.IntegrityError):
        save_job_results_batch(db_path, results_with_invalid_data)

    with sqlite3.connect(db_path) as conn:
        cursor = conn.execute("SELECT * FROM job")
        assert save_job_results_batch(db_path, results_with_invalid_data) == 0

    results_edge_cases = []
    saved_count_edge_cases = save_job_results_batch(db_path, results_edge_cases)
    assert saved_count_edge_cases == 0