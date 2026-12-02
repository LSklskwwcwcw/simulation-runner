import sys
import pytest
from src.db_store import init_state_db, register_job, transition_job, get_job_state
from src.runner import execute_tracked_job

def test_valid_lifecyle_pending_running_success(tmp_path):
    db_path = tmp_path / "state_test.db"
    init_state_db(db_path)
    register_job(db_path, "job1")
    assert get_job_state(db_path, "job1")["status"] == "pending"

    assert transition_job(db_path, "job1", "running") is True
    assert transition_job(db_path, "job1", "success", returncode=0, duration=1.5) is True

    job = get_job_state(db_path, "job1")
    assert job["status"] == "success"
    assert job["returncode"] == 0
    assert job["duration"] == 1.5


def test_invalid_transition_pending_to_success_rejected(tmp_path):
    db_path = tmp_path / "state_test.db"
    init_state_db(db_path)
    register_job(db_path, "job2")

    with pytest.raises(ValueError):
        transition_job(db_path, "job2", "success", returncode=0, duration=1.0)

    assert get_job_state(db_path, "job2")["status"] == "pending"

def test_transition_nonexistent_job_fails(tmp_path):
    db_path = tmp_path / "state_test.db"
    init_state_db(db_path)

    with pytest.raises(ValueError):
        transition_job(db_path, "ghost_job_999", "running")


def test_dummy_job_failure_persists_failed(tmp_path):
    db_path = tmp_path / "state_test.db"
    fail_cmd = [sys.executable, "-c", "import sys; sys.exit(1)"]

    final_job = execute_tracked_job(db_path, "dummy_fail_job", fail_cmd)

    assert final_job["status"] == "failed"
    assert final_job["returncode"] == 1
    assert final_job["duration"] >= 0