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
from data_cleaning import (
    clean_column_names, quote_identifier,
    clean_and_validate_dataframe, safe_create_table_sql,
    safe_insert_to_table,
)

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


def _map_columns_to_db_table(df_clean, table_name):
    """
    将清洗后的 DataFrame 列名（可能是中文）映射到数据库表的实际列名（英文）

    映射来源：
      1. data_cleaning.py::FIELD_MAPPING — 各表的中→英字段映射
      2. modules.db::TABLE_META — 表的有效列名列表

    参数:
        df_clean: 清洗后的 DataFrame
        table_name: 目标数据库表名
    返回:
        (df_mapped, mapping_report)
        - df_mapped: 列名已映射的 DataFrame（只保留能映射到DB列的字段）
        - mapping_report: dict — {"mapped": {...}, "unmapped": [...], "dropped": [...]}
    """
    meta = TABLE_META.get(table_name, {})
    db_columns = meta.get("columns", [])

    # ── 如果目标表不在 TABLE_META 中（新表/自定义表），直接使用清洗后的列名 ──
    if not db_columns:
        df_cols = list(df_clean.columns)
        report = {
            "mapped": {c: c for c in df_cols},
            "unmapped": [],
            "dropped": [],
            "final_columns": df_cols,
        }
        logger.info(f"表 {table_name} 不在 TABLE_META 中，使用全部 {len(df_cols)} 个清洗后列名")
        return df_clean.copy(), report

    # 尝试加载中→英字段映射
    zh_to_en = {}
    try:
        from data_cleaning import FIELD_MAPPING
        if table_name in FIELD_MAPPING:
            for en_name, zh_name, dtype in FIELD_MAPPING[table_name]:
                # 对中文名也做清洗（去掉特殊符号）以匹配清洗后的列名
                import re
                zh_cleaned = zh_name.strip()
                zh_cleaned = re.sub(r'[\s\(\)（）\[\]【】\{\}／/\\%％&＋+＝=：:；;。，,．.？?！!＠@＃#＄$＾^＊*～~`\'\"\|]+', '_', zh_cleaned)
                if len(zh_cleaned) > 1:
                    zh_cleaned = zh_cleaned.strip('_')
                zh_cleaned = re.sub(r'_+', '_', zh_cleaned)
                zh_to_en[zh_cleaned] = en_name
    except ImportError:
        pass

    # 同时尝试英文名精确匹配（清洗后可能正好是英文）
    df_cols = list(df_clean.columns)
    rename_map = {}
    unmapped = []
    mapped = {}

    for col in df_cols:
        if col in db_columns:
            # 已经是有效的DB列名
            mapped[col] = col
            continue
        if col in zh_to_en:
            en_name = zh_to_en[col]
            if en_name in db_columns:
                rename_map[col] = en_name
                mapped[col] = en_name
                continue
        # 无法映射
        unmapped.append(col)

    # ── 关键修复：如果所有列都无法映射，不丢弃 ──
    if not mapped and unmapped:
        logger.warning(
            f"表 {table_name} 所有 {len(unmapped)} 列都无法映射到DB字段，"
            f"将直接使用清洗后列名导入"
        )
        df_cols_final = list(df_clean.columns)
        report = {
            "mapped": {c: c for c in df_cols_final},
            "unmapped": [],
            "dropped": [],
            "final_columns": df_cols_final,
            "warning": f"所有列都无法映射到 {table_name} 的已知字段，已使用清洗后列名直接导入",
        }
        return df_clean.copy(), report

    # 应用重命名
    if rename_map:
        df_mapped = df_clean.rename(columns=rename_map)
        logger.info(f"字段名映射: {rename_map}")
    else:
        df_mapped = df_clean

    # 保留 DB 中存在的列 或 无法映射但原始列
    keep_cols = [c for c in df_mapped.columns if c in db_columns]
    dropped = [c for c in df_mapped.columns if c not in keep_cols]

    # ── 回退保护：如果 keep_cols 为空，保留所有清洗后列名 ──
    if not keep_cols:
        keep_cols = list(df_clean.columns)
        dropped = []
        df_mapped = df_clean.copy()
        logger.warning(f"映射后无保留列，回退到使用全部 {len(keep_cols)} 个清洗后列名")

    df_mapped = df_mapped[keep_cols]

    report = {
        "mapped": mapped,
        "unmapped": unmapped,
        "dropped": dropped,
        "final_columns": keep_cols,
    }

    return df_mapped, report


