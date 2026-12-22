import  json
from pathlib import Path
import numpy as np
import pandas as pd


def load_experiment_data(file_path: str | Path,required_cols: tuple[str, ...] = ("job_id", "mesh_size_k", "duration_s")) -> pd.DataFrame:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"file not exist {path}")

    df = pd.read_csv(path)
    if df.empty:
        raise ValueError(f"data is empty {path}")

    missing  = [col for col in required_cols if col not in df.columns]
    if missing:
        raise ValueError(f"missing colums {missing}")

    for col in ("mesh_size_k","duration_s"):
        values = pd.to_numeric(df[col], errors="raise").to_numpy(dtype=float)
        if not np.all(np.isfinite(values)):
            raise ValueError(f"列 '{col}' 包含 NaN 或 Inf 非有限值。")
        df[col] = values
    
    return df.reset_index(drop=True)

def fit_linear_model(x_train: np.ndarray, y_train: np.ndarray) -> dict[str, float]:
    x = np.asarray(x_train, dtype=float)
    y = np.asarray(y_train, dtype=float)

    if x.ndim != 1 or y.ndim != 1 or len(x) != len(y):
        raise ValueError("x_train 和 y_train 必须是一维且长度相等的数组。")
    if len(x) < 2:
        raise ValueError(f"样本量至少为 2 才能拟合直线，当前为 {len(x)}。")
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):
        raise ValueError("训练数据包含 NaN 或 Inf 非有限值。")

    x_mean = np.mean(x)
    y_mean = np.mean(y)

    dx = x - x_mean
    dy = y - y_mean
    denominator = np.sum(np.square(dx))

    if np.isclose(denominator, 0.0):
        raise ValueError(
            "训练输入特征 x_train 全部相同（方差为 0），无法计算斜率 w。"
        )

    w = np.sum(dx * dy) / denominator
    b = y_mean - w * x_mean

    return {"weight": float(w), "bias": float(b)}

def fit_mean_baseline(y_train: np.ndarray) -> dict[str, float]:
    """基线模型：始终预测训练集目标均值。"""
    y = np.asarray(y_train, dtype=float)
    if y.size == 0 or not np.all(np.isfinite(y)):
        raise ValueError("y_train 不能为空且必须全部为有限数值。")
    return {"mean_value": float(np.mean(y))}

def predict(model: dict[str, float], x: np.ndarray) -> np.ndarray:
    """根据模型参数预测目标值。"""
    x_arr = np.asarray(x, dtype=float)
    if x_arr.size == 0 or not np.all(np.isfinite(x_arr)):
        raise ValueError("待预测输入 x 不能为空且必须全部为有限数值。")

    if "weight" in model and "bias" in model:
        return model["weight"] * x_arr + model["bias"]
    if "mean_value" in model:
        return np.full_like(x_arr, fill_value=model["mean_value"], dtype=float)

    raise KeyError("model 字典缺少有效的参数键（weight/bias 或 mean_value）。")

def evaluate(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """计算回归评估指标：MAE、RMSE、R2。"""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)

    if yt.ndim != 1 or yp.ndim != 1 or len(yt) != len(yp):
        raise ValueError("y_true 和 y_pred 必须是一维且长度相等的数组。")
    if len(yt) == 0:
        raise ValueError("评估数组不能为空。")
    if not (np.all(np.isfinite(yt)) and np.all(np.isfinite(yp))):
        raise ValueError("评估数据包含 NaN 或 Inf 非有限值。")

    errors = yt - yp
    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(np.square(errors))))

    sst = float(np.sum(np.square(yt - np.mean(yt))))
    r2 = float(1.0 - np.sum(np.square(errors)) / sst) if not np.isclose(sst, 0.0) else float("nan")

    return {"mae": mae, "rmse": rmse, "r2": r2}


def main() -> None:
    data_path = Path("experiments/data/runtime.csv")
    output_dir = Path("outputs")
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. 加载数据并严格按顺序切分：前 9 条训练，最后 3 条测试
    df = load_experiment_data(data_path)
    if len(df) != 12:
        print(f"[提示] 当前数据总行数为 {len(df)}，将按前 9 条训练、剩余作为测试。")

    train_df = df.iloc[:9]
    test_df = df.iloc[9:]

    x_train = train_df["mesh_size_k"].to_numpy()
    y_train = train_df["duration_s"].to_numpy()
    x_test = test_df["mesh_size_k"].to_numpy()
    y_test = test_df["duration_s"].to_numpy()

    # 2. 仅用训练集拟合两个模型
    linear_model = fit_linear_model(x_train, y_train)
    baseline_model = fit_mean_baseline(y_train)

    # 3. 在同一测试集上预测并评估
    y_pred_linear = predict(linear_model, x_test)
    y_pred_baseline = predict(baseline_model, x_test)

    linear_metrics = evaluate(y_test, y_pred_linear)
    baseline_metrics = evaluate(y_test, y_pred_baseline)

    # 4. 保存模型参数与指标到 outputs/regression_metrics.json
    metrics_payload = {
        "split": {
            "train_size": int(len(train_df)),
            "test_size": int(len(test_df)),
        },
        "linear_model": {
            "params": linear_model,
            "test_metrics": linear_metrics,
        },
        "mean_baseline": {
            "params": baseline_model,
            "test_metrics": baseline_metrics,
        },
    }
    metrics_path = output_dir / "regression_metrics.json"
    with metrics_path.open("w", encoding="utf-8") as f:
        json.dump(metrics_payload, f, ensure_ascii=False, indent=2)

    # 5. 保存真实值、预测值及残差到 outputs/predictions.csv
    predictions_df = pd.DataFrame({
        "job_id": test_df["job_id"].values,
        "mesh_size_k": x_test,
        "y_true": y_test,
        "y_pred_linear": y_pred_linear,
        "residual_linear": y_test - y_pred_linear,
        "y_pred_baseline": y_pred_baseline,
        "residual_baseline": y_test - y_pred_baseline,
    })
    preds_path = output_dir / "predictions.csv"
    predictions_df.to_csv(preds_path, index=False)

    # 6. 打印对比结果并做验收断言
    print("=== 线性回归模型参数 ===")
    print(f"w = {linear_model['weight']:.4f}, b = {linear_model['bias']:.4f}")
    print("\n=== 测试集评估对比 ===")
    print(f"线性回归 -> MAE: {linear_metrics['mae']:.4f} s, RMSE: {linear_metrics['rmse']:.4f} s")
    print(f"均值基线 -> MAE: {baseline_metrics['mae']:.4f} s, RMSE: {baseline_metrics['rmse']:.4f} s")
    print("\n=== 测试集预测与残差 ===")
    print(predictions_df.round(4).to_string(index=False))

    assert linear_metrics["mae"] < 3.0, f"MAE 未达标: {linear_metrics['mae']}"
    assert linear_metrics["rmse"] < 4.0, f"RMSE 未达标: {linear_metrics['rmse']}"
    print("\n[验收通过] 线性模型测试集 MAE < 3s、RMSE < 4s，结果已导出至 outputs/。")


if __name__ == "__main__":
    main()