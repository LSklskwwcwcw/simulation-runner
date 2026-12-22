# 工业计算任务耗时回归模型接口设计 (`regression_design.md`)

## 1. 实验数据与问题定义

* **特征（Feature, $x$）**：`mesh_size_k`（网格数量，单位：千个，范围 $10 \sim 120$）。
* **目标变量（Target, $y$）**：`duration_s`（任务运行时间，单位：秒）。
* **基线模型（Baseline Model）**：一元线性回归模型 $\hat{y} = w \cdot x + b$。
* **训练 / 测试划分（按特征大小顺序切分，模拟外推场景）**：
  * **训练集（9 条）**：`J001` ～ `J009`（`mesh_size_k` 为 `10 ~ 90`）。
  * **测试集（3 条）**：`J010` ～ `J012`（`mesh_size_k` 为 `100 ~ 120`）。

## 2. 四个核心函数接口设计

### 2.1 `load_experiment_data(file_path, required_cols=("job_id", "mesh_size_k", "duration_s"))`
* **职责**：从 CSV 文件读取实验数据，完成基础字段校验、数值类型转换和缺失值检查，返回干净的数据对象。
* **参数**：
  * `file_path: str | Path` — CSV 数据文件路径。
  * `required_cols: tuple[str, ...]` — 必需包含的列名集合。
* **返回值**：`pd.DataFrame`（包含校验通过的 `job_id`、`mesh_size_k`、`duration_s` 列，按原顺序或 `mesh_size_k` 升序排列）。
* **异常处理策略**：
  * 文件不存在时抛出 `FileNotFoundError`。
  * 缺少必需列时抛出 `ValueError` 并列出缺失列名。
  * 特征或目标列存在非数值、缺失（`NaN`）或非有限值（`Inf`）时抛出 `ValueError`。
  * 数据行数为空时抛出 `ValueError`。

### 2.2 `fit_linear_model(x_train, y_train)`
* **职责**：仅使用**训练集**数据，通过最小二乘法（OLS）拟合一元线性回归参数斜率 $w$ 和截距 $b$。
* **参数**：
  * `x_train: np.ndarray | Sequence[float]` — 训练集特征（长度 $n$）。
  * `y_train: np.ndarray | Sequence[float]` — 训练集目标变量（长度 $n$）。
* **返回值**：`dict[str, float]`，例如 `{"weight": w, "bias": b}`（或封装为不可变的数据类 `LinearModelParams(weight=w, bias=b)`）。
* **异常处理策略**：
  * `x_train` 与 `y_train` 长度不一致或为空时抛出 `ValueError`。
  * 样本量小于 2（无法确定直线）时抛出 `ValueError`。
  * 输入包含 `NaN` / `Inf` 时抛出 `ValueError`。
  * 特征方差为 0（所有 `x_train` 相同，导致分母 $\sum (x_i - \bar{x})^2 = 0$）时抛出 `ValueError`。

### 2.3 `predict(model, x)`
* **职责**：使用已拟合好的模型参数，对输入特征数组计算预测耗时 $\hat{y} = w \cdot x + b$。
* **参数**：
  * `model: dict[str, float]` — 由 `fit_linear_model` 返回的模型参数字典，包含 `"weight"` 和 `"bias"`。
  * `x: np.ndarray | Sequence[float]` — 待预测的特征数组。
* **返回值**：`np.ndarray`（一维浮点数组，长度与输入 `x` 相同）。
* **异常处理策略**：
  * `model` 缺少 `"weight"` 或 `"bias"` 键时抛出 `KeyError` 或 `ValueError`。
  * 输入 `x` 为空或包含非有限值（`NaN` / `Inf`）时抛出 `ValueError`。
  * 内部计算参数非有限时抛出 `ValueError`。

### 2.4 `evaluate(y_true, y_pred)`
* **职责**：对比真实耗时与模型预测耗时，计算回归评估指标。
* **参数**：
  * `y_true: np.ndarray | Sequence[float]` — 真实目标值。
  * `y_pred: np.ndarray | Sequence[float]` — 模型预测值。
* **返回值**：`dict[str, float]`，至少包含：
  * `"mae"`：平均绝对误差 $\frac{1}{n}\sum |y_i - \hat{y}_i|$
  * `"rmse"`：均方根误差 $\sqrt{\frac{1}{n}\sum (y_i - \hat{y}_i)^2}$
  * `"r2"`：决定系数 $1 - \frac{\sum (y_i - \hat{y}_i)^2}{\sum (y_i - \bar{y})^2}$
* **异常处理策略**：
  * `y_true` 与 `y_pred` 长度不一致或为空时抛出 `ValueError`。
  * 任一数组包含 `NaN` / `Inf` 时抛出 `ValueError`。
  * 当 `y_true` 为常数（总离差平方和 $\text{SST} = 0$，无法定义 $R^2$）时，将 `r2` 设为 `float("nan")` 或抛出明确异常提示。

## 3. 核心概念与验收问题说明

### 3.1 为什么不能使用全部数据训练后再评估模型？（数据泄漏）
如果用全部 12 条数据拟合参数，再用这 12 条数据计算 MAE/RMSE，本质上是在**评估模型“背题”的能力（训练误差）**，而不是评估模型对未见过数据的**泛化能力（测试误差）**。这种做法属于**数据泄漏（Data Leakage）**，会带来两个直接后果：
1. **评估结果虚高**：模型已经见过测试样本并据此调整了斜率和截距，误差会被系统性低估。
2. **掩盖过拟合**：复杂模型甚至可以在训练集上做到误差为 0，但在新任务上表现极差。

因此必须严格遵循 **“先划分训练/测试集 $\rightarrow$ 仅用训练集 `fit` $\rightarrow$ 在测试集上 `predict` 与 `evaluate`”** 的流程。

### 3.2 本划分方式下的外推风险（Extrapolation Risk）
本实验将 `mesh_size_k = 10~90` 作为训练集、`100~120` 作为测试集，测试点位于训练特征范围之外，属于典型的**外推预测**：
* 线性回归隐含了“**网格规模增大时，运行时间始终按固定斜率线性增长**”的强假设。
* 但在真实的工业数值求解中，当网格规模超过某个阈值（例如突破内存/缓存容量，或算法复杂度呈超线性 $O(N \log N)$、$O(N^2)$ 增长）时，耗时可能突然飙升，线性外推会严重低估实际运行时间。