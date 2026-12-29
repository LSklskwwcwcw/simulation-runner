import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

def _validate_positive_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} 必须是正整数，当前为 {value!r}。")
    return value


def _validate_seed(seed: int | None) -> int | None:
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise ValueError(f"seed 必须是整数或 None，当前为 {seed!r}。")
    return seed

def _validate_bounds(bounds: list[tuple[float, float]] | list[list[float]]) -> np.ndarray:
    """校验边界列表，返回形状为 (n_dims, 2) 的浮点数组。"""
    if not isinstance(bounds, (list, tuple, np.ndarray)) or len(bounds) == 0:
        raise ValueError("bounds 必须是非空序列。")

    parsed = []
    for idx, pair in enumerate(bounds):
        if not isinstance(pair, (list, tuple, np.ndarray)) or len(pair) != 2:
            raise ValueError(f"第 {idx} 维边界必须是长度为 2 的区间。")
        low, high = pair[0], pair[1]
        for label, val in (("low", low), ("high", high)):
            if isinstance(val, bool) or not isinstance(val, (int, float, np.number)):
                raise ValueError(f"第 {idx} 维 {label} 必须是数值，当前为 {val!r}。")
            if not math.isfinite(float(val)):
                raise ValueError(f"第 {idx} 维 {label} 必须是有限数值，当前为 {val!r}。")
        low_f, high_f = float(low), float(high)
        if low_f >= high_f:
            raise ValueError(f"第 {idx} 维必须满足 low < high，当前为 ({low_f}, {high_f})。")
        parsed.append((low_f, high_f))

    return np.asarray(parsed, dtype=float)

def latin_hypercube(
    n_samples: int,
    n_dims: int,
    seed: int | None = None,
) -> np.ndarray:
    """
    纯 NumPy 实现多维拉丁超立方采样 (LHS)。
    返回形状为 (n_samples, n_dims)、值域在 [0, 1) 内的归一化样本矩阵。
    """
    n = _validate_positive_int(n_samples, "n_samples")
    d = _validate_positive_int(n_dims, "n_dims")
    seed = _validate_seed(seed)

    rng = np.random.default_rng(seed)
    samples = np.empty((n, d), dtype=float)
    base_strata = np.arange(n, dtype=float)

    for j in range(d):
        # 1. 层内随机扰动 u_ij ~ U(0, 1)
        u = rng.uniform(0.0, 1.0, size=n)
        points = (base_strata + u) / n
        # 2. 对当前维度独立随机排列，打破维度间对齐
        perm = rng.permutation(n)
        samples[:, j] = points[perm]

    return samples

def scale_samples(
    samples: np.ndarray,
    bounds: list[tuple[float, float]] | list[list[float]],
) -> np.ndarray:
    """ 
    按公式 x_j = a_j + (b_j - a_j) * u_j 将 [0, 1] 样本映射到真实参数范围。
    """
    arr = np.asarray(samples, dtype=float)
    if arr.ndim != 2 or arr.shape[0] == 0 or arr.shape[1] == 0:
        raise ValueError("samples 必须是非空二维数组。")
    if not np.all(np.isfinite(arr)):
        raise ValueError("samples 不能包含 NaN 或 Inf。")
    if np.any((arr < 0.0) | (arr > 1.0)):
        raise ValueError("samples 中的所有元素必须位于 [0, 1] 范围内。")

    bounds_arr = _validate_bounds(bounds)
    if bounds_arr.shape[0] != arr.shape[1]:
        raise ValueError(
            f"bounds 维度数 ({bounds_arr.shape[0]}) 与 samples 列数 ({arr.shape[1]}) 不一致。"
        )

    lows = bounds_arr[:, 0]
    highs = bounds_arr[:, 1]
    return lows + (highs - lows) * arr

