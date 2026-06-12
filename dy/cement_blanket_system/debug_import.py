#!/usr/bin/env python
"""
debug_import.py — 导入失败诊断脚本
逐步骤追踪 Excel/CSV 导入的全流程，精确定位失败原因

用法:
    python debug_import.py                          # 测试默认 Excel
    python debug_import.py <file_path>              # 测试指定文件
    python debug_import.py <file_path> <sheet> <table>  # 测试指定 Sheet+表
"""

import sys
import os
import io
import traceback
from pathlib import Path
from datetime import datetime

# ── 修复 Windows 终端编码 ──
if sys.platform == "win32":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

# 添加项目路径
sys.path.insert(0, os.path.dirname(__file__))

import pandas as pd
import numpy as np
import sqlite3

from database import get_connection, create_tables, DB_PATH
from data_cleaning import (
    clean_column_names, quote_identifier,
    clean_and_validate_dataframe, safe_create_table_sql,
    safe_insert_to_table,
)
from modules.db import TABLE_META, get_table_row_count, get_table_schema
from modules.import_export import (
    _map_columns_to_db_table,
    SHEET_TABLE_MAP,
    import_single_table_from_excel,
)


# ═══════════════════════════════════════════════════════════
# 辅助输出
# ═══════════════════════════════════════════════════════════

SEP = "=" * 70
MINI_SEP = "-" * 50


def print_header(title):
    print(f"\n{SEP}")
    print(f"  {title}")
    print(SEP)


def print_step(n, title):
    print(f"\n  [{n}] {title}")
    print(f"  {MINI_SEP}")


def print_ok(msg):
    print(f"    ✅ {msg}")


def print_warn(msg):
    print(f"    ⚠️ {msg}")


def print_fail(msg):
    print(f"    ❌ {msg}")


def print_info(msg):
    print(f"    📋 {msg}")


# ═══════════════════════════════════════════════════════════
# 核心诊断函数
# ═══════════════════════════════════════════════════════════

def diagnose_excel_file(file_path):
    """诊断 Excel 文件本身"""
    print_header(f"诊断文件: {file_path}")

    if not os.path.exists(file_path):
        print_fail(f"文件不存在: {file_path}")
        return None

    file_size_kb = os.path.getsize(file_path) / 1024
    ext = os.path.splitext(file_path)[1].lower()
    print_info(f"文件大小: {file_size_kb:.1f} KB")
    print_info(f"文件扩展名: {ext}")

    if ext not in (".xlsx", ".xls", ".csv"):
        print_fail(f"不支持的文件格式: {ext}（支持 .xlsx .xls .csv）")
        return None

    if ext == ".csv":
        try:
            df = pd.read_csv(file_path)
            sheets_info = {"__csv__": df}
            print_ok(f"CSV 读取成功: {len(df)} rows x {len(df.columns)} cols")
        except Exception as e:
            print_fail(f"CSV 读取失败: {e}")
            traceback.print_exc()
            return None
    else:
        try:
            xl = pd.ExcelFile(file_path)
            sheet_names = xl.sheet_names
            print_info(f"Sheet 数量: {len(sheet_names)}")
            sheets_info = {}
            for sn in sheet_names:
                df = pd.read_excel(file_path, sheet_name=sn)
                sheets_info[sn] = df
                empty_mark = " [空]" if len(df) == 0 else ""
                print_info(f"  [{sn}] → {len(df)} rows x {len(df.columns)} cols{empty_mark}")
        except Exception as e:
            print_fail(f"Excel 读取失败: {e}")
            traceback.print_exc()
            return None

    print_ok("文件读取阶段 — 通过")
    return sheets_info


