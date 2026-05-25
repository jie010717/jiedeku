import streamlit as st
from admin.auth import add_user, change_password, _load_config, AdminUser


def render(current_user: AdminUser):
    st.title("用户管理")

    if current_user.role != "superadmin":
        st.warning("仅超级管理员可管理用户")
        return

    st.subheader("现有用户")
    config = _load_config()
    for user in config.get("users", []):
        col1, col2, col3 = st.columns([2, 2, 1])
        with col1:
            st.write(f"**{user['username']}**")
        with col2:
            st.write(user["role"])
        with col3:
            st.write("---")

    st.subheader("添加用户")
    with st.form("add_user_form"):
        new_username = st.text_input("用户名")
        new_password = st.text_input("密码", type="password")
        new_role = st.selectbox("角色", ["admin", "viewer"])
        submitted = st.form_submit_button("添加")
        if submitted and new_username and new_password:
            if add_user(new_username, new_password, new_role):
                st.success(f"用户 {new_username} 已添加")
                st.rerun()
            else:
                st.error("用户名已存在")

    st.subheader("修改密码")
    with st.form("change_pw_form"):
        target_user = st.text_input("目标用户名")
        new_pw = st.text_input("新密码", type="password")
        pw_submitted = st.form_submit_button("修改")
        if pw_submitted and target_user and new_pw:
            if change_password(target_user, new_pw):
                st.success("密码已修改")
            else:
                st.error("用户不存在")