def validate_lhs(samples: np.ndarray) -> bool:
    """
    校验归一化样本矩阵是否满足 LHS 性质：
    每一维的 n 个等宽子区间 [i/n, (i+1)/n) 是否恰好各落入 1 个样本。
    """
    arr = np.asarray(samples, dtype=float)
    if arr.ndim != 2 or arr.shape[0] == 0 or arr.shape[1] == 0:
        return False
    if not np.all(np.isfinite(arr)):
        return False
    if np.any((arr < 0.0) | (arr > 1.0)):
        return False

    n, d = arr.shape
    expected = np.arange(n)

    for j in range(d):
        bins = np.floor(arr[:, j] * n).astype(int)
        bins = np.clip(bins, 0, n - 1)
        if not np.array_equal(np.sort(bins), expected):
            return False

    return True

def plot_lhs_projection(
    scaled_df: pd.DataFrame,
    bounds_dict: dict[str, list[float]],
    output_path: Path,
) -> None:
    """绘制五维 LHS 样本的二维投影图（前两个参数与后两个参数对照）。"""
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))

    pairs = [
        ("parameter_a", "parameter_b"),
        ("parameter_d", "parameter_e"),
    ]
    for ax, (px, py) in zip(axes, pairs):
        ax.scatter(
            scaled_df[px],
            scaled_df[py],
            s=18,
            alpha=0.75,
            color="#0f766e",
            edgecolors="none",
        )
        ax.set_xlim(bounds_dict[px])
        ax.set_ylim(bounds_dict[py])
        ax.set_xlabel(px)
        ax.set_ylabel(py)
        ax.set_title(f"LHS 2D Projection: {px} vs {py} (n={len(scaled_df)})")
        ax.grid(True, linestyle="--", alpha=0.35)

    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150)
    plt.show()


def load_config(config_path: str | Path) -> dict:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"配置文件不存在: {path}")
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def main() -> None:
    config = load_config("experiments/lhs_config.json")
    bounds_dict: dict[str, list[float]] = config["bounds"]
    param_names = list(bounds_dict.keys())
    bounds_list = [bounds_dict[k] for k in param_names]

    n_samples: int = config["n_samples"]
    n_dims: int = len(param_names)
    seed: int = config["seed"]
    control_seed: int = config["control_seed"]
    csv_path = Path(config["csv_output_path"])
    plot_path = Path(config["plot_output_path"])

    # 1. 生成主种子 (42) 两次，以及对照种子 (123) 一次
    u_42_run1 = latin_hypercube(n_samples, n_dims, seed=seed)
    u_42_run2 = latin_hypercube(n_samples, n_dims, seed=seed)
    u_123 = latin_hypercube(n_samples, n_dims, seed=control_seed)

    assert u_42_run1.shape == (n_samples, n_dims)
    assert np.array_equal(u_42_run1, u_42_run2), "相同种子 (42) 两次结果不一致！"
    assert not np.array_equal(u_42_run1, u_123), "不同种子 (42 vs 123) 产生相同样本！"

    # 2. 校验 LHS 每一维分层性质
    assert validate_lhs(u_42_run1), "种子 42 的样本未通过 LHS 分层校验！"
    assert validate_lhs(u_123), "种子 123 的样本未通过 LHS 分层校验！"

    # 3. 映射至真实参数范围并校验无越界
    scaled_42 = scale_samples(u_42_run1, bounds_list)
    for j, name in enumerate(param_names):
        low, high = bounds_dict[name]
        assert (scaled_42[:, j] >= low).all() and (scaled_42[:, j] <= high).all(), (
            f"参数 {name} 存在越界值！"
        )

    # 4. 保存 CSV 与二维投影图
    df = pd.DataFrame(scaled_42, columns=param_names)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False)

    plot_lhs_projection(df, bounds_dict, plot_path)

    print(f"=== 多维 LHS 生成与验收完成 ===")
    print(f"样本形状: {scaled_42.shape} | 每一维 200 层恰好各含 1 个样本: True")
    print(f"相同种子 ({seed}) 可复现: True | 不同种子 ({seed} vs {control_seed}) 结果不同: True")
    print(f"产出文件:\n  - {csv_path}\n  - {plot_path}\n")
    print("前 5 条样本预览:")
    print(df.head().round(6).to_string(index=False))


if __name__ == "__main__":
    main()