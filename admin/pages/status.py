import streamlit as st
import json
import subprocess
from pathlib import Path


def render():
    st.title("系统状态")

    state_path = Path("data/live_state.json")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        engine_running = state_path.exists()
        st.metric("交易引擎", "运行中" if engine_running else "已停止")
    with col2:
        if engine_running:
            state = json.loads(state_path.read_text())
            st.metric("持仓数量", len(state.get("positions", [])))
        else:
            st.metric("持仓数量", 0)
    with col3:
        st.metric("风控状态", "正常")
    with col4:
        if engine_running:
            st.metric("最后心跳", state.get("timestamp", "N/A"))
        else:
            st.metric("最后心跳", "N/A")

    st.subheader("Docker 服务状态")
    try:
        result = subprocess.run(
            ["docker", "compose", "ps", "--format", "json"],
            capture_output=True, text=True, timeout=5
        )
        if result.stdout.strip():
            st.code(result.stdout)
        else:
            st.info("未检测到 Docker 服务")
    except Exception:
        st.info("Docker 不可用或未安装")

    st.subheader("系统资源")
    col1, col2 = st.columns(2)
    with col1:
        st.metric("CPU", "N/A")
    with col2:
        st.metric("内存", "N/A")
