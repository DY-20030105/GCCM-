"""
查询模块 — 封装所有数据库查询逻辑
面向 Streamlit 前端的查询接口
"""

import sqlite3
import pandas as pd
from database import get_connection

# ══════════════════════════════════════════════════════════════
# 一级场景标准化映射（5 大场景分类）
# 将数据库中散列的 scene_level1 映射到标准化的 5 个一级场景
# ══════════════════════════════════════════════════════════════
LEVEL1_SCENE_MAPPING = {
    # 缓坡防冲刷
    "缓坡/路堤边坡表面防冲刷": "缓坡防冲刷",
    "土堤/围堰表面防护": "缓坡防冲刷",
    # 排水沟/截水沟/急流槽衬砌
    "排水沟/截水沟衬砌": "排水沟/截水沟/急流槽衬砌",
    "排水沟/急流槽衬砌": "排水沟/截水沟/急流槽衬砌",
    "截水沟/边坡排水沟衬砌": "排水沟/截水沟/急流槽衬砌",
    # 陆坡浅层封护
    "陡坡明渠/暴雨溢流路径": "陆坡浅层封护",
    # 涵洞/河岸/矿区导排修复
    "涵洞/暗渠内衬修复": "涵洞/河岸/矿区导排修复",
    "潮汐涵洞/水工衬砌": "涵洞/河岸/矿区导排修复",
    "既有护坡/河岸表层修复": "涵洞/河岸/矿区导排修复",
    "污染场地导排渠/矿区水环境控制": "涵洞/河岸/矿区导排修复",
    "矿区污染径流导排": "涵洞/河岸/矿区导排修复",
    # 边坡平台硬化
    "边坡平台硬化": "边坡平台硬化",
}

# 5 个标准一级场景列表
STANDARD_LEVEL1_SCENES = [
    "缓坡防冲刷",
    "排水沟/截水沟/急流槽衬砌",
    "陆坡浅层封护",
    "涵洞/河岸/矿区导排修复",
    "边坡平台硬化",
]


def apply_level1_mapping(df, source_col="scene_level1"):
    """
    将场景列映射到标准化的 5 个一级场景
    ⚠️ 直接替换原始列值，不新增列（避免与字段映射的「一级场景」列名冲突）

    参数:
        df: 包含 scene_level1 列的 DataFrame
        source_col: 源列名
    返回:
        场景值已标准化替换的 DataFrame（不新增列）
    """
    df = df.copy()
    if source_col in df.columns:
        df[source_col] = df[source_col].map(LEVEL1_SCENE_MAPPING).fillna(df[source_col])
    return df


# ============================================================
# 1. Dashboard 总览统计
# ============================================================

def get_dashboard_stats():
    """获取首页 Dashboard 统计数据"""
    conn = get_connection()

    stats = {}
    tables = [
        "products", "engineering_cases", "geology_conditions",
        "slope_risk_points", "adaptation_matrix", "references_lib",
        "scenario_requirements", "scoring_templates"
    ]
    for t in tables:
        cursor = conn.execute(f"SELECT COUNT(*) FROM {t}")
        stats[t] = cursor.fetchone()[0]

    # 按场景统计案例（使用标准化一级场景映射）
    df_scene_raw = pd.read_sql_query(
        "SELECT scene_level1, COUNT(*) as cnt FROM engineering_cases GROUP BY scene_level1",
        conn
    )
    df_scene = apply_level1_mapping(df_scene_raw)
    # 按标准化场景汇总（apply_level1_mapping 直接替换了 scene_level1 的值）
    df_scene = df_scene.groupby("scene_level1", as_index=False)["cnt"].sum()
    df_scene = df_scene.sort_values("cnt", ascending=False)
    df_scene = df_scene.rename(columns={"scene_level1": "一级场景"})
    stats["cases_by_scene"] = df_scene

    # 按地层类型统计
    df_strata = pd.read_sql_query(
        "SELECT strata_name_std, COUNT(*) as cnt FROM geology_conditions GROUP BY strata_name_std",
        conn
    )
    stats["strata_count"] = df_strata

    # 产品按 ASTM 类型统计
    df_astm = pd.read_sql_query(
        "SELECT astm_type_grade, COUNT(*) as cnt FROM products GROUP BY astm_type_grade",
        conn
    )
    stats["products_by_astm"] = df_astm

    # 案例按国家统计
    df_country = pd.read_sql_query(
        "SELECT country_region, COUNT(*) as cnt FROM engineering_cases GROUP BY country_region",
        conn
    )
    stats["cases_by_country"] = df_country

    conn.close()
    return stats


