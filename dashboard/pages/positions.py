import streamlit as st
import json
from pathlib import Path


def render():
    st.title("持仓管理")

    state_path = Path("data/live_state.json")
    if not state_path.exists():
        st.warning("实盘引擎未启动，无持仓数据")
        return

    state = json.loads(state_path.read_text())
    positions = state.get("positions", [])

    if not positions:
        st.info("当前无持仓")
        return

    st.subheader(f"当前持仓 ({len(positions)})")

    for pos in positions:
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.write(f"**{pos['symbol']}**")
        with col2:
            side_emoji = "🟢" if pos["side"] == "long" else "🔴"
            st.write(f"{side_emoji} {pos['side'].upper()}")
        with col3:
            st.write(f"数量: {pos['amount']:.4f}")
        with col4:
            st.write(f"入场价: ${pos['entry_price']:.2f}")

    st.subheader("持仓分布")
    if positions:
        import plotly.express as px
        values = [p["amount"] * p["entry_price"] for p in positions]
        labels = [p["symbol"] for p in positions]
        fig = px.pie(values=values, names=labels, hole=0.4)
        fig.update_layout(height=300, margin=dict(l=0, r=0, t=30, b=0))
        st.plotly_chart(fig, use_container_width=True)
