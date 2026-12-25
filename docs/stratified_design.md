# 分层采样算法设计文档 (`stratified_design.md`)

## 1. 任务背景与参数空间

在相同的 **25 组样本预算**下，对二维参数空间进行采样：

| 参数 | 最小值 (`low`) | 最大值 (`high`) |
| :--- | :---: | :---: |
| `x` | `0` | `1` |
| `y` | `0` | `1` |

* **普通随机采样**：直接在 $[0, 1] \times [0, 1]$ 全局空间内均匀抽取 25 个点，容易出现局部聚集和空白子区域。
* **网格分层采样（$5 \times 5$）**：将二维空间划分为 $5 \times 5 = 25$ 个等面积子区域（网格），每个子区域内随机抽取 **1 个点**，保证每个网格恰好有一个样本，从而显著提升空间覆盖的均匀性[cite: 42, 43]。

## 2. 核心数学原理

### 2.1 区间划分
对于一维区间 $[a, b]$，划分为 $n$ 个等宽子区间（层/Stratum），单个子区间的宽度为：
$$\Delta = \frac{b - a}{n}$$
第 $i$ 个子区间（$i = 0, 1, \dots, n - 1$）的范围为：
$$[a + i\Delta, \; a + (i + 1)\Delta)$$

### 2.2 局部随机采样与坐标转换
先在标准单位区间 $[0, 1)$ 内生成一个局部随机偏移量 $u_i \sim U(0, 1)$，再通过线性映射转换为第 $i$ 个子区间内的实际坐标：
$$s_i = a + (i + u_i) \cdot \Delta$$
同理，在二维 $n_x \times n_y$ 网格中，对于网格索引 $(i, j)$（$0 \le i < n_x, \; 0 \le j < n_y$）：
$$\begin{cases}
x_{i,j} = x_{\min} + (i + u_{i,j}) \cdot \Delta_x, & \Delta_x = \dfrac{x_{\max} - x_{\min}}{n_x} \\
y_{i,j} = y_{\min} + (j + v_{i,j}) \cdot \Delta_y, & \Delta_y = \dfrac{y_{\max} - y_{\min}}{n_y}
\end{cases}$$
其中 $u_{i,j}, v_{i,j} \overset{\text{i.i.d.}}{\sim} U(0, 1)$。

### 2.3 为什么不能直接用每个网格的中心点代替随机采样，而仍称其为“随机分层采样”？
如果直接取每个网格的中心点 $s_i = a + (i + 0.5)\Delta$，样本就变成了**确定性网格采样（Deterministic Grid Sampling）**，失去了“随机性”：
1. **估计无偏性丧失**：中心点固定不动，无法对区间内的任意函数进行无偏蒙特卡洛期望估计（若目标函数在中心点处恰有周期性极值或特殊对称性，会产生系统性偏差）。
2. **失去方差估计能力**：重复运行多少次结果都完全一样，无法通过改变随机种子来评估采样估计的标准误差（SE）和不确定性。
3. **混叠风险（Aliasing）**：在工业仿真中，如果系统响应存在与网格间距匹配的周期性特征，固定中心点会系统性漏掉波峰或波谷。

因此，只有**在每个分层子区域内部保留独立的随机扰动**，才能同时兼顾“空间覆盖均匀”和“统计无偏随机性”。

## 3. 三个核心函数接口设计

### 3.1 `stratified_sample_1d(low, high, n_strata, seed=None)`
* **职责**：将一维区间 $[low, high]$ 均分为 `n_strata` 个子区间，在每个子区间内独立随机抽取 1 个点。
* **输入参数**：
  * `low: float` — 区间下界。
  * `high: float` — 区间上界。
  * `n_strata: int` — 分层数量（同时也是返回的样本数量）。
  * `seed: int | None` — 随机种子（默认 `None`，使用 `np.random.default_rng(seed)` 保证可复现）。
* **返回值**：`np.ndarray`（一维浮点数组，长度为 `n_strata`，每个元素落在对应的第 $i$ 个子区间内）。
* **异常处理**：
  * `low`、`high` 为 `bool`、非数值、`NaN/Inf`，或 `low >= high` 时，抛出 `ValueError`。
  * `n_strata` 不是正整数（含 `<= 0` 或 `bool`）时，抛出 `ValueError`。
  * `seed` 不为 `None` 且不是整数（或为 `bool`）时，抛出 `ValueError`。

### 3.2 `stratified_sample_2d(x_range, y_range, n_x, n_y, seed=None)`
* **职责**：将二维矩形区域划分为 $n_x \times n_y$ 个网格，在每个网格内独立随机抽取 1 个点 $(x, y)$，共生成 $n_x \times n_y$ 个样本。
* **输入参数**：
  * `x_range: tuple[float, float]` — `x` 方向范围 `(x_min, x_max)`。
  * `y_range: tuple[float, float]` — `y` 方向范围 `(y_min, y_max)`。
  * `n_x: int` — `x` 方向分箱数（本任务为 `5`）。
  * `n_y: int` — `y` 方向分箱数（本任务为 `5`）。
  * `seed: int | None` — 随机种子（保证可复现）。
* **返回值**：`pd.DataFrame`（或形状为 `(n_x * n_y, 2)` 的二维 `np.ndarray`；工程上推荐返回包含 `sample_id, grid_i, grid_j, x, y` 列的 DataFrame，便于追溯和校验）。
* **异常处理**：
  * `x_range` / `y_range` 不是长度为 2 的合法数值区间或满足 `min >= max` 时，抛出 `ValueError`。
  * `n_x`、`n_y` 不是正整数时，抛出 `ValueError`。
  * `seed` 不合法时，抛出 `ValueError`。

### 3.3 `calculate_coverage(samples, x_range, y_range, n_x, n_y)`
* **职责**：统计给定样本集合在 $n_x \times n_y$ 网格上的**覆盖率**（至少落入 1 个样本的非空网格数 / 总网格数），用于定量对比“普通随机采样”与“网格分层采样”。
* **输入参数**：
  * `samples: np.ndarray | pd.DataFrame` — 样本坐标集合（形状 `(N, 2)` 或含 `x`, `y` 列的 DataFrame）。
  * `x_range: tuple[float, float]` — `x` 方向范围。
  * `y_range: tuple[float, float]` — `y` 方向范围。
  * `n_x: int` — `x` 方向网格数。
  * `n_y: int` — `y` 方向网格数。
* **返回值**：`dict[str, int | float]`，包含：
  * `covered_cells`: 被至少一个样本命中的网格数量
  * `total_cells`: 总网格数 `n_x * n_y`
  * `coverage_ratio`: 覆盖率 `covered_cells / total_cells`（`0.0 ~ 1.0`）
* **边界与异常处理**：
  * 样本为空或维度不是 2 列时，抛出 `ValueError`。
  * 若存在样本恰好落在上界（如 `x == x_max` 或 `y == y_max`），将其索引裁剪到最后一个合法网格 `n_x - 1` / `n_y - 1`（防止数组越界）。
  * 若存在明显超出 `[x_min, x_max]` 或 `[y_min, y_max]` 的越界点，抛出 `ValueError`。

## 4. 设计总结

通过将 `stratified_sample_1d`、`stratified_sample_2d` 与 `calculate_coverage` 三个接口解耦，既能独立验证每一维的区间映射正确性，也能用同一个覆盖率指标公平地对比“普通全局随机采样”和“$5 \times 5$ 网格分层采样”的效果。