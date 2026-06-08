"""
Excel 导入 SQLite 主脚本
运行: python import_excel.py
功能: 读取 Excel 所有 sheet → 清洗数据 → 导入 SQLite
"""

import pandas as pd
import numpy as np
import os
import sys

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(__file__))

from database import create_tables, get_connection
from data_cleaning import (
    load_and_clean_all_sheets,
    clean_products,
    clean_geology,
    clean_slope,
    clean_cases,
    clean_scenario,
    clean_adaptation,
    clean_scoring,
    clean_references,
    clean_field_dictionary,
    import_field_mapping,
)

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
EXCEL_FILE = os.path.join(DATA_DIR, "水泥毯产品-地质-案例综合数据库.xlsx")


def main():
    print("=" * 70)
    print("  水泥毯产品-地质-案例综合数据库 — 数据导入工具")
    print("=" * 70)

    # 1. 检查 Excel 文件
    if not os.path.exists(EXCEL_FILE):
        print(f"❌ 找不到 Excel 文件: {EXCEL_FILE}")
        print("   请将文件放置到 data/ 目录下。")
        return

    # 2. 创建数据库表
    print("\n📦 正在创建数据库表结构...")
    create_tables()

    # 3. 读取并清洗数据
    print("\n📖 正在读取 Excel 文件...")
    cleaned, quality_report = load_and_clean_all_sheets()

    # 4. 专项清洗
    print("\n🔧 正在进行专项数据清洗...")
    tables = {}

    if "01_产品性能库" in cleaned and len(cleaned["01_产品性能库"]) > 0:
        tables["products"] = clean_products(cleaned["01_产品性能库"])

    if "02_地质工程条件库" in cleaned and len(cleaned["02_地质工程条件库"]) > 0:
        tables["geology_conditions"] = clean_geology(cleaned["02_地质工程条件库"])

    if "03_边坡工点风险库" in cleaned and len(cleaned["03_边坡工点风险库"]) > 0:
        tables["slope_risk_points"] = clean_slope(cleaned["03_边坡工点风险库"])

    if "04_案例库_标准化" in cleaned and len(cleaned["04_案例库_标准化"]) > 0:
        tables["engineering_cases"] = clean_cases(cleaned["04_案例库_标准化"])

    if "05_场景需求矩阵" in cleaned and len(cleaned["05_场景需求矩阵"]) > 0:
        tables["scenario_requirements"] = clean_scenario(cleaned["05_场景需求矩阵"])

    if "06_产品地质案例适配矩阵" in cleaned and len(cleaned["06_产品地质案例适配矩阵"]) > 0:
        tables["adaptation_matrix"] = clean_adaptation(cleaned["06_产品地质案例适配矩阵"])

    if "07_评分模板" in cleaned and len(cleaned["07_评分模板"]) > 0:
        tables["scoring_templates"] = clean_scoring(cleaned["07_评分模板"])

    if "08_资料来源与文献" in cleaned and len(cleaned["08_资料来源与文献"]) > 0:
        tables["references_lib"] = clean_references(cleaned["08_资料来源与文献"])

    if "09_字段字典" in cleaned and len(cleaned["09_字段字典"]) > 0:
        tables["field_dictionary"] = clean_field_dictionary(cleaned["09_字段字典"])

    # 5. 导入数据到 SQLite
    print("\n💾 正在导入数据到 SQLite...")
    conn = get_connection()

    for table_name, df in tables.items():
        # 清除旧数据
        conn.execute(f"DELETE FROM {table_name}")

        # 处理 NaN 值
        df = df.where(pd.notnull(df), None)

        # 插入数据
        cols = list(df.columns)
        placeholders = ", ".join(["?"] * len(cols))
        sql = f"INSERT INTO {table_name} ({', '.join(cols)}) VALUES ({placeholders})"

        for idx, row in df.iterrows():
            values = []
            for col in cols:
                val = row[col]
                # numpy 类型转 Python 原生类型
                if isinstance(val, (np.integer,)):
                    val = int(val)
                elif isinstance(val, (np.floating,)):
                    if pd.isna(val):
                        val = None
                    else:
                        val = float(val)
                elif isinstance(val, (np.bool_,)):
                    val = bool(val)
                elif pd.isna(val):
                    val = None
                values.append(val)
            try:
                conn.execute(sql, values)
            except Exception as e:
                print(f"   ⚠️  插入 {table_name} 第 {idx} 行出错: {e}")

        conn.commit()
        print(f"   ✅ {table_name}: 导入 {len(df)} 条记录")

    conn.close()

    # 6. 导入字段映射
    print("\n📝 导入字段名映射...")
    import_field_mapping()

    # 7. 输出统计
    print("\n" + "=" * 70)
    print("  📊 导入完成 — 数据统计")
    print("=" * 70)

    conn = get_connection()
    for table_name in [
        "products", "geology_conditions", "slope_risk_points",
        "engineering_cases", "scenario_requirements", "adaptation_matrix",
        "scoring_templates", "references_lib", "field_dictionary"
    ]:
        cursor = conn.execute(f"SELECT COUNT(*) FROM {table_name}")
        count = cursor.fetchone()[0]
        print(f"   {table_name}: {count} 条记录")
    conn.close()

    # 8. 数据质量报告
    print("\n" + "=" * 70)
    print("  📋 数据质量报告")
    print("=" * 70)
    for sheet_name, info in quality_report.items():
        print(f"\n   [{sheet_name}]")
        print(f"     行数: {info['rows']}, 列数: {info['cols']}")
        print(f"     缺失值总数: {info['missing_total']}")
        if info['missing_by_col']:
            for col, cnt in info['missing_by_col'].items():
                print(f"       - {col}: {cnt} 缺失")
        print(f"     重复行: {info['duplicates']}")

    print("\n✅ 全部完成！现在可以运行: streamlit run app.py")


if __name__ == "__main__":
    main()
