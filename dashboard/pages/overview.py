import streamlit as st
import json
import time
from pathlib import Path
import plotly.graph_objects as go


def render():
    st.title("系统总览")

    state_path = Path("data/live_state.json")
    state = _load_state(state_path)

    col1, col2, col3, col4 = st.columns(4)
    positions = state.get("positions", [])
    total_pnl = sum(p.get("unrealized_pnl", 0) for p in positions)

    with col1:
        st.metric("持仓数量", len(positions))
    with col2:
        st.metric("未实现盈亏", f"${total_pnl:.2f}")
    with col3:
        st.metric("引擎状态", "运行中" if state else "未启动")
    with col4:
        st.metric("最后更新", state.get("timestamp", "N/A"))

    st.subheader("净值曲线")
    equity_path = Path("data/equity_history.json")
    if equity_path.exists():
        equity_data = json.loads(equity_path.read_text())
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=[e["time"] for e in equity_data],
            y=[e["equity"] for e in equity_data],
            mode="lines", name="净值",
            line=dict(color="royalblue", width=2),
        ))
        fig.update_layout(height=300, margin=dict(l=0, r=0, t=30, b=0))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("暂无净值数据，启动实盘引擎后自动记录")

    st.subheader("最近交易")
    trades_path = Path("data/recent_trades.json")
    if trades_path.exists():
        trades = json.loads(trades_path.read_text())
        st.dataframe(trades[-20:], use_container_width=True)
    else:
        st.info("暂无交易记录")


def _load_state(path: Path) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text())
        except Exception:
            return {}
    return {}
