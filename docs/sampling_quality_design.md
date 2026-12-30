# 采样质量评价模块设计文档 (`sampling_quality_design.md`)

## 1. 背景：为什么只检查 LHS 分层性质不够？

拉丁超立方采样（LHS）仅保证**每个一维边缘投影**上的 $n$ 个等宽子区间恰好各含 1 个样本，但**不保证联合空间（高维）的均匀性**。例如：
* **样本集 A（集中于对角线）**：边缘分层覆盖率为 100%，但所有点高度线性相关，存在大片未探索的空白区域；
* **样本集 B（较均匀分散）**：边缘分层覆盖率同样为 100%，但样本在二维平面内分布均匀，无明显聚集与方向性偏置。

因此，需要引入多维空间填充与相关性评价指标，定量衡量采样质量。

## 2. 四项采样质量评价指标

| 指标 | 数学/统计含义 | 评价目标 | 通常期望 |
| :--- | :--- | :--- | :---: |
| **最小点间距离** (`min_pairwise_distance`) | 所有不同样本点对之间欧氏距离的最小值：$\min_{i < j} \Vert{}x_i - x_j\Vert{}_2$ | 检查是否存在过于接近、几乎重合的冗余样本 | **较大** |
| **平均最近邻距离** (`mean_nearest_neighbor_distance`) | 每个样本到其最近的其他样本距离的平均值：$\frac{1}{n}\sum_{i=1}^n \min_{j \ne i} \Vert{}x_i - x_j\Vert{}_2$ | 衡量样本整体的局部疏密程度与分布均衡性 | **结合其他指标判断** |
| **最大绝对相关系数** (`max_abs_correlation`) | 参数矩阵任意两列皮尔逊相关系数的最大绝对值：$\max_{p \ne q} \Vert{}r_{pq}\Vert{}$ | 检测参数之间是否存在虚假的线性相关（如样本集 A 的对角线排列） | **较小**（越接近 0 越好） |
| **Centered Discrepancy** (`centered_discrepancy`) | 衡量样本经验分布与理想均匀分布之间偏差的中心化 $L_2$-偏差（CD） | 综合评价样本在单位超立方体 $[0, 1]^d$ 内的全局空间填充均匀性 | **较小**（越接近 0 越好） |

## 3. 核心接口设计与职责分离

所有接口均默认输入为归一化到 $[0, 1]^d$ 的二维浮点矩阵 `samples`（形状为 `(n_samples, n_dims)`），确保不同量纲的参数在计算欧氏距离时具有同等权重。

### 3.1 `min_pairwise_distance(samples)`
* **职责**：计算样本集中任意两个不同点之间的最小欧氏距离。
* **输入参数**：`samples: np.ndarray`（形状 `(n_samples, n_dims)`，`n_samples >= 2`）。
* **返回值**：`float`（非负标量；若存在重合点则为 `0.0`）。
* **异常处理**：
  * `samples` 不是二维数组、包含 `NaN/Inf` 或非数值时，抛出 `ValueError`。
  * `n_samples < 2`（无法构成点对）时，抛出 `ValueError`。

### 3.2 `mean_nearest_neighbor_distance(samples)`
* **职责**：计算每个样本到其余样本的最近邻欧氏距离，并返回所有样本最近邻距离的均值。
* **输入参数**：`samples: np.ndarray`（形状 `(n_samples, n_dims)`，`n_samples >= 2`）。
* **返回值**：`float`（非负标量）。
* **实现与边界提示**：构造距离矩阵后需将对角线（自身到自身的距离 `0`）置为 `np.inf`，防止误把自身当成最近邻。异常校验同上。

### 3.3 `max_abs_correlation(samples)`
* **职责**：计算各参数列之间的皮尔逊相关系数矩阵，忽略主对角线（恒为 `1.0`），返回其余元素的最大绝对值。
* **输入参数**：`samples: np.ndarray`（形状 `(n_samples, n_dims)`，`n_samples >= 2` 且 `n_dims >= 2`）。
* **返回值**：`float`（取值范围 `[0.0, 1.0]`）。
* **异常处理**：
  * `n_dims < 2`（单维数据无法计算列间相关性）时，抛出 `ValueError`。
  * 若存在某列为常数列（标准差为 `0`，导致皮尔逊相关系数分母为 `0` 产生 `NaN`），明确抛出 `ValueError` 或提示无法计算相关系数。

### 3.4 `evaluate_sampling_quality(samples)`
* **职责**：作为顶层汇总入口，统一调用上述三项指标以及 Centered Discrepancy 计算（如 `scipy.stats.qmc.discrepancy(samples, method="CD")`），输出完整的采样质量报告字典。
* **输入参数**：`samples: np.ndarray`（形状 `(n_samples, n_dims)`，建议严格处于 $[0, 1]^d$ 内）。
* **返回值**：`dict[str, float]`，例如：
  ```python
  {
      "min_pairwise_distance": 0.0842,
      "mean_nearest_neighbor_distance": 0.1456,
      "max_abs_correlation": 0.0621,
      "centered_discrepancy": 0.0043,
  }