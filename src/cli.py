"""Simulation Runner 命令行入口。

两种运行方式都支持：
    python -m src.cli run --job-id j1 --mode success
    python src/cli.py  run --job-id j1 --mode success
"""

import argparse
import sqlite3
import sys
import traceback
from pathlib import Path

# 修改1（致命问题）：原来直接写 from src.db_store import ...
# 用 `python src/cli.py` 运行时，sys.path[0] 是 src/ 而不是项目根，
# 于是找不到 `src` 包，直接 ModuleNotFoundError。
# 这里判断"是否被当作脚本直接运行"（此时 __package__ 为空），
# 如果是，就把项目根插进 sys.path，两种运行方式都能工作。
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# 修改11：删掉未使用的 register_job / transition_job 导入——
# 这两个函数只在 runner.py 内部使用，cli 层不需要直接调用它们。
from src.db_store import (
    init_state_db,
    get_job_state,
    get_jobs_by_state,
)
from src.runner import execute_tracked_job

# 修改2：原来是相对路径 "jobs.db"，数据库落在哪个目录取决于当前工作目录，
# 换个目录运行就会连到另一个（甚至自动新建的空）库。
# 改成基于本文件位置，任何目录下运行都指向同一个文件。
DEFAULT_DB_PATH = str(Path(__file__).resolve().parents[1] / "jobs.db")


def handle_init(args: argparse.Namespace) -> None:
    init_state_db(args.db_path)
    print(f"Initialized job state database at {args.db_path}")


def handle_run(args: argparse.Namespace) -> None:
    if args.mode == "success":
        cmd = [sys.executable, "-c", "import sys; sys.exit(0)"]
    elif args.mode == "failure":
        cmd = [sys.executable, "-c", "import sys; sys.exit(1)"]
    elif args.mode == "slow":
        cmd = [sys.executable, "-c", "import time; time.sleep(2)"]
    else:
        # 修改3：虽然 argparse 的 choices 已经挡住非法值，
        # 但 handler 也可能被测试/其他代码直接调用。
        # 显式抛错，避免 cmd / timeout 未绑定导致的 UnboundLocalError。
        raise ValueError(f"Unknown mode: {args.mode}")

    # 修改4：提前检查 job_id 是否已存在。
    # 原来重复 ID 会抛原始错误 "UNIQUE constraint failed: job_states.job_id"，
    # 看不出是自己传了重复的 ID。现在给出可读提示。
    # 捕获 OperationalError 是因为库/表还没建时 get_job_state 会抛这个。
    try:
        existing = get_job_state(args.db_path, args.job_id)
    except (ValueError, sqlite3.OperationalError):
        existing = None
    if existing is not None:
        print(
            f"Error: job_id '{args.job_id}' already exists (status={existing['status']})",
            file=sys.stderr,
        )
        sys.exit(1)

    # 修改5：超时时间不再写死在分支里，改由 --timeout 统一控制
    result = execute_tracked_job(args.db_path, args.job_id, cmd, timeout=args.timeout)

    print(
        f"Job {args.job_id} finished with status: {result['status']} "
        f"(returncode={result['returncode']}, duration={result['duration']}s)"
    )

    # 修改6：任务失败/超时时用非 0 退出码。
    # 原来无论成败都返回 0，脚本和 CI 无法判断运行结果。
    if result["status"] != "success":
        sys.exit(1)


def handle_query(args: argparse.Namespace) -> None:
    # 修改7：sqlite3.connect 遇到不存在的文件会自动创建空库，
    # 于是"库根本不存在"和"查过了但没有记录"的提示一模一样。
    # 这里先确认文件存在，给出明确错误。
    if not Path(args.db_path).exists():
        print(f"Error: database not found: {args.db_path}", file=sys.stderr)
        sys.exit(1)

    rows = get_jobs_by_state(args.db_path, args.status)
    if not rows:
        print(f"No jobs found with status '{args.status}'")
    else:
        for row in rows:
            print(
                f"job_id={row['job_id']} | status={row['status']} | "
                f"returncode={row['returncode']} | duration={row['duration']}"
            )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Simulation Runner CLI")

    # 修改8：--db-path 原来在三个子命令里各写一遍，容易改漏。
    # 抽成"父解析器"，三个子命令共享，同时把 --debug 也放进来。
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--db-path", default=DEFAULT_DB_PATH, help="Path to the SQLite database file"
    )
    common.add_argument(
        "--debug", action="store_true", help="Show full traceback on error"
    )

    subparsers = parser.add_subparsers(dest="command", required=True, help="Available commands")

    init_parser = subparsers.add_parser(
        "init", parents=[common], help="Initialize the job state database"
    )
    init_parser.set_defaults(func=handle_init)

    run_parser = subparsers.add_parser(
        "run", parents=[common], help="Run a tracked job"
    )
    run_parser.add_argument("--job-id", required=True, help="Unique identifier for the job")
    run_parser.add_argument(
        "--mode",
        choices=["success", "failure", "slow"],
        default="success",
        help="Mode of the job to run",
    )
    # 修改9：超时从写死变成参数，默认 5 秒；slow 模式自己会睡 2 秒，靠这个值决定是否超时
    run_parser.add_argument(
        "--timeout", type=float, default=5.0, help="Timeout in seconds (default: 5.0)"
    )
    run_parser.set_defaults(func=handle_run)

    query_parser = subparsers.add_parser(
        "query", parents=[common], help="Query jobs by status"
    )
    query_parser.add_argument(
        "--status",
        required=True,
        choices=["pending", "running", "success", "failed", "timeout"],
        help="Status to filter jobs by",
    )
    query_parser.set_defaults(func=handle_query)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    # 修改10：原来 except Exception 会吞掉所有异常且不打印堆栈，
    # schema 变了、字段名写错这类 bug 只剩一行 "Error: ..."，无法定位。
    # 现在只捕获"预期内"的业务/数据库异常；--debug 时额外打印完整堆栈。
    # 其他异常（TypeError、AttributeError 等）直接向外抛，让错误暴露出来。
    try:
        args.func(args)
    except (ValueError, sqlite3.Error) as e:
        if args.debug:
            traceback.print_exc()
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()