import streamlit as st
import json
from pathlib import Path


def render():
    st.title("风控监控")

    state_path = Path("data/live_state.json")
    state = {}
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text())
        except Exception:
            pass

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("风控模式", "强制执行")
        st.metric("最大日回撤", "2.0%")
    with col2:
        st.metric("最大总回撤", "5.0%")
        st.metric("熔断时间", "24h")
    with col3:
        st.metric("最大净敞口", "30%")
        st.metric("最大杠杆", "3.0x")

    st.subheader("回撤监控")
    st.progress(0.0, text="当前回撤: 0.00%")

    st.subheader("敞口分布")
    positions = state.get("positions", [])
    if positions:
        long_val = sum(p["amount"] * p["entry_price"]
                      for p in positions if p["side"] == "long")
        short_val = sum(p["amount"] * p["entry_price"]
                       for p in positions if p["side"] == "short")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("多头敞口", f"${long_val:.0f}")
        with col2:
            st.metric("空头敞口", f"${short_val:.0f}")
        with col3:
            net = long_val - short_val
            st.metric("净敞口", f"${net:.0f}")
    else:
        st.info("无持仓数据")

    st.subheader("风控事件日志")
    log_path = Path("data/risk_events.json")
    if log_path.exists():
        events = json.loads(log_path.read_text())
        for event in events[-10:]:
            st.write(f"[{event.get('time', '')}] {event.get('msg', '')}")
    else:
        st.info("暂无风控事件")
