子命令：init run query
位置参数：不带 --前缀，按出现顺序识别的必填项
可选参数：
默认值：自动兜底值

全局入口与帮助：python -m src.cli --help
python -m src.cli init [--db-path PATH]
--db-path（可选，默认 jobs.db）：指定 SQLite 数据库文件路径。

后端映射与行为：直接调用 db_store.py 中的 init_state_db(db_path)（或 init_db），创建任务状态表并输出初始化成功提示（退出码 0）。

python -m src.cli run --job-id job_001 --mode success [--db-path PATH]
--job-id（必填，类型 str）：任务唯一标识符。  
 --mode（可选，枚举限制 choices=["success", "failed", "timeout"]，默认 "success"）：模拟任务的预期运行模式（对应构造不同的测试命令或超时参数）。
  --db-path（可选，默认 jobs.db）：数据库路径。

根据 --mode 构造对应命令参数，调用 runner.py 中的 execute_tracked_job(db_path, job_id, ...) 完成 pending -> running -> 终止态 的完整流转与落库，并在终端打印最终状态摘要


python -m src.cli query --status success [--db-path PATH]
--status（可选，枚举限制 choices=["pending", "running", "success", "failed", "timeout"]）：按任务状态过滤查询。   
--job-id（可选，扩展支持）：按单个 job_id 精确查询。
--db-path（可选，默认 jobs.db）：数据库路径。

