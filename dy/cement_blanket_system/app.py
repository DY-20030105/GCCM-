"""
水泥毯产品-地质-案例综合数据库与适配分析系统
Streamlit 可视化查询系统 — 主入口
运行: streamlit run app.py

系统角色说明:
  - 管理员 (admin): 可增删改数据、导入导出、配置系统
  - 普通用户 (viewer): 只能查询、筛选、查看图表和导出结果
"""

import streamlit as st
import pandas as pd
import os
import sys
import time as time_module
from io import BytesIO
from datetime import datetime

# 确保能找到项目模块
sys.path.insert(0, os.path.dirname(__file__))

# ── 加载配置 ──
from config import (
    SYSTEM_NAME, SYSTEM_VERSION, DB_PATH, AUTH_MODE, APP_PASSWORD,
    SESSION_TIMEOUT, SEARCH_ENABLED, LOG_LEVEL,
)
from database import get_connection, DB_PATH
from data_cleaning import get_field_mapping_dict
from online_search import (
    search_cement_blanket_online, search_astm_standards,
    search_papers, search_web, check_latest_info, check_connectivity,
    get_search_status, get_connectivity_status_text,
)
from queries import (
    get_dashboard_stats,
    query_products, get_all_products, get_product_brands, get_astm_types,
    query_geology, get_all_geology, get_strata_names,
    query_slope, get_all_slopes,
    query_cases, get_all_cases, get_scene_level1_list, get_countries,
    query_scenarios, get_all_scenarios,
    query_adaptation, get_all_adaptations, get_adaptation_water_sensitivities,
    query_scoring, get_all_scoring, add_scoring_scheme,
    query_references, get_all_references, get_ref_types,
    get_field_dictionary, get_field_mapping,
    get_geology_scenario_product_link,
    search_global,
)
from visualization import (
    chart_product_thickness_bar, chart_product_weight_bar,
    chart_astm_type_pie, chart_scene_case_count,
    chart_strata_product_grade, chart_water_sensitivity_thickness,
    chart_cases_country_map, chart_cases_year,
    chart_scoring_radar, chart_scoring_bar,
    chart_sankey_adaptation, chart_network_graph,
    chart_thickness_range, chart_risk_distribution,
)
from modules.utils import get_logger, setup_logging

# ── 初始化日志 ──
setup_logging(log_level=LOG_LEVEL)
logger = get_logger("app")

