import math
from pathlib import Path
import numpy as np
import pandas as pd


def _validate_range(bounds: tuple[float, float] | list[float], name: str) -> tuple[float, float]:
    """校验区间 (low, high) 是否合法。"""
    if not isinstance(bounds, (tuple, list)) or len(bounds) != 2:
        raise ValueError(f"{name} 必须是长度为 2 的元组或列表。")

    low, high = bounds
    for label, val in (("low", low), ("high", high)):
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(f"{name} 的 {label} 必须是数值，当前为 {val!r}。")
        if not math.isfinite(val):
            raise ValueError(f"{name} 的 {label} 必须是有限数值，当前为 {val!r}。")

    low_f, high_f = float(low), float(high)
    if low_f >= high_f:
        raise ValueError(f"{name} 必须满足 low < high，当前为 ({low_f}, {high_f})。")
    return low_f, high_f


def _validate_positive_int(value: int, name: str) -> int:
    """校验正整数参数。"""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} 必须是正整数，当前为 {value!r}。")
    return value


def _validate_seed(seed: int | None) -> int | None:
    """校验随机种子。"""
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise ValueError(f"seed 必须是整数或 None，当前为 {seed!r}。")
    return seed


def stratified_sample_1d(
    low: float,
    high: float,
    n_strata: int,
    seed: int | None = None,
) -> np.ndarray:
    """
    一维分层随机采样：
        x_i = a + ((b - a) / n) * (i + u_i),  i = 0..n-1,  u_i ~ U(0, 1)
    """
    a, b = _validate_range((low, high), "range")
    n = _validate_positive_int(n_strata, "n_strata")
    seed = _validate_seed(seed)

    rng = np.random.default_rng(seed)
    i = np.arange(n, dtype=float)
    u = rng.uniform(0.0, 1.0, size=n)

    width = (b - a) / n
    samples = a + width * (i + u)
    return samples


def stratified_sample_2d(
    x_range: tuple[float, float],
    y_range: tuple[float, float],
    n_x: int,
    n_y: int,
    seed: int | None = None,
) -> pd.DataFrame:
    """
    二维网格分层随机采样：
    将区域划分为 n_x * n_y 个子区域，在每个子区域内独立生成两个坐标 (x, y)。
    """
    x_min, x_max = _validate_range(x_range, "x_range")
    y_min, y_max = _validate_range(y_range, "y_range")
    nx = _validate_positive_int(n_x, "n_x")
    ny = _validate_positive_int(n_y, "n_y")
    seed = _validate_seed(seed)

    rng = np.random.default_rng(seed)
    dx = (x_max - x_min) / nx
    dy = (y_max - y_min) / ny

    # 构造网格索引 (grid_i, grid_j)，共 nx * ny 个子区域
    grid_i, grid_j = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
    grid_i_flat = grid_i.ravel()
    grid_j_flat = grid_j.ravel()
    total_samples = nx * ny

    # 在每个子区域内分别生成独立的局部随机偏移 u, v ~ U(0, 1)
    u = rng.uniform(0.0, 1.0, size=total_samples)
    v = rng.uniform(0.0, 1.0, size=total_samples)

    x_samples = x_min + (grid_i_flat + u) * dx
    y_samples = y_min + (grid_j_flat + v) * dy

    width = max(4, len(str(total_samples)))
    return pd.DataFrame({
        "sample_id": [f"S{k:0{width}d}" for k in range(1, total_samples + 1)],
        "grid_i": grid_i_flat,
        "grid_j": grid_j_flat,
        "x": x_samples,
        "y": y_samples,
    })


def calculate_coverage(
    samples: pd.DataFrame | np.ndarray,
    x_range: tuple[float, float],
    y_range: tuple[float, float],
    n_x: int,
    n_y: int,
) -> dict[str, int | float]:
    """统计二维样本在 n_x * n_y 网格上的覆盖率。"""
    x_min, x_max = _validate_range(x_range, "x_range")
    y_min, y_max = _validate_range(y_range, "y_range")
    nx = _validate_positive_int(n_x, "n_x")
    ny = _validate_positive_int(n_y, "n_y")

    if isinstance(samples, pd.DataFrame):
        if not {"x", "y"}.issubset(samples.columns):
            raise ValueError("DataFrame 样本必须包含 'x' 和 'y' 列。")
        x = samples["x"].to_numpy(dtype=float)
        y = samples["y"].to_numpy(dtype=float)
    else:
        arr = np.asarray(samples, dtype=float)
        if arr.ndim != 2 or arr.shape[1] != 2:
            raise ValueError("ndarray 样本形状必须为 (N, 2)。")
        x, y = arr[:, 0], arr[:, 1]

    if len(x) == 0:
        raise ValueError("样本不能为空。")

    if np.any((x < x_min) | (x > x_max)) or np.any((y < y_min) | (y > y_max)):
        raise ValueError("存在超出指定范围的越界样本。")

    dx = (x_max - x_min) / nx
    dy = (y_max - y_min) / ny

    idx_x = np.floor((x - x_min) / dx).astype(int)
    idx_y = np.floor((y - y_min) / dy).astype(int)

    # 若样本恰好落在上界，裁剪至最后一个合法网格索引
    idx_x = np.clip(idx_x, 0, nx - 1)
    idx_y = np.clip(idx_y, 0, ny - 1)

    covered = len(set(zip(idx_x.tolist(), idx_y.tolist())))
    total = nx * ny
    return {
        "covered_cells": covered,
        "total_cells": total,
        "coverage_ratio": covered / total,
    }