def import_single_table_from_excel(excel_file, sheet_name, table_name,
                                    import_mode="append"):
    """
    从上传的文件导入单个表（用于 Streamlit file_uploader）— 安全导入模式

    参数:
        excel_file: Streamlit UploadedFile 对象 或 文件路径
        sheet_name: Sheet 名称
        table_name: 目标数据库表名
        import_mode: "append"（追加）| "replace"（覆盖）| "new_table"（新建表）
    返回:
        (success, fail, errors, result_info)
        result_info 包含: {"preview": df_head, "fields_before": [...], "fields_after": [...],
                           "fields_mapped": [...], "mapping_report": {...}, ...}
    """
    from datetime import datetime
    import tempfile

    result_info = {
        "preview": None,
        "fields_before": [],
        "fields_after": [],
        "fields_mapped": [],
        "sheet": sheet_name,
        "table": table_name,
        "cleaned_rows": 0,
        "dropped_cols": [],
        "warnings": [],
        "backup_path": "",
        "mapping_report": {},
    }

    # ── 1. 备份数据库 ──
    from modules.db import backup_database
    backup_ok, backup_msg, backup_path = backup_database()
    if backup_ok:
        result_info["backup_path"] = str(backup_path)
        logger.info(f"导入前备份: {backup_path}")
    else:
        logger.warning(f"备份失败: {backup_msg}")

    # ── 2. 读取文件 ──
    try:
        if isinstance(excel_file, str):
            # 文件路径
            if excel_file.lower().endswith('.csv'):
                df = pd.read_csv(excel_file)
            else:
                df = pd.read_excel(excel_file, sheet_name=sheet_name)
        else:
            # Streamlit UploadedFile（需重置指针）
            filename = getattr(excel_file, 'name', '')
            if filename.lower().endswith('.csv'):
                df = pd.read_csv(excel_file)
            else:
                excel_file.seek(0)  # 重置文件指针，防止重复读取失败
                df = pd.read_excel(excel_file, sheet_name=sheet_name)
    except Exception as e:
        return 0, 0, [f"读取文件失败: {str(e)}"], result_info

    if len(df) == 0:
        return 0, 0, ["文件为空（0 行数据）"], result_info

    original_shape = df.shape
    result_info["fields_before"] = list(df.columns)

    # ── 3. 列名和数据清洗 ──
    df_clean, clean_warnings = clean_and_validate_dataframe(df, sheet_name)
    result_info["warnings"] = clean_warnings
    result_info["fields_after"] = list(df_clean.columns) if len(df_clean.columns) > 0 else []

    if clean_warnings:
        logger.info(f"数据清洗警告: {'; '.join(clean_warnings)}")

    if len(df_clean) == 0 or len(df_clean.columns) == 0:
        msg = f"清洗后无有效数据（原始 {original_shape[0]} 行 × {original_shape[1]} 列"
        return 0, 0, [msg], result_info

    result_info["cleaned_rows"] = len(df_clean)
    result_info["dropped_cols"] = [
        c for c in result_info["fields_before"] if c not in result_info["fields_after"]
    ]

    # ── 3.5 字段名映射：中文列名 → 数据库英文列名 ──
    df_mapped, mapping_report = _map_columns_to_db_table(df_clean, table_name)
    result_info["mapping_report"] = mapping_report
    result_info["fields_mapped"] = mapping_report.get("final_columns", list(df_mapped.columns))
    result_info["fields_unmapped"] = mapping_report.get("unmapped", [])

    if len(df_mapped.columns) == 0:
        msg = (
            f"字段映射后无有效列。\n"
            f"清洗后列名: {result_info['fields_after']}\n"
            f"数据库列名: {TABLE_META.get(table_name, {}).get('columns', [])}\n"
            f"未映射列: {mapping_report.get('unmapped', [])}"
        )
        return 0, 0, [msg], result_info

    if mapping_report.get("unmapped"):
        logger.info(
            f"以下列无法映射到 {table_name}，已丢弃: {mapping_report['unmapped']}"
        )

    # 保存前5行预览
    result_info["preview"] = df_mapped.head(5).copy()

    # ── 4. 导入数据库 ──
    conn = get_connection()

    try:
        conn.execute("BEGIN TRANSACTION")

        meta = TABLE_META.get(table_name, {})

        if import_mode == "replace":
            # 覆盖模式：先断开外键约束再清除旧数据
            conn.execute("PRAGMA foreign_keys = OFF")
            quoted_table = quote_identifier(table_name)
            try:
                conn.execute(f"DELETE FROM {quoted_table}")
                logger.info(f"覆盖模式：已清除表 {table_name} 的旧数据")
            except Exception as del_err:
                logger.warning(f"清除旧数据失败（可能被外键约束阻止）: {del_err}")
            conn.execute("PRAGMA foreign_keys = ON")

        if import_mode == "new_table":
            # 新建表模式：用映射后的列名建表
            create_ok, create_msg = safe_create_table_sql(conn, table_name, df_mapped)
            if not create_ok:
                conn.execute("ROLLBACK")
                return 0, 0, [f"建表失败: {create_msg}"], result_info
            logger.info(f"新建表模式：已创建表 {table_name}")

        # 确保表存在（追加/覆盖模式下表应该已存在）
        try:
            safe_create_table_sql(conn, table_name, df_mapped)
        except Exception:
            pass  # 表已存在则忽略

        # 安全插入（使用映射后的列名）
        success, fail, errors = safe_insert_to_table(
            conn, table_name, df_mapped, use_replace=(import_mode == "replace")
        )

        if fail > 0:
            conn.execute("ROLLBACK")
            logger.error(f"导入 {sheet_name} → {table_name} 失败: {len(errors)} 条错误")
            # 增强错误信息
            enhanced_errors = []
            for err in errors[:5]:
                enhanced_errors.append(
                    f"文件: {getattr(excel_file, 'name', sheet_name)} | "
                    f"Sheet: {sheet_name} | 表: {table_name} | "
                    f"清洗后字段: {result_info['fields_after']} | "
                    f"映射后字段: {result_info['fields_mapped']} | "
                    f"错误: {err}"
                )
            return 0, fail, enhanced_errors, result_info

        # 成功
        conn.execute("COMMIT")
        logger.info(f"安全导入 {sheet_name} → {table_name}: {success} 条")

        # 操作日志
        from modules.utils import log_db_operation
        mode_cn = {"append": "追加", "replace": "覆盖", "new_table": "新建表"}
        log_db_operation(
            "导入", table_name,
            f"模式:{mode_cn.get(import_mode, import_mode)} | Sheet:{sheet_name} | "
            f"导入 {success} 条 | 映射:{len(mapping_report.get('mapped', {}))} 个字段",
            success=True
        )

        return success, 0, [], result_info

    except Exception as e:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        logger.error(f"导入事务异常: {e}")
        return 0, 0, [
            f"文件: {getattr(excel_file, 'name', sheet_name)} | "
            f"Sheet: {sheet_name} | 表: {table_name} | "
            f"清洗后字段: {result_info.get('fields_after', [])} | "
            f"映射后字段: {result_info.get('fields_mapped', [])} | "
            f"SQL错误: {str(e)[:200]}"
        ], result_info
    finally:
        conn.close()