# ── 页面配置 ──
st.set_page_config(
    page_title=SYSTEM_NAME,
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── 字段映射（中文显示） ──
FIELD_MAP = get_field_mapping_dict()

# ── 初始化 session_state ──
if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False
if "user_role" not in st.session_state:
    st.session_state["user_role"] = "viewer"  # 默认普通用户
if "username" not in st.session_state:
    st.session_state["username"] = "访客"
if "login_time" not in st.session_state:
    st.session_state["login_time"] = 0


def check_auth():
    """
    认证检查（整合 auth.py 的逻辑）
    根据 config.yaml 中的 auth.mode 决定认证方式
    """
    # 如果配置为 none 且无密码，跳过认证
    if AUTH_MODE == "none" and not APP_PASSWORD:
        if not st.session_state["authenticated"]:
            st.session_state["authenticated"] = True
            st.session_state["user_role"] = "admin"
            st.session_state["username"] = "本地管理员"
            st.session_state["login_time"] = time_module.time()
        return True

    # 已登录则检查会话超时
    if st.session_state["authenticated"]:
        elapsed = time_module.time() - st.session_state["login_time"]
        if elapsed < SESSION_TIMEOUT:
            return True
        else:
            st.session_state["authenticated"] = False
            st.warning("⏰ 登录已过期，请重新登录")

    # 登录界面
    st.markdown(f"## 🔐 {SYSTEM_NAME}")
    st.markdown("请输入访问密码以继续")

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        password = st.text_input("密码", type="password", key="auth_password_input")
        if st.button("🔑 登录", type="primary", use_container_width=True):
            if AUTH_MODE == "single":
                if password == APP_PASSWORD:
                    st.session_state["authenticated"] = True
                    st.session_state["user_role"] = "admin"
                    st.session_state["username"] = "管理员"
                    st.session_state["login_time"] = time_module.time()
                    logger.info(f"用户登录成功（单密码模式）")
                    st.rerun()
                else:
                    st.error("❌ 密码错误，请重试")

            elif AUTH_MODE == "multi":
                import hashlib
                from config import MULTI_USERS
                hashed = hashlib.sha256(password.encode()).hexdigest()
                matched = None
                for username, info in MULTI_USERS.items():
                    expected = info.get("password", "")
                    # 支持明文密码（SHA256比较）
                    expected_hashed = hashlib.sha256(expected.encode()).hexdigest()
                    if hashed == expected_hashed:
                        matched = username
                        break
                if matched:
                    user_info = MULTI_USERS.get(matched, {})
                    st.session_state["authenticated"] = True
                    st.session_state["user_role"] = user_info.get("role", "viewer")
                    st.session_state["username"] = user_info.get("display_name", matched)
                    st.session_state["login_time"] = time_module.time()
                    logger.info(f"用户 {matched} 登录成功，角色: {st.session_state['user_role']}")
                    st.rerun()
                else:
                    st.error("❌ 用户名或密码错误，请重试")

    return False


def get_user_role():
    """获取当前用户角色（admin 或 viewer）"""
    return st.session_state.get("user_role", "viewer")


def is_admin():
    """检查是否为管理员"""
    return get_user_role() == "admin"


# ── 通用导出函数 ──
@st.cache_data(ttl=60)
def convert_df_to_csv(df):
    """将 DataFrame 转为 CSV bytes"""
    return df.to_csv(index=False).encode("utf-8-sig")

def export_button(df, filename="查询结果"):
    """导出按钮组件"""
    if len(df) > 0:
        csv = convert_df_to_csv(df)
        st.download_button(
            label=f"📥 导出 {filename}.csv",
            data=csv,
            file_name=f"{filename}.csv",
            mime="text/csv",
        )

def export_excel_button(df, filename="查询结果"):
    """导出 Excel 按钮"""
    if len(df) > 0:
        output = BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="查询结果")
        st.download_button(
            label=f"📥 导出 {filename}.xlsx",
            data=output.getvalue(),
            file_name=f"{filename}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

def rename_cols_for_display(df, table_name):
    """将英文列名转为中文显示"""
    if table_name in FIELD_MAP:
        mapping = FIELD_MAP[table_name]
        # 只保留存在的列
        rename = {k: v for k, v in mapping.items() if k in df.columns}
        df = df.rename(columns=rename)
    return df


# ============================================================
# 侧边栏导航
# ============================================================
def sidebar_nav():
    st.sidebar.title("🏗️ 水泥毯综合数据库")
    st.sidebar.markdown("**产品—地质—案例适配分析系统**")
    st.sidebar.markdown("---")

    # ── 用户信息 ──
    user_role = get_user_role()
    username = st.session_state.get("username", "访客")

    if user_role == "admin":
        st.sidebar.success(f"👤 管理员: {username}")
    else:
        st.sidebar.info(f"👤 用户: {username}（只读）")

    # 退出登录按钮
    if AUTH_MODE != "none" or APP_PASSWORD:
        if st.sidebar.button("🚪 退出登录", key="logout_btn"):
            for key in ["authenticated", "login_time", "user_role", "username"]:
                st.session_state.pop(key, None)
            st.rerun()

    st.sidebar.markdown("---")

    # 检查数据库是否存在
    if not os.path.exists(str(DB_PATH)):
        st.sidebar.warning("⚠️ 数据库未初始化\n请先运行:\n`python import_excel.py`")

    # ── 网络状态指示器 ──
    try:
        from modules.utils import get_local_ip
        local_ip = get_local_ip()
        st.sidebar.success(f"🌐 局域网: http://{local_ip}:8501")
    except Exception:
        st.sidebar.info("📍 本机: http://localhost:8501")

    # ── 联网查询状态 ──
    try:
        net_status = get_connectivity_status_text()
        st.sidebar.caption(net_status)
    except Exception:
        pass

    # ── 导航菜单（根据角色显示不同菜单） ──
    pages = {
        "🏠 首页 Dashboard": "dashboard",
        "📦 产品性能查询": "products",
        "🌍 地质工程条件查询": "geology",
        "⛰️ 边坡工点风险查询": "slope",
        "📋 工程案例查询": "cases",
        "🎯 场景需求矩阵": "scenario",
        "🔗 产品—地质—案例适配分析": "adaptation",
        "📊 适配评分": "scoring",
        "📚 文献与资料来源": "references",
        "🌐 联网查询": "online",
        "🔍 全局搜索": "search",
    }

    # 管理员专属菜单
    admin_pages = {
        "✏️ 数据编辑管理": "data_editor",
        "⚙️ 系统管理": "system_admin",
    }

    # 合并菜单
    all_pages = dict(pages)
    if user_role == "admin":
        all_pages.update(admin_pages)

    selection = st.sidebar.radio("导航菜单", list(all_pages.keys()))
    return all_pages[selection]


# ============================================================
# 页面1: 首页 Dashboard
# ============================================================
def page_dashboard():
    st.title("🏠 首页 Dashboard")
    st.markdown(f"**{SYSTEM_NAME}** | 版本 {SYSTEM_VERSION}")
    st.markdown("---")

    if not os.path.exists(str(DB_PATH)):
        st.error("❌ 数据库未初始化，请先运行: `python import_excel.py`")
        return

    stats = get_dashboard_stats()

    # KPI 指标卡
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    col1.metric("📦 产品数量", stats.get("products", 0))
    col2.metric("📋 工程案例", stats.get("engineering_cases", 0))
    col3.metric("🌍 地质条件", stats.get("geology_conditions", 0))
    col4.metric("⛰️ 边坡工点", stats.get("slope_risk_points", 0))
    col5.metric("🔗 适配规则", stats.get("adaptation_matrix", 0))
    col6.metric("📚 文献资料", stats.get("references_lib", 0))

    st.markdown("---")

    # ── 系统状态行 ──
    status_col1, status_col2, status_col3, status_col4 = st.columns(4)
    with status_col1:
        try:
            from modules.utils import get_file_age_text
            db_age = get_file_age_text(str(DB_PATH))
            st.info(f"📅 数据库更新: {db_age}")
        except Exception:
            st.info("📅 数据库: 已就绪")
    with status_col2:
        db_type = "SQLite (WAL模式)" if True else "SQLite"
        st.info(f"🗄️ 数据来源: {db_type}")
    with status_col3:
        try:
            net_status = get_connectivity_status_text()
            st.info(f"🌐 联网: {'可用' if '正常' in net_status else '受限'}")
        except Exception:
            st.info("🌐 联网: 未知")
    with status_col4:
        user_role = get_user_role()
        st.info(f"🔐 角色: {'管理员' if user_role == 'admin' else '普通用户'}")

    st.markdown("---")

    # 使用边界
    with st.expander("📌 数据库使用边界（重要）", expanded=False):
        st.info(
            "本数据库用于方案比选和初筛，**不替代**稳定性验算、水力计算、锚固支挡设计和现场试铺。\n\n"
            "**核心结论**: 粤西山区高速边坡水泥毯优先用于表层防冲刷、平台硬化、"
            "截排水沟/急流槽衬砌和受限空间快速修复。"
        )

    st.markdown("---")

    # 图表区
    st.subheader("📊 数据总览图表")

    tab1, tab2, tab3, tab4 = st.tabs(["产品统计", "案例分布", "场景分布", "关联关系"])

    with tab1:
        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(chart_product_thickness_bar(), use_container_width=True)
        with col2:
            st.plotly_chart(chart_astm_type_pie(), use_container_width=True)
        st.plotly_chart(chart_thickness_range(), use_container_width=True)

    with tab2:
        col3, col4 = st.columns(2)
        with col3:
            st.plotly_chart(chart_cases_year(), use_container_width=True)
        with col4:
            st.plotly_chart(chart_cases_country_map(), use_container_width=True)

    with tab3:
        col5, col6 = st.columns(2)
        with col5:
            st.plotly_chart(chart_scene_case_count(), use_container_width=True)
        with col6:
            st.plotly_chart(chart_strata_product_grade(), use_container_width=True)

    with tab4:
        st.plotly_chart(chart_sankey_adaptation(), use_container_width=True)

    # 场景-案例统计表
    st.subheader("📋 各应用场景案例统计")
    st.dataframe(
        rename_cols_for_display(stats.get("cases_by_scene", pd.DataFrame()), "engineering_cases"),
        use_container_width=True
    )


# ============================================================
# 页面2: 产品性能查询
# ============================================================
def page_products():
    st.title("📦 产品性能查询")
    st.markdown("查询水泥毯产品的性能指标、适宜场景和适用范围。")

    if not os.path.exists(DB_PATH):
        st.error("❌ 数据库未初始化")
        return

    # 筛选区
    col1, col2, col3 = st.columns(3)
    with col1:
        brand_filter = st.selectbox("厂家/品牌", ["全部"] + get_product_brands())
    with col2:
        astm_filter = st.selectbox("ASTM类型/建议等级", ["全部"] + get_astm_types())
    with col3:
        keyword = st.text_input("关键词搜索（型号/场景）", placeholder="如: CCT, 排水沟...")

    col4, col5, col6, col7 = st.columns(4)
    with col4:
        thick_min = st.number_input("最小厚度(mm)", min_value=0.0, value=0.0, step=1.0)
    with col5:
        thick_max = st.number_input("最大厚度(mm)", min_value=0.0, value=100.0, step=1.0)
    with col6:
        weight_min = st.number_input("最小单位面积质量(kg/m²)", min_value=0.0, value=0.0, step=1.0)
    with col7:
        comp_min = st.number_input("最小抗压强度(MPa)", min_value=0.0, value=0.0, step=5.0)

    # 查询
    _, center_col, _ = st.columns([2, 1, 2])
    with center_col:
        search_btn = st.button("🔍 查询产品", type="primary", use_container_width=True)

    if search_btn or "products_data" not in st.session_state:
        df = query_products(
            brand=None if brand_filter == "全部" else brand_filter,
            astm_type=None if astm_filter == "全部" else astm_filter,
            thickness_min=thick_min if thick_min > 0 else None,
            thickness_max=thick_max if thick_max < 100 else None,
            weight_min=weight_min if weight_min > 0 else None,
            comp_strength_min=comp_min if comp_min > 0 else None,
            keyword=keyword if keyword else None,
        )
        st.session_state["products_data"] = df
    else:
        df = st.session_state.get("products_data", get_all_products())

    st.markdown(f"**查询结果: {len(df)} 条记录**")

    # 显示
    df_display = rename_cols_for_display(df, "products")
    st.dataframe(df_display, use_container_width=True)

    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        export_button(df, "产品查询结果")
    with col_exp2:
        export_excel_button(df, "产品查询结果")

    # 产品详情
    if len(df) > 0:
        st.subheader("📌 产品详情")
        selected_product = st.selectbox("选择产品查看详情", df["product_id"].tolist())
        if selected_product:
            row = df[df["product_id"] == selected_product].iloc[0]
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown(f"**产品ID**: {row['product_id']}")
                st.markdown(f"**厂家/品牌**: {row['brand']}")
                st.markdown(f"**型号/规格**: {row['model_spec']}")
                st.markdown(f"**ASTM类型/建议等级**: {row['astm_type_grade']}")
                st.markdown(f"**厚度**: {row['thickness_mm']} mm")
            with col_b:
                st.markdown(f"**单位面积质量**: {row['unit_weight_kg_m2']} kg/m²")
                st.markdown(f"**抗压强度**: {row['compressive_strength_mpa']} MPa")
                st.markdown(f"**抗拉强度**: {row['tensile_strength_mpa']} MPa")
                st.markdown(f"**抗折强度**: {row['flexural_strength_mpa']} MPa")
                st.markdown(f"**硬化厚度**: {row['hardened_thickness_min']} mm")
            st.markdown(f"**抗冲击/穿刺**: {row['impact_puncture_raw']}")
            st.markdown(f"**抗冻/耐久性**: {row['freeze_thaw_raw']}")
            st.markdown(f"**不透水性**: {row['impermeability_raw']}")
            st.markdown(f"**适宜优先场景**: {row['priority_scenarios']}")


# ============================================================
# 页面3: 地质工程条件查询
# ============================================================
def page_geology():
    st.title("🌍 地质工程条件查询")
    st.markdown("查询区域地质条件、主控风险、水泥毯适用性边界。")

    if not os.path.exists(DB_PATH):
        st.error("❌ 数据库未初始化")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        strata_filter = st.selectbox("地层/基质", ["全部"] + get_strata_names())
    with col2:
        water_filter = st.selectbox("水敏性", ["全部", "低", "中", "高", "很高", "中-高", "低-中", "中-低"])
    with col3:
        risk_filter = st.text_input("主控风险关键词", placeholder="如: 滑移, 冲刷...")

    _, center_col, _ = st.columns([2, 1, 2])
    with center_col:
        search_btn = st.button("🔍 查询地质条件", type="primary", use_container_width=True)

    if search_btn or "geology_data" not in st.session_state:
        df = query_geology(
            strata_name=None if strata_filter == "全部" else strata_filter,
            water_sensitivity=None if water_filter == "全部" else water_filter,
            primary_risk=risk_filter if risk_filter else None,
        )
        st.session_state["geology_data"] = df
    else:
        df = st.session_state.get("geology_data", get_all_geology())

    st.markdown(f"**查询结果: {len(df)} 条记录**")
    df_display = rename_cols_for_display(df, "geology_conditions")
    st.dataframe(df_display, use_container_width=True)
    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        export_button(df, "地质条件查询结果")
    with col_exp2:
        export_excel_button(df, "地质条件查询结果")

    # 水泥毯适用性边界
    if len(df) > 0:
        st.subheader("⚠️ 水泥毯适用性边界")
        for _, row in df.iterrows():
            with st.expander(f"{row['strata_name_std'] or row['strata_name']} — {row['water_sensitivity']}水敏性"):
                st.markdown(f"**主控风险**: {row['primary_risk']}")
                st.markdown(f"**适宜防护方向**: {row['suitable_protection']}")
                st.markdown(f"**水泥毯适用性**: {row['cc_applicability']}")


# ============================================================
# 页面4: 边坡工点风险查询
# ============================================================
def page_slope():
    st.title("⛰️ 边坡工点风险查询")
    st.markdown("查询粤西山区高速边坡工点的风险信息与初步防护需求。")

    if not os.path.exists(DB_PATH):
        st.error("❌ 数据库未初始化")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        contract_filter = st.text_input("合同段", placeholder="如: 第二合同段")
    with col2:
        mileage_filter = st.text_input("里程", placeholder="如: K60+800")
    with col3:
        side_filter = st.selectbox("侧别", ["全部", "左侧", "右侧", "两侧", "多处"])

    col4, col5, col6 = st.columns(3)
    with col4:
        type_filter = st.text_input("工点类型", placeholder="如: 高边坡横断面")
    with col5:
        strata_filter = st.text_input("地层组合关键词", placeholder="如: 花岗岩")
    with col6:
        risk_filter = st.text_input("风险关键词", placeholder="如: 滑移, 冲刷")

    _, center_col, _ = st.columns([2, 1, 2])
    with center_col:
        search_btn = st.button("🔍 查询边坡工点", type="primary", use_container_width=True)

    if search_btn or "slope_data" not in st.session_state:
        df = query_slope(
            contract_section=contract_filter if contract_filter else None,
            mileage=mileage_filter if mileage_filter else None,
            side=None if side_filter == "全部" else side_filter,
            slope_type=type_filter if type_filter else None,
            strata_combo=strata_filter if strata_filter else None,
            primary_risk=risk_filter if risk_filter else None,
        )
        st.session_state["slope_data"] = df
    else:
        df = st.session_state.get("slope_data", get_all_slopes())

    st.markdown(f"**查询结果: {len(df)} 条记录**")
    df_display = rename_cols_for_display(df, "slope_risk_points")
    st.dataframe(df_display, use_container_width=True)
    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        export_button(df, "边坡工点查询结果")
    with col_exp2:
        export_excel_button(df, "边坡工点查询结果")


# ============================================================
# 页面5: 工程案例查询
# ============================================================
def page_cases():
    st.title("📋 工程案例查询")
    st.markdown("查询国内外水泥毯工程应用案例、取得效果与适配启示。")

    if not os.path.exists(DB_PATH):
        st.error("❌ 数据库未初始化")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        country_filter = st.selectbox("国家/地区", ["全部"] + get_countries())
    with col2:
        scene_filter = st.selectbox("一级场景", ["全部"] + get_scene_level1_list())
    with col3:
        year_filter = st.text_input("年份", placeholder="如: 2022")

    col4, col5 = st.columns(2)
    with col4:
        product_filter = st.text_input("产品/规格", placeholder="如: CC8, CCT...")
    with col5:
        problem_filter = st.text_input("主要工程问题关键词", placeholder="如: 冲刷, 腐蚀...")

    _, center_col, _ = st.columns([2, 1, 2])
    with center_col:
        search_btn = st.button("🔍 查询案例", type="primary", use_container_width=True)

    if search_btn or "cases_data" not in st.session_state:
        df = query_cases(
            country=None if country_filter == "全部" else country_filter,
            scene_level1=None if scene_filter == "全部" else scene_filter,
            year=year_filter if year_filter else None,
            product_spec=product_filter if product_filter else None,
            main_problem=problem_filter if problem_filter else None,
        )
        st.session_state["cases_data"] = df
    else:
        df = st.session_state.get("cases_data", get_all_cases())

    st.markdown(f"**查询结果: {len(df)} 条记录**")
    df_display = rename_cols_for_display(df, "engineering_cases")
    st.dataframe(df_display, use_container_width=True)
    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        export_button(df, "案例查询结果")
    with col_exp2:
        export_excel_button(df, "案例查询结果")

    # 案例详情
    if len(df) > 0:
        st.subheader("📌 案例详情")
        selected_case = st.selectbox("选择案例查看详情", df["case_id"].tolist())
        if selected_case:
            row = df[df["case_id"] == selected_case].iloc[0]
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown(f"**案例名称**: {row['case_name']}")
                st.markdown(f"**国家/地区**: {row['country_region']}")
                st.markdown(f"**年份**: {row['year']}")
                st.markdown(f"**一级场景**: {row['scene_level1']}")
                st.markdown(f"**二级场景**: {row['scene_level2']}")
                st.markdown(f"**产品/规格**: {row['product_spec']}")
                st.markdown(f"**面积/规模**: {row['area_scale']}")
            with col_b:
                st.markdown(f"**主要工程问题**: {row['main_eng_problem']}")
                st.markdown(f"**水文/降雨条件**: {row['hydro_rainfall']}")
                st.markdown(f"**岩土体/基底**: {row['geo_base']}")
                st.markdown(f"**铺设方式**: {row['install_method']}")
                st.markdown(f"**锚固/节点**: {row['anchor_detail']}")

            st.markdown("---")
            st.success(f"**✅ 取得效果**: {row['achieved_effect']}")
            st.info(f"**💡 适配启示**: {row['adaptation_insight']}")
            st.warning(f"**⚠️ 风险控制**: {row['risk_control']}")
            st.markdown(f"**🏷️ 建议性能等级**: {row['recommended_grade']}")


# ============================================================
# 页面6: 场景需求矩阵
# ============================================================
def page_scenario():
    st.title("🎯 场景需求矩阵")
    st.markdown("查询不同应用场景的性能需求、推荐厚度/等级和不适用边界。")

    if not os.path.exists(DB_PATH):
        st.error("❌ 数据库未初始化")
        return

    # 场景选择
    all_scenarios = get_all_scenarios()
    scene_list = all_scenarios["app_scenario"].tolist() if len(all_scenarios) > 0 else []
    selected_scene = st.selectbox("选择应用场景", ["全部"] + scene_list)

    if selected_scene and selected_scene != "全部":
        df = query_scenarios(app_scenario=selected_scene)
    else:
        df = get_all_scenarios()

    st.markdown(f"**共 {len(df)} 个场景**")
    df_display = rename_cols_for_display(df, "scenario_requirements")
    st.dataframe(df_display, use_container_width=True)
    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        export_button(df, "场景需求矩阵")
    with col_exp2:
        export_excel_button(df, "场景需求矩阵")

    # 场景详情卡片
    for _, row in df.iterrows():
        with st.expander(f"🎯 {row['app_scenario']}"):
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown(f"**典型工程条件**: {row['typical_eng_cond']}")
                st.markdown(f"**主要控制荷载/作用**: {row['main_load_action']}")
                st.markdown(f"**关键性能指标**: {row['key_performance']}")
            with col_b:
                st.markdown(f"**推荐厚度/等级**: {row['recommended_thickness_grade']}")
                st.markdown(f"**自重控制**: {row['weight_control']}")
                st.markdown(f"**施工控制要点**: {row['construction_points']}")
            st.warning(f"**⚠️ 不适用边界**: {row['not_applicable_boundary']}")


# ============================================================
# 页面7: 产品—地质—案例适配分析（核心页面）
# ============================================================
def page_adaptation():
    st.title("🔗 产品—地质—案例适配分析")
    st.markdown(
        "**核心分析链**: 地质工程条件 → 主控风险 → 应用场景 → 性能需求 → "
        "推荐产品等级 → 推荐厚度 → 工程案例证据 → 适配结论 → 风险控制措施"
    )

    if not os.path.exists(DB_PATH):
        st.error("❌ 数据库未初始化")
        return

    # 联动查询区
    st.subheader("🔍 联动查询条件")

    col1, col2 = st.columns(2)
    with col1:
        a_strata = st.selectbox("地层/基质", ["全部"] + get_strata_names(), key="ad_strata")
        a_water = st.selectbox("水敏性", ["全部"] + get_adaptation_water_sensitivities(), key="ad_water")
    with col2:
        a_risk = st.text_input("典型风险关键词", placeholder="如: 降雨入渗, 遇水崩解", key="ad_risk")
        a_scene = st.text_input("推荐场景关键词", placeholder="如: 排水沟, 缓坡防冲刷", key="ad_scene")

    _, center_col, _ = st.columns([2, 1, 2])
    with center_col:
        search_btn = st.button("🔍 联动查询适配方案", type="primary", use_container_width=True)

    if search_btn or "adaptation_data" not in st.session_state:
        df = query_adaptation(
            strata_name=None if a_strata == "全部" else a_strata,
            water_sensitivity=None if a_water == "全部" else a_water,
            typical_risk=a_risk if a_risk else None,
            recommended_scene=a_scene if a_scene else None,
        )
        st.session_state["adaptation_data"] = df
    else:
        df = st.session_state.get("adaptation_data", get_all_adaptations())

    st.markdown(f"**适配方案: {len(df)} 条**")
    df_display = rename_cols_for_display(df, "adaptation_matrix")
    st.dataframe(df_display, use_container_width=True)
    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        export_button(df, "适配分析结果")
    with col_exp2:
        export_excel_button(df, "适配分析结果")

    # 适配分析逻辑展示
    if len(df) > 0:
        st.subheader("📊 适配分析逻辑链")
        for _, row in df.iterrows():
            with st.expander(
                f"🔗 {row['strata_name']} → {row['recommended_scene']} → {row['recommended_grade']}",
                expanded=(len(df) <= 3)
            ):
                # 展示分析链步骤
                steps = [
                    ("🌍 地质条件", f"**{row['strata_name']}** | 水敏性: {row['water_sensitivity']}"),
                    ("⚠️ 典型风险", f"{row['typical_risk']}"),
                    ("🎯 推荐场景", f"{row['recommended_scene']}"),
                    ("📦 推荐产品等级", f"**{row['recommended_grade']}**"),
                    ("📏 推荐厚度", f"{row['recommended_thickness_mm']}"),
                    ("⚡ 优先性能指标", f"{row['priority_performance']}"),
                    ("📋 案例证据", f"{row['case_evidence']}"),
                    ("✅ 适配结论", f"**{row['adaptation_conclusion']}**"),
                    ("🛡️ 必须配套措施", f"{row['required_measures']}"),
                    ("🔍 需复核参数", f"{row['params_to_review']}"),
                ]

                # 以步骤条形式展示
                for i, (label, content) in enumerate(steps):
                    cols = st.columns([1, 6])
                    with cols[0]:
                        st.markdown(f"**{label}**")
                    with cols[1]:
                        st.markdown(content)
                    if i < len(steps) - 1:
                        st.markdown(
                            '<div style="margin-left:20px; border-left: 2px solid #3498DB; height: 10px;"></div>',
                            unsafe_allow_html=True
                        )

    # 全局关联关系图
    st.subheader("📊 产品—地质—场景适配关系")
    tab1, tab2 = st.tabs(["桑基图", "网络关系图"])
    with tab1:
        st.plotly_chart(chart_sankey_adaptation(), use_container_width=True)
    with tab2:
        st.plotly_chart(chart_network_graph(), use_container_width=True)

    # 完整关联表
    st.subheader("📋 地质—场景—产品完整关联表")
    df_link = get_geology_scenario_product_link()
    st.dataframe(df_link, use_container_width=True)
    export_button(df_link, "地质场景产品关联")


# ============================================================
# 页面8: 适配评分
# ============================================================
def page_scoring():
    st.title("📊 适配评分")
    st.markdown("产品适配方案比选与综合评分。")

    if not os.path.exists(DB_PATH):
        st.error("❌ 数据库未初始化")
        return

    tab1, tab2 = st.tabs(["📋 评分列表", "➕ 新增评分方案"])

    with tab1:
        df = get_all_scoring()
        st.markdown(f"**共 {len(df)} 个评分方案**")

        if len(df) > 0:
            # 按综合适配分排序
            df_display = df.copy()
            df_display = rename_cols_for_display(df_display, "scoring_templates")
            st.dataframe(df_display, use_container_width=True)
            col_exp1, col_exp2 = st.columns(2)
            with col_exp1:
                export_button(df, "评分结果")
            with col_exp2:
                export_excel_button(df, "评分结果")

            # 图表
            st.subheader("📊 评分可视化")
            col_g1, col_g2 = st.columns(2)
            with col_g1:
                st.plotly_chart(chart_scoring_bar(), use_container_width=True)
            with col_g2:
                st.plotly_chart(chart_scoring_radar(), use_container_width=True)

            # 门槛项
            st.subheader("⚠️ 门槛项审查")
            for _, row in df.iterrows():
                conclusion = row["threshold_conclusion"]
                if "通过" in str(conclusion):
                    st.success(f"**{row['scheme_id']}** {row['product_spec']}: {conclusion}")
                elif "需复核" in str(conclusion):
                    st.warning(f"**{row['scheme_id']}** {row['product_spec']}: {conclusion}")
                else:
                    st.info(f"**{row['scheme_id']}** {row['product_spec']}: {conclusion}")

    with tab2:
        st.subheader("➕ 新增评分方案")
        st.markdown("添加新的产品—地质—场景适配评分方案。")

        # 获取选项
        products = get_all_products()
        product_list = products["product_id"].tolist() if len(products) > 0 else []
        strata_list = get_strata_names()
        scenes = get_all_scenarios()
        scene_list = scenes["app_scenario"].tolist() if len(scenes) > 0 else []

        col_n1, col_n2 = st.columns(2)
        with col_n1:
            new_id = st.text_input("方案ID", placeholder="如: S05")
            new_product_id = st.selectbox("产品ID", product_list, key="new_product")
            new_strata = st.selectbox("地层/基质", strata_list, key="new_strata")
        with col_n2:
            new_scene = st.selectbox("应用场景", scene_list, key="new_scene")
            # 获取产品规格
            if new_product_id:
                selected_prod = products[products["product_id"] == new_product_id]
                if len(selected_prod) > 0:
                    new_spec = f"{selected_prod.iloc[0]['brand']} {selected_prod.iloc[0]['model_spec']}"
                else:
                    new_spec = ""
            else:
                new_spec = ""

        st.markdown("**评分（1-5分）**")
        col_s1, col_s2, col_s3, col_s4, col_s5 = st.columns(5)
        with col_s1:
            s1 = st.slider("水力/冲刷", 1, 5, 3)
        with col_s2:
            s2 = st.slider("力学/强度", 1, 5, 3)
        with col_s3:
            s3 = st.slider("防渗/耐久", 1, 5, 3)
        with col_s4:
            s4 = st.slider("施工/锚固", 1, 5, 3)
        with col_s5:
            s5 = st.slider("经济/自重", 1, 5, 3)

        new_conclusion = st.text_input("门槛项结论", placeholder="如: 通过：需水力和消能验算")
        new_remarks = st.text_area("备注", placeholder="可选")

        if st.button("💾 保存评分方案", type="primary"):
            if not new_id:
                st.error("请输入方案ID")
            elif not new_product_id:
                st.error("请选择产品")
            else:
                success, msg = add_scoring_scheme(
                    new_id, new_product_id, new_spec, new_strata, new_scene,
                    s1, s2, s3, s4, s5, new_conclusion, new_remarks
                )
                if success:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)


