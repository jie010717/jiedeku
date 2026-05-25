import streamlit as st
import pandas as pd
from pathlib import Path


def render():
    st.title("实时信号")

    signals_path = Path("data/backtest/realtime_signals.csv")
    if not signals_path.exists():
        st.warning("暂无信号数据，请先运行 realtime 扫盘模式")
        return

    df = pd.read_csv(signals_path)
    if df.empty:
        st.info("当前无活跃信号")
        return

    st.subheader(f"活跃信号 ({len(df)})")

    if "score" in df.columns:
        df_sorted = df.sort_values("score", ascending=False)
    else:
        df_sorted = df

    st.dataframe(df_sorted, use_container_width=True, height=400)

    st.subheader("信号强度分布")
    if "score" in df.columns:
        import plotly.express as px
        fig = px.histogram(df, x="score", nbins=20,
                          color_discrete_sequence=["royalblue"])
        fig.update_layout(height=250, margin=dict(l=0, r=0, t=30, b=0))
        st.plotly_chart(fig, use_container_width=True)

    if st.button("刷新信号"):
        st.rerun()
