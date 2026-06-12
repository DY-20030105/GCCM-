"""
数据清洗与处理模块
负责：读取 Excel、检查数据质量、标准化字段、数值提取、写入 SQLite
"""

import pandas as pd
import numpy as np
import re
import os
from database import get_connection

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
EXCEL_FILE = os.path.join(DATA_DIR, "水泥毯产品-地质-案例综合数据库.xlsx")


# ============================================================
# 中英文字段名映射表
# ============================================================
FIELD_MAPPING = {
    "products": [
        ("product_id",             "产品ID",             "TEXT"),
        ("brand",                  "厂家/品牌",           "TEXT"),
        ("model_spec",             "型号/规格",           "TEXT"),
        ("astm_type_grade",        "ASTM类型/建议等级",    "TEXT"),
        ("thickness_mm",           "厚度_mm",             "REAL"),
        ("thickness_mm_min",       "厚度最小值_mm",        "REAL"),
        ("thickness_mm_max",       "厚度最大值_mm",        "REAL"),
        ("unit_weight_kg_m2",      "单位面积质量_kg_m2",   "REAL"),
        ("unit_weight_min",        "单位面积质量最小值",    "REAL"),
        ("unit_weight_max",        "单位面积质量最大值",    "REAL"),
        ("tensile_strength_mpa",   "抗拉强度_MPa",         "REAL"),
        ("tensile_strength_raw",   "抗拉强度_原始",        "TEXT"),
        ("impact_puncture_raw",    "抗冲击穿刺_原始",      "TEXT"),
        ("compressive_strength_mpa","抗压强度_MPa",        "REAL"),
        ("flexural_strength_mpa",  "抗折强度_MPa",         "REAL"),
        ("freeze_thaw_raw",        "抗冻耐久性_原始",      "TEXT"),
        ("impermeability_raw",     "不透水性_原始",        "TEXT"),
        ("hardened_thickness_raw", "硬化厚度_原始",        "TEXT"),
        ("hardened_thickness_min", "硬化厚度最小值_mm",     "REAL"),
        ("priority_scenarios",     "适宜优先场景",         "TEXT"),
    ],
    "geology_conditions": [
        ("strata_id",             "strata_id",            "TEXT"),
        ("strata_name",           "地层/基质",            "TEXT"),
        ("strata_name_std",       "地层/基质_标准化",      "TEXT"),
        ("lithology_desc",        "典型岩性/描述",         "TEXT"),
        ("exposure_thickness",    "揭露厚度或分布",        "TEXT"),
        ("water_sensitivity",     "水敏性",               "TEXT"),
        ("engineering_props",     "工程特性",              "TEXT"),
        ("primary_risk",          "主控风险",              "TEXT"),
        ("suitable_protection",   "适宜防护方向",          "TEXT"),
        ("cc_applicability",      "水泥毯适用性",          "TEXT"),
    ],
    "slope_risk_points": [
        ("slope_id",             "slope_id",             "TEXT"),
        ("contract_section",      "合同段",               "TEXT"),
        ("mileage",               "里程",                 "TEXT"),
        ("side",                  "侧别",                 "TEXT"),
        ("slope_type",            "工点类型",              "TEXT"),
        ("max_height_m",          "最大坡高_m",            "TEXT"),
        ("slope_platform_combo",  "坡率/平台组合",         "TEXT"),
        ("strata_combo",          "地层组合",              "TEXT"),
        ("hydro_boundary",        "水文边界",              "TEXT"),
        ("primary_risk",          "主控风险",              "TEXT"),
        ("preliminary_protection","初步防护需求",          "TEXT"),
    ],
    "engineering_cases": [
        ("case_id",              "案例ID",               "TEXT"),
        ("case_name",            "工程案例",              "TEXT"),
        ("country_region",       "国家/地区",             "TEXT"),
        ("year",                 "年份",                 "TEXT"),
        ("scene_level1",         "一级场景",              "TEXT"),
        ("scene_level2",         "二级场景",              "TEXT"),
        ("main_eng_problem",     "主要工程问题",           "TEXT"),
        ("slope_terrain",        "坡度/地形",             "TEXT"),
        ("geo_base",             "岩土体/基底",            "TEXT"),
        ("hydro_rainfall",       "水文/降雨条件",          "TEXT"),
        ("product_spec",         "产品/规格",             "TEXT"),
        ("area_scale",           "面积/规模",             "TEXT"),
        ("install_method",       "铺设方式",              "TEXT"),
        ("anchor_detail",        "锚固/节点",             "TEXT"),
        ("achieved_effect",      "取得效果",              "TEXT"),
        ("adaptation_insight",   "适配启示",              "TEXT"),
        ("risk_control",         "风险控制",              "TEXT"),
        ("recommended_grade",    "建议性能等级",           "TEXT"),
    ],
    "scenario_requirements": [
        ("app_scenario",               "应用场景",               "TEXT"),
        ("typical_eng_cond",           "典型工程条件",            "TEXT"),
        ("main_load_action",           "主要控制荷载/作用",        "TEXT"),
        ("key_performance",            "关键性能指标",            "TEXT"),
        ("recommended_thickness_grade","推荐厚度/等级",           "TEXT"),
        ("weight_control",             "自重控制",               "TEXT"),
        ("construction_points",        "施工控制要点",            "TEXT"),
        ("not_applicable_boundary",    "不适用边界",              "TEXT"),
    ],
    "adaptation_matrix": [
        ("adaptation_id",            "适配ID",              "TEXT"),
        ("strata_name",              "地层/基质",            "TEXT"),
        ("water_sensitivity",        "水敏性",               "TEXT"),
        ("typical_risk",             "典型风险",              "TEXT"),
        ("recommended_scene",        "推荐场景",              "TEXT"),
        ("recommended_grade",        "推荐产品等级",           "TEXT"),
        ("recommended_thickness_mm", "推荐厚度_mm",           "TEXT"),
        ("priority_performance",     "优先性能指标",           "TEXT"),
        ("case_evidence",            "案例证据",              "TEXT"),
        ("required_measures",        "必须配套措施",           "TEXT"),
        ("adaptation_conclusion",    "适配结论",              "TEXT"),
        ("params_to_review",         "需复核参数",             "TEXT"),
    ],
    "scoring_templates": [
        ("scheme_id",                    "方案ID",              "TEXT"),
        ("product_id",                   "产品ID",              "TEXT"),
        ("product_spec",                 "产品/规格",            "TEXT"),
        ("strata_name",                  "地层/基质",            "TEXT"),
        ("app_scenario",                 "应用场景",             "TEXT"),
        ("score_hydro_erosion",          "水力/冲刷(1-5)",       "INTEGER"),
        ("score_mech_strength",          "力学/强度(1-5)",       "INTEGER"),
        ("score_impermeability_durability","防渗/耐久(1-5)",     "INTEGER"),
        ("score_construction_anchor",    "施工/锚固(1-5)",       "INTEGER"),
        ("score_economy_weight",         "经济/自重(1-5)",       "INTEGER"),
        ("composite_score",              "综合适配分",           "REAL"),
        ("threshold_conclusion",         "门槛项结论",           "TEXT"),
        ("remarks",                      "备注",                "TEXT"),
    ],
    "references_lib": [
        ("ref_id",        "编号",        "TEXT"),
        ("ref_type",      "类型",        "TEXT"),
        ("title",         "文献/资料",    "TEXT"),
        ("usage_in_doc",  "用于本文的内容","TEXT"),
        ("link_source",   "链接/来源",    "TEXT"),
        ("verify_status", "核实状态",     "TEXT"),
    ],
    "field_dictionary": [
        ("table_name",     "表名",         "TEXT"),
        ("primary_key",    "主键",         "TEXT"),
        ("usage_desc",     "用途",         "TEXT"),
        ("linkable_fields", "可关联字段",   "TEXT"),
    ],
}