def diagnose_dataframe(df, sheet_name):
    """诊断 DataFrame 原始数据"""
    print_header(f"诊断 DataFrame: [{sheet_name}]")

    # 0. 基本信息
    print_info(f"原始: {len(df)} rows x {len(df.columns)} cols")

    # 1. 列名分析
    print_step(1, "原始字段名分析")
    for i, col in enumerate(df.columns):
        name = str(col)
        issues = []
        if name == "" or name.lower() == "nan":
            issues.append("空字段名")
        if name.startswith("Unnamed:"):
            issues.append("Unnamed 列")
        if any(c in name for c in ["(", ")", "（", "）", "/", "\\", "%", "\n", "\r", "\t"]):
            issues.append("含特殊符号")
        if list(df.columns).count(col) > 1:
            issues.append("重复字段名")

        status = " ⚠️ " + ", ".join(issues) if issues else " ✅"
        print(f"    [{i}] '{name}'{status}")

    # 2. 空行检查
    print_step(2, "空行检查")
    all_nan_rows = df[df.isna().all(axis=1)].index.tolist()
    if all_nan_rows:
        print_warn(f"全空行: {len(all_nan_rows)} 行 (索引: {all_nan_rows[:10]})")
    else:
        print_ok("无全空行")

    # 3. 空列检查
    print_step(3, "空列检查")
    all_nan_cols = [c for c in df.columns if df[c].isna().all()]
    if all_nan_cols:
        print_warn(f"全空列: {len(all_nan_cols)} 列 ({all_nan_cols})")
    else:
        print_ok("无全空列")

    # 4. 前5行预览
    print_step(4, "前5行数据预览")
    print(df.head(5).to_string(max_colwidth=30))
    print()

    return True


def diagnose_cleaning(df, sheet_name):
    """诊断数据清洗"""
    print_header(f"诊断数据清洗: [{sheet_name}]")

    # 1. 列名清洗
    print_step(1, "列名清洗结果")
    old_cols = list(df.columns)
    new_cols, drop_indices = clean_column_names(old_cols)

    for i, (old, new) in enumerate(zip(old_cols, new_cols)):
        if i in drop_indices:
            print(f"    [{i}] '{old}' → 已删除（空列/Unnamed）")
        elif old != new:
            print(f"    [{i}] '{old}' → '{new}' (已清洗)")
        else:
            print(f"    [{i}] '{old}' → '{new}' (不变)")

    # 2. 全空行/列删除
    print_step(2, "全空行/列删除")
    df_clean, warnings = clean_and_validate_dataframe(df, sheet_name)
    if warnings:
        for w in warnings:
            print_warn(w)
    else:
        print_ok("无需删除")

    print_info(f"清洗后: {len(df_clean)} rows x {len(df_clean.columns)} cols")

    if len(df_clean) == 0:
        print_fail("清洗后无有效数据！")
        return None, None
    if len(df_clean.columns) == 0:
        print_fail("清洗后无有效列！")
        return None, None

    # 3. 有效列名
    print_step(3, "清洗后有效字段")
    for c in df_clean.columns:
        print(f"    '{c}'")

    return df_clean, warnings


