import json
from pathlib import  Path
import numpy as np
import pandas as pd

ALLOWED_STATUSES = {"success", "failed", "timeout"}

def clean_runs(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    work = df.copy()
    reject_reason = pd.Series("", index=work.index, dtype="string")

    job_id_clean = work["job_id"].astype("string").str.strip()
    status_clean = work["status"].astype("string").str.strip().str.lower()

    raw_dur_str = work["duration_s"].astype("string").str.strip()
    has_raw_dur = raw_dur_str.notna() & (raw_dur_str != "")
    dur_num = pd.to_numeric(raw_dur_str, errors="coerce")
    raw_rmse_str = work["rmse"].astype("string").str.strip()
    has_raw_rmse = raw_rmse_str.notna() & (raw_rmse_str != "")
    rmse_num = pd.to_numeric(raw_rmse_str, errors="coerce")

    norm_df = pd.DataFrame({
        "job_id": job_id_clean,
        "status": status_clean,
        "duration_s": dur_num,
        "rmse": rmse_num,
    }, index=work.index)

    def _mark(mask:pd.Series,reason:str):
        nonlocal reject_reason
        target = (reject_reason == "") & mask.fillna(False)
        reject_reason = reject_reason.mask(target, reason)

    _mark(job_id_clean.isna() | (job_id_clean == ""), "missing_job_id")
    all_cols = ["job_id", "status", "duration_s", "rmse"]
    conflict_mask = norm_df.duplicated(subset=["job_id"], keep=False) & ~norm_df.duplicated(subset=all_cols, keep=False)
    _mark(conflict_mask, "conflicting_duplicate_job_id")

    exact_dup_mask = norm_df.duplicated(subset=all_cols, keep="first")
    _mark(exact_dup_mask, "exact_duplicate_record")

    _mark(~status_clean.isin(ALLOWED_STATUSES), "unknown_status")

    _mark(~has_raw_dur, "missing_duration")
    _mark(has_raw_dur & (~np.isfinite(dur_num) | (dur_num <= 0)), "invalid_duration")

    _mark(has_raw_rmse & (~np.isfinite(rmse_num) | (rmse_num < 0)), "invalid_rmse")
    _mark((status_clean == "success") & (~has_raw_rmse), "missing_rmse_for_success")

    clean_mask = reject_reason == ""
    clean_df = norm_df.loc[clean_mask].reset_index(drop=True)

    rejected_df = work.loc[~clean_mask].copy()
    rejected_df["reject_reason"] = reject_reason.loc[~clean_mask].values
    rejected_df = rejected_df.reset_index(drop=True)

    reason_counts = rejected_df["reject_reason"].value_counts().to_dict()
    report = {
        "total_rows": int(len(work)),
        "clean_rows": int(len(clean_df)),
        "rejected_rows": int(len(rejected_df)),
        "clean_rate": round(len(clean_df) / len(work), 4) if len(work) > 0 else 0.0,
        "status_distribution_clean": clean_df["status"].value_counts().to_dict(),
        "reject_reason_counts": reason_counts,
    }

    return clean_df,rejected_df,report
