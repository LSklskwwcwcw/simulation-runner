# 求解器性能分组聚合指标设计 (`aggregation_design.md`)

## 1. 分析背景与 Split–Apply–Combine 流程

本实验对比数值求解算法 `A` 与 `B` 在不同负载（`normal` / `high`）下的运行性能：
1. **Split**：按 `solver` 或 `(solver, load)` 将原始任务记录拆分为独立子集。
2. **Apply**：在每个子集上分别计算可靠性、耗时与误差 7 项指标。
3. **Combine**：汇总生成结构化对比表，用于算法选型。

## 2. 七项指标精确定义

| 指标名 | 计算公式 | 分母 | 缺失值与边界处理规则 |
| :--- | :--- | :--- | :--- |
| **总任务数量** (`total_jobs`) | `len(group)` | 无 | 包含 `success`、`failed`、`timeout` 全部记录。 |
| **成功率** (`success_rate`) | `n_success / total_jobs` | `total_jobs` | 若 `total_jobs == 0` 返回 `NaN`。 |
| **超时率** (`timeout_rate`) | `n_timeout / total_jobs` | `total_jobs` | 与 `failed_rate`（`n_failed / total_jobs`）独立统计，互不混用。 |
| **平均运行时间** (`avg_duration_s`) | `group['duration_s'].mean()` | `total_jobs` | 包含 `timeout` 与 `failed` 任务，反映真实算力资源消耗。 |
| **成功任务平均运行时间** (`avg_success_duration_s`) | `group.loc[success, 'duration_s'].mean()` | `n_success` | 仅统计成功任务，排除早退失败与超时截断的干扰。 |
| **平均 RMSE** (`avg_rmse`) | `group.loc[success, 'rmse'].mean()` | `n_success` | `failed`/`timeout` 的 `rmse` 属合理缺失，计算时跳过（`skipna=True`），严禁填 `0`。 |
| **RMSE 标准差** (`std_rmse`) | `group.loc[success, 'rmse'].std(ddof=1)` | `n_success - 1` | 当 `n_success <= 1` 时结果为 `NaN`，表示样本不足无法估计离散度，严禁填 `0`。 |

## 3. 为什么只比较“平均 RMSE”不足以评价整个求解系统？

1. **忽略了可靠性与可用性成本**：如果某个算法只在极其简单的任务上成功（其余全 `failed` 或 `timeout`），它的成功任务平均 RMSE 可能很好看，但整体系统根本不可用。
2. **忽略了算力耗时与超时代价**：高精度往往伴随着高耗时或高超时率，必须结合 `avg_duration_s` 和 `timeout_rate` 评估性价比。
3. **掩盖了负载分布混淆效应（辛普森悖论风险）**：在本数据集中：
   - 总体看，**A 的平均 RMSE（0.165）优于 B（0.200）**；
   - 但按负载拆开看：
     - **`normal` 负载**：B 的平均 RMSE（`0.080`）低于 A（`0.120`）；
     - **`high` 负载**：B 的平均 RMSE（`0.230`）低于 A（`0.300`）。
   - **原因**：B 承担了更多高难度 `high` 负载任务（4 个 vs A 的 2 个），拉高了 B 的总体平均 RMSE。如果不按 `(solver, load)` 分组拆分，仅凭总体平均 RMSE 就会得出完全错误的算法选型结论。