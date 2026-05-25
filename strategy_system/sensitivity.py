import copy
import numpy as np
import pandas as pd

from .backtest import run_backtest


def _normalize_weights(w: dict) -> dict:
    s = sum(max(v, 0) for v in w.values())
    if s <= 0:
        n = len(w)
        return {k: 1.0 / n for k in w}
    return {k: max(v, 0) / s for k, v in w.items()}


def run_weight_sensitivity_test(cfg):
    rng = np.random.default_rng(cfg.random_seed)
    base = cfg.factor_weights

    rows = []
    for i in range(cfg.sensitivity_runs):
        noisy = {k: v * (1 + rng.normal(0, cfg.sensitivity_noise_scale)) for k, v in base.items()}
        noisy = _normalize_weights(noisy)
        _, summary = run_backtest(cfg, factor_weights=noisy)
        rows.append({
            "run": i,
            "weights": noisy,
            "annual_return": summary["annual_return"],
            "sharpe": summary["sharpe"],
            "max_drawdown": summary["max_drawdown"],
        })

    return pd.DataFrame(rows)
