"""
数据库管理模块 — CRUD 操作、数据导入导出
水泥毯产品-地质-案例综合数据库与适配分析系统

说明：
  - 所有数据操作通过本模块执行，确保数据一致性和校验
  - SQLite WAL 模式开启以提高并发性能
  - 预留 PostgreSQL/MySQL 升级接口
"""

import os
import sys
import sqlite3
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Tuple, Any

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from database import get_connection, DB_PATH, create_tables
from modules.utils import get_logger, validate_record

logger = get_logger(__name__)

# ── 数据表元数据 ──

# 各数据表的中文名称和主键
TABLE_META = {
    "products": {
        "name_zh": "产品性能库",
        "pk": "product_id",
        "columns": [
            "product_id", "brand", "model_spec", "astm_type_grade",
            "thickness_mm", "thickness_mm_min", "thickness_mm_max",
            "unit_weight_kg_m2", "unit_weight_min", "unit_weight_max",
            "tensile_strength_mpa", "tensile_strength_raw",
            "impact_puncture_raw", "compressive_strength_mpa",
            "flexural_strength_mpa", "freeze_thaw_raw",
            "impermeability_raw", "hardened_thickness_raw",
            "hardened_thickness_min", "priority_scenarios"
        ],
        "dropdown_fields": {
            "astm_type_grade": ["Type I", "Type II", "Type III", "CC5", "CC8", "CC13", "CCT"],
            "brand": ["Concrete Canvas", "国产水泥毯"],
        }
    },
    "geology_conditions": {
        "name_zh": "地质工程条件库",
        "pk": "strata_id",
        "columns": [
            "strata_id", "strata_name", "strata_name_std", "lithology_desc",
            "exposure_thickness", "water_sensitivity", "engineering_props",
            "primary_risk", "suitable_protection", "cc_applicability"
        ],
        "dropdown_fields": {
            "water_sensitivity": ["低", "中", "高", "很高", "中-高", "低-中"],
        }
    },
    "slope_risk_points": {
        "name_zh": "边坡工点风险库",
        "pk": "slope_id",
        "columns": [
            "slope_id", "contract_section", "mileage", "side",
            "slope_type", "max_height_m", "slope_platform_combo",
            "strata_combo", "hydro_boundary", "primary_risk",
            "preliminary_protection"
        ],
        "dropdown_fields": {
            "side": ["左侧", "右侧", "两侧", "多处"],
        }
    },
    "engineering_cases": {
        "name_zh": "工程案例库",
        "pk": "case_id",
        "columns": [
            "case_id", "case_name", "country_region", "year",
            "scene_level1", "scene_level2", "main_eng_problem",
            "slope_terrain", "geo_base", "hydro_rainfall",
            "product_spec", "area_scale", "install_method",
            "anchor_detail", "achieved_effect", "adaptation_insight",
            "risk_control", "recommended_grade"
        ],
        "dropdown_fields": {
            "scene_level1": ["边坡防护", "排水设施", "渠道衬砌", "岸坡防护", "修复加固", "其他"],
            "country_region": ["中国", "美国", "英国", "克罗地亚", "阿联酋", "新西兰"],
        }
    },
    "scenario_requirements": {
        "name_zh": "场景需求矩阵",
        "pk": "scenario_id",
        "columns": [
            "scenario_id", "app_scenario", "typical_eng_cond",
            "main_load_action", "key_performance",
            "recommended_thickness_grade", "weight_control",
            "construction_points", "not_applicable_boundary"
        ],
    },
    "adaptation_matrix": {
        "name_zh": "产品—地质—案例适配矩阵",
        "pk": "adaptation_id",
        "columns": [
            "adaptation_id", "strata_name", "water_sensitivity",
            "typical_risk", "recommended_scene", "recommended_grade",
            "recommended_thickness_mm", "priority_performance",
            "case_evidence", "required_measures",
            "adaptation_conclusion", "params_to_review"
        ],
        "dropdown_fields": {
            "water_sensitivity": ["低", "中", "高", "很高"],
        }
    },
    "scoring_templates": {
        "name_zh": "评分模板",
        "pk": "scheme_id",
        "columns": [
            "scheme_id", "product_id", "product_spec", "strata_name",
            "app_scenario", "score_hydro_erosion", "score_mech_strength",
            "score_impermeability_durability", "score_construction_anchor",
            "score_economy_weight", "composite_score",
            "threshold_conclusion", "remarks"
        ],
    },
    "references_lib": {
        "name_zh": "资料来源与文献",
        "pk": "ref_id",
        "columns": [
            "ref_id", "ref_type", "title", "usage_in_doc",
            "link_source", "verify_status"
        ],
        "dropdown_fields": {
            "ref_type": ["标准", "产品资料/厂商", "论文/期刊", "技术报告", "规范"],
            "verify_status": ["已核实", "未核实", "待核实"],
        }
    },
}


def get_all_table_names():
    """获取所有可编辑的数据表名"""
    return list(TABLE_META.keys())


