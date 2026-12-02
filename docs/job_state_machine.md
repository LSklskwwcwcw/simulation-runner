状态：系统在某一时刻所处的静态快照（共 5 个）：
非终止状态（中间态）：pending（等待执行）、running（正在执行）——任务生命周期还在继续。
终止状态（Terminal States）：success（执行成功）、failed（执行失败）、timeout（执行超时）——在当前最小状态机规则下，一旦进入终止态就彻底锁死，不能再向任何其他状态流转。


状态转换（Transition）：由外部事件（Event）触发的合法有向边（如“调度器启动任务”触发 pending -> running，“子进程正常退出且返回码为 0”触发



ALLOWED_TRANSITIONS = {
    "pending": {"running"},
    "running": {"success", "failed", "timeout"},
    "success": set(),   # 终止态，无出边
    "failed": set(),    # 终止态，无出边
    "timeout": set(),   # 终止态，无出边
}


数据库字段：
job_id（主键）、status（状态枚举约束）、returncode（进程退出码，可为 NULL）、duration（耗时，可为 NULL 或 >= 0）、created_at / started_at / finished_at（时间戳）。

当 status 为 pending 或 running 时：finished_at 和 returncode 必须为 NULL
当 status 为 success 时：returncode 必须为 0，且 finished_at 不为空。
当 status 为 failed 时：returncode 必须为非零整数（或特定内部错误码），且 finished_at 不为空。
当 status 为 timeout 时：进程是被外部强杀的，returncode 通常为 NULL（或约定特殊值如 -1 / 124），且 duration 应达到或略超超时阈值。

