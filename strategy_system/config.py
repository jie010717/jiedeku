from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class GlobalConfig:
    # 全局回测参数（拒绝一币一策）
    start_date: str = "2021-01-01"
    end_date: str = "2024-12-31"
    rebalance_freq: str = "W"  # D/W/M
    lookback_momentum: int = 20
    lookback_volatility: int = 20
    lookback_liquidity: int = 20
    lookback_threshold: int = 60
    lookback_correlation: int = 30

    # 动态阈值参数
    threshold_quantile: float = 0.7
    min_selected: int = 3
    max_selected: int = 10

    # 仓位和风险控制
    max_position_per_asset: float = 0.20
    gross_exposure: float = 1.0
    transaction_cost_bps: float = 5.0

    # 因子权重（总和建议为1）
    factor_weights: Dict[str, float] = field(
        default_factory=lambda: {
            "momentum": 0.35,
            "volatility": 0.20,
            "liquidity": 0.20,
            "drawdown": 0.15,
            "size": 0.10,
        }
    )

    # 压力测试参数
    position_caps_to_test: List[float] = field(default_factory=lambda: [0.10, 0.15, 0.20, 0.25])
    correlation_thresholds_to_test: List[float] = field(default_factory=lambda: [0.60, 0.70, 0.80, 0.90])

    # 权重扰动
    sensitivity_noise_scale: float = 0.15
    sensitivity_runs: int = 50
    random_seed: int = 42

    # 数据路径（优先分层后的 staging）
    bars_path: str = "data/staging/daily_bars.parquet"
    universe_path: str = "data/staging/universe_history.parquet"

    # 小时级数据路径
    hourly_bars_path: str = "data/staging/hourly_bars.parquet"
    hourly_universe_path: str = "data/staging/hourly_universe_history.parquet"

    # 主流币清单规则
    universe_top_n: int = 20
    universe_lookback_days: int = 90
    universe_refresh_freq: str = "MS"  # 月初刷新

    # 实时扫盘与入场信号
    realtime_scan_interval_sec: int = 60
    realtime_signal_score_threshold: float = 7.0
    realtime_signal_mom_threshold: float = 0.01
    realtime_signal_volatility_cap: float = 0.08
    realtime_output_path: str = "data/backtest/realtime_signals.csv"

    # 小时级多空双开参数
    hourly_rebalance_n_hours: int = 1
    hourly_lookback_momentum: int = 24
    hourly_lookback_volatility: int = 24
    hourly_long_count: int = 5
    hourly_short_count: int = 5
    hourly_leg_gross: float = 0.5  # 多头0.5 + 空头0.5 = 1.0
    hourly_funding_rate_bps_per_8h: float = 1.0
    hourly_take_profit: float = 0.03  # 单仓位止盈阈值（3%）
    hourly_stop_loss: float = 0.02  # 单仓位止损阈值（2%）
    hourly_enable_trailing_stop: bool = True
    hourly_trailing_stop: float = 0.015  # 从持仓峰值回撤1.5%触发
    hourly_fib_lookback: int = 48
    hourly_leg_method: str = "zigzag"  # zigzag / swing
    hourly_swing_window: int = 3
    hourly_zigzag_pct: float = 0.05  # 5%反转阈值
    hourly_ema_period: int = 200
    hourly_enable_fib_382_small_buy: bool = True
    hourly_small_buy_boost: float = 1.2
    hourly_big_buy_boost: float = 1.6
    hourly_volume_lookback: int = 24
    hourly_volume_surge_multiplier: float = 1.5
    hourly_rsi_period: int = 14
    hourly_rsi_oversold: float = 30.0

    # 震荡区间 Fib 网格策略参数
    range_symbol: str = "BTC-USDT-SWAP"
    range_lookback: int = 72
    range_max_width_pct: float = 0.20  # 区间宽度不超过20%
    range_min_touches: int = 2
    range_breakout_buffer: float = 0.003
    range_grid_levels: List[float] = field(default_factory=lambda: [0.236, 0.382, 0.5, 0.618, 0.786])
    range_grid_weights: List[float] = field(default_factory=lambda: [0.10, 0.15, 0.20, 0.25, 0.30])
    range_take_profit_level: float = 0.236  # 向上反弹到该回撤位附近分批止盈
    range_ema_period: int = 200
    range_rsi_period: int = 14
    range_rsi_buy_max: float = 35.0
    range_rsi_sell_min: float = 65.0
    range_hard_stop_loss_pct: float = 0.03  # 持仓均价回撤3%强平

    # === 交易所配置 ===
    exchange_id: str = "binance"
    api_key: str = ""
    api_secret: str = ""
    passphrase: str = ""
    use_testnet: bool = True
    default_leverage: int = 3
    margin_mode: str = "cross"

    # === 实盘引擎配置 ===
    live_scan_interval_sec: int = 30
    live_max_open_orders: int = 20
    live_order_type: str = "limit"
    live_slippage_tolerance_bps: float = 10.0
    live_state_file: str = "data/live_state.json"

    # === 做T（高频scalp）配置 ===
    scalp_enabled: bool = True
    scalp_target_profit_pct: float = 0.005
    scalp_max_hold_minutes: int = 120
    scalp_position_pct: float = 0.10
    scalp_max_concurrent: int = 3

    # === D7 新增风控参数 ===
    daily_stop_loss_pct: float = 0.05  # 单日跌幅超5%强制清仓止损
    drawdown_halve_pct: float = 0.08   # 净值从峰值回撤超8%时减半仓
    drawdown_hard_stop_pct: float = 0.15  # 总回撤超15%直接结束回测

    # === 风控配置 ===
    risk_max_daily_drawdown: float = 0.02
    risk_max_total_drawdown: float = 0.05
    risk_circuit_breaker_hours: int = 24
    risk_max_correlation: float = 0.70
    risk_max_net_exposure: float = 0.30
    risk_max_leverage: float = 3.0
    risk_mode: str = "enforce"

    # === Dashboard 配置 ===
    dashboard_port: int = 8501
    dashboard_refresh_sec: int = 5