# ============================================================
# 2. 产品性能查询
# ============================================================

def query_products(brand=None, astm_type=None, thickness_min=None, thickness_max=None,
                   weight_min=None, weight_max=None, comp_strength_min=None,
                   tensile_min=None, keyword=None):
    """按条件查询产品"""
    conn = get_connection()
    sql = "SELECT * FROM products WHERE 1=1"
    params = []

    if brand:
        sql += " AND brand LIKE ?"
        params.append(f"%{brand}%")
    if astm_type:
        sql += " AND astm_type_grade LIKE ?"
        params.append(f"%{astm_type}%")
    if thickness_min is not None:
        sql += " AND (thickness_mm >= ? OR thickness_mm_max >= ?)"
        params.extend([thickness_min, thickness_min])
    if thickness_max is not None:
        sql += " AND (thickness_mm <= ? OR thickness_mm_min <= ?)"
        params.extend([thickness_max, thickness_max])
    if weight_min is not None:
        sql += " AND (unit_weight_kg_m2 >= ? OR unit_weight_max >= ?)"
        params.extend([weight_min, weight_min])
    if weight_max is not None:
        sql += " AND (unit_weight_kg_m2 <= ? OR unit_weight_min <= ?)"
        params.extend([weight_max, weight_max])
    if comp_strength_min is not None:
        sql += " AND compressive_strength_mpa >= ?"
        params.append(comp_strength_min)
    if tensile_min is not None:
        sql += " AND tensile_strength_mpa >= ?"
        params.append(tensile_min)
    if keyword:
        sql += " AND (model_spec LIKE ? OR priority_scenarios LIKE ?)"
        params.extend([f"%{keyword}%", f"%{keyword}%"])

    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def get_all_products():
    """获取所有产品"""
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM products", conn)
    conn.close()
    return df


def get_product_brands():
    """获取厂家列表"""
    conn = get_connection()
    cursor = conn.execute("SELECT DISTINCT brand FROM products ORDER BY brand")
    brands = [row[0] for row in cursor.fetchall()]
    conn.close()
    return brands


def get_astm_types():
    """获取 ASTM 类型列表"""
    conn = get_connection()
    cursor = conn.execute("SELECT DISTINCT astm_type_grade FROM products ORDER BY astm_type_grade")
    types = [row[0] for row in cursor.fetchall()]
    conn.close()
    return types


# ============================================================
# 3. 地质工程条件查询
# ============================================================

def query_geology(strata_name=None, water_sensitivity=None, primary_risk=None):
    """按条件查询地质工程条件"""
    conn = get_connection()
    sql = "SELECT * FROM geology_conditions WHERE 1=1"
    params = []

    if strata_name:
        sql += " AND (strata_name LIKE ? OR strata_name_std LIKE ?)"
        params.extend([f"%{strata_name}%", f"%{strata_name}%"])
    if water_sensitivity:
        sql += " AND water_sensitivity LIKE ?"
        params.append(f"%{water_sensitivity}%")
    if primary_risk:
        sql += " AND primary_risk LIKE ?"
        params.append(f"%{primary_risk}%")

    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def get_all_geology():
    """获取所有地质条件"""
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM geology_conditions", conn)
    conn.close()
    return df


def get_strata_names():
    """获取地层名称列表"""
    conn = get_connection()
    cursor = conn.execute("SELECT DISTINCT strata_name FROM geology_conditions ORDER BY strata_name")
    names = [row[0] for row in cursor.fetchall()]
    conn.close()
    return names


# ============================================================
# 4. 边坡工点风险查询
# ============================================================