def get_table_meta(table_name):
    """获取表的元数据"""
    return TABLE_META.get(table_name, {})


def get_table_data(table_name, as_df=True):
    """
    读取整张表的数据
    返回 DataFrame（默认）或 list of dict
    """
    conn = get_connection()
    try:
        df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
        return df if as_df else df.to_dict("records")
    except Exception as e:
        logger.error(f"读取表 {table_name} 失败: {e}")
        return pd.DataFrame() if as_df else []
    finally:
        conn.close()


def get_table_count(table_name):
    """获取表记录数"""
    conn = get_connection()
    try:
        cursor = conn.execute(f"SELECT COUNT(*) FROM {table_name}")
        return cursor.fetchone()[0]
    except Exception:
        return 0
    finally:
        conn.close()


def insert_record(table_name, data_dict):
    """
    新增一条记录（带数据校验）
    返回: (success, message)
    """
    conn = get_connection()
    try:
        meta = TABLE_META.get(table_name, {})
        pk = meta.get("pk", "")

        # 数据校验
        is_valid, errors = validate_record(table_name, data_dict, conn)
        if not is_valid:
            return False, "\n".join(errors)

        # 主键不可重复
        if pk and pk in data_dict:
            cursor = conn.execute(
                f"SELECT COUNT(*) FROM {table_name} WHERE {pk} = ?",
                (data_dict[pk],)
            )
            if cursor.fetchone()[0] > 0:
                return False, f"❌ 主键「{data_dict[pk]}」已存在，请使用其他值。"

        # 构建 INSERT SQL
        columns = [c for c in meta.get("columns", []) if c in data_dict]
        placeholders = ", ".join(["?"] * len(columns))
        col_names = ", ".join(columns)
        values = [data_dict.get(c) for c in columns]

        sql = f"INSERT INTO {table_name} ({col_names}) VALUES ({placeholders})"
        conn.execute(sql, values)
        conn.commit()

        logger.info(f"新增记录: {table_name} {pk}={data_dict.get(pk, '?')}")
        return True, f"✅ 已成功新增记录到「{meta.get('name_zh', table_name)}」。"
    except Exception as e:
        logger.error(f"新增记录失败: {e}")
        return False, f"❌ 新增记录失败: {str(e)}"
    finally:
        conn.close()


def update_record(table_name, pk_value, data_dict):
    """
    修改一条记录（带数据校验）
    pk_value: 主键值，用于定位要修改的记录
    data_dict: 要修改的字段和值
    返回: (success, message)
    """
    conn = get_connection()
    try:
        meta = TABLE_META.get(table_name, {})
        pk = meta.get("pk", "")

        if not pk:
            return False, "❌ 该表未定义主键，无法修改。"

        # 检查记录是否存在
        cursor = conn.execute(
            f"SELECT COUNT(*) FROM {table_name} WHERE {pk} = ?", (pk_value,)
        )
        if cursor.fetchone()[0] == 0:
            return False, f"❌ 未找到 {pk}={pk_value} 的记录。"

        # 数据校验（排除自身）
        is_valid, errors = validate_record(
            table_name, data_dict, conn,
            is_update=True, original_id=pk_value, id_field=pk
        )
        if not is_valid:
            return False, "\n".join(errors)

        # 构建 UPDATE SQL
        set_clauses = []
        values = []
        for col in meta.get("columns", []):
            if col in data_dict:
                set_clauses.append(f"{col} = ?")
                values.append(data_dict[col])

        if not set_clauses:
            return False, "❌ 没有需要修改的字段。"

        values.append(pk_value)
        sql = f"UPDATE {table_name} SET {', '.join(set_clauses)} WHERE {pk} = ?"
        conn.execute(sql, values)
        conn.commit()

        logger.info(f"修改记录: {table_name} {pk}={pk_value}")
        return True, f"✅ 已成功修改「{meta.get('name_zh', table_name)}」中的记录 {pk_value}。"
    except Exception as e:
        logger.error(f"修改记录失败: {e}")
        return False, f"❌ 修改记录失败: {str(e)}"
    finally:
        conn.close()


def delete_record(table_name, pk_value):
    """
    删除一条记录
    返回: (success, message)
    """
    conn = get_connection()
    try:
        meta = TABLE_META.get(table_name, {})
        pk = meta.get("pk", "")

        if not pk:
            return False, "❌ 该表未定义主键，无法删除。"

        cursor = conn.execute(
            f"SELECT COUNT(*) FROM {table_name} WHERE {pk} = ?", (pk_value,)
        )
        if cursor.fetchone()[0] == 0:
            return False, f"❌ 未找到 {pk}={pk_value} 的记录。"

        conn.execute(f"DELETE FROM {table_name} WHERE {pk} = ?", (pk_value,))
        conn.commit()

        logger.info(f"删除记录: {table_name} {pk}={pk_value}")
        return True, f"✅ 已成功从「{meta.get('name_zh', table_name)}」中删除记录 {pk_value}。"
    except Exception as e:
        logger.error(f"删除记录失败: {e}")
        return False, f"❌ 删除记录失败: {str(e)}"
    finally:
        conn.close()