def diagnose_mapping(df_clean, target_table):
    """诊断字段映射"""
    print_header(f"诊断字段映射 → 目标表: {target_table}")

    # 1. 目标表信息
    print_step(1, "目标数据库表信息")
    if target_table in TABLE_META:
        meta = TABLE_META[target_table]
        db_columns = meta.get("columns", [])
        pk = meta.get("pk", "")
        print_info(f"表名: {target_table} ({meta.get('name_zh', '')})")
        print_info(f"主键: {pk}")
        print_info(f"DB字段 ({len(db_columns)}): {db_columns}")
    else:
        db_columns = []
        print_warn(f"表 {target_table} 不在 TABLE_META 中，将作为新表处理")

    # 2. 执行映射
    print_step(2, "字段映射结果")
    df_mapped, report = _map_columns_to_db_table(df_clean, target_table)

    print_info(f"映射后字段 ({len(df_mapped.columns)}): {list(df_mapped.columns)}")

    if report.get("mapped"):
        print_ok(f"成功映射 {len(report['mapped'])} 个字段:")
        for zh, en in report["mapped"].items():
            if zh != en:
                print(f"      '{zh}' → '{en}'")
            else:
                print(f"      '{en}' (直接匹配)")

    if report.get("unmapped"):
        print_warn(f"无法映射 {len(report['unmapped'])} 个字段（将丢弃）:")
        for col in report["unmapped"]:
            print(f"      '{col}'")

    if report.get("dropped"):
        print_info(f"映射后丢弃的字段: {report['dropped']}")

    if len(df_mapped.columns) == 0 or (len(db_columns) > 0 and len(df_mapped.columns) == 0):
        print_fail("映射后无有效字段！导入将失败。")
        print_fail(f"原因: 清洗后字段与DB字段无法匹配")
        print_fail(f"  清洗后: {list(df_clean.columns)}")
        print_fail(f"  DB字段: {db_columns}")
        return None, report

    if len(db_columns) > 0:
        # 只保留DB中存在的列
        extra_in_db = set(db_columns) - set(df_mapped.columns)
        if extra_in_db:
            print_info(f"DB中有但导入文件中无的字段 ({len(extra_in_db)}): {list(extra_in_db)[:10]}")

    return df_mapped, report


def diagnose_sql_generation(conn, df_mapped, table_name, import_mode):
    """诊断 SQL 生成"""
    print_header(f"诊断 SQL 生成 → 表: {table_name} (模式: {import_mode})")

    # 1. CREATE TABLE
    print_step(1, "CREATE TABLE SQL")
    ok, msg = safe_create_table_sql(conn, table_name, df_mapped)
    if ok:
        print_ok(msg)
        cursor = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table_name,)
        )
        row = cursor.fetchone()
        if row:
            sql = row[0]
            print_info(f"SQL ({len(sql)} chars):")
            print(f"    {sql[:500]}")
            # 检查危险模式
            bad = []
            if "()" in sql:
                bad.append("空字段列表 '()'")
            if ", )" in sql or ", \n)" in sql:
                bad.append("末尾多余逗号")
            if bad:
                for b in bad:
                    print_fail(f"发现危险模式: {b}")
            else:
                print_ok("SQL 语法安全")
    else:
        print_fail(msg)

    # 2. INSERT SQL
    print_step(2, "INSERT SQL 预览")
    cols = list(df_mapped.columns)
    quoted_cols = [quote_identifier(c) for c in cols]
    placeholders = ", ".join(["?"] * len(cols))
    quoted_table = quote_identifier(table_name)
    insert_cmd = "INSERT OR REPLACE" if import_mode == "replace" else "INSERT"
    insert_sql = f"{insert_cmd} INTO {quoted_table} ({', '.join(quoted_cols)}) VALUES ({placeholders})"
    print_info(f"INSERT SQL ({len(insert_sql)} chars):")
    print(f"    {insert_sql[:300]}")

    # 验证
    if len(cols) == 0:
        print_fail("字段列表为空！会生成 INSERT INTO table () VALUES ()")
        return False
    if insert_sql.rstrip().endswith(","):
        print_fail("SQL 末尾有多余逗号")
        return False
    print_ok("INSERT SQL 安全")

    return True