def _verify_1d_strata(samples: np.ndarray, low: float, high: float, n: int) -> None:
    """断言一维样本严格做到每层恰好一个点。"""
    assert len(samples) == n
    width = (high - low) / n
    for i, val in enumerate(samples):
        left = low + i * width
        right = low + (i + 1) * width
        assert left <= val <= right, f"第 {i} 层样本 {val} 超出 [{left}, {right}]"


def main() -> None:
    out_dir = Path("outputs")
    out_dir.mkdir(parents=True, exist_ok=True)
    seed_main = 42
    seed_ctrl = 123

    print("=== 1. 一维分层采样实验 ===")
    for (low, high, n, fname) in [
        (0.0, 1.0, 10, "stratified_1d_0_1_n10.csv"),
        (2.0, 8.0, 20, "stratified_1d_2_8_n20.csv"),
    ]:
        s_42_a = stratified_sample_1d(low, high, n, seed=seed_main)
        s_42_b = stratified_sample_1d(low, high, n, seed=seed_main)
        s_123 = stratified_sample_1d(low, high, n, seed=seed_ctrl)

        _verify_1d_strata(s_42_a, low, high, n)
        assert np.array_equal(s_42_a, s_42_b), "相同种子 (42) 两次结果不一致！"
        assert not np.array_equal(s_42_a, s_123), "不同种子 (42 vs 123) 产生相同样本！"

        pd.DataFrame({"stratum": np.arange(n), "x": s_42_a}).to_csv(out_dir / fname, index=False)
        print(f"  [通过] [{low}, {high}], n={n}: 均值={s_42_a.mean():.4f} | 已保存至 outputs/{fname}")

    print("\n=== 2. 二维分层采样实验 ===")
    for (nx, ny, fname) in [
        (5, 5, "stratified_2d_5x5.csv"),
        (10, 10, "stratified_2d_10x10.csv"),
    ]:
        df_42_a = stratified_sample_2d((0.0, 1.0), (0.0, 1.0), nx, ny, seed=seed_main)
        df_42_b = stratified_sample_2d((0.0, 1.0), (0.0, 1.0), nx, ny, seed=seed_main)
        df_123 = stratified_sample_2d((0.0, 1.0), (0.0, 1.0), nx, ny, seed=seed_ctrl)

        assert df_42_a.equals(df_42_b), "相同种子 (42) 两次结果不一致！"
        assert not df_42_a[["x", "y"]].equals(df_123[["x", "y"]]), "不同种子 (42 vs 123) 产生相同样本！"

        cov = calculate_coverage(df_42_a, (0.0, 1.0), (0.0, 1.0), nx, ny)
        assert cov["covered_cells"] == nx * ny and math.isclose(cov["coverage_ratio"], 1.0)

        # 顺手对比同预算普通全局随机采样的覆盖率
        rng_rand = np.random.default_rng(seed_main)
        rand_pts = rng_rand.uniform(0.0, 1.0, size=(nx * ny, 2))
        rand_cov = calculate_coverage(rand_pts, (0.0, 1.0), (0.0, 1.0), nx, ny)

        df_42_a.to_csv(out_dir / fname, index=False)
        print(
            f"  [通过] [0,1]^2, {nx}x{ny} ({nx*ny}点): "
            f"分层覆盖率={cov['covered_cells']}/{cov['total_cells']} ({cov['coverage_ratio']:.0%}) | "
            f"同预算普通随机覆盖率={rand_cov['covered_cells']}/{rand_cov['total_cells']} ({rand_cov['coverage_ratio']:.0%}) | "
            f"已保存至 outputs/{fname}"
        )

    print("\n[全部验收通过] 随机种子 42 可复现，种子 123 随机性验证通过！")


if __name__ == "__main__":
    main()