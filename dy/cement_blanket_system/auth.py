"""
轻量级认证模块 — 为水泥毯数据库系统添加团队访问控制
支持:
  1. 单密码模式（适合小团队，默认）
  2. 多用户模式（适合课题组，可选）
  3. 无密码模式（公开访问）
"""

import streamlit as st
import hashlib
import hmac
import os
import time

# ── 配置（通过环境变量覆盖） ──

APP_PASSWORD = os.environ.get("APP_PASSWORD", "")           # 单密码
AUTH_MODE = os.environ.get("AUTH_MODE", "none")             # "single" / "multi" / "none"
SESSION_TIMEOUT = int(os.environ.get("SESSION_TIMEOUT", "86400"))  # 默认24小时

# 多用户配置（管理员账号）
ADMIN_USERS = {
    "admin": hashlib.sha256("cement2026".encode()).hexdigest(),
    "researcher": hashlib.sha256("research2026".encode()).hexdigest(),
}


# ── 认证函数 ──

def check_password():
    """
    单密码模式 — 返回 True/False
    在 app.py 开头调用: if not check_password(): st.stop()
    """
    if AUTH_MODE == "none" and not APP_PASSWORD:
        return True

    # 已登录则跳过
    if "authenticated" in st.session_state and st.session_state["authenticated"]:
        # 检查会话超时
        login_time = st.session_state.get("login_time", 0)
        if time.time() - login_time < SESSION_TIMEOUT:
            return True
        else:
            # 会话过期
            st.session_state["authenticated"] = False
            st.warning("⏰ 登录已过期，请重新登录")

    # 登录表单
    st.markdown("## 🔐 水泥毯综合数据库系统")
    st.markdown("请输入访问密码")

    password = st.text_input("密码", type="password", key="login_password")

    if st.button("登录", type="primary", use_container_width=True):
        if AUTH_MODE == "single":
            if password == APP_PASSWORD:
                st.session_state["authenticated"] = True
                st.session_state["login_time"] = time.time()
                st.session_state["user_role"] = "user"
                st.rerun()
            else:
                st.error("❌ 密码错误")
        elif AUTH_MODE == "multi":
            hashed = hashlib.sha256(password.encode()).hexdigest()
            matched_user = None
            for user, pw_hash in ADMIN_USERS.items():
                if hmac.compare_digest(hashed, pw_hash):
                    matched_user = user
                    break
            if matched_user:
                st.session_state["authenticated"] = True
                st.session_state["login_time"] = time.time()
                st.session_state["user_role"] = matched_user
                st.session_state["username"] = matched_user
                st.rerun()
            else:
                st.error("❌ 用户名或密码错误")

    return False


def require_auth():
    """
    在主页面中调用，如需认证则显示登录界面
    用法: require_auth()
    """
    if AUTH_MODE != "none" or APP_PASSWORD:
        if not check_password():
            st.stop()


def get_current_user():
    """获取当前登录用户"""
    return st.session_state.get("username", "访客")


def logout_button():
    """在侧边栏添加登出按钮"""
    if "authenticated" in st.session_state and st.session_state["authenticated"]:
        if st.sidebar.button("🚪 退出登录"):
            for key in ["authenticated", "login_time", "user_role", "username"]:
                st.session_state.pop(key, None)
            st.rerun()
        st.sidebar.caption(f"👤 当前用户: **{get_current_user()}**")


def is_admin():
    """检查是否为管理员"""
    return st.session_state.get("user_role") == "admin"