def query_slope(contract_section=None, mileage=None, side=None,
                slope_type=None, strata_combo=None, primary_risk=None):
    """按条件查询边坡工点"""
    conn = get_connection()
    sql = "SELECT * FROM slope_risk_points WHERE 1=1"
    params = []

    if contract_section:
        sql += " AND contract_section LIKE ?"
        params.append(f"%{contract_section}%")
    if mileage:
        sql += " AND mileage LIKE ?"
        params.append(f"%{mileage}%")
    if side:
        sql += " AND side LIKE ?"
        params.append(f"%{side}%")
    if slope_type:
        sql += " AND slope_type LIKE ?"
        params.append(f"%{slope_type}%")
    if strata_combo:
        sql += " AND strata_combo LIKE ?"
        params.append(f"%{strata_combo}%")
    if primary_risk:
        sql += " AND primary_risk LIKE ?"
        params.append(f"%{primary_risk}%")

    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def get_all_slopes():
    """获取所有边坡工点"""
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM slope_risk_points", conn)
    conn.close()
    return df


# ============================================================
# 5. 工程案例查询
# ============================================================

def query_cases(country=None, year=None, scene_level1=None, scene_level2=None,
                product_spec=None, main_problem=None, geo_base=None):
    """按条件查询工程案例（支持标准化一级场景筛选）"""
    conn = get_connection()
    sql = "SELECT * FROM engineering_cases WHERE 1=1"
    params = []

    if country:
        sql += " AND country_region LIKE ?"
        params.append(f"%{country}%")
    if year:
        sql += " AND year LIKE ?"
        params.append(f"%{year}%")
    if scene_level1:
        # ⚠️ 使用标准化映射：找出映射到目标标准场景的所有原始值
        matched_raw = [k for k, v in LEVEL1_SCENE_MAPPING.items() if v == scene_level1]
        if matched_raw:
            placeholders = ", ".join(["?"] * len(matched_raw))
            sql += f" AND scene_level1 IN ({placeholders})"
            params.extend(matched_raw)
        else:
            # 未在映射表中，按模糊匹配
            sql += " AND scene_level1 LIKE ?"
            params.append(f"%{scene_level1}%")
    if scene_level2:
        sql += " AND scene_level2 LIKE ?"
        params.append(f"%{scene_level2}%")
    if product_spec:
        sql += " AND product_spec LIKE ?"
        params.append(f"%{product_spec}%")
    if main_problem:
        sql += " AND main_eng_problem LIKE ?"
        params.append(f"%{main_problem}%")
    if geo_base:
        sql += " AND geo_base LIKE ?"
        params.append(f"%{geo_base}%")

    df = pd.read_sql_query(sql, conn, params=params)
    # 添加标准化一级场景列
    df = apply_level1_mapping(df)
    conn.close()
    return df


def get_all_cases():
    """获取所有案例（含标准化一级场景列）"""
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM engineering_cases", conn)
    conn.close()
    df = apply_level1_mapping(df)
    return df


def get_scene_level1_list():
    """获取标准化的一级场景列表（5 大场景）"""
    return list(STANDARD_LEVEL1_SCENES)


def get_countries():
    """获取国家列表"""
    conn = get_connection()
    cursor = conn.execute("SELECT DISTINCT country_region FROM engineering_cases ORDER BY country_region")
    countries = [row[0] for row in cursor.fetchall()]
    conn.close()
    return countries


# ============================================================
# 6. 场景需求矩阵查询
# ============================================================

def query_scenarios(app_scenario=None):
    """按场景查询需求"""
    conn = get_connection()
    sql = "SELECT * FROM scenario_requirements WHERE 1=1"
    params = []

    if app_scenario:
        sql += " AND app_scenario LIKE ?"
        params.append(f"%{app_scenario}%")

    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def get_all_scenarios():
    """获取所有场景"""
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM scenario_requirements", conn)
    conn.close()
    return df


# ============================================================
# 7. 适配矩阵查询（核心联动查询）
# ============================================================

def query_adaptation(strata_name=None, water_sensitivity=None,
                     typical_risk=None, recommended_scene=None):
    """按地质条件—场景—产品等级联动查询"""
    conn = get_connection()
    sql = "SELECT * FROM adaptation_matrix WHERE 1=1"
    params = []

    if strata_name:
        sql += " AND strata_name LIKE ?"
        params.append(f"%{strata_name}%")
    if water_sensitivity:
        sql += " AND water_sensitivity LIKE ?"
        params.append(f"%{water_sensitivity}%")
    if typical_risk:
        sql += " AND typical_risk LIKE ?"
        params.append(f"%{typical_risk}%")
    if recommended_scene:
        sql += " AND recommended_scene LIKE ?"
        params.append(f"%{recommended_scene}%")

    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def get_all_adaptations():
    """获取所有适配项"""
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM adaptation_matrix", conn)
    conn.close()
    return df