# ============================================================
# 页面9: 文献与资料来源
# ============================================================
def page_references():
    st.title("📚 文献与资料来源")
    st.markdown("查看数据库所依据的标准、产品资料、论文和技术说明。")

    if not os.path.exists(DB_PATH):
        st.error("❌ 数据库未初始化")
        return

    col1, col2 = st.columns(2)
    with col1:
        ref_type = st.selectbox("类型筛选", ["全部"] + get_ref_types())
    with col2:
        keyword = st.text_input("关键词搜索", placeholder="如: ASTM, GCCM...")

    df = query_references(
        ref_type=None if ref_type == "全部" else ref_type,
        keyword=keyword if keyword else None,
    )

    st.markdown(f"**共 {len(df)} 条文献/资料**")
    df_display = rename_cols_for_display(df, "references_lib")
    st.dataframe(df_display, use_container_width=True)
    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        export_button(df, "文献资料")
    with col_exp2:
        export_excel_button(df, "文献资料")

    # 文献详情
    if len(df) > 0:
        st.subheader("📌 文献详情")
        for _, row in df.iterrows():
            with st.expander(f"[{row['ref_type']}] {row['title']}"):
                st.markdown(f"**用于本文的内容**: {row['usage_in_doc']}")
                st.markdown(f"**链接/来源**: {row['link_source']}")
                status = row['verify_status']
                if "已核实" in str(status):
                    st.success(f"**核实状态**: {status}")
                else:
                    st.warning(f"**核实状态**: {status}")


