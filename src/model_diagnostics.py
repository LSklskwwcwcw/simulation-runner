from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def calculate_metrics(y_true,y_pred) -> dict[str,float]:

    yt = np.asarray(y_true,dtype=float)
    yp = np.asarray(y_pred,dtype=float)


    if yt.ndim != 1 or yp.ndim != 1 or len(yt) != len(yp):
        raise ValueError("y_true 和 y_pred 必须是一维且长度相等的数组。")
    if len(yt) == 0:
        raise ValueError("输入数组不能为空。")
    if not (np.all(np.isfinite(yt)) and np.all(np.isfinite(yp))):
        raise ValueError("输入数据包含 NaN 或 Inf 非有限值。")
    
    residuals = yt - yp
    abs_errors = np.abs(residuals)

    mae = float(np.mean(abs_errors))
    rmse = float(np.sqrt(np.mean(np.square(residuals))))
    mean_error = float(np.mean(residuals))
    max_ae = float(np.max(abs_errors))

    sst = float(np.sum(np.square(yt - np.mean(yt))))
    r2 = float(1.0 - np.sum(np.square(residuals)) / sst) if not np.isclose(sst, 0.0) else float("nan")

    return {
        "mae": mae,
        "rmse": rmse,
        "mean_error": mean_error,
        "max_ae": max_ae,
        "r2": r2,
    }

def analyze_residuals(df: pd.DataFrame,prediction_col:str) -> pd.DataFrame:
    required = {"job_id", "mesh_size_k", "actual", prediction_col}
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"DataFrame 缺少必需列: {missing}")
    result = df[["job_id", "mesh_size_k", "actual", prediction_col]].copy()
    result["residual"] = result["actual"] - result[prediction_col]
    result["abs_error"] = result["residual"].abs()
    result["error_direction"] = np.where(
        result["residual"] > 0,
        "under_predict",
        np.where(result["residual"] < 0, "over_predict", "exact"),
    )
    return result

def plot_residuals(
    df: pd.DataFrame,
    prediction_col: str,
    ax: plt.Axes | None = None,
    save_path: str | Path | None = None,
) -> plt.Axes:
    """
    绘制指定模型的残差与输入特征 (mesh_size_k) 散点图。
    """
    diag_df = analyze_residuals(df, prediction_col)

    created_fig = False
    if ax is None:
        _, ax = plt.subplots(figsize=(6, 4))
        created_fig = True

    ax.scatter(
        diag_df["mesh_size_k"],
        diag_df["residual"],
        s=70,
        alpha=0.85,
        label=f"{prediction_col} residuals",
    )
    ax.axhline(0, color="gray", linestyle="--", linewidth=1.2, label="Zero Error")
    ax.set_title(f"Residuals vs Mesh Size ({prediction_col})")
    ax.set_xlabel("Mesh Size (k)")
    ax.set_ylabel("Residual (actual - pred)")
    ax.set_ylim(-4, 4)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend()

    if created_fig and save_path is not None:
        plt.tight_layout()
        plt.savefig(save_path, dpi=150)
        plt.close()

    return ax


def plot_prediction_comparison(
    df: pd.DataFrame,
    model_cols: list[str],
    save_path: str | Path,
) -> None:
    """
    绘制真实值 vs 预测值散点图（含 y=x 理想对角参考线）。
    """
    plt.figure(figsize=(7, 5))
    actual = df["actual"].to_numpy(dtype=float)

    min_val = min(actual.min(), *(df[c].min() for c in model_cols))
    max_val = max(actual.max(), *(df[c].max() for c in model_cols))

    plt.plot(
        [min_val, max_val],
        [min_val, max_val],
        color="gray",
        linestyle="--",
        linewidth=1.5,
        label="Ideal (y = x)",
    )

    markers = ["o", "s", "^", "D"]
    for idx, col in enumerate(model_cols):
        plt.scatter(
            actual,
            df[col].to_numpy(dtype=float),
            s=65,
            alpha=0.85,
            marker=markers[idx % len(markers)],
            label=col,
        )

    plt.title("Actual vs Predicted Runtime")
    plt.xlabel("Actual Runtime (s)")
    plt.ylabel("Predicted Runtime (s)")
    plt.grid(True, linestyle="--", alpha=0.35)
    plt.legend()
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()


def main() -> None:
    data_path = Path("experiments/data/diagnostics.csv")
    output_dir = Path("outputs")
    output_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(data_path)
    model_cols = ["model_a", "model_b"]

    # 1. 计算并保存五项指标对照表
    rows = []
    for col in model_cols:
        metrics = calculate_metrics(df["actual"], df[col])
        rows.append({"model": col, **metrics})

        res_df = analyze_residuals(df, col)
        print(f"\n=== 残差明细: {col} ===")
        print(res_df.to_string(index=False))

    metrics_df = pd.DataFrame(rows)
    metrics_path = output_dir / "diagnostic_metrics.csv"
    metrics_df.to_csv(metrics_path, index=False)

    print("\n=== 模型指标对照 (outputs/diagnostic_metrics.csv) ===")
    print(metrics_df.round(6).to_string(index=False))

    # 2. 绘制并排残差图 (outputs/residuals.png)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
    for ax, col in zip(axes, model_cols):
        plot_residuals(df, col, ax=ax)
    fig.suptitle("Residual Comparison: model_a vs model_b", fontsize=13)
    plt.tight_layout()
    residuals_path = output_dir / "residuals.png"
    plt.savefig(residuals_path, dpi=150)
    plt.close(fig)

    # 3. 绘制真实值 vs 预测值对照图 (outputs/prediction_comparison.png)
    comparison_path = output_dir / "prediction_comparison.png"
    plot_prediction_comparison(df, model_cols, comparison_path)

    print(f"\n已生成文件:\n  - {metrics_path}\n  - {residuals_path}\n  - {comparison_path}")


if __name__ == "__main__":
    main()