# ============================================================
# 数值提取辅助函数
# ============================================================

def extract_numeric_range(value):
    """
    从文本中提取数值范围，返回 (min_val, max_val, mean_val)
    支持格式：8~10, ≥1.1, 约35–40, 5, NaN, /
    """
    if value is None or pd.isna(value):
        return (None, None, None)

    s = str(value).strip().replace("～", "~").replace("–", "-").replace("—", "-")

    # 去除 "约"
    s = s.replace("约", "").strip()

    # 提取所有数值
    numbers = re.findall(r'[\d.]+', s)
    nums = []
    for n in numbers:
        try:
            nums.append(float(n))
        except ValueError:
            continue

    if not nums:
        return (None, None, None)

    if "≥" in s or ">=" in s or "不低于" in s:
        return (nums[0], None, nums[0])
    elif "≤" in s or "<=" in s or "不超过" in s:
        return (None, nums[0], nums[0])
    elif "~" in s or "-" in s:
        if len(nums) >= 2:
            return (nums[0], nums[1], round((nums[0] + nums[1]) / 2, 2))
        return (nums[0], None, nums[0])
    elif len(nums) == 1:
        return (nums[0], nums[0], nums[0])

    return (None, None, None)


def standardize_strata_name(name):
    """标准化地层/基质名称"""
    if name is None or pd.isna(name):
        return None
    mapping = {
        "Qml 填筑土": "填筑土(Qml)",
        "Qpl 根植土/耕植土": "根植土/耕植土(Qpl)",
        "Qal 冲积层": "冲积层(Qal)",
        "Qdl 坡积层": "坡积层(Qdl)",
        "Qel 残积层": "残积层(Qel)",
        "高液限红黏土": "高液限红黏土",
        "全风化花岗岩": "全风化花岗岩",
        "强风化花岗岩": "强风化花岗岩",
        "中风化花岗岩": "中风化花岗岩",
        "红层泥质粉砂岩/泥质砂岩": "红层泥质粉砂岩/泥质砂岩",
        "灰岩/岩溶地层": "灰岩/岩溶地层",
    }
    return mapping.get(name, name)