# ============================================================
# 页面10: 联网查询（公网版核心功能）
# ============================================================
def page_online():
    st.title("🌐 联网查询")
    st.markdown("**在线检索**水泥毯/GCCM最新标准、论文、产品和工程案例。此页面需要网络连接。")
    st.markdown("---")

    if not os.path.exists(DB_PATH):
        st.error("❌ 数据库未初始化")
        return

    # 网络连通性检测
    online = check_connectivity()
    if online:
        st.success("🟢 网络连接正常 — 可进行在线查询")
    else:
        st.warning("🟡 网络连接异常 — 在线查询可能受限，仅显示已知标准库")

    st.markdown("---")

    # 搜索区域
    col1, col2 = st.columns([3, 1])
    with col1:
        query = st.text_input(
            "🔍 输入检索关键词",
            placeholder="如: slope protection, 边坡防护, GCCM durability, ASTM standard...",
            key="online_query"
        )
    with col2:
        search_type = st.selectbox(
            "检索类型",
            ["all", "web", "paper", "standard"],
            format_func=lambda x: {"all":"🔍 全部", "web":"🌍 网页", "paper":"📄 学术论文", "standard":"📏 ASTM标准"}[x],
            key="search_type"
        )

    if st.button("🔍 开始联网检索", type="primary", use_container_width=True) and query:
        with st.spinner("正在联网检索中，请稍候..."):
            results = search_cement_blanket_online(query, search_type=search_type)

        # ── 显示结果 ──
        total = sum(len(v) for v in results.values())
        if total > 0:
            st.success(f"检索完成！共找到 {total} 条结果")

            # 网页结果
            if "网页" in results and results["网页"]:
                st.subheader(f"🌍 网页结果 ({len(results['网页'])} 条)")
                for item in results["网页"]:
                    with st.expander(f"🔗 {item['title'][:100]}"):
                        st.markdown(f"**链接**: [{item['url']}]({item['url']})")
                        st.markdown(f"**摘要**: {item['snippet'][:300]}")

            # 论文结果
            if "学术论文" in results and results["学术论文"]:
                st.subheader(f"📄 学术论文 ({len(results['学术论文'])} 条)")
                for paper in results["学术论文"]:
                    with st.expander(f"📝 [{paper.get('year','')}] {paper['title'][:120]}"):
                        st.markdown(f"**作者**: {paper.get('authors','')}")
                        st.markdown(f"**期刊/会议**: {paper.get('venue','')}  |  引用: {paper.get('citations',0)} 次")
                        st.markdown(f"**摘要**: {paper.get('abstract','')[:400]}")
                        if paper.get('url'):
                            st.markdown(f"**链接**: [{paper['url']}]({paper['url']})")
                        if paper.get('doi'):
                            st.markdown(f"**DOI**: {paper['doi']}")

            # ASTM标准结果
            if "ASTM标准" in results and results["ASTM标准"]:
                st.subheader(f"📏 ASTM标准 ({len(results['ASTM标准'])} 条)")
                cols = st.columns(2)
                for i, std in enumerate(results["ASTM标准"]):
                    with cols[i % 2]:
                        with st.container(border=True):
                            st.markdown(f"**{std['id']}**")
                            st.caption(f"[{std['category']}]")
                            st.markdown(std['description'][:150])
                            st.markdown(f"[🔗 查看详情]({std['url']})")
        else:
            st.info("未找到匹配结果，请尝试其他关键词。")

    # ── 快速查询区 ──
    st.markdown("---")
    st.subheader("⚡ 快速查询")

    quick_topics = [
        ("GCCM边坡防护最新研究", "GCCM slope protection case study"),
        ("水泥毯耐久性研究", "cement blanket GCCM durability freeze thaw"),
        ("ASTM GCCM标准", "ASTM D8364 GCCM standard specification"),
        ("矿区酸性排水导排", "acid mine drainage GCCM channel lining"),
        ("高速边坡排水沟衬砌", "highway slope drainage ditch concrete canvas"),
        ("潮汐涵洞修复", "tidal culvert repair GCCM concrete canvas"),
    ]

    q_cols = st.columns(3)
    for i, (label, q) in enumerate(quick_topics):
        with q_cols[i % 3]:
            if st.button(f"🔍 {label}", key=f"quick_{i}", use_container_width=True):
                st.session_state["online_query"] = q
                st.rerun()

    # ── 已知标准库（离线也可用） ──
    st.markdown("---")
    st.subheader("📏 水泥毯(GCCM)相关ASTM标准库")
    all_standards = search_astm_standards()
    for std in all_standards:
        with st.expander(f"📐 {std['id']} — {std['category']}"):
            st.markdown(f"**{std['title']}**")
            st.markdown(std['description'])
            st.markdown(f"🔗 [{std['url']}]({std['url']})")

    # ── 公网访问说明 ──
    st.markdown("---")
    st.subheader("📡 公网访问说明")
    st.markdown("""
    **让团队成员访问本系统的方式**：

    | 方式 | 命令 | 适用场景 |
    |------|------|----------|
    | 局域网共享 | 直接分享侧边栏显示的网址 | 同一WiFi/办公室网络 |
    | ngrok公网隧道 | `python deploy.py --ngrok` | 远程协作（免费，需安装ngrok） |
    | Cloudflare Tunnel | `cloudflared tunnel --url http://localhost:8501` | 更稳定的公网方案 |
    | 服务器部署 | 部署到云服务器 + nginx反向代理 | 企业级长期使用 |

    **当前系统已监听所有网络接口（0.0.0.0:8501），同局域网设备可直接访问。**
    """)


