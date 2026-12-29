# 拉丁超立方采样算法设计文档 (`lhs_design.md`)

## 1. 算法背景与对比：LHS vs 普通网格分层采样

在相同的 **25 组样本预算**下，三种采样方法的差异如下：

| 对比维度 | 普通随机采样 | 网格分层采样（如 $5 \times 5$） | 拉丁超立方采样（LHS） |
| :--- | :--- | :--- | :--- |
| **划分方式** | 不划分，全局随机 | 将二维空间划分为 $n_x \times n_y$ 个网格 | 将**每个维度**独立划分为 $n$ 个等概率子区间 |
| **样本数量与维度关系** | 任意 | $n = k^d$，随维度**指数级爆炸** | $n$ 与维度 $d$ **完全解耦**，任意预算均可 |
| **一维投影均匀性** | 差，容易聚集和留白 | 中等，多个点共享同一行/列区间 | 极好，**每个维度的每个子区间恰好只有 1 个点** |
| **适用场景** | 极低成本或无约束抽样 | 仅适合极低维（2D/3D） | 高维昂贵工业仿真的主力空间填充采样 |

**核心区别总结**：
* 普通网格分层为了填满空间，需要样本数满足 $n = k^d$（例如 10 维每维分 5 份需要 $5^{10} \approx 976$ 万个点），在高维下不可行；
* **LHS** 在每一维上都只切分 $n$ 层（与样本数相等），通过**独立随机排列**将各维坐标重新组合，从而在任意预算 $n$ 下保证**所有一维边缘投影都达到严格分层均匀**。

## 2. LHS 核心算法流程

给定样本数量 $n = \text{n\_samples}$ 和维度数量 $d = \text{n\_dims}$：

1. **创建局部随机生成器**：`rng = np.random.default_rng(seed)`，确保实验可复现且不污染全局随机状态。
2. **区间划分与局部随机扰动**（在标准单位超立方体 $[0, 1)^d$ 内生成）：
   对每一维 $j \in \{0, 1, \dots, d - 1\}$：
   * 构造长度为 $n$ 的层索引数组 $[0, 1, \dots, n - 1]$；
   * 在每一层内生成独立的随机扰动 $u_{i, j} \sim U(0, 1)$；
   * 计算该层内的归一化坐标：
     $$x_{i, j}^{\text{base}} = \frac{i + u_{i, j}}{n}$$
3. **维度独立随机排列（Permutation）**：
   * 对每一维 $j$ 分别执行 `rng.permutation(n)`，打乱样本与层的对应关系；
   * 这一步打破了不同维度之间的对齐或单调相关性，避免样本全部挤在超立方体的主对角线上。
4. **组合输出**：将 $d$ 列拼成形状为 `(n_samples, n_dims)` 的二维 NumPy 数组，所有元素严格落在 $[0, 1)$ 内。
5. **参数区间映射（Scaling）**：对于给定的各维真实边界 `bounds = [(low_j, high_j), ...]`，执行线性映射：
   $$x_{i, j}^{\text{real}} = \text{low}_j + x_{i, j} \cdot (\text{high}_j - \text{low}_j)$$

## 3. 三个核心函数接口设计

### 3.1 `latin_hypercube(n_samples, n_dims, seed=None)`
* **职责**：在标准单位超立方体 $[0, 1)^{\text{n\_dims}}$ 内生成 LHS 样本矩阵。**不做真实边界缩放，不做文件读写。**
* **输入参数**：
  * `n_samples: int` — 样本数量（同时也是每一维的切分层数）。
  * `n_dims: int` — 参数维度数量。
  * `seed: int | None` — 随机种子（默认 `None`）。
* **返回值**：`np.ndarray`，形状为 `(n_samples, n_dims)`，数据类型 `float64`，值域 $[0, 1)$。
* **异常处理**：
  * `n_samples` 或 `n_dims` 不是正整数（含 `<= 0` 或 `bool`）时，抛出 `ValueError`。
  * `seed` 不为 `None` 且不是整数（或为 `bool`）时，抛出 `ValueError`。

### 3.2 `scale_samples(samples, bounds)`
* **职责**：将 $[0, 1]$ 内的归一化样本矩阵线性映射到各参数的真实物理范围。
* **输入参数**：
  * `samples: np.ndarray` — 形状为 `(n_samples, n_dims)` 的归一化样本矩阵。
  * `bounds: list[tuple[float, float]] | np.ndarray` — 长度为 `n_dims` 的边界列表，每项为 `(low, high)`。
* **返回值**：`np.ndarray`，形状与 `samples` 相同，第 $j$ 列严格落在 $[\text{low}_j, \text{high}_j]$ 内。
* **异常处理**：
  * `samples` 不是二维数组、为空，或包含 `NaN` / `Inf` 时，抛出 `ValueError`。
  * `samples` 中存在超出 $[0, 1]$ 范围的数值时，抛出 `ValueError`。
  * `len(bounds) != samples.shape[1]` 时，抛出 `ValueError`。
  * 任一边界 `(low, high)` 包含非数值、`bool`、`NaN/Inf`，或满足 `low >= high` 时，抛出 `ValueError`。

### 3.3 `validate_lhs(samples)`
* **职责**：校验归一化样本矩阵是否满足 LHS 的核心数学性质——**每一维的 $n$ 个等宽子区间内是否恰好各落入 1 个样本**。
* **输入参数**：
  * `samples: np.ndarray` — 形状为 `(n_samples, n_dims)`、理论值域在 $[0, 1]$ 内的样本矩阵。
* **返回值**：`bool`（或校验明细字典；若严格按布尔契约，通过返回 `True`，否则返回 `False` 并可配合抛出说明或日志）。
* **校验逻辑与边界处理**：
  * 检查 `samples` 为非空二维有限数值数组且所有元素位于 $[0, 1]$ 内；
  * 将每一维乘以 `n_samples` 后向下取整得到层索引 `bins = np.floor(samples * n_samples).astype(int)`；
  * 对恰好等于 `1.0` 的极端边界值做 `np.clip(bins, 0, n_samples - 1)` 裁剪，避免越界；
  * 检查每一列 `j` 排序后的 `bins[:, j]` 是否