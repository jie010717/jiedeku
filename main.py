import argparse
import json
import os

from dotenv import load_dotenv
load_dotenv()

from strategy_system.config import GlobalConfig
from strategy_system.backtest import run_backtest
from strategy_system.sensitivity import run_weight_sensitivity_test
from strategy_system.stress import run_stress_tests
from strategy_system.realtime_scanner import run_realtime_scanner
from strategy_system.hourly_longshort import run_hourly_longshort_backtest
from strategy_system.range_fib_grid import run_range_fib_grid_backtest


def _load_config() -> GlobalConfig:
    cfg = GlobalConfig()
    cfg.exchange_id = os.getenv("EXCHANGE_ID", cfg.exchange_id)
    cfg.api_key = os.getenv("BINANCE_API_KEY", "") or os.getenv("OKX_API_KEY", "")
    cfg.api_secret = os.getenv("BINANCE_API_SECRET", "") or os.getenv("OKX_API_SECRET", "")
    cfg.passphrase = os.getenv("OKX_PASSPHRASE", "")
    cfg.use_testnet = os.getenv("USE_TESTNET", "true").lower() == "true"
    cfg.default_leverage = int(os.getenv("DEFAULT_LEVERAGE", str(cfg.default_leverage)))
    return cfg


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=[
        "backtest", "realtime", "hourly", "range", "live", "scalp", "dashboard", "admin", "all"
    ], default="all")
    parser.add_argument("--loops", type=int, default=1, help="realtime mode scan loops")
    args = parser.parse_args()

    cfg = _load_config()
    print("=== D7自动交易系统 ===")

    if args.mode in ("backtest", "all"):
        perf, summary = run_backtest(cfg)
        sens = run_weight_sensitivity_test(cfg)
        stress = run_stress_tests(cfg)

        print("=== Base Backtest Summary ===")
        print(json.dumps(summary, indent=2, ensure_ascii=False))

        print("\n=== Sensitivity Test (top 5 by sharpe) ===")
        print(sens.sort_values("sharpe", ascending=False).head(5).to_string(index=False))

        print("\n=== Stress Test (top 10 by sharpe) ===")
        print(stress.sort_values("sharpe", ascending=False).head(10).to_string(index=False))

        perf.to_csv("backtest_daily_result.csv", index=False)
        sens.to_csv("sensitivity_result.csv", index=False)
        stress.to_csv("stress_result.csv", index=False)

    if args.mode in ("realtime", "all"):
        run_realtime_scanner(cfg, max_loops=args.loops)

    if args.mode in ("hourly", "all"):
        hperf, hsummary = run_hourly_longshort_backtest(cfg)
        print("\n=== Hourly Long/Short Summary ===")
        print(json.dumps(hsummary, indent=2, ensure_ascii=False))
        hperf.to_csv("hourly_longshort_result.csv", index=False)

    if args.mode in ("range", "all"):
        rperf, rsummary = run_range_fib_grid_backtest(cfg)
        print("\n=== Range Fib Grid Summary ===")
        print(json.dumps(rsummary, indent=2, ensure_ascii=False))
        rperf.to_csv("range_fib_grid_result.csv", index=False)

    if args.mode == "live":
        from live.live_engine import LiveEngine
        engine = LiveEngine(cfg)
        try:
            engine.start()
        except KeyboardInterrupt:
            engine.stop()

    if args.mode == "scalp":
        from live.live_engine import LiveEngine
        cfg.scalp_enabled = True
        engine = LiveEngine(cfg)
        try:
            engine.start()
        except KeyboardInterrupt:
            engine.stop()

    if args.mode == "dashboard":
        import subprocess
        subprocess.run([
            "streamlit", "run", "dashboard/app.py",
            "--server.port", str(cfg.dashboard_port),
        ])

    if args.mode == "admin":
        import subprocess
        subprocess.run([
            "streamlit", "run", "admin/app.py",
            "--server.port", "8502",
        ])


if __name__ == "__main__":
    main()
