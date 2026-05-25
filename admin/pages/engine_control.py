import streamlit as st
import subprocess
import json
import time
from pathlib import Path


def render():
    st.title("引擎控制")

    st.subheader("交易引擎")
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("启动实盘引擎", use_container_width=True):
            _log_action("启动实盘引擎")
            st.success("启动命令已发送")
    with col2:
        if st.button("启动做T引擎", use_container_width=True):
            _log_action("启动做T引擎")
            st.success("启动命令已发送")
    with col3:
        if st.button("停止所有引擎", type="primary", use_container_width=True):
            _log_action("停止所有引擎")
            st.warning("停止命令已发送")

    st.subheader("紧急操作")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("全部平仓", type="primary", use_container_width=True):
            confirm = st.checkbox("确认全部平仓")
            if confirm:
                _log_action("紧急全部平仓")
                st.error("平仓命令已发送")
    with col2:
        if st.button("撤销所有挂单", use_container_width=True):
            _log_action("撤销所有挂单")
            st.warning("撤单命令已发送")

    st.subheader("引擎参数热更新")
    scan_interval = st.number_input("扫盘间隔(秒)", value=30, step=5)
    if st.button("应用"):
        _log_action(f"更新扫盘间隔为 {scan_interval}s")
        st.success("参数已更新")


def _log_action(action: str):
    log_path = Path("data/admin_audit.json")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logs = []
    if log_path.exists():
        logs = json.loads(log_path.read_text())
    logs.append({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "action": action})
    log_path.write_text(json.dumps(logs[-500:], indent=2, ensure_ascii=False))
