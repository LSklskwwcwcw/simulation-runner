import subprocess
import time
from src.db_store import init_state_db, register_job, transition_job, get_job_state


def run_job(cmd, timeout=None):
    """执行单个外部命令任务，返回包含 status、returncode、duration 的结果字典"""
    start_time = time.perf_counter()
    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        duration = round(time.perf_counter() - start_time, 4)
        status = "success" if completed.returncode == 0 else "failed"
        return {
            "status": status,
            "returncode": completed.returncode,
            "duration": duration,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }
    except subprocess.TimeoutExpired:
        duration = round(time.perf_counter() - start_time, 4)
        return {
            "status": "timeout",
            "returncode": None,
            "duration": duration,
            "stdout": "",
            "stderr": "Job execution timed out",
        }


def execute_tracked_job(db_path, job_id, cmd, timeout=None):
    """带数据库有限状态机追踪的任务执行入口"""
    # 1. 确保状态表存在，并注册任务为 pending
    init_state_db(db_path)
    register_job(db_path, job_id)

    # 2. 更新状态为 running
    transition_job(db_path, job_id, "running")

    # 3. 调用 run_job() 执行真实命令
    result = run_job(cmd, timeout=timeout)

    # 4. 持久化终止状态与运行结果
    transition_job(
        db_path,
        job_id,
        result["status"],
        returncode=result["returncode"],
        duration=result["duration"],
    )

    # 5. 查询并返回最新持久化的任务记录
    return get_job_state(db_path, job_id)