def diagnose_db_write(conn, df_mapped, table_name, import_mode):
    """诊断数据库写入"""
    print_header(f"诊断数据库写入 → 表: {table_name}")

    # 1. 写入前记录数
    print_step(1, "写入前数据库状态")
    try:
        before_count = get_table_row_count(table_name)
        print_info(f"表 {table_name} 当前记录数: {before_count}")
    except Exception:
        before_count = 0
        print_info(f"表 {table_name} 不存在（将新建）")

    # 2. 写入
    print_step(2, "执行写入（事务保护）")
    try:
        conn.execute("BEGIN TRANSACTION")

        if import_mode == "replace":
            conn.execute("PRAGMA foreign_keys = OFF")
            try:
                conn.execute(f"DELETE FROM {quote_identifier(table_name)}")
                print_info(f"覆盖模式：已删除旧数据")
            except Exception as e:
                print_warn(f"清除旧数据失败: {e}")
            conn.execute("PRAGMA foreign_keys = ON")

        # 确保表存在
        safe_create_table_sql(conn, table_name, df_mapped)

        # 执行插入
        success, fail, errors = safe_insert_to_table(
            conn, table_name, df_mapped, use_replace=(import_mode == "replace")
        )

        if fail > 0:
            conn.execute("ROLLBACK")
            print_fail(f"插入部分失败，已回滚！成功 {success}, 失败 {fail}")
            for e in errors[:5]:
                print_fail(f"  {e}")
            return False, 0
        else:
            conn.execute("COMMIT")
            print_ok(f"插入成功: {success} 条")

    except Exception as e:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        print_fail(f"事务异常，已回滚: {e}")
        traceback.print_exc()
        return False, 0

    # 3. 写入后验证
    print_step(3, "写入后验证（反查数据库）")
    try:
        after_count = get_table_row_count(table_name)
        print_info(f"表 {table_name} 当前记录数: {after_count}")

        # 直接 SELECT COUNT(*)
        cursor = conn.execute(f"SELECT COUNT(*) FROM {quote_identifier(table_name)}")
        verify_count = cursor.fetchone()[0]
        print_info(f"SELECT COUNT(*) 验证: {verify_count}")

        if verify_count >= before_count and import_mode != "replace":
            print_ok(f"数据已成功写入！新增 {verify_count - before_count} 条")
        elif import_mode == "replace" and success > 0:
            print_ok(f"数据已成功覆盖！共 {verify_count} 条")

        # 读前3行确认
        cursor = conn.execute(f"SELECT * FROM {quote_identifier(table_name)} LIMIT 3")
        cols = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        print_info(f"前3行验证 ({len(cols)} 列):")
        for row in rows:
            print(f"    {dict(zip(cols, row))}")

    except Exception as e:
        print_fail(f"反查失败: {e}")

    return True, success


# ═══════════════════════════════════════════════════════════
# 主诊断流程
# ═══════════════════════════════════════════════════════════

