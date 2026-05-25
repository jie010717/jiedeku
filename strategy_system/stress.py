import pandas as pd

from .backtest import run_backtest


def run_stress_tests(cfg):
    rows = []
    for cap in cfg.position_caps_to_test:
        for corr in cfg.correlation_thresholds_to_test:
            _, summary = run_backtest(cfg, corr_limit=corr, position_cap=cap)
            rows.append({
                "position_cap": cap,
                "corr_limit": corr,
                "annual_return": summary["annual_return"],
                "sharpe": summary["sharpe"],
                "max_drawdown": summary["max_drawdown"],
                "avg_positions": summary["avg_positions"],
            })
    return pd.DataFrame(rows)
