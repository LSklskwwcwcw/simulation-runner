from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def run_sample_size_experiment(
    low: float = 2.0,
    high: float = 8.0,
    sample_sizes: tuple[int, ...] = (10, 100, 1000, 10000),
    seeds: range = range(30),
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    对 U(low, high) 执行 len(sample_sizes) * len(seeds) 次独立采样实验。
    返回 (明细表 runs_df, 按样本量汇总表 summary_df)。
    """
    theo_mean = (low + high) / 2.0
    theo_var = ((high - low) ** 2) / 12.0
    theo_std = float(np.sqrt(theo_var))

    records: list[dict] = []

    for n in sample_sizes:
        for seed in seeds:
            rng = np.random.default_rng(seed)
            samples = rng.uniform(low=low, high=high, size=n)

            sample_mean = float(np.mean(samples))
            sample_var = float(np.var(samples, ddof=1))  # 题目要求 ddof=1

            records.append({
                "n": n,
                "seed": seed,
                "sample_mean": sample_mean,
                "sample_var": sample_var,
            })

    runs_df = pd.DataFrame(records)

    # 按样本量 n 汇总 30 次实验结果
    summary_rows: list[dict] = []
    for n, group in runs_df.groupby("n", sort=True):
        mean_of_means = float(group["sample_mean"].mean())
        mean_of_vars = float(group["sample_var"].mean())
        # 30 次均值估计的标准差（经验标准误差），使用无偏 ddof=1
        empirical_se = float(np.std(group["sample_mean"].to_numpy(), ddof=1))
        theoretical_se = float(theo_std / np.sqrt(n))

        summary_rows.append({
            "n": int(n),
            "repeats": int(len(group)),
            "theo_mean": theo_mean,
            "mean_of_sample_means": mean_of_means,
            "theo_var": theo_var,
            "mean_of_sample_vars": mean_of_vars,
            "empirical_se": empirical_se,
            "theoretical_se": theoretical_se,
            "se_abs_diff": abs(empirical_se - theoretical_se),
        })

    summary_df = pd.DataFrame(summary_rows)
    return runs_df, summary_df


def plot_se_comparison(summary_df: pd.DataFrame, output_path: Path) -> None:
    """绘制经验标准误差 vs 理论标准误差随样本量变化的曲线。"""
    n_labels = [str(n) for n in summary_df["n"]]
    x_pos = np.arange(len(n_labels))

    plt.figure(figsize=(8.5, 5))
    plt.plot(
        x_pos,
        summary_df["theoretical_se"],
        marker="o",
        linewidth=2,
        color="#3b82f6",
        label="Theoretical SE (σ / √n)",
    )
    plt.plot(
        x_pos,
        summary_df["empirical_se"],
        marker="s",
        linewidth=2,
        linestyle="--",
        color="#f97316",
        label="Empirical SE (std of 30 sample means)",
    )

    plt.xticks(x_pos, n_labels)
    plt.xlabel("Sample Size (n)")
    plt.ylabel("Standard Error of Sample Mean")
    plt.title("U(2, 8) Standard Error: Theoretical vs. Empirical (30 Repeats)")
    plt.grid(True, linestyle="--", alpha=0.4)
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.show()


def main() -> None:
    out_dir = Path("outputs")
    out_dir.mkdir(parents=True, exist_ok=True)

    runs_df, summary_df = run_sample_size_experiment(
        low=2.0,
        high=8.0,
        sample_sizes=(10, 100, 1000, 10000),
        seeds=range(30),
    )

    # 保存 120 次明细与汇总表
    runs_path = out_dir / "sample_size_runs.csv"
    summary_path = out_dir / "sample_size_summary.csv"
    fig_path = out_dir / "sample_size_se.png"

    runs_df.to_csv(runs_path, index=False)
    summary_df.to_csv(summary_path, index=False)

    assert len(runs_df) == 120, f"预期 120 次实验，实际 {len(runs_df)}"
    print(f"已完成 {len(runs_df)} 次独立采样实验！\n")
    print("=== 按样本量汇总（经验 vs 理论）===")
    print(summary_df.round(5).to_string(index=False))

    plot_se_comparison(summary_df, fig_path)
    print(f"\n产出文件已保存:\n  - {runs_path}\n  - {summary_path}\n  - {fig_path}")


if __name__ == "__main__":
    main()