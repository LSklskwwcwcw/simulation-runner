import json
import math
from pathlib import Path
import numpy as np
import pandas as pd


def validate_parameter_ranges(
    parameter_ranges: dict[str, tuple[float, float] | list[float]]
) -> dict[str, tuple[float, float]]:
    """校验参数范围字典的合法性，返回规范化后的 (low, high) 浮点元组字典。"""
    if not isinstance(parameter_ranges, dict) or len(parameter_ranges) == 0:
        raise ValueError("parameter_ranges 必须是非空字典。")

    validated: dict[str, tuple[float, float]] = {}
    for name, bounds in parameter_ranges.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"参数名必须是非空字符串，当前为 {name!r}。")
        if not isinstance(bounds, (tuple, list)) or len(bounds) != 2:
            raise ValueError(f"参数 '{name}' 的范围必须是长度为 2 的元组或列表。")

        low, high = bounds
        for label, val in (("low", low), ("high", high)):
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                raise ValueError(f"参数 '{name}' 的 {label} 必须是数值，当前为 {val!r}。")
            if not math.isfinite(val):
                raise ValueError(f"参数 '{name}' 的 {label} 必须是有限数值，当前为 {val!r}。")

        low_f, high_f = float(low), float(high)
        if low_f >= high_f:
            raise ValueError(f"参数 '{name}' 必须满足 low < high，当前为 ({low_f}, {high_f})。")

        validated[name] = (low_f, high_f)

    return validated


def generate_random_samples(
    parameter_ranges: dict[str, tuple[float, float] | list[float]],
    n_samples: int,
    seed: int | None = None,
) -> pd.DataFrame:
    """
    使用 np.random.default_rng(seed) 生成多维均匀随机样本。
    返回包含 job_id (J0001—J0200...) 及各参数列的 DataFrame。
    """
    ranges = validate_parameter_ranges(parameter_ranges)

    if isinstance(n_samples, bool) or not isinstance(n_samples, int) or n_samples <= 0:
        raise ValueError(f"n_samples 必须是正整数，当前为 {n_samples!r}。")

    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise ValueError(f"seed 必须是整数或 None，当前为 {seed!r}。")

    rng = np.random.default_rng(seed)

    # 统一格式化任务编号，至少 4 位补零：J0001—J0200
    width = max(4, len(str(n_samples)))
    data: dict[str, list[str] | np.ndarray] = {
        "job_id": [f"J{i:0{width}d}" for i in range(1, n_samples + 1)]
    }

    for name, (low, high) in ranges.items():
        data[name] = rng.uniform(low=low, high=high, size=n_samples)

    return pd.DataFrame(data)


def save_samples(samples_df: pd.DataFrame, output_path: str | Path) -> Path:
    """将样本 DataFrame 安全保存为 CSV 文件。"""
    if not isinstance(samples_df, pd.DataFrame) or samples_df.empty:
        raise ValueError("samples_df 必须是非空的 pandas DataFrame。")

    path = Path(output_path)
    if path.suffix.lower() != ".csv":
        raise ValueError(f"仅支持保存为 .csv 文件，当前路径: {path}")

    path.parent.mkdir(parents=True, exist_ok=True)
    samples_df.to_csv(path, index=False)
    return path


def load_config(config_path: str | Path) -> dict:
    """读取 JSON 采样配置。"""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"配置文件不存在: {path}")
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def main() -> None:
    config = load_config("experiments/sampling_config.json")
    param_ranges = config["parameter_ranges"]
    n_samples = config["n_samples"]
    seed = config["seed"]
    control_seed = config["control_seed"]
    output_path = config["output_path"]

    # 1. 使用主种子 (42) 生成两次，验证可复现性
    df_seed42_run1 = generate_random_samples(param_ranges, n_samples=n_samples, seed=seed)
    df_seed42_run2 = generate_random_samples(param_ranges, n_samples=n_samples, seed=seed)

    # 2. 使用对照种子 (123) 生成一次，验证不同种子产生不同样本
    df_seed123 = generate_random_samples(param_ranges, n_samples=n_samples, seed=control_seed)

    # 3. 验收断言
    param_cols = list(param_ranges.keys())
    assert len(df_seed42_run1) == n_samples
    assert df_seed42_run1["job_id"].is_unique
    assert df_seed42_run1["job_id"].iloc[0] == "J0001"
    assert df_seed42_run1["job_id"].iloc[-1] == f"J{n_samples:04d}"

    # 验证所有样本均落在 [low, high] 范围内
    for name, (low, high) in param_ranges.items():
        col = df_seed42_run1[name]
        assert (col >= low).all() and (col <= high).all(), f"参数 {name} 越界！"

    # 验证可复现性与种子差异
    assert df_seed42_run1.equals(df_seed42_run2), "相同种子两次生成结果不一致！"
    assert not df_seed42_run1[param_cols].equals(df_seed123[param_cols]), "不同种子生成了相同样本！"

    # 4. 保存主样本集
    saved_path = save_samples(df_seed42_run1, output_path)

    print(f"=== 采样完成，已保存至: {saved_path} ===")
    print(f"记录数: {len(df_seed42_run1)} | 参数列: {param_cols}")
    print(f"相同种子 ({seed}) 两次结果完全一致: True")
    print(f"不同种子 ({seed} vs {control_seed}) 样本不同: True")
    print("\n前 5 条样本预览:")
    print(df_seed42_run1.head().round(6).to_string(index=False))


if __name__ == "__main__":
    main()