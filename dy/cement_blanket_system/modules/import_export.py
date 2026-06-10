"""
导入导出模块 — Excel 批量导入、数据库导出 Excel
水泥毯产品-地质-案例综合数据库与适配分析系统
"""

import os
import sys
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
from io import BytesIO
from typing import Tuple, List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from database import get_connection
from modules.db import TABLE_META, bulk_insert_from_df, get_table_data
from modules.utils import get_logger, ensure_dir

logger = get_logger(__name__)

# ── Excel 导入 ──

# Excel Sheet 名称到数据库表的映射
SHEET_TABLE_MAP = {
    "01_产品性能库": "products",
    "02_地质工程条件库": "geology_conditions",
    "03_边坡工点风险库": "slope_risk_points",
    "04_案例库_标准化": "engineering_cases",
    "05_场景需求矩阵": "scenario_requirements",
    "06_产品地质案例适配矩阵": "adaptation_matrix",
    "07_评分模板": "scoring_templates",
    "08_资料来源与文献": "references_lib",
}


def import_excel_to_db(excel_path, sheet_table_map=None):
    """
    从 Excel 文件导入数据到数据库
    参数:
        excel_path: Excel 文件路径
        sheet_table_map: Sheet 名称到数据库表的映射（默认使用内置映射）
    返回:
        (total_success, total_fail, report_dict)
    """
    if sheet_table_map is None:
        sheet_table_map = SHEET_TABLE_MAP

    if not os.path.exists(excel_path):
        return 0, 0, {"error": f"❌ Excel 文件不存在: {excel_path}"}

    logger.info(f"开始从 Excel 导入数据: {excel_path}")

    total_success = 0
    total_fail = 0
    report = {}

    try:
        # 读取 Excel 中实际存在的 sheet
        xl = pd.ExcelFile(excel_path)
        available_sheets = xl.sheet_names

        for sheet_name, table_name in sheet_table_map.items():
            if sheet_name not in available_sheets:
                report[sheet_name] = {"状态": "Sheet 不存在，已跳过"}
                continue

            meta = TABLE_META.get(table_name, {})
            name_zh = meta.get("name_zh", table_name)

            try:
                df = pd.read_excel(excel_path, sheet_name=sheet_name)

                # 跳过空表
                if len(df) == 0:
                    report[sheet_name] = {
                        "表名": name_zh,
                        "状态": "空表，已跳过",
                        "成功": 0, "失败": 0
                    }
                    continue

                # 清洗列名：去除多余空格
                df.columns = [str(c).strip() for c in df.columns]

                # 跳过可能的重复表头行
                pk = meta.get("pk", "")
                if pk and pk in df.columns:
                    first_val = str(df.iloc[0][pk]) if len(df) > 0 else ""
                    if first_val == pk or first_val == "nan":
                        df = df.iloc[1:].reset_index(drop=True)

                # 批量导入
                success, fail, errors = bulk_insert_from_df(table_name, df)

                total_success += success
                total_fail += fail

                report[sheet_name] = {
                    "表名": name_zh,
                    "状态": "✅ 导入完成" if fail == 0 else "⚠️ 部分导入",
                    "成功": success,
                    "失败": fail,
                    "总计": len(df),
                }
                if errors:
                    report[sheet_name]["错误"] = errors[:5]  # 只保留前5条

            except Exception as e:
                logger.error(f"导入 {sheet_name} 失败: {e}")
                report[sheet_name] = {
                    "表名": name_zh,
                    "状态": f"❌ 导入失败: {str(e)}",
                    "成功": 0, "失败": 0
                }
                total_fail += 1

        logger.info(f"Excel 导入完成: 成功 {total_success}, 失败 {total_fail}")

    except Exception as e:
        logger.error(f"读取 Excel 文件失败: {e}")
        return total_success, total_fail, {"error": f"❌ 读取 Excel 文件失败: {str(e)}"}

    return total_success, total_fail, report


