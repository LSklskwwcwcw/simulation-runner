import numpy as np
from scipy.spatial.distance import cdist, pdist
from scipy.stats import qmc


def _validate_samples(
    samples: np.ndarray,
    *,
    require_unit_cube: bool = False,
    min_samples: int = 2,
    min_dims: int = 1,
) -> np.ndarray:
    """校验并返回拷贝后的二维浮点数组，确保不修改原始样本。"""
    arr = np.array(samples, dtype=float, copy=True)
    if arr.ndim != 2:
        raise ValueError(f"samples 必须是二维数组，当前维度为 {arr.ndim}。")
    n_samples, n_dims = arr.shape
    if n_samples < min_samples:
        raise ValueError(f"样本数量必须 >= {min_samples}，当前为 {n_samples}。")
    if n_dims < min_dims:
        raise ValueError(f"参数维度必须 >= {min_dims}，当前为 {n_dims}。")
    if not np.all(np.isfinite(arr)):
        raise ValueError("samples 不能包含 NaN 或 Inf。")
    if require_unit_cube and (np.any(arr < 0.0) or np.any(arr > 1.0)):
        raise ValueError("samples 必须归一化至 [0, 1] 范围内。")
    return arr


def min_pairwise_distance(samples: np.ndarray) -> float:
    """计算任意两个不同样本点之间的最小欧氏距离。"""
    arr = _validate_samples(samples, min_samples=2, min_dims=1)
    dists = pdist(arr, metric="euclidean")
    return float(np.min(dists))


def mean_nearest_neighbor_distance(samples: np.ndarray) -> float:
    """计算每个样本到其最近邻样本距离的平均值。"""
    arr = _validate_samples(samples, min_samples=2, min_dims=1)
    dist_matrix = cdist(arr, arr, metric="euclidean")
    np.fill_diagonal(dist_matrix, np.inf)
    nn_dists = np.min(dist_matrix, axis=1)
    return float(np.mean(nn_dists))


def max_abs_correlation(samples: np.ndarray) -> float:
    """计算任意两列参数之间皮尔逊相关系数的最大绝对值。"""
    arr = _validate_samples(samples, min_samples=2, min_dims=2)
    stds = np.std(arr, axis=0)
    if np.any(stds == 0.0):
        raise ValueError("存在常数列（标准差为 0），无法计算皮尔逊相关系数。")

    corr = np.corrcoef(arr, rowvar=False)
    np.fill_diagonal(corr, 0.0)
    return float(np.max(np.abs(corr)))


def centered_discrepancy(samples: np.ndarray) -> float:
    """使用 SciPy 计算样本在 [0, 1]^d 上的 Centered Discrepancy (CD)。"""
    arr = _validate_samples(samples, require_unit_cube=True, min_samples=1, min_dims=1)
    return float(qmc.discrepancy(arr, method="CD"))


def evaluate_sampling_quality(samples: np.ndarray) -> dict[str, float]:
    """统一评价入口：返回包含四项质量指标的字典，不修改原始样本。"""
    arr = _validate_samples(samples, require_unit_cube=True, min_samples=2, min_dims=2)
    return {
        "min_pairwise_distance": min_pairwise_distance(arr),
        "mean_nearest_neighbor_distance": mean_nearest_neighbor_distance(arr),
        "max_abs_correlation": max_abs_correlation(arr),
        "centered_discrepancy": centered_discrepancy(arr),
    }