def standardize_scene_name(scene):
    """标准化应用场景名称"""
    if scene is None or pd.isna(scene):
        return None
    # 去除多余空格和换行
    scene = str(scene).strip().replace("\n", "/").replace("\r", "")
    return scene


def load_and_clean_all_sheets():
    """
    读取 Excel 所有 sheet 并进行数据清洗
    返回清洗后的 DataFrame 字典
    """
    print("📖 正在读取 Excel 文件...")

    sheets_info = {
        "00_总览": None,
        "01_产品性能库": "products",
        "02_地质工程条件库": "geology_conditions",
        "03_边坡工点风险库": "slope_risk_points",
        "04_案例库_标准化": "engineering_cases",
        "05_场景需求矩阵": "scenario_requirements",
        "06_产品地质案例适配矩阵": "adaptation_matrix",
        "07_评分模板": "scoring_templates",
        "08_资料来源与文献": "references_lib",
        "09_字段字典": "field_dictionary",
    }

    cleaned = {}
    quality_report = {}

    for sheet_name, table_name in sheets_info.items():
        print(f"\n{'='*60}")
        print(f"📋 处理 Sheet: {sheet_name} → 表: {table_name}")
        print(f"{'='*60}")

        # 读取（第0行是表头，第1行是真实数据）
        df = pd.read_excel(EXCEL_FILE, sheet_name=sheet_name, header=0)

        # 跳过表头说明行（第一行可能重复表头）
        # 对于某些 sheet，第0行数据可能是重复表头，需要跳过
        first_val = str(df.iloc[0, 0]) if len(df) > 0 else ""

        # 检测并去除可能重复的表头行
        rows_to_drop = []
        for i in range(len(df)):
            if str(df.iloc[i, 0]) in ["产品ID", "strata_id", "slope_id", "案例ID",
                                        "应用场景", "适配ID", "方案ID", "编号", "表名"]:
                rows_to_drop.append(i)
        # 保留第一个（作为表头），去掉后面的
        if len(rows_to_drop) > 1:
            df = df.drop(df.index[rows_to_drop[1:]])
            df = df.reset_index(drop=True)

        n_rows = len(df)
        n_cols = len(df.columns)

        # 质量检查
        missing_count = df.isnull().sum().sum()
        missing_cols = {col: int(df[col].isnull().sum()) for col in df.columns if df[col].isnull().sum() > 0}

        # 重复行检查
        dup_count = df.duplicated().sum()

        print(f"   行数: {n_rows}, 列数: {n_cols}")
        print(f"   缺失值总数: {missing_count}")
        if missing_cols:
            for col, cnt in missing_cols.items():
                print(f"     - {col}: {cnt} 缺失")
        print(f"   完全重复行: {dup_count}")

        quality_report[sheet_name] = {
            "rows": n_rows,
            "cols": n_cols,
            "missing_total": missing_count,
            "missing_by_col": missing_cols,
            "duplicates": dup_count,
        }

        cleaned[sheet_name] = df

    return cleaned, quality_report