# ============================================================
# 页面11: 全局搜索
# ============================================================
def page_search():
    st.title("🔍 全局搜索")
    st.markdown("跨表搜索产品、地质条件、案例和适配规则。")

    if not os.path.exists(DB_PATH):
        st.error("❌ 数据库未初始化")
        return

    keyword = st.text_input("输入搜索关键词", placeholder="如: 红黏土, 排水沟, CCT, 冲刷...")
    if keyword:
        results = search_global(keyword)
        if results:
            st.success(f"找到 {sum(len(v) for v in results.values())} 条结果")
            for category, df in results.items():
                st.subheader(f"📂 {category} ({len(df)} 条)")
                st.dataframe(df, use_container_width=True)
        else:
            st.info("未找到匹配结果。")

    # 字段字典
    st.markdown("---")
    st.subheader("📖 字段字典")
    if st.checkbox("显示字段字典"):
        df_dict = get_field_dictionary()
        st.dataframe(df_dict, use_container_width=True)

    st.subheader("🔤 中英文字段名映射")
    if st.checkbox("显示字段名映射"):
        df_map = get_field_mapping()
        st.dataframe(df_map, use_container_width=True)


# ============================================================
# 页面12: 数据编辑管理（管理员专用）
# ============================================================
def page_data_editor():
    st.title("✏️ 数据编辑管理")
    st.markdown("**在线维护数据库内容** — 支持新增、修改、删除记录，导入导出 Excel。")

    if not is_admin():
        st.warning("⚠️ 您没有数据编辑权限。请联系管理员获取编辑权限。")
        st.info("当前角色：普通用户（只能查看和导出数据）")
        return

    if not os.path.exists(str(DB_PATH)):
        st.error("❌ 数据库未初始化，请先运行: `python import_excel.py`")
        return

    from modules.db import (
        get_all_table_names, get_table_meta, get_table_data,
        insert_record, update_record, delete_record,
        get_primary_key_values, get_dropdown_options,
    )
    from modules.import_export import (
        import_single_table_from_excel, export_single_table_to_excel,
        export_single_table_to_csv, get_table_info_for_display,
    )

    # ── 选择要编辑的表 ──
    st.subheader("📋 选择数据表")
    table_names = get_all_table_names()
    table_labels = {t: get_table_meta(t)["name_zh"] for t in table_names}

    selected_table = st.selectbox(
        "选择要编辑的数据表",
        table_names,
        format_func=lambda t: f"{table_labels[t]} ({t})",
        key="editor_table_select"
    )

    if not selected_table:
        return

    meta = get_table_meta(selected_table)
    pk = meta.get("pk", "")
    name_zh = meta.get("name_zh", selected_table)

    # ── 表信息 ──
    info = get_table_info_for_display()
    current_info = next((i for i in info if i["数据库表名"] == selected_table), {})
    st.caption(f"表名: {selected_table} | 主键: {pk} | 记录数: {current_info.get('记录数', '?')}")

    # ── 三个 Tab: 查看/编辑 | 新增记录 | 导入导出 ──
    tab_view, tab_add, tab_import = st.tabs(["📋 查看与编辑", "➕ 新增记录", "📥 导入导出"])

    # ── Tab 1: 查看与编辑 ──
    with tab_view:
        df = get_table_data(selected_table)
        if len(df) > 0:
            st.markdown(f"**共 {len(df)} 条记录** — 可直接在表格中编辑或删除")

            # 使用 st.data_editor 实现表格内编辑
            edited_df = st.data_editor(
                df,
                num_rows="dynamic",  # 允许动态添加行
                use_container_width=True,
                hide_index=True,
                column_config={
                    pk: st.column_config.TextColumn(pk, disabled=True),  # 主键不可编辑
                },
                key=f"editor_{selected_table}"
            )

            # 保存修改按钮
            col_save, col_del, col_space = st.columns([1, 1, 4])
            with col_save:
                if st.button("💾 保存修改", type="primary", key=f"save_{selected_table}"):
                    changes_made = 0
                    errors = []
                    # 比较原始数据与编辑后数据
                    for idx, row in edited_df.iterrows():
                        pk_val = row.get(pk)
                        if pk_val is None or (isinstance(pk_val, float) and pd.isna(pk_val)):
                            # 新行（无主键值）→ 新增
                            data_dict = {c: row[c] for c in meta["columns"] if c in edited_df.columns and not pd.isna(row[c])}
                            success, msg = insert_record(selected_table, data_dict)
                            if success:
                                changes_made += 1
                            else:
                                errors.append(msg)
                        else:
                            # 已有主键 → 检查是否被修改
                            if idx < len(df):
                                orig_row = df.iloc[idx]
                                data_dict = {}
                                for c in meta["columns"]:
                                    if c in edited_df.columns:
                                        new_val = row[c]
                                        old_val = orig_row.get(c) if c in df.columns else None
                                        if str(new_val) != str(old_val) and not (pd.isna(new_val) and pd.isna(old_val)):
                                            data_dict[c] = new_val if not pd.isna(new_val) else None
                                if data_dict:
                                    success, msg = update_record(selected_table, pk_val, data_dict)
                                    if success:
                                        changes_made += 1
                                    else:
                                        errors.append(msg)

                    if changes_made > 0:
                        st.success(f"✅ 已保存 {changes_made} 处修改")
                        st.rerun()
                    if errors:
                        for e in errors[:5]:
                            st.error(e)
                    if changes_made == 0 and not errors:
                        st.info("没有检测到修改。")

            # 删除功能
            with col_del:
                st.subheader("🗑️ 删除记录")
                pk_values = get_primary_key_values(selected_table)
                del_target = st.selectbox("选择要删除的记录", ["— 请选择 —"] + pk_values, key=f"del_{selected_table}")
                if del_target and del_target != "— 请选择 —":
                    if st.button(f"⚠️ 确认删除 {del_target}", type="secondary", key=f"del_confirm_{selected_table}"):
                        success, msg = delete_record(selected_table, del_target)
                        if success:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
        else:
            st.info(f"「{name_zh}」当前无数据，请先导入 Excel 或新增记录。")

    # ── Tab 2: 新增记录 ──
    with tab_add:
        st.subheader(f"➕ 新增记录 — {name_zh}")
        st.markdown("填写以下表单新增一条记录。标记 * 的为必填字段。")

        with st.form(key=f"add_form_{selected_table}"):
            new_data = {}
            cols = meta.get("columns", [])
            pk_idx = cols.index(pk) if pk in cols else 0

            # 分两列显示
            col_a, col_b = st.columns(2)
            for i, col_name in enumerate(cols):
                with col_a if i % 2 == 0 else col_b:
                    # 检查是否为下拉字段
                    dropdown_options = get_dropdown_options(selected_table, col_name)
                    is_required = col_name == pk or col_name in ["product_id", "case_id", "strata_id", "slope_id"]

                    label = f"{col_name}{' *' if is_required else ''}"

                    if dropdown_options:
                        options = ["（留空）"] + [str(o) for o in dropdown_options]
                        val = st.selectbox(label, options, key=f"add_{selected_table}_{col_name}")
                        if val != "（留空）":
                            new_data[col_name] = val
                    else:
                        val = st.text_input(label, key=f"add_{selected_table}_{col_name}")
                        if val:
                            new_data[col_name] = val

            submitted = st.form_submit_button("💾 保存记录", type="primary")
            if submitted:
                if pk and pk in cols and (pk not in new_data or not new_data[pk]):
                    st.error(f"❌ 主键「{pk}」为必填项，不能为空。")
                else:
                    success, msg = insert_record(selected_table, new_data)
                    if success:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

    # ── Tab 3: 导入导出 ──
    with tab_import:
        st.subheader("📥 导入导出")

        col_imp, col_exp = st.columns(2)

        with col_imp:
            st.markdown("**📤 从 Excel 导入**")
            uploaded_file = st.file_uploader(
                f"上传 Excel 文件导入到「{name_zh}」",
                type=["xlsx", "xls"],
                key=f"upload_{selected_table}"
            )
            if uploaded_file is not None:
                # 让用户选择 sheet
                try:
                    xl = pd.ExcelFile(uploaded_file)
                    sheets = xl.sheet_names
                    sheet_sel = st.selectbox("选择 Sheet", sheets, key=f"sheet_{selected_table}")

                    if st.button("🚀 开始导入", type="primary", key=f"import_btn_{selected_table}"):
                        with st.spinner("正在导入..."):
                            success, fail, errors = import_single_table_from_excel(
                                uploaded_file, sheet_sel, selected_table
                            )
                        if success > 0:
                            st.success(f"✅ 成功导入 {success} 条记录")
                        if fail > 0:
                            st.warning(f"⚠️ {fail} 条记录导入失败")
                            for e in errors[:5]:
                                st.caption(e)
                        if success > 0:
                            st.rerun()
                except Exception as e:
                    st.error(f"读取 Excel 失败: {e}")

        with col_exp:
            st.markdown("**📥 导出当前表**")
            excel_data = export_single_table_to_excel(selected_table)
            csv_data = export_single_table_to_csv(selected_table)

            if excel_data:
                st.download_button(
                    label=f"📥 导出 {name_zh}.xlsx",
                    data=excel_data,
                    file_name=f"{name_zh}_{datetime.now().strftime('%Y%m%d')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key=f"export_excel_{selected_table}"
                )
            if csv_data:
                st.download_button(
                    label=f"📥 导出 {name_zh}.csv",
                    data=csv_data,
                    file_name=f"{name_zh}_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv",
                    key=f"export_csv_{selected_table}"
                )

            # 数据库整体导出
            st.markdown("---")
            st.markdown("**📦 导出全部数据库**")
            from modules.import_export import export_db_to_excel
            success, msg, data = export_db_to_excel()
            if success:
                st.download_button(
                    label="📦 下载完整数据库 (Excel)",
                    data=data,
                    file_name=f"水泥毯数据库_完整导出_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key="export_full_db"
                )