def import_single_table_from_excel(excel_file, sheet_name, table_name):
    """
    从上传的文件导入单个表（用于 Streamlit file_uploader）
    参数:
        excel_file: Streamlit UploadedFile 对象
        sheet_name: Sheet 名称
        table_name: 目标数据库表名
    返回:
        (success, fail, errors)
    """
    try:
        df = pd.read_excel(excel_file, sheet_name=sheet_name)
    except Exception as e:
        return 0, 0, [f"读取 Excel 失败: {str(e)}"]

    if len(df) == 0:
        return 0, 0, ["Excel 为空"]

    # 列名清洗
    df.columns = [str(c).strip() for c in df.columns]
    meta = TABLE_META.get(table_name, {})

    # 跳过可能的重复表头
    pk = meta.get("pk", "")
    if pk and pk in df.columns:
        first_val = str(df.iloc[0][pk]) if len(df) > 0 else ""
        if first_val == pk or first_val == "nan":
            df = df.iloc[1:].reset_index(drop=True)

    return bulk_insert_from_df(table_name, df)


# ── 数据库导出 Excel ──

def export_db_to_excel(output_path=None, tables=None):
    """
    将数据库导出为 Excel 文件（多 Sheet）
    参数:
        output_path: 输出文件路径（可选）
        tables: 要导出的表名列表（默认全部）
    返回:
        (success, message, file_path_or_bytes)
    """
    if tables is None:
        tables = list(TABLE_META.keys())

    export_tables = [(t, TABLE_META[t]["name_zh"]) for t in tables if t in TABLE_META]

    if output_path is not None:
        # 导出到文件
        ensure_dir(os.path.dirname(output_path))
        with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
            for table_name, name_zh in export_tables:
                df = get_table_data(table_name)
                if len(df) > 0:
                    sheet_name = name_zh[:31]  # Excel Sheet 名最长31字符
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
        logger.info(f"数据库已导出到: {output_path}")
        return True, f"✅ 已导出 {len(export_tables)} 个表到 {output_path}", output_path
    else:
        # 导出到内存（用于下载）
        output = BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            for table_name, name_zh in export_tables:
                df = get_table_data(table_name)
                if len(df) > 0:
                    sheet_name = name_zh[:31]
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
        output.seek(0)
        logger.info(f"数据库已导出到内存，{len(export_tables)} 个表")
        return True, f"✅ 已导出 {len(export_tables)} 个表", output.getvalue()


def export_single_table_to_excel(table_name):
    """
    导出单个表为 Excel bytes（用于 Streamlit download_button）
    返回: BytesIO 对象或 None
    """
    df = get_table_data(table_name)
    if len(df) == 0:
        return None

    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        meta = TABLE_META.get(table_name, {})
        sheet_name = meta.get("name_zh", table_name)[:31]
        df.to_excel(writer, sheet_name=sheet_name, index=False)
    output.seek(0)
    return output.getvalue()


def export_single_table_to_csv(table_name):
    """
    导出单个表为 CSV bytes
    返回: bytes 或 None
    """
    df = get_table_data(table_name)
    if len(df) == 0:
        return None
    return df.to_csv(index=False).encode("utf-8-sig")


# ── 获取可导入的表列表 ──

def get_importable_tables():
    """获取可导入的表及其对应 Sheet 名称"""
    return [(sheet, table) for sheet, table in SHEET_TABLE_MAP.items()]


def get_table_info_for_display():
    """获取表信息用于前端展示"""
    info = []
    for table_name, meta in TABLE_META.items():
        sheet_name = None
        for s, t in SHEET_TABLE_MAP.items():
            if t == table_name:
                sheet_name = s
                break

        conn = get_connection()
        cursor = conn.execute(f"SELECT COUNT(*) FROM {table_name}")
        count = cursor.fetchone()[0]
        conn.close()

        info.append({
            "数据库表名": table_name,
            "中文名称": meta["name_zh"],
            "主键": meta["pk"],
            "记录数": count,
            "Excel Sheet": sheet_name or "—",
        })
    return info


if __name__ == "__main__":
    # 测试导出
    success, msg, data = export_db_to_excel()
    print(msg)
