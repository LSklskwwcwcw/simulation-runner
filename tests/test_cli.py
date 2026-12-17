"""CLI 黑盒测试。

核心原则：不 import cli 模块、不调用内部函数，而是用 subprocess 启动
真实的命令行程序，只观察它对外暴露的三样东西：
    returncode  —— 进程退出码
    stdout      —— 标准输出
    stderr      —— 标准错误

这样测的是"用户看到的行为"，内部怎么重构都不影响这些测试。

────────────────────────────────────────────────────────
两种退出码，不要混淆
────────────────────────────────────────────────────────
1) 任务子进程的退出码（execute_tracked_job 内部启动的那个 python 进程）
   - 由被执行的命令自己决定，可能是 0/1/2/42...
   - 它被记录进数据库的 returncode 字段，但**不会**透传给操作系统

2) CLI 进程自己的退出码（本测试断言的对象）
   - 由 cli.py 在结束时返回给 shell / CI
   - 本项目约定的映射规则：

       场景                        退出码   谁决定的
       ─────────────────────────────────────────────
       --help                      0        argparse
       任务成功 (status=success)    0        cli.py
       任务失败 (status=failed)     1        cli.py
       任务超时 (status=timeout)    1        cli.py
       非法子命令 / 缺少必填参数     2        argparse

   也就是说：无论子进程退出码是 1、2 还是 42，CLI 只做二值映射——
   success → 0，其余 → 1。
"""

import subprocess
import sys
from pathlib import Path

# 项目根目录：tests/ 的上一级
ROOT = Path(__file__).resolve().parents[1]

# 用 `python -m src.cli` 启动，而不是 `python src/cli.py`：
# 前者不依赖 sys.path 技巧，更接近"装好之后的正式用法"。
CLI = [sys.executable, "-m", "src.cli"]

# 退出码常量，避免测试里出现魔法数字
EXIT_OK = 0
EXIT_TASK_FAILED = 1
EXIT_USAGE = 2          # argparse 遇到参数错误时的固定约定


def run_cli(*args: str) -> subprocess.CompletedProcess:
    """以子进程方式运行 CLI，返回 CompletedProcess。"""
    return subprocess.run(
        [*CLI, *args],
        cwd=ROOT,               # 保证 `src` 包能被找到
        capture_output=True,    # 抓取 stdout / stderr
        text=True,              # 解码成 str
        timeout=60,
    )


def test_help_exits_zero():
    """--help 属于正常请求，不是错误，退出码应为 0。"""
    proc = run_cli("--help")

    assert proc.returncode == EXIT_OK
    # argparse 的帮助信息输出到 stdout，不是 stderr
    assert "usage" in proc.stdout.lower()
    assert proc.stderr == ""


def test_successful_job_returns_zero(tmp_path):
    """任务成功执行时，CLI 返回 0。"""
    db = tmp_path / "jobs.db"

    proc = run_cli("run", "--job-id", "job_ok", "--mode", "success",
                   "--db-path", str(db))

    assert proc.returncode == EXIT_OK
    assert "success" in proc.stdout
    # 任务确实落库了：库文件被创建出来
    assert db.exists()


def test_failed_job_returns_one(tmp_path):
    """任务业务失败时，CLI 返回 1（本项目的约定）。

    注意：子进程的退出码是 1，CLI 的退出码也是 1，这里是巧合。
    如果子进程退出码换成 42，CLI 仍然返回 1——CLI 只做二值映射。
    """
    db = tmp_path / "jobs.db"

    proc = run_cli("run", "--job-id", "job_fail", "--mode", "failure",
                   "--db-path", str(db))

    assert proc.returncode == EXIT_TASK_FAILED
    assert "failed" in proc.stdout


def test_timeout_job_returns_one(tmp_path):
    """任务超时同样属于"非成功"，CLI 返回 1。

    这条最能体现"两种退出码不同"：
      子进程根本没跑完就被杀掉，没有正常退出码（数据库里记 NULL）；
      但 CLI 必须给操作系统一个确定的数字，所以映射成 1。
    """
    db = tmp_path / "jobs.db"

    proc = run_cli("run", "--job-id", "job_slow", "--mode", "slow",
                   "--timeout", "0.2", "--db-path", str(db))

    assert proc.returncode == EXIT_TASK_FAILED
    assert "timeout" in proc.stdout


def test_unknown_command_exits_two():
    """非法子命令由 argparse 拦截，退出码 2。"""
    proc = run_cli("nonexistent_command")

    assert proc.returncode == EXIT_USAGE
    # 错误信息在 stderr，不在 stdout
    assert "invalid choice" in proc.stderr.lower()
    assert proc.stdout == ""


def test_missing_required_argument_exits_two(tmp_path):
    """缺少必填参数（--job-id）同样由 argparse 拦截，退出码 2。"""
    db = tmp_path / "jobs.db"

    proc = run_cli("run", "--mode", "success", "--db-path", str(db))

    assert proc.returncode == EXIT_USAGE
    assert "job-id" in proc.stderr.lower()
    # 参数解析就失败了，不应该创建数据库
    assert not db.exists()