def diagnose_import(file_path, target_sheet=None, target_table=None, import_mode="replace"):
    """完整导入诊断"""

    print("=" * 70)
    print(f"  🔍 导入诊断工具 — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  项目路径: {os.path.dirname(__file__)}")
    print(f"  数据库路径: {DB_PATH}")
    print(f"  数据库存在: {DB_PATH.exists()}")
    print("=" * 70)

    # ── 阶段 0：确保表结构就绪 ──
    print_header("阶段 0：初始化数据库表结构")
    create_tables()
    print_ok("表结构初始化完成")

    # ── 阶段 1：文件诊断 ──
    sheets = diagnose_excel_file(file_path)
    if sheets is None:
        return

    # 确定要诊断的 sheet
    if target_sheet:
        sheets_to_test = [(target_sheet, sheets.get(target_sheet))]
        if sheets_to_test[0][1] is None:
            print_fail(f"Sheet [{target_sheet}] 不在文件中")
            print_info(f"可用的 Sheet: {list(sheets.keys())}")
            return
    else:
        # 使用 SHEET_TABLE_MAP 中存在的 sheet
        sheets_to_test = []
        for sn, tn in SHEET_TABLE_MAP.items():
            if sn in sheets:
                sheets_to_test.append((sn, sheets[sn], tn))
        if not sheets_to_test:
            # 如果没有匹配，则诊断第一个非空 sheet
            for sn, df in sheets.items():
                if len(df) > 0:
                    sheets_to_test.append((sn, df, "test_import_debug"))
                    break

    if target_table:
        # 覆盖默认的表名映射
        sheets_to_test = [(sn, df, target_table) for sn, df, tn in sheets_to_test]

    # ── 阶段 2-6：逐 sheet 诊断 ──
    conn = get_connection()
    total_ok = 0
    total_fail = 0

    for sheet_name, df, table_name in sheets_to_test:
        print_header(f"完整诊断: [{sheet_name}] → {table_name}")

        # 阶段 2：原始数据诊断
        if len(df) == 0:
            print_warn(f"Sheet [{sheet_name}] 为空，跳过")
            continue

        diagnose_dataframe(df, sheet_name)

        # 阶段 3：数据清洗诊断
        df_clean, warnings = diagnose_cleaning(df, sheet_name)
        if df_clean is None:
            print_fail(f"Sheet [{sheet_name}] 清洗失败，跳过")
            total_fail += 1
            continue

        # 阶段 4：字段映射诊断
        df_mapped, report = diagnose_mapping(df_clean, table_name)
        if df_mapped is None:
            print_fail(f"Sheet [{sheet_name}] → {table_name} 字段映射失败")
            total_fail += 1
            continue

        # 阶段 5：SQL 生成诊断
        sql_ok = diagnose_sql_generation(conn, df_mapped, table_name, import_mode)
        if not sql_ok:
            print_fail("SQL 生成失败")
            total_fail += 1
            continue

        # 阶段 6：数据库写入诊断
        write_ok, rows = diagnose_db_write(conn, df_mapped, table_name, import_mode)
        if write_ok:
            total_ok += 1
            print_ok(f"Sheet [{sheet_name}] → {table_name} 导入成功！({rows} 条)")
        else:
            total_fail += 1
            print_fail(f"Sheet [{sheet_name}] → {table_name} 导入失败！")

    conn.close()

    # ── 总结 ──
    print_header("诊断总结")
    print(f"  成功: {total_ok} 个 Sheet")
    print(f"  失败: {total_fail} 个 Sheet")
    print(f"  数据库路径: {DB_PATH}")
    print(f"  数据库文件大小: {DB_PATH.stat().st_size / 1024:.1f} KB" if DB_PATH.exists() else "  数据库不存在")

    # 最终验证
    conn = get_connection()
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [r[0] for r in cursor.fetchall()]
    print(f"\n  数据库表 ({len(tables)}):")
    for t in tables:
        if t == "sqlite_sequence":
            continue
        try:
            cnt = conn.execute(f"SELECT COUNT(*) FROM {quote_identifier(t)}").fetchone()[0]
            print(f"    {t}: {cnt} 条")
        except Exception:
            print(f"    {t}: 读取失败")
    conn.close()

    return total_ok, total_fail


# ═══════════════════════════════════════════════════════════
# 入口
# ═══════════════════════════════════════════════════════════

if __name__ == "__main__":
    # 默认文件
    excel_file = os.path.join(os.path.dirname(__file__), "data", "水泥毯产品-地质-案例综合数据库.xlsx")

    target_sheet = None
    target_table = None

    # 解析命令行参数
    if len(sys.argv) >= 2:
        excel_file = sys.argv[1]
    if len(sys.argv) >= 3:
        target_sheet = sys.argv[2]
    if len(sys.argv) >= 4:
        target_table = sys.argv[3]

    print(f"\n调试参数:")
    print(f"  文件: {excel_file}")
    print(f"  Sheet: {target_sheet or '自动（全部映射的 sheet）'}")
    print(f"  目标表: {target_table or '自动（SHEET_TABLE_MAP）'}")
    print()

    ok, fail = diagnose_import(excel_file, target_sheet, target_table)

    print(f"\n{'='*70}")
    if fail == 0:
        print(f"  ✅ 全部通过！所有 Sheet 导入成功。")
    else:
        print(f"  ❌ {fail} 个 Sheet 导入失败，请检查上述诊断输出。")
    print(f"{'='*70}")
