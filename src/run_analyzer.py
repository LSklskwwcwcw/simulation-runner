from pathlib import Path
import pandas as pd

def summarize_runs(df:pd.DataFrame,group_cols:list[str]) -> pd.DataFrame:
    """
    按指定的 group_cols 对任务运行数据进行分组统计（全程向量化，无 iterrows）。

    至少返回以下 8 个统计字段：
        total_count, success_count, success_rate, timeout_rate,
        mean_duration, mean_success_duration, mean_rmse, std_rmse
    """
    if not group_cols:
        raise ValueError("group_cols cant be empty")
    missing_cols = [c for c in group_cols if c not in df.columns]
    if missing_cols:
        raise ValueError(f"df require {missing_cols}")

    work = df.copy()
    is_success = work["status"] == "success"
    is_timeout = work["status"] == "timeout"

    work["is_success"] = is_success
    work["is_timeout"] = is_timeout
    work["success_duration"] = work["duration_s"].where(is_success)
    work["success_rmse"] = work["rmse"].where(is_success)

    summary = (
        work.groupby(group_cols, as_index=True)
        .agg(
            total_count=("job_id", "size"),              # size() 统计总行数（含 NaN）
            success_count=("is_success", "sum"),
            success_rate=("is_success", "mean"),
            timeout_rate=("is_timeout", "mean"),
            mean_duration=("duration_s", "mean"),
            mean_success_duration=("success_duration", "mean"),
            mean_rmse=("success_rmse", "mean"),
            std_rmse=("success_rmse", "std"),            # Pandas 默认 ddof=1 样本标准差
        )
        .reset_index()
    )

    return summary

def main() -> None:
    data_path = Path("experiments/data/benchmark_runs.csv")
    output_dir = Path("outputs")
    output_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(data_path)

    tasks = [
        (["solver"], "by_solver.csv"),
        (["load"], "by_load.csv"),
        (["solver", "load"], "by_solver_load.csv"),
    ]

    for group_cols,filename in tasks:
        result = summarize_runs(df,group_cols)
        out_path = output_dir / filename
        result.to_csv(out_path,index=False)

        print(f"\n=== 分组方式: {group_cols} -> {out_path} ({len(result)} 行) ===")
        print(result.round(4).to_string(index=False))

        assert result["total_count"].sum() == len(df)


if __name__ == "__main__":
    main()