import streamlit as st

st.set_page_config(
    page_title="D7 量化交易系统",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main():
    st.sidebar.title("D7 量化机器人")
    page = st.sidebar.radio("导航", [
        "总览", "持仓管理", "实时信号", "风控监控", "参数设置"
    ])

    if page == "总览":
        from dashboard.pages.overview import render
        render()
    elif page == "持仓管理":
        from dashboard.pages.positions import render
        render()
    elif page == "实时信号":
        from dashboard.pages.signals import render
        render()
    elif page == "风控监控":
        from dashboard.pages.risk_monitor import render
        render()
    elif page == "参数设置":
        from dashboard.pages.settings import render
        render()


if __name__ == "__main__":
    main()
