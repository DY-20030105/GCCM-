"""
数据库模块 — SQLite 数据库连接与表结构定义
水泥毯产品-地质-案例综合数据库与适配分析系统
"""

import sqlite3
import os

DB_DIR = os.path.join(os.path.dirname(__file__), "database")
DB_PATH = os.path.join(DB_DIR, "cement_blanket.db")


def get_connection():
    """获取 SQLite 数据库连接"""
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_tables():
    """创建所有数据表"""
    conn = get_connection()
    cursor = conn.cursor()

    # ── 1. products — 产品性能库 ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            product_id          TEXT PRIMARY KEY,
            brand               TEXT,
            model_spec          TEXT,
            astm_type_grade     TEXT,
            thickness_mm        REAL,
            thickness_mm_min    REAL,
            thickness_mm_max    REAL,
            unit_weight_kg_m2   REAL,
            unit_weight_min     REAL,
            unit_weight_max     REAL,
            tensile_strength_mpa REAL,
            tensile_strength_raw TEXT,
            impact_puncture_raw TEXT,
            compressive_strength_mpa REAL,
            flexural_strength_mpa REAL,
            freeze_thaw_raw     TEXT,
            impermeability_raw  TEXT,
            hardened_thickness_raw TEXT,
            hardened_thickness_min REAL,
            priority_scenarios  TEXT
        )
    """)

    # ── 2. geology_conditions — 地质工程条件库 ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS geology_conditions (
            strata_id           TEXT PRIMARY KEY,
            strata_name         TEXT,
            strata_name_std     TEXT,
            lithology_desc      TEXT,
            exposure_thickness  TEXT,
            water_sensitivity   TEXT,
            engineering_props   TEXT,
            primary_risk        TEXT,
            suitable_protection TEXT,
            cc_applicability    TEXT
        )
    """)

    # ── 3. slope_risk_points — 边坡工点风险库 ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS slope_risk_points (
            slope_id            TEXT PRIMARY KEY,
            contract_section    TEXT,
            mileage             TEXT,
            side                TEXT,
            slope_type          TEXT,
            max_height_m        TEXT,
            slope_platform_combo TEXT,
            strata_combo        TEXT,
            hydro_boundary      TEXT,
            primary_risk        TEXT,
            preliminary_protection TEXT
        )
    """)

    # ── 4. engineering_cases — 案例库 ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS engineering_cases (
            case_id             TEXT PRIMARY KEY,
            case_name           TEXT,
            country_region      TEXT,
            year                TEXT,
            scene_level1        TEXT,
            scene_level2        TEXT,
            main_eng_problem    TEXT,
            slope_terrain       TEXT,
            geo_base            TEXT,
            hydro_rainfall      TEXT,
            product_spec        TEXT,
            area_scale          TEXT,
            install_method      TEXT,
            anchor_detail       TEXT,
            achieved_effect     TEXT,
            adaptation_insight  TEXT,
            risk_control        TEXT,
            recommended_grade   TEXT
        )
    """)

    # ── 5. scenario_requirements — 场景需求矩阵 ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scenario_requirements (
            scenario_id         INTEGER PRIMARY KEY AUTOINCREMENT,
            app_scenario        TEXT UNIQUE,
            typical_eng_cond    TEXT,
            main_load_action    TEXT,
            key_performance     TEXT,
            recommended_thickness_grade TEXT,
            weight_control      TEXT,
            construction_points TEXT,
            not_applicable_boundary TEXT
        )
    """)

    # ── 6. adaptation_matrix — 产品地质案例适配矩阵 ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS adaptation_matrix (
            adaptation_id       TEXT PRIMARY KEY,
            strata_name         TEXT,
            water_sensitivity   TEXT,
            typical_risk        TEXT,
            recommended_scene   TEXT,
            recommended_grade   TEXT,
            recommended_thickness_mm TEXT,
            priority_performance TEXT,
            case_evidence       TEXT,
            required_measures   TEXT,
            adaptation_conclusion TEXT,
            params_to_review    TEXT
        )
    """)

    # ── 7. scoring_templates — 评分模板 ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scoring_templates (
            scheme_id           TEXT PRIMARY KEY,
            product_id          TEXT,
            product_spec        TEXT,
            strata_name         TEXT,
            app_scenario        TEXT,
            score_hydro_erosion INTEGER,
            score_mech_strength INTEGER,
            score_impermeability_durability INTEGER,
            score_construction_anchor INTEGER,
            score_economy_weight INTEGER,
            composite_score     REAL,
            threshold_conclusion TEXT,
            remarks             TEXT,
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        )
    """)

    # ── 8. references — 资料来源与文献 ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS references_lib (
            ref_id              TEXT PRIMARY KEY,
            ref_type            TEXT,
            title               TEXT,
            usage_in_doc        TEXT,
            link_source         TEXT,
            verify_status       TEXT
        )
    """)

    # ── 9. field_dictionary — 字段字典 ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS field_dictionary (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            table_name          TEXT,
            primary_key         TEXT,
            usage_desc          TEXT,
            linkable_fields     TEXT
        )
    """)

    # ── 10. field_mapping — 中英文字段名映射表 ──
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS field_mapping (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            table_en            TEXT,
            field_en            TEXT,
            field_zh            TEXT,
            data_type           TEXT
        )
    """)

    conn.commit()
    conn.close()
    print("✅ 数据库表结构创建完成。")


if __name__ == "__main__":
    create_tables()