# ============================================================
# 页面13: 系统管理（管理员专用）
# ============================================================
def page_system_admin():
    st.title("⚙️ 系统管理")
    st.markdown("**系统配置、数据库维护与运行状态监控**")

    if not is_admin():
        st.warning("⚠️ 您没有系统管理权限。")
        return

    # ── Tab 结构 ──
    tab_status, tab_db, tab_config = st.tabs(["📊 系统状态", "🗄️ 数据库维护", "⚙️ 配置信息"])

    # ── Tab 1: 系统状态 ──
    with tab_status:
        st.subheader("📊 系统运行状态")

        # 系统基本信息
        from config import get_config_summary
        config_info = get_config_summary()

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**系统信息**")
            for k, v in list(config_info.items())[:6]:
                st.text(f"{k}: {v}")

        with col2:
            st.markdown("**网络与搜索**")

            # 网络状态
            net_status = get_connectivity_status_text()
            st.text(f"网络: {net_status}")

            # 搜索状态
            try:
                search_status = get_search_status()
                for k, v in search_status.items():
                    st.text(f"{k}: {v}")
            except Exception:
                st.text("搜索模块: 加载中...")

        # 数据库状态
        st.markdown("---")
        st.subheader("🗄️ 数据库表统计")

        from modules.db import get_databases_stats, get_db_info
        stats = get_databases_stats()

        # 构建统计表
        rows = []
        for table_name, info in stats.items():
            rows.append({
                "表名": info["name_zh"],
                "数据库表": table_name,
                "主键": info["pk"],
                "记录数": info["count"],
            })

        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        # 数据库文件信息
        st.markdown("---")
        st.subheader("📁 数据库文件")
        db_info = get_db_info()
        for k, v in db_info.items():
            st.text(f"{k}: {v}")

    # ── Tab 2: 数据库维护 ──
    with tab_db:
        st.subheader("🗄️ 数据库维护")

        # 备份
        st.markdown("**📦 数据库备份**")
        col_bak1, col_bak2 = st.columns([1, 3])
        with col_bak1:
            if st.button("💾 创建备份", type="primary", key="create_backup"):
                from modules.db import backup_database
                success, msg, path = backup_database()
                if success:
                    st.success(msg)
                else:
                    st.error(msg)

        with col_bak2:
            st.caption("备份文件将保存在 outputs/backups/ 目录下")

        # 从 Excel 重新导入
        st.markdown("---")
        st.markdown("**🔄 从 Excel 批量导入数据**")
        st.warning("⚠️ 重新导入将覆盖当前数据库中的对应数据，请先备份！")

        uploaded_excel = st.file_uploader(
            "上传 Excel 文件进行批量导入",
            type=["xlsx", "xls"],
            key="admin_upload_excel"
        )

        if uploaded_excel is not None:
            # 保存到临时文件
            import tempfile
            with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
                tmp.write(uploaded_excel.getvalue())
                tmp_path = tmp.name

            if st.button("🚀 开始批量导入", type="primary", key="bulk_import"):
                from modules.import_export import import_excel_to_db
                with st.spinner("正在导入数据..."):
                    total_success, total_fail, report = import_excel_to_db(tmp_path)

                st.success(f"✅ 成功: {total_success} 条, 失败: {total_fail} 条")

                # 详细报告
                for sheet, info in report.items():
                    if isinstance(info, dict):
                        with st.expander(f"{info.get('表名', sheet)}: {info.get('状态', '')}"):
                            for k, v in info.items():
                                if k != "错误":
                                    st.write(f"- {k}: {v}")
                            if "错误" in info:
                                st.error("; ".join(info["错误"]))

                # 清理临时文件
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass

        # 数据导出
        st.markdown("---")
        st.markdown("**📥 导出完整数据库**")
        from modules.import_export import export_db_to_excel
        success, msg, data = export_db_to_excel()
        if success:
            st.download_button(
                label="📥 下载完整数据库 Excel",
                data=data,
                file_name=f"水泥毯数据库_完整备份_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="admin_export_db"
            )

    # ── Tab 3: 配置信息 ──
    with tab_config:
        st.subheader("⚙️ 系统配置信息")

        from config import get_config_summary
        config_info = get_config_summary()

        st.dataframe(
            pd.DataFrame(list(config_info.items()), columns=["配置项", "当前值"]),
            use_container_width=True,
            hide_index=True
        )

        st.markdown("---")
        st.markdown("**📝 配置修改说明**")
        st.markdown("""
        所有系统配置集中在 `config.yaml` 文件中。修改配置后需**重启系统**生效。

        **常用配置修改**：
        - **修改端口**: 修改 `server.port` 的值
        - **修改数据库路径**: 修改 `database.sqlite.path`
        - **设置访问密码**: 修改 `auth.mode` 为 `single` 并设置 `auth.single_password`
        - **添加多用户**: 修改 `auth.mode` 为 `multi` 并配置 `auth.multi_users`
        - **禁用联网查询**: 修改 `online_search.enabled` 为 `false`
        - **切换搜索后端**: 修改 `online_search.search_backends` 列表
        - **配置 API Key**: 设置对应的 `bing_api_key` / `tavily_api_key` / `serpapi_api_key`

        **通过环境变量配置**（更安全，优先级高于 config.yaml）：
        ```bash
        export APP_PASSWORD=your_password
        export BING_API_KEY=your_key
        export PORT=8502
        export AUTH_MODE=single
        ```
        """)

        # 日志查看
        st.markdown("---")
        st.subheader("📋 最近日志")
        try:
            log_file = "logs/system.log"
            if os.path.exists(log_file):
                with open(log_file, "r", encoding="utf-8") as f:
                    lines = f.readlines()[-50:]  # 最近50行
                st.code("".join(lines), language="log")
            else:
                st.info("日志文件尚未生成。")
        except Exception as e:
            st.error(f"读取日志失败: {e}")


