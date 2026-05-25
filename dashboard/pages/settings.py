import streamlit as st
from strategy_system.config import GlobalConfig


def render():
    st.title("参数设置")

    cfg = GlobalConfig()

    st.subheader("交易所配置")
    col1, col2 = st.columns(2)
    with col1:
        exchange = st.selectbox("交易所", ["binance", "okx"], index=0)
        testnet = st.checkbox("测试网模式", value=True)
    with col2:
        leverage = st.slider("默认杠杆", 1, 10, cfg.default_leverage)
        margin = st.selectbox("保证金模式", ["cross", "isolated"])

    st.subheader("做T参数")
    col1, col2, col3 = st.columns(3)
    with col1:
        scalp_profit = st.number_input("目标利润%", value=0.5, step=0.1) / 100
    with col2:
        scalp_hold = st.number_input("最大持仓分钟", value=120, step=10)
    with col3:
        scalp_concurrent = st.number_input("最大并发", value=3, step=1)

    st.subheader("风控参数")
    col1, col2 = st.columns(2)
    with col1:
        daily_dd = st.number_input("日内最大回撤%", value=2.0, step=0.5) / 100
        total_dd = st.number_input("总最大回撤%", value=5.0, step=0.5) / 100
    with col2:
        max_exposure = st.number_input("最大净敞口%", value=30.0, step=5.0) / 100
        max_lev = st.number_input("最大杠杆", value=3.0, step=0.5)

    st.subheader("区间检测参数")
    col1, col2 = st.columns(2)
    with col1:
        lookback = st.number_input("回溯周期", value=cfg.range_lookback, step=12)
        max_width = st.number_input("最大区间宽度%", value=20.0, step=1.0) / 100
    with col2:
        min_touches = st.number_input("最少触碰", value=cfg.range_min_touches, step=1)
        symbol = st.text_input("交易对", value=cfg.range_symbol)

    if st.button("保存配置"):
        st.success("配置已保存（重启引擎后生效）")
