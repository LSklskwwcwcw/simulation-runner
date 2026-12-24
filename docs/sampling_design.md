# 工业计算实验参数与采样接口设计 (`sampling_design.md`)

## 1. 任务背景与参数空间

为工业计算程序生成 **200 组**实验输入参数（仅做参数设计，不运行实际仿真）。当前虚构的参数范围如下：

| 参数名称 | 最小值 (`min`) | 最大值 (`max`) |
| :--- | :---: | :---: |
| `parameter_a` | `0.1` | `1.0` |
| `parameter_b` | `10` | `100` |
| `parameter_c` | `0.01` | `0.05` |

## 2. 为什么不能简单依靠“全组合实验”解决高维采样问题？

全组合（Full Factorial / Grid Search）的实验总次数随参数维度呈**指数级增长**：若每个维度取 $k$ 个值、共有 $d$ 个参数，则总组合数为 $N = k^d$。

以每个参数取 $10$ 个值为例：
* **3 维**：$10^3 = 1,000$ 次
* **5 维**：$10^5 = 100,000$ 次
* **8 维**：$10^8 = 100,000,000$ 次
* **10 维**：$10^{10} = 10,000,000,000$ 次

对于单次运行成本很高的工业计算程序，全组合实验会直接导致**组合爆炸（Combinatorial Explosion）**，算力与时间预算在现实中完全无法承受。同时，全网格采样在很多情况下还会浪费大量预算在边缘或不敏感的参数组合上。因此，实际工程中通常采用**固定预算的随机采样**（或拉丁超立方采样 LHS、Sobol 序列等空间填充设计），在可控成本（如 200 组）内覆盖高维参数空间。

## 3. 三个核心函数接口设计（职责分离）

整个采样流程拆分为 **“校验参数 $\rightarrow$ 生成样本 $\rightarrow$ 持久化保存”** 三个互不越权的独立函数。

### 3.1 `validate_parameter_ranges(param_ranges)`
* **职责**：只负责校验参数范围字典的合法性，确保后续采样不会因为脏配置而出错或产生无意义数据。
* **输入参数**：
  * `param_ranges: dict[str, tuple[float, float]]` — 键为参数名，值为 `(low, high)` 二元组。
* **返回值**：`dict[str, tuple[float, float]]`（校验通过并统一转为浮点数的规范化范围字典）。
* **异常处理策略**：
  * `param_ranges` 不是字典或为空时，抛出 `ValueError`。
  * 任一参数名不是非空字符串时，抛出 `ValueError`。
  * 任一范围不是长度为 2 的元组/列表，或上下界包含 `bool`、非数值、`NaN`、`Inf` 时，抛出 `ValueError`。
  * 存在 `low >= high`（下界大于等于上界）时，抛出 `ValueError`。

### 3.2 `generate_random_samples(param_ranges, n_samples=200, seed=42)`
* **职责**：使用 `np.random.default_rng(seed)`（NumPy 新一代 Random Generator）在合法参数范围内执行均匀随机采样，保证实验完全可复现。**不做文件读写。**
* **输入参数**：
  * `param_ranges: dict[str, tuple[float, float]]` — 经 `validate_parameter_ranges` 校验的参数范围。
  * `n_samples: int` — 目标样本数量（默认 `200`）。
  * `seed: int | None` — 随机种子（默认 `42`，用于保证相同种子生成完全一致的样本矩阵）。
* **返回值**：`pd.DataFrame`（形状为 `(n_samples, len(param_ranges))`，包含 `sample_id` 或直接以各参数名为列，如 `parameter_a`、`parameter_b`、`parameter_c`）。
* **异常处理策略**：
  * `n_samples` 不是正整数（含 `<= 0` 或 `bool`）时，抛出 `ValueError`。
  * `seed` 不为 `None` 且不是整数（或为 `bool`）时，抛出 `ValueError`。
  * 调用内部或前置 `validate_parameter_ranges(param_ranges)`，确保范围合法。

### 3.3 `save_samples(samples_df, output_path)`
* **职责**：只负责将生成的样本表安全写入磁盘（如 CSV 格式），不修改采样逻辑或随机状态。
* **输入参数**：
  * `samples_df: pd.DataFrame` — 由 `generate_random_samples` 生成的样本表。
  * `output_path: str | Path` — 目标输出文件路径（如 `outputs/random_samples.csv`）。
* **返回值**：`Path`（实际保存成功的文件路径）。
* **异常处理策略**：
  * `samples_df` 为空或不是 `pd.DataFrame` 时，抛出 `ValueError` / `TypeError`。
  * 若父目录不存在，自动执行 `mkdir(parents=True, exist_ok=True)` 创建。
  * 输出路径格式不受支持（如非 `.csv`）或写入失败时，抛出明确异常（`ValueError` / `OSError`）。

## 4. 关键设计原则与自检

1. **职责分离**：校验、采样、落盘各自独立，任何一步都能单独编写单元测试；更换输出格式（如从 CSV 改为 JSON/Parquet）时无需动采样算法。
2. **可复现性**：显式使用局部随机生成器 `rng = np.random.default_rng(seed)`，避免污染全局 `np.random.seed()` 状态。
3. **边界严谨**：明确拒绝 `low >= high`、`n_samples <= 0`、`NaN/Inf` 以及 `bool` 冒充数值等边界异常。