# ============================================================
# 主入口
# ============================================================
def main():
    """主函数 — 认证检查 + 页面路由"""
    # 先检查认证
    if not check_auth():
        st.stop()

    page = sidebar_nav()

    # 路由到对应页面
    page_funcs = {
        "dashboard": page_dashboard,
        "products": page_products,
        "geology": page_geology,
        "slope": page_slope,
        "cases": page_cases,
        "scenario": page_scenario,
        "adaptation": page_adaptation,
        "scoring": page_scoring,
        "references": page_references,
        "online": page_online,
        "search": page_search,
        "data_editor": page_data_editor,
        "system_admin": page_system_admin,
    }

    if page in page_funcs:
        page_funcs[page]()

    # ── 页脚 ──
    st.sidebar.markdown("---")
    st.sidebar.markdown(
        f"**{SYSTEM_NAME}**\n\n"
        f"版本 {SYSTEM_VERSION}\n\n"
        "粤西山区高速边坡水泥毯适配分析系统"
    )
    st.sidebar.info(
        "💡 **使用提示**\n"
        "1. 首次使用需运行 `python import_excel.py` 导入数据\n"
        "2. 核心分析功能在「适配分析」页面\n"
        "3. 管理员可在「数据编辑」页面维护数据\n"
        "4. 所有查询结果支持 CSV/Excel 导出\n"
        "5. 联网查询支持多后端切换（见 config.yaml）"
    )

    logger.info(f"用户访问页面: {page}")


if __name__ == "__main__":
    main()