def get_adaptation_water_sensitivities():
    """获取水敏性选项"""
    conn = get_connection()
    cursor = conn.execute("SELECT DISTINCT water_sensitivity FROM adaptation_matrix ORDER BY water_sensitivity")
    vals = [row[0] for row in cursor.fetchall()]
    conn.close()
    return vals


# ============================================================
# 8. 评分查询
# ============================================================

def query_scoring(scheme_id=None, product_id=None, strata_name=None, app_scenario=None):
    """查询评分"""
    conn = get_connection()
    sql = """SELECT st.*, p.brand, p.model_spec
             FROM scoring_templates st
             LEFT JOIN products p ON st.product_id = p.product_id
             WHERE 1=1"""
    params = []

    if scheme_id:
        sql += " AND st.scheme_id LIKE ?"
        params.append(f"%{scheme_id}%")
    if product_id:
        sql += " AND st.product_id LIKE ?"
        params.append(f"%{product_id}%")
    if strata_name:
        sql += " AND st.strata_name LIKE ?"
        params.append(f"%{strata_name}%")
    if app_scenario:
        sql += " AND st.app_scenario LIKE ?"
        params.append(f"%{app_scenario}%")

    sql += " ORDER BY st.composite_score DESC"
    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def get_all_scoring():
    """获取所有评分"""
    conn = get_connection()
    df = pd.read_sql_query("""SELECT st.*, p.brand, p.model_spec
                               FROM scoring_templates st
                               LEFT JOIN products p ON st.product_id = p.product_id
                               ORDER BY st.composite_score DESC""", conn)
    conn.close()
    return df


