import streamlit as st
import json
from pathlib import Path


def render():
    st.title("操作日志")

    log_path = Path("data/admin_audit.json")
    if not log_path.exists():
        st.info("暂无操作记录")
        return

    logs = json.loads(log_path.read_text())
    logs.reverse()

    st.subheader(f"共 {len(logs)} 条记录")

    for entry in logs[:100]:
        col1, col2 = st.columns([1, 3])
        with col1:
            st.caption(entry.get("time", ""))
        with col2:
            st.write(entry.get("action", ""))

    if len(logs) > 100:
        st.info(f"仅显示最近 100 条，共 {len(logs)} 条")
