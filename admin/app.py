import streamlit as st
from admin.auth import verify_login, AdminUser

st.set_page_config(
    page_title="D7 管理后台",
    page_icon="🔒",
    layout="wide",
)


def login_page():
    st.markdown("## D7 量化系统 - 管理后台")
    st.markdown("---")

    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        st.markdown("### 管理员登录")
        username = st.text_input("用户名")
        password = st.text_input("密码", type="password")

        if st.button("登录", use_container_width=True):
            user = verify_login(username, password)
            if user:
                st.session_state["admin_user"] = user
                st.session_state["logged_in"] = True
                st.rerun()
            else:
                st.error("用户名或密码错误")


def main_app():
    user: AdminUser = st.session_state["admin_user"]

    st.sidebar.markdown(f"**{user.username}** ({user.role})")
    if st.sidebar.button("退出登录"):
        st.session_state.clear()
        st.rerun()

    st.sidebar.markdown("---")
    page = st.sidebar.radio("管理菜单", [
        "系统状态", "引擎控制", "用户管理", "风控设置", "操作日志"
    ])

    if page == "系统状态":
        from admin.pages.status import render
        render()
    elif page == "引擎控制":
        from admin.pages.engine_control import render
        render()
    elif page == "用户管理":
        from admin.pages.user_mgmt import render
        render(user)
    elif page == "风控设置":
        from admin.pages.risk_settings import render
        render()
    elif page == "操作日志":
        from admin.pages.audit_log import render
        render()


def main():
    if st.session_state.get("logged_in"):
        main_app()
    else:
        login_page()


if __name__ == "__main__":
    main()