def add_scoring_scheme(scheme_id, product_id, product_spec, strata_name, app_scenario,
                       s1, s2, s3, s4, s5, conclusion, remarks=""):
    """新增评分方案"""
    conn = get_connection()
    composite = round((s1 * 0.30 + s2 * 0.25 + s3 * 0.20 + s4 * 0.15 + s5 * 0.10), 2)
    try:
        conn.execute("""
            INSERT INTO scoring_templates
            (scheme_id, product_id, product_spec, strata_name, app_scenario,
             score_hydro_erosion, score_mech_strength, score_impermeability_durability,
             score_construction_anchor, score_economy_weight, composite_score,
             threshold_conclusion, remarks)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (scheme_id, product_id, product_spec, strata_name, app_scenario,
              s1, s2, s3, s4, s5, composite, conclusion, remarks))
        conn.commit()
        conn.close()
        return True, f"方案 {scheme_id} 已添加，综合适配分: {composite}"
    except Exception as e:
        conn.close()
        return False, str(e)


# ============================================================
# 9. 文献查询
# ============================================================

def query_references(ref_type=None, keyword=None):
    """查询文献"""
    conn = get_connection()
    sql = "SELECT * FROM references_lib WHERE 1=1"
    params = []

    if ref_type:
        sql += " AND ref_type LIKE ?"
        params.append(f"%{ref_type}%")
    if keyword:
        sql += " AND (title LIKE ? OR usage_in_doc LIKE ?)"
        params.extend([f"%{keyword}%", f"%{keyword}%"])

    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def get_all_references():
    """获取所有文献"""
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM references_lib", conn)
    conn.close()
    return df


def get_ref_types():
    """获取文献类型"""
    conn = get_connection()
    cursor = conn.execute("SELECT DISTINCT ref_type FROM references_lib ORDER BY ref_type")
    types = [row[0] for row in cursor.fetchall()]
    conn.close()
    return types


# ============================================================
# 10. 字段字典查询
# ============================================================

def get_field_dictionary():
    """获取字段字典"""
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM field_dictionary", conn)
    conn.close()
    return df


def get_field_mapping():
    """获取字段名映射"""
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM field_mapping ORDER BY table_en, id", conn)
    conn.close()
    return df


# ============================================================
# 11. 关联查询（核心分析逻辑）
# ============================================================

def get_geology_scenario_product_link():
    """
    获取地质条件 → 场景 → 产品 联动关系
    实现核心分析链：
    地质条件 → 主控风险 → 应用场景 → 性能需求 → 推荐产品 → 案例证据
    """
    conn = get_connection()
    sql = """
        SELECT
            g.strata_name_std as 地层,
            g.water_sensitivity as 水敏性,
            g.primary_risk as 主控风险,
            a.recommended_scene as 推荐场景,
            a.recommended_grade as 推荐产品等级,
            a.recommended_thickness_mm as 推荐厚度,
            a.priority_performance as 优先性能指标,
            a.case_evidence as 案例证据,
            a.adaptation_conclusion as 适配结论,
            a.required_measures as 必须配套措施,
            a.params_to_review as 需复核参数
        FROM geology_conditions g
        LEFT JOIN adaptation_matrix a
            ON g.strata_name_std LIKE '%' || a.strata_name || '%'
            OR a.strata_name LIKE '%' || g.strata_name || '%'
        ORDER BY g.strata_name_std
    """
    df = pd.read_sql_query(sql, conn)
    conn.close()
    return df


# ============================================================
# 9b. 国内规范查询
# ============================================================

def query_domestic_standards(standard_code=None, standard_type=None,
                              issuing_authority=None, related_scene=None,
                              keyword=None):
    """查询国内规范"""
    conn = get_connection()
    sql = "SELECT * FROM domestic_standards WHERE 1=1"
    params = []

    if standard_code:
        sql += " AND standard_code LIKE ?"
        params.append(f"%{standard_code}%")
    if standard_type:
        sql += " AND standard_type LIKE ?"
        params.append(f"%{standard_type}%")
    if issuing_authority:
        sql += " AND issuing_authority LIKE ?"
        params.append(f"%{issuing_authority}%")
    if related_scene:
        sql += " AND related_scene LIKE ?"
        params.append(f"%{related_scene}%")
    if keyword:
        sql += " AND (standard_name LIKE ? OR key_content LIKE ? OR search_keyword LIKE ?)"
        params.extend([f"%{keyword}%"] * 3)

    sql += " ORDER BY standard_code"
    try:
        df = pd.read_sql_query(sql, conn, params=params)
    except Exception:
        df = pd.DataFrame()
    conn.close()
    return df


def get_all_domestic_standards():
    """获取所有国内规范"""
    conn = get_connection()
    try:
        df = pd.read_sql_query("SELECT * FROM domestic_standards ORDER BY standard_code", conn)
    except Exception:
        df = pd.DataFrame()
    conn.close()
    return df


def get_domestic_standard_types():
    """获取规范类型列表"""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "SELECT DISTINCT standard_type FROM domestic_standards ORDER BY standard_type"
        )
        types = [row[0] for row in cursor.fetchall()]
    except Exception:
        types = []
    conn.close()
    return types


def search_global(keyword):
    """全局关键词搜索"""
    conn = get_connection()
    results = {}

    # 搜索产品
    df_p = pd.read_sql_query(
        "SELECT product_id, brand, model_spec, astm_type_grade, priority_scenarios FROM products WHERE brand LIKE ? OR model_spec LIKE ? OR astm_type_grade LIKE ? OR priority_scenarios LIKE ?",
        conn, params=[f"%{keyword}%"] * 4
    )
    if len(df_p) > 0:
        results["产品"] = df_p

    # 搜索地质
    df_g = pd.read_sql_query(
        "SELECT strata_id, strata_name, primary_risk, cc_applicability FROM geology_conditions WHERE strata_name LIKE ? OR primary_risk LIKE ? OR cc_applicability LIKE ?",
        conn, params=[f"%{keyword}%"] * 3
    )
    if len(df_g) > 0:
        results["地质条件"] = df_g

    # 搜索案例
    df_c = pd.read_sql_query(
        "SELECT case_id, case_name, country_region, scene_level1, recommended_grade FROM engineering_cases WHERE case_name LIKE ? OR scene_level1 LIKE ? OR main_eng_problem LIKE ?",
        conn, params=[f"%{keyword}%"] * 3
    )
    if len(df_c) > 0:
        results["工程案例"] = df_c

    # 搜索适配
    df_a = pd.read_sql_query(
        "SELECT adaptation_id, strata_name, typical_risk, recommended_scene, adaptation_conclusion FROM adaptation_matrix WHERE strata_name LIKE ? OR typical_risk LIKE ? OR recommended_scene LIKE ?",
        conn, params=[f"%{keyword}%"] * 3
    )
    if len(df_a) > 0:
        results["适配规则"] = df_a

    conn.close()
    return results
