import streamlit as st
import json
from pathlib import Path
from strategy_system.config import GlobalConfig


def render():
    st.title("风控设置")

    cfg = GlobalConfig()

    st.subheader("回撤熔断")
    col1, col2 = st.columns(2)
    with col1:
        daily_dd = st.number_input(
            "日内最大回撤%", value=cfg.risk_max_daily_drawdown * 100,
            step=0.5, min_value=0.5, max_value=20.0) / 100
        total_dd = st.number_input(
            "总最大回撤%", value=cfg.risk_max_total_drawdown * 100,
            step=0.5, min_value=1.0, max_value=50.0) / 100
    with col2:
        breaker_hours = st.number_input(
            "熔断恢复时间(h)", value=cfg.risk_circuit_breaker_hours,
            step=1, min_value=1, max_value=72)
        risk_mode = st.selectbox("风控模式", ["enforce", "warn_only"],
                                 index=0 if cfg.risk_mode == "enforce" else 1)

    st.subheader("仓位与敞口")
    col1, col2 = st.columns(2)
    with col1:
        max_per_asset = st.number_input(
            "单币最大仓位%", value=cfg.max_position_per_asset * 100,
            step=1.0, min_value=5.0, max_value=50.0) / 100
        max_net = st.number_input(
            "最大净敞口%", value=cfg.risk_max_net_exposure * 100,
            step=5.0, min_value=10.0, max_value=100.0) / 100
    with col2:
        max_lev = st.number_input(
            "最大杠杆", value=cfg.risk_max_leverage,
            step=0.5, min_value=1.0, max_value=20.0)
        max_corr = st.number_input(
            "最大相关性", value=cfg.risk_max_correlation,
            step=0.05, min_value=0.3, max_value=1.0)

    if st.button("保存风控参数", type="primary"):
        params = {
            "risk_max_daily_drawdown": daily_dd,
            "risk_max_total_drawdown": total_dd,
            "risk_circuit_breaker_hours": breaker_hours,
            "risk_mode": risk_mode,
            "max_position_per_asset": max_per_asset,
            "risk_max_net_exposure": max_net,
            "risk_max_leverage": max_lev,
            "risk_max_correlation": max_corr,
        }
        path = Path("data/risk_override.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(params, indent=2))
        st.success("风控参数已保存，重启引擎后生效")
