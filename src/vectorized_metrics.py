import math
import numpy as np

def _validate_inputs(predictions,observed) -> tuple[np.ndarray,np.ndarray]:
    pred = np.asarray(predictions,dtype=float)
    obs = np.asarray(observed,dtype=float)
    if pred.ndim !=2 or obs.ndim !=1:
        raise ValueError("Both predictions and observed must be 2D arrays.")
    if pred.shape[0] <= 0 or obs.shape[0] <=0 or pred.shape[1] <= 0:
        raise ValueError("Both predictions and observed must have at least one row.")
    if pred.shape[1] != obs.shape[0]:
        raise ValueError("Predictions and observed must have the same number of rows.")
    return pred, obs

def evaluate_loop(predictions,observed) -> dict:
    if not isinstance(observed,(list,tuple,np.ndarray)) or len(observed) == 0:
        raise ValueError("Observed must be a non-empty list, tuple, or numpy array.")
    if any(isinstance(x, (list, tuple, np.ndarray)) for x in observed):
        raise ValueError("observed must be 1D.")
    if not isinstance(predictions, (list, tuple, np.ndarray)) or len(predictions) == 0:
        raise ValueError("predictions must be a non-empty 2D sequence.")

    n_obs = len(observed)
    mae_list: list[float] = []
    mse_list: list[float] = []
    rmse_list: list[float] = []
    for model_preds in predictions:
        if not isinstance(model_preds, (list, tuple, np.ndarray)) or len(model_preds) != n_obs:
            raise ValueError("Each model's predictions must be a 1D sequence of the same length as observed.")
        if any(isinstance(x, (list, tuple, np.ndarray)) for x in model_preds):
            raise ValueError("Each model's predictions must be 1D.")
        abs_err_sum = 0.0
        sq_err_sum = 0.0
        for y_hat, y in zip(model_preds, observed):
            diff = float(y_hat) - float(y)
            abs_err_sum += abs(diff)
            sq_err_sum += diff * diff
        mae = abs_err_sum / n_obs
        mse = sq_err_sum / n_obs
        rmse = math.sqrt(mse)
        mae_list.append(mae)
        mse_list.append(mse)
        rmse_list.append(rmse)
    best_idx = min(range(len(rmse_list)), key=lambda i: rmse_list[i])
    return {
        "mae": mae_list,
        "mse": mse_list,
        "rmse": rmse_list,
        "best_idx": best_idx,
    }
def evaluate_vectorized(predictions,observed) -> dict:
    pred,obs = _validate_inputs(predictions,observed)
    diff = pred - obs
    mae = np.mean(np.abs(diff),axis=1)
    mse = np.mean(diff**2,axis=1)
    rmse = np.sqrt(mse)


    best_idx = int(np.argmin(rmse))
    return {
        "mae": mae,
        "mse": mse,
        "rmse": rmse,
        "best_idx": best_idx,
    }

if __name__ == "__main__":
    observed = [2.0, 4.0, 6.0, 8.0]
    predictions = [
        [2.1, 3.9, 6.2, 7.8],
        [1.5, 4.5, 5.5, 8.5],
        [2.0, 4.0, 6.0, 8.0],
    ]

    loop_res = evaluate_loop(predictions, observed)
    vec_res = evaluate_vectorized(predictions, observed)

    print("循环版本结果:", loop_res)
    print("向量化版本结果:", vec_res)

    # 验收断言
    assert np.allclose(loop_res["mae"], vec_res["mae"])
    assert np.allclose(loop_res["mse"], vec_res["mse"])
    assert np.allclose(loop_res["rmse"], vec_res["rmse"])
    assert np.allclose([vec_res["mae"][2], vec_res["mse"][2], vec_res["rmse"][2]], 0.0)
    assert loop_res["best_idx"] == 2 and vec_res["best_idx"] == 2
    assert vec_res["mae"].shape == (3,)
    print("所有验收标准全部通过！")