def get_dropdown_options(table_name, field_name):
    """
    获取下拉选项（从已有数据中提取 + 预定义值）
    返回: list of unique values
    """
    meta = TABLE_META.get(table_name, {})
    # 先从预定义值获取
    predefined = meta.get("dropdown_fields", {}).get(field_name, [])

    # 再从数据库获取已有值
    conn = get_connection()
    try:
        cursor = conn.execute(
            f"SELECT DISTINCT {field_name} FROM {table_name} WHERE {field_name} IS NOT NULL AND {field_name} != ''"
        )
        db_values = [row[0] for row in cursor.fetchall()]
    except Exception:
        db_values = []
    finally:
        conn.close()

    # 合并去重
    all_values = list(dict.fromkeys(predefined + db_values))
    return [v for v in all_values if v is not None and str(v).strip() != ""]


def bulk_insert_from_df(table_name, df):
    """
    从 DataFrame 批量插入数据
    返回: (success_count, fail_count, error_messages)
    """
    conn = get_connection()
    success = 0
    fail = 0
    errors = []

    meta = TABLE_META.get(table_name, {})
    columns = meta.get("columns", [])
    available_cols = [c for c in columns if c in df.columns]

    try:
        for idx, row in df.iterrows():
            data_dict = {c: row[c] for c in available_cols if not pd.isna(row[c])}
            # 处理 numpy 类型
            for k, v in data_dict.items():
                if isinstance(v, (np.integer,)):
                    data_dict[k] = int(v)
                elif isinstance(v, (np.floating,)):
                    data_dict[k] = float(v)
                elif isinstance(v, (np.bool_,)):
                    data_dict[k] = bool(v)

            is_valid, err_msgs = validate_record(table_name, data_dict, conn)
            if not is_valid:
                fail += 1
                errors.append(f"行 {idx}: {'; '.join(err_msgs)}")
                continue

            try:
                cols = ", ".join(data_dict.keys())
                placeholders = ", ".join(["?"] * len(data_dict))
                sql = f"INSERT OR REPLACE INTO {table_name} ({cols}) VALUES ({placeholders})"
                conn.execute(sql, list(data_dict.values()))
                success += 1
            except Exception as e:
                fail += 1
                errors.append(f"行 {idx}: {str(e)}")

        conn.commit()
        logger.info(f"批量导入 {table_name}: 成功 {success}, 失败 {fail}")
    except Exception as e:
        logger.error(f"批量导入失败: {e}")
        return success, fail + 1, [str(e)]
    finally:
        conn.close()

    return success, fail, errors


def get_primary_key_values(table_name):
    """获取表的所有主键值（用于下拉选择）"""
    meta = TABLE_META.get(table_name, {})
    pk = meta.get("pk", "")
    if not pk:
        return []

    conn = get_connection()
    try:
        cursor = conn.execute(f"SELECT {pk} FROM {table_name} ORDER BY {pk}")
        return [row[0] for row in cursor.fetchall()]
    except Exception:
        return []
    finally:
        conn.close()


def get_databases_stats():
    """获取数据库所有表的统计信息"""
    conn = get_connection()
    stats = {}
    try:
        for table_name, meta in TABLE_META.items():
            cursor = conn.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            stats[table_name] = {
                "name_zh": meta["name_zh"],
                "count": count,
                "pk": meta["pk"],
            }
    finally:
        conn.close()
    return stats


# ── 数据库备份与恢复 ──

def backup_database(backup_path=None):
    """
    备份 SQLite 数据库
    返回: (success, message, backup_path)
    """
    import shutil
    if backup_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = Path(__file__).parent.parent / "outputs" / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_path = backup_dir / f"cement_blanket_backup_{timestamp}.db"

    try:
        shutil.copy2(DB_PATH, backup_path)
        logger.info(f"数据库已备份到: {backup_path}")
        return True, f"✅ 数据库已备份到: {backup_path}", str(backup_path)
    except Exception as e:
        logger.error(f"数据库备份失败: {e}")
        return False, f"❌ 备份失败: {e}", str(backup_path)


def get_db_info():
    """获取数据库文件信息（大小、修改时间等）"""
    import time
    from modules.utils import get_file_age_text

    path = Path(DB_PATH)
    if not path.exists():
        return {"状态": "数据库未初始化", "路径": str(DB_PATH)}

    size_bytes = path.stat().st_size
    if size_bytes > 1024 * 1024:
        size_str = f"{size_bytes / (1024 * 1024):.1f} MB"
    else:
        size_str = f"{size_bytes / 1024:.0f} KB"

    return {
        "路径": str(DB_PATH),
        "大小": size_str,
        "最后修改": get_file_age_text(path),
        "类型": "SQLite",
    }


if __name__ == "__main__":
    # 测试
    from database import create_tables
    create_tables()
    stats = get_databases_stats()
    for t, info in stats.items():
        print(f"  {info['name_zh']}: {info['count']} 条")
