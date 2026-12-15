import statistics
import time
import numpy as np
from vectorized_metrics import evaluate_vectorized, evaluate_loop
def run_benchmark(seed:int = 42,repeats:int=5) -> None:
    rng = np.random.default_rng(seed)
    scales = [(10,100),(100,100),(1000,100)]

    for n_models,n_obs in scales:
        total_elements = n_models * n_obs
        pred_arr = rng.normal(loc=0.0, scale=1.0, size=(n_models, n_obs))
        obs_arr = rng.normal(loc=0.0, scale=1.0, size=(n_obs,))
        pred_list = pred_arr.tolist()
        obs_list = obs_arr.tolist()


        res_loop = evaluate_loop(pred_list, obs_list)
        res_vec = evaluate_vectorized(pred_arr, obs_arr)
        assert np.allclose(res_loop["mae"], res_vec["mae"])
        assert np.allclose(res_loop["mse"], res_vec["mse"])
        assert np.allclose(res_loop["rmse"], res_vec["rmse"])
        assert res_loop["best_idx"] == res_vec["best_idx"]

        loop_times = []
        for _ in range(repeats):
            t0 = time.perf_counter()
            evaluate_loop(pred_list,obs_list)
            loop_times.append(time.perf_counter() - t0)

        vec_times = []
        for _ in range(repeats):
            t0 = time.perf_counter()
            evaluate_vectorized(pred_arr, obs_arr)
            vec_times.append(time.perf_counter() - t0)

        t_loop_med = statistics.median(loop_times)
        t_vec_med = statistics.median(vec_times)
        speedup = t_loop_med / t_vec_med

        print(f"{n_models:<8} | {n_obs:<8} | {total_elements:<10} | {t_loop_med*1000:<16.4f} | {t_vec_med*1000:<18.4f} | {speedup:.2f}x")