def clean_products(df):
    """专项清洗：产品性能库"""
    print("\n🔧 清洗产品性能库...")

    # 列重命名
    col_map = {
        "产品ID": "product_id",
        "厂家/品牌": "brand",
        "型号/规格": "model_spec",
        "ASTM类型/建议等级": "astm_type_grade",
        "厚度_mm": "thickness_mm_raw",
        "单位面积质量_kg_m2": "unit_weight_kg_m2_raw",
        "抗拉强度_MPa": "tensile_strength_raw",
        "抗冲击/穿刺/磨耗指标": "impact_puncture_raw",
        "抗压强度_MPa": "compressive_strength_mpa",
        "抗折强度_MPa": "flexural_strength_mpa",
        "抗冻/耐久性": "freeze_thaw_raw",
        "不透水性/防渗": "impermeability_raw",
        "硬化厚度_mm": "hardened_thickness_raw",
        "适宜优先场景": "priority_scenarios",
    }
    df = df.rename(columns=col_map)

    # 提取厚度数值范围
    thickness_vals = df["thickness_mm_raw"].apply(extract_numeric_range)
    df["thickness_mm"] = thickness_vals.apply(lambda x: x[2])  # mean
    df["thickness_mm_min"] = thickness_vals.apply(lambda x: x[0])
    df["thickness_mm_max"] = thickness_vals.apply(lambda x: x[1])

    # 提取单位面积质量
    weight_vals = df["unit_weight_kg_m2_raw"].apply(extract_numeric_range)
    df["unit_weight_kg_m2"] = weight_vals.apply(lambda x: x[2])
    df["unit_weight_min"] = weight_vals.apply(lambda x: x[0])
    df["unit_weight_max"] = weight_vals.apply(lambda x: x[1])

    # 提取抗拉强度
    tensile_vals = df["tensile_strength_raw"].apply(extract_numeric_range)
    df["tensile_strength_mpa"] = tensile_vals.apply(lambda x: x[2])

    # 提取硬化厚度
    hardened_vals = df["hardened_thickness_raw"].apply(extract_numeric_range)
    df["hardened_thickness_min"] = hardened_vals.apply(lambda x: x[0] if x[0] is not None else x[2])

    # 转换数值列
    for col in ["compressive_strength_mpa", "flexural_strength_mpa"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # 保留需要的列
    keep_cols = [
        "product_id", "brand", "model_spec", "astm_type_grade",
        "thickness_mm", "thickness_mm_min", "thickness_mm_max",
        "unit_weight_kg_m2", "unit_weight_min", "unit_weight_max",
        "tensile_strength_mpa", "tensile_strength_raw",
        "impact_puncture_raw",
        "compressive_strength_mpa", "flexural_strength_mpa",
        "freeze_thaw_raw", "impermeability_raw",
        "hardened_thickness_raw", "hardened_thickness_min",
        "priority_scenarios"
    ]
    df = df[keep_cols]

    print(f"   ✅ 产品性能库清洗完成，保留 {len(df)} 条记录")
    return df


def clean_geology(df):
    """专项清洗：地质工程条件库"""
    print("\n🔧 清洗地质工程条件库...")

    col_map = {
        "strata_id": "strata_id",
        "地层/基质": "strata_name",
        "典型岩性/描述": "lithology_desc",
        "揭露厚度或分布": "exposure_thickness",
        "水敏性": "water_sensitivity",
        "工程特性": "engineering_props",
        "主控风险": "primary_risk",
        "适宜防护方向": "suitable_protection",
        "水泥毯适用性": "cc_applicability",
    }
    df = df.rename(columns=col_map)

    # 标准化地层名称
    df["strata_name_std"] = df["strata_name"].apply(standardize_strata_name)

    keep_cols = [
        "strata_id", "strata_name", "strata_name_std",
        "lithology_desc", "exposure_thickness", "water_sensitivity",
        "engineering_props", "primary_risk", "suitable_protection",
        "cc_applicability"
    ]
    df = df[keep_cols]

    print(f"   ✅ 地质工程条件库清洗完成，保留 {len(df)} 条记录")
    return df


def clean_slope(df):
    """专项清洗：边坡工点风险库"""
    print("\n🔧 清洗边坡工点风险库...")

    col_map = {
        "slope_id": "slope_id",
        "合同段": "contract_section",
        "里程": "mileage",
        "侧别": "side",
        "工点类型": "slope_type",
        "最大坡高_m": "max_height_m",
        "坡率/平台组合": "slope_platform_combo",
        "地层组合": "strata_combo",
        "水文边界": "hydro_boundary",
        "主控风险": "primary_risk",
        "初步防护需求": "preliminary_protection",
    }
    df = df.rename(columns=col_map)
    keep_cols = list(col_map.values())
    df = df[keep_cols]

    print(f"   ✅ 边坡工点风险库清洗完成，保留 {len(df)} 条记录")
    return df


def clean_cases(df):
    """专项清洗：案例库"""
    print("\n🔧 清洗案例库...")

    col_map = {
        "案例ID": "case_id",
        "工程案例": "case_name",
        "国家/地区": "country_region",
        "年份": "year",
        "一级场景": "scene_level1",
        "二级场景": "scene_level2",
        "主要工程问题": "main_eng_problem",
        "坡度/地形": "slope_terrain",
        "岩土体/基底": "geo_base",
        "水文/降雨条件": "hydro_rainfall",
        "产品/规格": "product_spec",
        "面积/规模": "area_scale",
        "铺设方式": "install_method",
        "锚固/节点": "anchor_detail",
        "取得效果": "achieved_effect",
        "适配启示": "adaptation_insight",
        "风险控制": "risk_control",
        "建议性能等级": "recommended_grade",
    }
    df = df.rename(columns=col_map)
    keep_cols = list(col_map.values())
    df = df[keep_cols]

    print(f"   ✅ 案例库清洗完成，保留 {len(df)} 条记录")
    return df


def clean_scenario(df):
    """专项清洗：场景需求矩阵"""
    print("\n🔧 清洗场景需求矩阵...")

    col_map = {
        "应用场景": "app_scenario",
        "典型工程条件": "typical_eng_cond",
        "主要控制荷载/作用": "main_load_action",
        "关键性能指标": "key_performance",
        "推荐厚度/等级": "recommended_thickness_grade",
        "自重控制": "weight_control",
        "施工控制要点": "construction_points",
        "不适用边界": "not_applicable_boundary",
    }
    df = df.rename(columns=col_map)
    keep_cols = list(col_map.values())
    df = df[keep_cols]

    print(f"   ✅ 场景需求矩阵清洗完成，保留 {len(df)} 条记录")
    return df


def clean_adaptation(df):
    """专项清洗：适配矩阵"""
    print("\n🔧 清洗产品地质案例适配矩阵...")

    col_map = {
        "适配ID": "adaptation_id",
        "地层/基质": "strata_name",
        "水敏性": "water_sensitivity",
        "典型风险": "typical_risk",
        "推荐场景": "recommended_scene",
        "推荐产品等级": "recommended_grade",
        "推荐厚度_mm": "recommended_thickness_mm",
        "优先性能指标": "priority_performance",
        "案例证据": "case_evidence",
        "必须配套措施": "required_measures",
        "适配结论": "adaptation_conclusion",
        "需复核参数": "params_to_review",
    }
    df = df.rename(columns=col_map)
    keep_cols = list(col_map.values())
    df = df[keep_cols]

    print(f"   ✅ 适配矩阵清洗完成，保留 {len(df)} 条记录")
    return df


def clean_scoring(df):
    """专项清洗：评分模板"""
    print("\n🔧 清洗评分模板...")

    col_map = {
        "方案ID": "scheme_id",
        "产品ID": "product_id",
        "产品/规格": "product_spec",
        "地层/基质": "strata_name",
        "应用场景": "app_scenario",
        "水力/冲刷(1-5)": "score_hydro_erosion",
        "力学/强度(1-5)": "score_mech_strength",
        "防渗/耐久(1-5)": "score_impermeability_durability",
        "施工/锚固(1-5)": "score_construction_anchor",
        "经济/自重(1-5)": "score_economy_weight",
        "综合适配分": "composite_score",
        "门槛项结论": "threshold_conclusion",
        "备注": "remarks",
    }
    df = df.rename(columns=col_map)
    keep_cols = list(col_map.values())
    df = df[keep_cols]

    # 确保数值列为数值类型
    for col in ["score_hydro_erosion", "score_mech_strength",
                "score_impermeability_durability", "score_construction_anchor",
                "score_economy_weight", "composite_score"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    print(f"   ✅ 评分模板清洗完成，保留 {len(df)} 条记录")
    return df


def clean_references(df):
    """专项清洗：资料来源"""
    print("\n🔧 清洗资料来源与文献...")

    col_map = {
        "编号": "ref_id",
        "类型": "ref_type",
        "文献/资料": "title",
        "用于本文的内容": "usage_in_doc",
        "链接/来源": "link_source",
        "核实状态": "verify_status",
    }
    df = df.rename(columns=col_map)
    keep_cols = list(col_map.values())
    df = df[keep_cols]

    print(f"   ✅ 资料来源清洗完成，保留 {len(df)} 条记录")
    return df


def clean_field_dictionary(df):
    """专项清洗：字段字典"""
    print("\n🔧 清洗字段字典...")

    col_map = {
        "表名": "table_name",
        "主键": "primary_key",
        "用途": "usage_desc",
        "可关联字段": "linkable_fields",
    }
    df = df.rename(columns=col_map)
    keep_cols = list(col_map.values())
    df = df[keep_cols]

    print(f"   ✅ 字段字典清洗完成，保留 {len(df)} 条记录")
    return df


def import_field_mapping():
    """将中英文字段名映射导入数据库"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM field_mapping")
    for table_en, fields in FIELD_MAPPING.items():
        for field_en, field_zh, data_type in fields:
            cursor.execute(
                "INSERT INTO field_mapping (table_en, field_en, field_zh, data_type) VALUES (?, ?, ?, ?)",
                (table_en, field_en, field_zh, data_type)
            )

    conn.commit()
    conn.close()
    print("✅ 字段名映射表已导入。")


def get_field_mapping_dict():
    """获取表级字段映射字典，用于前端显示"""
    mapping = {}
    for table_en, fields in FIELD_MAPPING.items():
        mapping[table_en] = {f[0]: f[1] for f in fields}
    return mapping


# ============================================================
# 通用列名清洗与 SQL 安全转义函数
# 用于 Excel 导入等场景，防止 SQL 注入和建表/插入报错
# ============================================================

def clean_column_names(columns):
    """
    清洗 DataFrame 列名，处理以下问题：
      1. 去除前后空格、换行符、制表符
      2. 删除 Unnamed 列（pandas 自动生成的无名列）
      3. 空字段名自动命名为 col_1、col_2 等
      4. 删除特殊符号：空格、括号、斜杠、百分号、中文标点等
      5. 处理重复字段名：name、name_2、name_3 等
      6. 返回清洗后的列名列表和需要删除的列索引

    参数:
        columns: 原始列名列表（如 df.columns）
    返回:
        (cleaned_names, drop_indices)
        - cleaned_names: list[str]，清洗后的列名
        - drop_indices: list[int]，需要从 DataFrame 中删除的全空列索引
    """
    import re

    cleaned = []
    drop_indices = []

    for i, col in enumerate(columns):
        # 转为字符串，去除前后空白
        name = str(col).strip()
        # 去除换行符、制表符
        name = name.replace("\n", "").replace("\r", "").replace("\t", "").strip()

        # 检测 Unnamed 列（pandas 自动命名）
        if name.startswith("Unnamed:") or name == "" or name.lower() == "nan":
            drop_indices.append(i)
            cleaned.append(None)  # 临时占位
            continue

        # 删除特殊符号（保留字母、数字、中文、下划线、连字符）
        # 替换常见中文标点和特殊符号为下划线
        name = re.sub(r'[\s\(\)（）\[\]【】\{\}／/\\%％&＋+＝=：:；;。，,．.？?！!＠@＃#＄$＾^＊*～~`\'\"\|]+', '_', name)
        # 去除首尾下划线（单个字符情况除外）
        if len(name) > 1:
            name = name.strip('_')
        # 去除连续下划线
        name = re.sub(r'_+', '_', name)

        if name == "":
            name = f"col_{i + 1}"

        cleaned.append(name)

    # ── 处理重复列名 ──
    seen = {}
    final_names = []
    for i, name in enumerate(cleaned):
        if i in drop_indices:
            final_names.append(None)
            continue
        if name in seen:
            seen[name] += 1
            final_names.append(f"{name}_{seen[name]}")
        else:
            seen[name] = 0
            final_names.append(name)

    return final_names, drop_indices


def quote_identifier(name):
    """
    对 SQL 标识符（表名、字段名）进行安全引用
    用双引号包裹，内部双引号转义为两个双引号
    例如: my"table → "my""table"

    参数:
        name: 原始标识符
    返回:
        安全引用的标识符字符串
    """
    if name is None:
        return '""'
    # 转为字符串
    s = str(name).strip()
    # 内部双引号转义
    s = s.replace('"', '""')
    return f'"{s}"'


def clean_and_validate_dataframe(df, sheet_name=""):
    """
    清洗 DataFrame：删除全空行、全空列、无效列
    用于导入前预处理

    参数:
        df: pandas DataFrame
        sheet_name: Sheet 名称（用于日志）
    返回:
        (cleaned_df, warnings)
        - cleaned_df: 清洗后的 DataFrame
        - warnings: list[str]，清洗过程中的警告信息
    """
    if df is None:
        return None, ["DataFrame 为空"]

    warnings = []
    original_shape = df.shape

    # 1. 清洗列名
    old_columns = list(df.columns)
    new_columns, drop_indices = clean_column_names(old_columns)

    # 删除 Unnamed/空列
    if drop_indices:
        warned_cols = [old_columns[i] for i in drop_indices if i < len(old_columns)]
        warnings.append(f"[{sheet_name}] 删除无效列: {warned_cols}")
        df = df.drop(columns=[old_columns[i] for i in drop_indices if i < len(old_columns)], errors='ignore')
        # 同步 new_columns（去除 None）
        new_valid = [c for i, c in enumerate(new_columns) if i not in drop_indices]
    else:
        new_valid = new_columns

    # 应用清洗后的列名
    df.columns = new_valid

    # 2. 删除全空行
    before_rows = len(df)
    df = df.dropna(how='all')
    df = df.reset_index(drop=True)
    if len(df) < before_rows:
        warnings.append(f"[{sheet_name}] 删除全空行: {before_rows - len(df)} 行")

    # 3. 删除全空列
    before_cols = len(df.columns)
    df = df.dropna(axis=1, how='all')
    if len(df.columns) < before_cols:
        warnings.append(f"[{sheet_name}] 删除全空列: {before_cols - len(df.columns)} 列")

    # 4. 最终检查
    if len(df) == 0:
        warnings.append(f"[{sheet_name}] 清洗后无有效数据")

    if len(df.columns) == 0:
        warnings.append(f"[{sheet_name}] 清洗后无有效列")

    return df, warnings


def safe_create_table_sql(conn, table_name, df):
    """
    安全创建 SQLite 表的 SQL 并执行
    - 避免空字段列表
    - 避免末尾多余逗号
    - 所有字段名用双引号包裹
    - 使用 IF NOT EXISTS

    参数:
        conn: SQLite 连接
        table_name: 表名
        df: 包含数据的 DataFrame（用于推断列）
    返回:
        (success, message)
    """
    if df is None or len(df.columns) == 0:
        return False, f"❌ 无法创建表 {table_name}：DataFrame 列为空"

    columns = list(df.columns)
    if len(columns) == 0:
        return False, f"❌ 无法创建表 {table_name}：无可用的列"

    # 构建字段定义
    col_defs = []
    for col in columns:
        quoted_col = quote_identifier(col)
        # 根据列名和数据类型推断 SQLite 类型
        col_lower = col.lower()
        if any(kw in col_lower for kw in ['id', '编号', '序号']):
            col_type = 'TEXT'
        elif any(kw in col_lower for kw in ['厚度', '强度', '重量', '质量', '面积', '密度',
                                               'mm', 'mpa', 'kg', 'score', '评分', '分']):
            col_type = 'REAL'
        elif any(kw in col_lower for kw in ['数量', '数量', '次数', '年份', 'year']):
            col_type = 'INTEGER'
        else:
            col_type = 'TEXT'
        col_defs.append(f"{quoted_col} {col_type}")

    # 拼接字段列表 — 这里不会出现空列表或末尾多余逗号
    col_defs_str = ",\n            ".join(col_defs)

    quoted_table = quote_identifier(table_name)
    sql = f"CREATE TABLE IF NOT EXISTS {quoted_table} (\n            {col_defs_str}\n        )"

    try:
        conn.execute(sql)
        conn.commit()
        return True, f"✅ 表 {table_name} 创建成功（{len(columns)} 个字段）"
    except Exception as e:
        return False, f"❌ 创建表 {table_name} 失败: {e}\nSQL: {sql[:500]}"


def safe_insert_to_table(conn, table_name, df, use_replace=True):
    """
    安全插入数据到 SQLite 表
    - 空 DataFrame 跳过
    - 空字段保护
    - 所有标识符用双引号包裹
    - 使用事务保护

    参数:
        conn: SQLite 连接
        table_name: 表名
        df: 数据 DataFrame
        use_replace: 使用 INSERT OR REPLACE（默认）还是 INSERT
    返回:
        (success_count, fail_count, errors)
    """
    if df is None or len(df) == 0:
        return 0, 0, ["DataFrame 为空，跳过插入"]

    columns = list(df.columns)
    if len(columns) == 0:
        return 0, 0, ["无可用的列，跳过插入"]

    quoted_table = quote_identifier(table_name)
    quoted_cols = [quote_identifier(c) for c in columns]
    col_list = ", ".join(quoted_cols)
    placeholders = ", ".join(["?"] * len(columns))

    insert_cmd = "INSERT OR REPLACE" if use_replace else "INSERT"
    sql = f"{insert_cmd} INTO {quoted_table} ({col_list}) VALUES ({placeholders})"

    success = 0
    fail = 0
    errors = []

    for idx, row in df.iterrows():
        # 跳过全空行
        if row.isna().all():
            continue

        values = []
        for col in columns:
            val = row[col]
            # 处理 numpy/pandas 类型
            if pd.isna(val):
                val = None
            elif isinstance(val, (np.integer,)):
                val = int(val)
            elif isinstance(val, (np.floating,)):
                val = float(val)
            elif isinstance(val, (np.bool_,)):
                val = bool(val)
            values.append(val)

        # ⚠️ 再次检查：如果所有值都是 None，跳过该行
        if all(v is None for v in values):
            continue

        try:
            conn.execute(sql, values)
            success += 1
        except Exception as e:
            fail += 1
            errors.append(f"行 {idx}: {str(e)[:200]}")

    return success, fail, errors


if __name__ == "__main__":
    # 测试：读取并清洗所有 sheet
    cleaned, report = load_and_clean_all_sheets()
    for name, info in report.items():
        print(f"\n{name}: {info}")

    # 测试列名清洗
    print("\n--- 测试 clean_column_names ---")
    test_cols = ["产品ID", " 抗拉强度 (MPa) ", "", "Unnamed: 1", "产品ID", "抗压强度/MPa"]
    cleaned, drops = clean_column_names(test_cols)
    print(f"原始: {test_cols}")
    print(f"清洗后: {cleaned}")
    print(f"需删除: {drops}")