def import_csv_to_db(csv_file, table_name, import_mode="append"):
    """
    从 CSV 文件导入数据到数据库
    参数同 import_single_table_from_excel（CSV 无 sheet_name，传空字符串）
    返回: (success, fail, errors, result_info)
    """
    return import_single_table_from_excel(csv_file, "", table_name, import_mode=import_mode)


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


# ── 安全导入（带备份、事务、详细日志）──

def import_excel_to_db_safe(excel_path, sheet_table_map=None, backup_before=True):
    """
    安全从 Excel 导入数据到数据库
    相比 import_excel_to_db，增加：
      - 导入前自动备份数据库
      - 列名清洗（空列、重复列、特殊符号、Unnamed 列）
      - 全空行/全空列自动删除
      - 空 sheet 自动跳过
      - SQL 安全转义
      - 事务保护（失败自动回滚）
      - 详细错误日志

    参数:
        excel_path: Excel 文件路径
        sheet_table_map: Sheet 名称到数据库表的映射
        backup_before: 导入前是否备份数据库（默认 True）
    返回:
        (total_success, total_fail, report)
    """
    import shutil
    import tempfile
    from datetime import datetime

    if sheet_table_map is None:
        sheet_table_map = SHEET_TABLE_MAP

    if not os.path.exists(excel_path):
        return 0, 0, {"error": f"❌ Excel 文件不存在: {excel_path}"}

    logger.info(f"🔒 安全导入模式启动: {excel_path}")
    print(f"\n{'='*60}")
    print(f"  🔒 安全导入模式 — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}")

    # ── 1. 备份数据库 ──
    if backup_before:
        logger.info("📦 正在备份数据库...")
        print("📦 步骤 1/5: 正在备份数据库...")
        from modules.db import backup_database
        backup_ok, backup_msg, backup_path = backup_database()
        if backup_ok:
            logger.info(f"数据库已备份: {backup_path}")
            print(f"   {backup_msg}")
        else:
            logger.error(f"备份失败: {backup_msg}")
            print(f"   ⚠️ 备份失败，继续导入: {backup_msg}")
    else:
        print("📦 步骤 1/5: 跳过备份（用户指定不备份）")

    # ── 2. 读取 Excel ──
    print("📖 步骤 2/5: 正在读取 Excel 文件...")
    total_success = 0
    total_fail = 0
    report = {}

    try:
        xl = pd.ExcelFile(excel_path)
        available_sheets = xl.sheet_names
        print(f"   发现 {len(available_sheets)} 个 Sheet: {available_sheets}")
    except Exception as e:
        logger.error(f"读取 Excel 失败: {e}")
        return 0, 0, {"error": f"❌ 读取 Excel 文件失败: {str(e)}"}

    # ── 3. 逐个 Sheet 处理 ──
    conn = get_connection()

    for sheet_name, table_name in sheet_table_map.items():
        print(f"\n{'─'*50}")
        print(f"  📋 处理 Sheet: [{sheet_name}] → 表: {table_name}")

        # 检查 sheet 是否存在
        if sheet_name not in available_sheets:
            msg = f"⚠️ Sheet [{sheet_name}] 不在 Excel 中，已跳过"
            print(f"   {msg}")
            report[sheet_name] = {"状态": "Sheet 不存在，已跳过"}
            logger.info(msg)
            continue

        meta = TABLE_META.get(table_name, {})
        name_zh = meta.get("name_zh", table_name)

        try:
            # 读取 sheet
            df = pd.read_excel(excel_path, sheet_name=sheet_name)
            original_shape = df.shape
            print(f"   原始: {original_shape[0]} 行 × {original_shape[1]} 列")

            # 跳过空 sheet
            if len(df) == 0:
                msg = f"⚠️ Sheet [{sheet_name}] 为空，已跳过"
                print(f"   {msg}")
                report[sheet_name] = {
                    "表名": name_zh,
                    "状态": "空表，已跳过",
                    "成功": 0, "失败": 0
                }
                continue

            # ── 清洗 DataFrame ──
            print(f"   🔧 正在清洗数据...")
            df_clean, clean_warnings = clean_and_validate_dataframe(df, sheet_name)
            for w in clean_warnings:
                print(f"   {w}")
                logger.info(w)

            # 再次检查是否为空
            if len(df_clean) == 0 or len(df_clean.columns) == 0:
                msg = f"⚠️ Sheet [{sheet_name}] 清洗后无有效数据，已跳过"
                print(f"   {msg}")
                report[sheet_name] = {
                    "表名": name_zh,
                    "状态": "清洗后无有效数据，已跳过",
                    "原始行数": original_shape[0],
                    "清洗后行数": len(df_clean),
                    "成功": 0, "失败": 0
                }
                continue

            print(f"   清洗后: {len(df_clean)} 行 × {len(df_clean.columns)} 列")
            print(f"   字段列表: {list(df_clean.columns)}")

            # ── 开始事务 ──
            try:
                conn.execute("BEGIN TRANSACTION")

                # 清除旧数据
                quoted_table = quote_identifier(table_name)
                conn.execute(f"DELETE FROM {quoted_table}")
                logger.info(f"已清除表 {table_name} 的旧数据")

                # 创建表（确保结构存在）
                create_ok, create_msg = safe_create_table_sql(conn, table_name, df_clean)
                if not create_ok:
                    print(f"   ⚠️ 建表失败: {create_msg}")
                    logger.error(create_msg)

                # 插入数据
                success, fail, errors = safe_insert_to_table(
                    conn, table_name, df_clean, use_replace=True
                )

                if fail > 0:
                    # 有失败的记录，回滚
                    conn.execute("ROLLBACK")
                    logger.error(f"导入 {sheet_name} 部分失败，已回滚。 成功 {success}, 失败 {fail}")
                    print(f"   ❌ 导入失败，已回滚！成功 {success} 条, 失败 {fail} 条")
                    print(f"   前5条错误: {errors[:5]}")
                    report[sheet_name] = {
                        "表名": name_zh,
                        "状态": "❌ 导入失败，已回滚",
                        "成功": 0, "失败": fail,
                        "错误": errors[:5],
                        "生成的SQL字段": list(df_clean.columns),
                    }
                    total_fail += fail
                else:
                    # 全部成功，提交
                    conn.execute("COMMIT")
                    total_success += success
                    print(f"   ✅ 导入完成: {success} 条记录")
                    report[sheet_name] = {
                        "表名": name_zh,
                        "状态": "✅ 导入完成",
                        "成功": success,
                        "失败": 0,
                        "字段列表": list(df_clean.columns),
                    }

            except Exception as tx_err:
                # 事务异常，回滚
                try:
                    conn.execute("ROLLBACK")
                except Exception:
                    pass
                logger.error(f"导入 {sheet_name} 事务异常: {tx_err}")
                print(f"   ❌ 事务异常，已回滚: {str(tx_err)[:200]}")
                report[sheet_name] = {
                    "表名": name_zh,
                    "状态": f"❌ 事务异常，已回滚: {str(tx_err)[:200]}",
                    "成功": 0, "失败": 0,
                    "字段列表": list(df_clean.columns) if len(df_clean.columns) > 0 else [],
                }
                total_fail += 1

        except Exception as e:
            logger.error(f"导入 Sheet [{sheet_name}] 失败: {e}")
            print(f"   ❌ 导入失败: {str(e)[:300]}")
            report[sheet_name] = {
                "表名": name_zh,
                "状态": f"❌ 导入失败: {str(e)[:300]}",
                "成功": 0, "失败": 0
            }
            total_fail += 1

    conn.close()

    # ── 5. 汇总报告 ──
    print(f"\n{'='*60}")
    print(f"  📊 导入完成")
    print(f"{'='*60}")
    print(f"   ✅ 成功: {total_success} 条")
    print(f"   ❌ 失败: {total_fail} 条")

    # 详细报告
    for sheet, info in report.items():
        if isinstance(info, dict):
            status = info.get("状态", "未知")
            success = info.get("成功", 0)
            fail = info.get("失败", 0)
            print(f"   [{sheet}] {status} (成功:{success}, 失败:{fail})")
            if "错误" in info:
                for err in info["错误"][:3]:
                    print(f"       └─ {err}")

    logger.info(f"安全导入完成: 成功 {total_success}, 失败 {total_fail}")
    return total_success, total_fail, report


if __name__ == "__main__":
    # 测试导出
    success, msg, data = export_db_to_excel()
    print(msg)
