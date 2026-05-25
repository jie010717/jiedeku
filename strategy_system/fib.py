import numpy as np
import pandas as pd


def fibonacci_drawdown_levels(equity_curve: pd.Series):
    peak = equity_curve.cummax()
    dd = equity_curve / peak - 1.0
    max_dd = dd.min()

    # 使用最大回撤绝对值构造斐波那契层级
    depth = abs(max_dd)
    fib = {
        "23.6%": -0.236 * depth,
        "38.2%": -0.382 * depth,
        "50.0%": -0.500 * depth,
        "61.8%": -0.618 * depth,
        "78.6%": -0.786 * depth,
        "100.0%": -1.000 * depth,
    }

    breached = {k: bool((dd <= v).any()) for k, v in fib.items()}
    return {
        "max_drawdown": float(max_dd),
        "fib_levels": fib,
        "breached": breached,
    }
