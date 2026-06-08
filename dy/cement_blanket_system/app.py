"""
水泥毯产品-地质-案例综合数据库与适配分析系统
Streamlit 可视化查询系统 — 主入口
运行: streamlit run app.py
"""

import streamlit as st
import pandas as pd
import os
import sys
from io import BytesIO

# 确保能找到项目模块
sys.path.insert(0, os.path.dirname(__file__))

from database import get_connection, DB_PATH
from data_cleaning import get_field_mapping_dict
from online_search import (
    search_cement_blanket_online, search_astm_standards,
    search_papers, search_web, check_latest_info, check_connectivity,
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

# ── 页面配置 ──
st.set_page_config(
    page_title="水泥毯综合数据库与适配分析系统",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── 字段映射（中文显示） ──
FIELD_MAP = get_field_mapping_dict()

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

    # 检查数据库是否存在
    if not os.path.exists(DB_PATH):
        st.sidebar.warning("⚠️ 数据库未初始化\n请先运行:\n`python import_excel.py`")

    # ── 网络状态指示器 ──
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        st.sidebar.success(f"🌐 局域网: http://{local_ip}:8501")
    except Exception:
        st.sidebar.info("📍 本机: http://localhost:8501")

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
        "🌐 联网查询（公网版）": "online",
        "🔍 全局搜索": "search",
    }

    selection = st.sidebar.radio("导航菜单", list(pages.keys()))
    return pages[selection]


# ============================================================
# 页面1: 首页 Dashboard
# ============================================================
def page_dashboard():
    st.title("🏠 首页 Dashboard")
    st.markdown("**水泥毯产品—地质—案例综合数据库与适配分析系统** | 版本 2026-05-31")
    st.markdown("---")

    if not os.path.exists(DB_PATH):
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
# 主入口
# ============================================================
def main():
    """主函数"""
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
    }

    if page in page_funcs:
        page_funcs[page]()

    # 页脚
    st.sidebar.markdown("---")
    st.sidebar.markdown(
        "**水泥毯产品-地质-案例综合数据库**\n\n"
        "版本 2026-05-31\n\n"
        "粤西山区高速边坡水泥毯适配分析系统"
    )
    st.sidebar.info(
        "💡 **使用提示**\n"
        "1. 首先运行 `python import_excel.py` 导入数据\n"
        "2. 核心功能在「适配分析」页面\n"
        "3. 所有查询结果支持 CSV/Excel 导出"
    )


if __name__ == "__main__":
    main()
