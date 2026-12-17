# 工业任务运行数据质量治理规范 (`data_quality.md`)

## 1. 数据处理流水线架构

原始数据（Raw CSV）经过两级流水线处理，实现“清洁数据可用、脏数据可追溯、质量指标可量化”：

1. **第一阶段：类型转换与格式标准化（Normalization & Parsing）**
   - 去除所有字段首尾空白字符（`strip()`）。
   - 将 `status` 字段统一转换为小写（`lower()`）。
   - 对数值字段执行安全类型解析（`float`），同时拒绝 `NaN` 和 `Inf`。
2. **第二阶段：业务规则与质量检查（Validation & Deduplication）**
   - 主键唯一性检查、状态白名单检查、物理范围检查以及基于任务状态的条件空值检查。
3. **第三阶段：三路分流输出（Three-Way Routing）**
   - `clean.csv`：通过全部校验规则的有效任务记录，供下游指标聚合与建模使用。
   - `rejected.csv`：未通过校验的异常记录，额外附加 `reject_reason` 字段以便排查上游埋点故障。
   - `report.json`：记录总行数、有效行数、拒绝行数、去重数及各类异常原因分布的审计报告。

---

## 2. 字段级清洗与业务校验规则

| 问题类别 | 识别条件 | 处理策略 | 是否计入异常拒绝 | 拒绝原因标签 (`reject_reason`) |
| :--- | :--- | :--- | :--- | :--- |
| **`status` 大小写及空格** | 首尾含空格或大写字母（如 `" SUCCESS "`） | 执行 `status.strip().lower()` 标准化后继续校验 | 否（格式修复） | — |
| **未知任务状态** | 标准化后不在 `{"success", "failed", "timeout"}` 内 | 拒绝并隔离，防止污染状态分布分母 | 是 | `unknown_status` |
| **重复 `job_id`** | `job_id` 已在先前记录中出现（或为空） | 保留首次出现的有效记录（Keep First），拦截后续重复行 | 是 | `duplicate_job_id` |
| **`duration_s` 缺失** | `duration_s` 为空字符串或 `None` | 禁止均值/中位数填充，直接隔离拒绝 | 是 | `missing_duration` |
| **`duration_s` 非法/为负** | 无法转为浮点数，或 `duration_s <= 0` | 物理耗时必须严格为正数，负数判定为埋点异常 | 是 | `invalid_duration` |
| **`RMSE` 格式错误** | 非空但无法解析为合法浮点数（如 `"bad"`） | 类型转换失败，直接隔离拒绝 | 是 | `invalid_rmse_format` |
| **`RMSE` 为负数** | `rmse < 0` | 均方根误差数学定义域为 $[0, +\infty)$，负数非法 | 是 | `negative_rmse` |
| **`failed`/`timeout` 无 `RMSE`** | `status in {"failed", "timeout"}` 且 `rmse` 为空 | **合法业务空值**：未成功完成的任务无预测误差，保留为 `None` | **否** | — |
| **`success` 缺少 `RMSE`** | `status == "success"` 但 `rmse` 为空 | 成功任务必须产出评估指标，缺失视为数据不完整 | 是 | `missing_rmse_for_success` |
| **`RMSE` 为 `0`** | `status == "success"` 且 `rmse == 0.0` | **合法边界值**：代表预测值与真值完全零误差匹配 | **否** | — |

---

## 3. 样本数据预期分流结果（共 12 条原始记录）

- **进入 `clean.csv`（7 条）**：`J001`、`J002`（首条）、`J003`（`failed` 无 RMSE）、`J006`（`timeout` 无 RMSE）、`J008`（标准化为 `success`）、`J010`（`rmse=0.00`）、`J011`。
- **进入 `rejected.csv`（5 条）**：
  - `J004` $\rightarrow$ `missing_duration`
  - `J005` $\rightarrow$ `invalid_duration`（`-2.0`）
  - `J007` $\rightarrow$ `invalid_rmse_format`（`bad`）
  - `J002`（第 2 条）$\rightarrow$ `duplicate_job_id`
  - `J009` $\rightarrow$ `unknown_status`（`unknown`）


