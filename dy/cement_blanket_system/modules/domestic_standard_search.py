"""
国内规范联网查询模块
水泥毯产品-地质-案例综合数据库与适配分析系统

功能:
  - 联网检索中国国内相关规范、标准、规程、技术指南、施工工法
  - 查询对象：国家标准、行业标准、公路/水利/水土保持/边坡防护/排水防渗相关规范
  - 结构化提取：standard_code, standard_name, issuing_authority, 适用范围等
  - 写入选填：去重、更新、日志

重要原则:
  - ❌ 不编造规范名称、编号、条文内容
  - ❌ 如果未查到明确内容，标记"未明确"或"待核实"
  - ✅ 所有结果保留 source_url 和 search_time
"""

import os
import sys
import re
import time
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent))

from database import get_connection
from data_cleaning import quote_identifier
from modules.utils import get_logger

logger = get_logger(__name__)


# ── 国内规范快速入口配置 ──
# 每个入口包含名称和对应的检索关键词列表

QUICK_STANDARD_ENTRIES = [
    {
        "name": "水泥毯相关规范",
        "keywords": [
            "水泥毯 工程应用 规范",
            "水泥毯 边坡防护 规范",
            "水泥毯 施工工法",
        ],
    },
    {
        "name": "边坡防护相关规范",
        "keywords": [
            "边坡防护 设计规范",
            "边坡防护 施工技术规范",
            "公路边坡防护 规范 JTG",
        ],
    },
    {
        "name": "排水沟/截水沟/急流槽相关规范",
        "keywords": [
            "排水沟 截水沟 急流槽 施工规范",
            "公路排水设施 施工规范",
            "排水沟衬砌 设计规范",
        ],
    },
    {
        "name": "水土保持相关规范",
        "keywords": [
            "水土保持 工程措施 规范",
            "水土保持 边坡防护 技术规范",
        ],
    },
    {
        "name": "防渗/防冲刷相关规范",
        "keywords": [
            "防渗 工程材料 规范",
            "防冲刷 工程 施工规范",
            "土工合成材料 防渗 防冲刷 规范",
        ],
    },
    {
        "name": "国家标准 GB/GB/T",
        "keywords": [
            "GB 土工合成材料 规范",
            "GB/T 边坡工程 规范",
            "GB 水土保持 规范",
        ],
    },
    {
        "name": "公路行业标准 JTG",
        "keywords": [
            "JTG 公路 边坡 防护 规范",
            "JTG 公路 排水 设计 规范",
            "JTG 公路 路基 施工 规范",
        ],
    },
    {
        "name": "水利行业标准 SL",
        "keywords": [
            "SL 水利 边坡 防护 规范",
            "SL 渠道 衬砌 施工 规范",
            "SL 水土保持 技术 规范",
        ],
    },
    {
        "name": "电力行业标准 DL/DL/T",
        "keywords": [
            "DL 电力 边坡 防护 规范",
            "DL/T 电力 水工 构筑物 规范",
        ],
    },
    {
        "name": "铁路行业标准 TB/TB/T",
        "keywords": [
            "TB 铁路 边坡 防护 规范",
            "TB 铁路 排水 设计 规范",
        ],
    },
    {
        "name": "地方标准 DB",
        "keywords": [
            "DB 边坡 防护 施工 技术 规程",
            "DB 水泥毯 工程 应用",
        ],
    },
    {
        "name": "团体标准 T/CECS",
        "keywords": [
            "T/CECS 边坡 防护 技术 规程",
            "T/CECS 土工合成材料 应用 规范",
        ],
    },
    {
        "name": "施工工法",
        "keywords": [
            "水泥毯 铺设施工 质量控制",
            "水泥毯 施工工法 工艺流程",
            "边坡防护 施工工法 水泥毯",
        ],
    },
]


def get_quick_entries():
    """获取国内规范快速入口配置"""
    return QUICK_STANDARD_ENTRIES


def get_entry_by_name(name):
    """根据名称获取快速入口配置"""
    for entry in QUICK_STANDARD_ENTRIES:
        if entry["name"] == name:
            return entry
    return None


# ============================================================
# 本地数据库查询
# ============================================================

def search_local_standards(conn, keyword="", standard_code="", standard_type=""):
    """
    在本地 domestic_standards 表中检索规范

    参数:
        conn: 数据库连接
        keyword: 关键词（模糊匹配 standard_name, key_content, related_scene）
        standard_code: 规范编号（模糊匹配）
        standard_type: 规范类型（精确匹配）
    返回:
        list[dict] — 匹配的规范记录
    """
    if conn is None:
        conn = get_connection()
        own_conn = True
    else:
        own_conn = False

    results = []
    try:
        sql = "SELECT * FROM domestic_standards WHERE 1=1"
        params = []

        if keyword:
            sql += """ AND (
                standard_name LIKE ? OR key_content LIKE ?
                OR related_scene LIKE ? OR search_keyword LIKE ?
            )"""
            kw = f"%{keyword}%"
            params.extend([kw, kw, kw, kw])

        if standard_code:
            sql += " AND standard_code LIKE ?"
            params.append(f"%{standard_code}%")

        if standard_type:
            sql += " AND standard_type LIKE ?"
            params.append(f"%{standard_type}%")

        sql += " ORDER BY standard_code"

        cursor = conn.execute(sql, params)
        columns = [desc[0] for desc in cursor.description]
        for row in cursor.fetchall():
            results.append(dict(zip(columns, row)))

    except Exception as e:
        # 表可能还不存在
        logger.warning(f"查询 domestic_standards 失败（表可能尚未创建）: {e}")
        results = []
    finally:
        if own_conn and conn:
            conn.close()

    return results


def search_local_standards_and_references(conn, keyword=""):
    """
    同时查询 domestic_standards 和 references_lib 表

    返回:
        (standards_results, references_results)
    """
    if conn is None:
        conn = get_connection()
        own_conn = True
    else:
        own_conn = False

    standards = search_local_standards(conn, keyword=keyword)

    refs = []
    try:
        sql = """SELECT * FROM references_lib
                 WHERE ref_type IN ('标准', '规范', '国家标准', '行业标准',
                                    '地方标准', '团体标准', '施工工法', '技术指南')
                   AND (title LIKE ? OR usage_in_doc LIKE ?)
                 ORDER BY ref_id"""
        kw = f"%{keyword}%"
        cursor = conn.execute(sql, (kw, kw))
        columns = [desc[0] for desc in cursor.description]
        for row in cursor.fetchall():
            refs.append(dict(zip(columns, row)))
    except Exception as e:
        logger.warning(f"查询 references_lib 规范条目失败: {e}")

    if own_conn and conn:
        conn.close()

    return standards, refs


# ============================================================
# 保存到数据库（带去重）
# ============================================================

def save_domestic_standards(conn, results):
    """
    保存国内规范查询结果到 domestic_standards 表（带去重）

    去重规则:
      - 按 standard_code + standard_name 去重
      - 如果 standard_code 为空，按 standard_name + issuing_authority 去重
      - 已存在数据可更新 source_url、search_time、verification_status、remarks
      - 重复数据不重复插入

    参数:
        conn: 数据库连接
        results: list[dict]，每条记录包含规范字段
    返回:
        (inserted, updated, skipped, errors)
    """
    if not results:
        return 0, 0, 0, []

    quoted_table = quote_identifier("domestic_standards")
    inserted = 0
    updated = 0
    skipped = 0
    errors = []

    # 所有字段
    all_columns = [
        "standard_id", "standard_code", "standard_name", "standard_type",
        "issuing_authority", "issue_date", "implementation_date",
        "applicable_scope", "related_scene", "related_risk", "related_index",
        "key_content", "source_url", "search_keyword", "search_time",
        "verification_status", "remarks",
    ]

    try:
        for i, rec in enumerate(results):
            # 生成或获取 standard_id
            standard_id = rec.get("standard_id", "")
            if not standard_id:
                standard_id = rec.get("standard_code", "STD") + f"_{i + 1:03d}"

            standard_code = rec.get("standard_code", "") or ""
            standard_name = rec.get("standard_name", "") or ""
            issuing_authority = rec.get("issuing_authority", "") or ""

            # ── 去重检查 ──
            if standard_code:
                cursor = conn.execute(
                    "SELECT standard_id FROM domestic_standards WHERE standard_code = ? AND standard_name = ?",
                    (standard_code, standard_name)
                )
            else:
                cursor = conn.execute(
                    "SELECT standard_id FROM domestic_standards WHERE standard_name = ? AND issuing_authority = ?",
                    (standard_name, issuing_authority)
                )
            existing = cursor.fetchone()

            if existing:
                # ── 已存在，更新可更新的字段 ──
                update_fields = []
                update_values = []

                for field in ["source_url", "search_time", "verification_status", "remarks",
                              "key_content", "related_scene", "related_risk", "related_index",
                              "issue_date", "implementation_date"]:
                    new_val = rec.get(field, "")
                    if new_val:
                        update_fields.append(f"{quote_identifier(field)} = ?")
                        update_values.append(new_val)

                if update_fields:
                    update_values.append(existing["standard_id"])
                    update_sql = f"UPDATE {quoted_table} SET {', '.join(update_fields)} WHERE standard_id = ?"
                    try:
                        conn.execute(update_sql, update_values)
                        updated += 1
                    except Exception as e:
                        errors.append(f"更新 {standard_code} {standard_name} 失败: {str(e)[:200]}")
                else:
                    skipped += 1
                continue

            # ── 新记录，插入 ──
            # 确保必要字段
            rec["standard_id"] = standard_id
            if "search_time" not in rec or not rec["search_time"]:
                rec["search_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            cols = [c for c in all_columns if c in rec]
            quoted_cols = [quote_identifier(c) for c in cols]
            placeholders = ", ".join(["?"] * len(cols))
            values = [rec.get(c) for c in cols]

            insert_sql = f"INSERT INTO {quoted_table} ({', '.join(quoted_cols)}) VALUES ({placeholders})"
            try:
                conn.execute(insert_sql, values)
                inserted += 1
            except Exception as e:
                errors.append(f"插入 {standard_code} {standard_name} 失败: {str(e)[:200]}")

        conn.commit()
        logger.info(f"国内规范保存完成: 新增 {inserted}, 更新 {updated}, 跳过 {skipped}")

    except Exception as e:
        logger.error(f"保存国内规范失败: {e}")
        errors.append(f"保存失败: {str(e)[:200]}")
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass

    return inserted, updated, skipped, errors


def append_standards_to_references(conn, results):
    """
    将国内规范结果追加到 references_lib 表

    字段映射规则:
      standard_code → standard_code (新字段)
      standard_name → title
      standard_type → ref_type
      issuing_authority → issuing_authority (新字段)
      issue_date → year (新字段)
      source_url → source_url (新字段)
      related_scene → used_for (新字段)
      verification_status → verification_status (新字段)
      key_content → usage_in_doc
      search_keyword + search_time → remarks

    参数:
        conn: 数据库连接
        results: list[dict]
    返回:
        (inserted, skipped, errors)
    """
    if not results:
        return 0, 0, []

    inserted = 0
    skipped = 0
    errors = []

    quoted_table = quote_identifier("references_lib")

    try:
        for i, rec in enumerate(results):
            title = rec.get("standard_name", "") or ""
            standard_code = rec.get("standard_code", "") or ""

            # 去重：按 title + standard_code
            if standard_code:
                cursor = conn.execute(
                    "SELECT ref_id FROM references_lib WHERE title = ? AND standard_code = ?",
                    (title, standard_code)
                )
            else:
                cursor = conn.execute(
                    "SELECT ref_id FROM references_lib WHERE title = ?",
                    (title,)
                )
            if cursor.fetchone():
                skipped += 1
                continue

            # 生成 ref_id
            ref_id = rec.get("standard_id", f"REF_D{i + 1:03d}")

            # 字段映射
            ref_type = rec.get("standard_type", "规范")
            usage = rec.get("key_content", "") or ""
            link = rec.get("source_url", "") or ""
            authority = rec.get("issuing_authority", "") or ""
            year = rec.get("issue_date", "") or ""
            verify = rec.get("verification_status", "待核实") or "待核实"
            search_info = f"检索关键词: {rec.get('search_keyword', '')}; 检索时间: {rec.get('search_time', '')}"
            use_for = rec.get("related_scene", "") or ""

            try:
                conn.execute(
                    f"""INSERT INTO {quoted_table}
                        (ref_id, ref_type, title, usage_in_doc, link_source, verify_status,
                         standard_code, issuing_authority, year, source_url, used_for, verification_status)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (ref_id, ref_type, title, usage, link, verify,
                     standard_code, authority, year,
                     rec.get("source_url", ""), use_for, verify)
                )
                inserted += 1
            except Exception as e:
                errors.append(f"追加参考文献 {title} 失败: {str(e)[:200]}")

        conn.commit()
        logger.info(f"参考文献追加完成: 新增 {inserted}, 跳过 {skipped}")

    except Exception as e:
        logger.error(f"追加参考文献失败: {e}")
        errors.append(f"追加失败: {str(e)[:200]}")

    return inserted, skipped, errors


# ============================================================
# 联网查询国内规范（骨架：不编造结果）
# ============================================================

def search_domestic_standards_online(keywords, max_results=10):
    """
    联网查询中国国内规范

    重要原则:
      - 不编造规范名称、编号、条文内容
      - 通过公开搜索引擎检索可核实的规范信息
      - 如果未查到明确内容，标记"未明确"或"待核实"
      - 只从搜索结果中提取可核实的信息

    参数:
        keywords: str 或 list[str] — 一个或多个检索关键词
        max_results: int — 每个关键词最大结果数
    返回:
        list[dict] — 结构化规范记录
    """
    if isinstance(keywords, str):
        keywords = [keywords]

    all_results = []

    # 尝试导入联网搜索功能
    try:
        from online_search import search_web, check_connectivity
        online = check_connectivity()
    except ImportError:
        online = False

    if not online:
        logger.warning("无法联网，跳过在线规范检索")
        return []

    # 构建针对性强的检索 query（加入 "标准" "规范" "GB" "JTG" "SL" 等限定词）
    for kw in keywords:
        # 给每个关键词增加"标准 规范"限定
        search_query = f"{kw} 标准 规范"

        logger.info(f"联网检索规范: {search_query}")

        try:
            raw_results = search_web(search_query, max_results=max_results)
        except Exception as e:
            logger.warning(f"联网搜索 '{search_query}' 失败: {e}")
            continue

        # 从搜索结果中提取可能的规范信息
        for item in raw_results:
            title = item.get("title", "")
            url = item.get("url", "")
            snippet = item.get("snippet", "")

            # 跳过明显非规范的结果
            if not title or not snippet:
                continue

            # 尝试从标题和摘要中提取规范编号
            standard_info = _extract_standard_info(title, snippet, url, kw)

            if standard_info:
                all_results.append(standard_info)

        # 请求间隔
        time.sleep(0.5)

    # 去重（按 standard_code + standard_name）
    seen = set()
    deduped = []
    for r in all_results:
        key = (r.get("standard_code", ""), r.get("standard_name", ""))
        if key not in seen:
            seen.add(key)
            deduped.append(r)

    return deduped


def _extract_standard_info(title, snippet, url, search_keyword):
    """
    从搜索结果中提取规范信息

    不编造内容 — 仅从标题和摘要中提取可核实的字段：
      - 规范编号（如 GB/T 50290, JTG D30, SL 204 等）
      - 规范名称
      - 发布单位（从片段中推断）
      - 适用范围（从片段中推断）

    返回: dict 或 None（如果无法提取任何信息）
    """
    # ⚠️ 仅提取搜索结果中明确可核实的信息，不编造
    combined = f"{title}\n{snippet}"

    # ── 尝试识别规范编号 ──
    # 常见格式: GB/T 50290-2014, GB 50021-2001, JTG D30-2015, SL 260-2014,
    #           DL/T 5125-2020, TB 10025-2019, DB XX/XXX-XXXX, T/CECS XXX-XXXX
    code_patterns = [
        r'(GB(?:\/T)?\s*\d+(?:\.\d+)?(?:\s*[-–—]\s*\d{4})?)',   # GB, GB/T
        r'(JTG\s*[A-Z]?\d*(?:\.\d+)?(?:\s*[-–—]\s*\d{4})?)',     # JTG
        r'(SL\s*\d+(?:\.\d+)?(?:\s*[-–—]\s*\d{4})?)',            # SL
        r'(DL(?:\/T)?\s*\d+(?:\.\d+)?(?:\s*[-–—]\s*\d{4})?)',    # DL, DL/T
        r'(TB(?:\/T)?\s*\d+(?:\.\d+)?(?:\s*[-–—]\s*\d{4})?)',    # TB, TB/T
        r'(DB\d*\s*[\d\/]+(?:\s*[-–—]\s*\d{4})?)',              # DB 地方标准
        r'(T\/CECS\s*\d+(?:\s*[-–—]\s*\d{4})?)',                # T/CECS 团体标准
        r'(DB\d{2}\/T\s*\d+(?:\.\d+)?(?:\s*[-–—]\s*\d{4})?)',   # DBXX/T 地方推荐标准
    ]

    detected_code = ""
    for pattern in code_patterns:
        matches = re.findall(pattern, combined, re.IGNORECASE)
        if matches:
            detected_code = matches[0].strip()
            break

    # ── 推断规范类型 ──
    if detected_code:
        code_upper = detected_code.upper()
        if code_upper.startswith("GB/T"):
            std_type = "国家标准（推荐性）"
        elif code_upper.startswith("GB"):
            std_type = "国家标准（强制性）"
        elif code_upper.startswith("JTG"):
            std_type = "行业标准（公路）"
        elif code_upper.startswith("SL"):
            std_type = "行业标准（水利）"
        elif code_upper.startswith("DL"):
            std_type = "行业标准（电力）"
        elif code_upper.startswith("TB"):
            std_type = "行业标准（铁路）"
        elif code_upper.startswith("DB"):
            std_type = "地方标准"
        elif code_upper.startswith("T/CECS") or code_upper.startswith("T/"):
            std_type = "团体标准"
        else:
            std_type = "行业标准"
    else:
        std_type = "未明确"

    # ── 提取规范名称 ──
    # 从标题中获取（去掉 URL 编码等）
    std_name = title.strip()
    # 如果标题疑似规范名称，保留；否则标记
    if len(std_name) < 10:
        std_name = f"{title[:100]}（信息不完整）"

    # ── 提取发布单位（从摘要中）──
    authority = "待核实"
    authority_patterns = [
        r'(住房和城乡建设部)',
        r'(交通运输部)',
        r'(水利部)',
        r'(国家能源局)',
        r'(国家铁路局)',
        r'(中国工程建设标准化协会)',
        r'(中国水利学会)',
        r'(中国公路学会)',
        r'([一-鿿]+省[一-鿿]+厅)',
        r'(国家标准化管理委员会)',
    ]
    for pat in authority_patterns:
        match = re.search(pat, combined)
        if match:
            authority = match.group(1)
            break

    # ── 提取适用场景（从摘要中）──
    scenes = []
    scene_keywords = [
        ("边坡防护", ["边坡", "坡面", "斜坡", "路堑", "路堤"]),
        ("排水沟衬砌", ["排水沟", "排水设施", "截水沟", "急流槽"]),
        ("防渗", ["防渗", "防渗漏", "不透水", "防水"]),
        ("防冲刷", ["防冲刷", "抗冲刷", "冲刷防护", "抗冲"]),
        ("水土保持", ["水土保持", "水土流失", "水土"]),
        ("土工合成材料", ["土工合成材料", "土工布", "土工膜", "土工格栅"]),
    ]
    for scene_name, scene_patterns in scene_keywords:
        for pat in scene_patterns:
            if pat in combined:
                scenes.append(scene_name)
                break
    related_scene = "、".join(scenes) if scenes else "未明确"

    # ── 构建结果记录 ──
    standard_id = f"STD_{detected_code.replace('/', '_').replace(' ', '')}" if detected_code else f"STD_UNK_{hash(std_name) % 10000:04d}"

    record = {
        "standard_id": standard_id[:50],
        "standard_code": detected_code if detected_code else "待核实",
        "standard_name": std_name[:200],
        "standard_type": std_type,
        "issuing_authority": authority,
        "issue_date": "待核实",
        "implementation_date": "待核实",
        "applicable_scope": "仅核实到标准名称/编号，正文内容待核实",
        "related_scene": related_scene,
        "related_risk": "待核实",
        "related_index": "待核实",
        "key_content": f"联网检索结果摘要: {snippet[:300]}",
        "source_url": url,
        "search_keyword": search_keyword,
        "search_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "verification_status": "待核实",
        "remarks": "联网自动检索结果，详细信息需人工核实。此条目仅提取搜索结果中可识别信息，不包含编造内容。",
    }

    return record


# ============================================================
# 综合入口：联网查询 + 本地存储
# ============================================================

def run_domestic_standard_search(keywords, save_to_db=True, conn=None):
    """
    执行国内规范检索的完整流程

    流程:
      1. 首先查询本地 domestic_standards 表
      2. 如果启用联网，联网检索并更新 domestic_standards 表
      3. 如果联网失败，提示并返回本地结果
      4. 同时查询 references_lib 中的规范条目

    参数:
        keywords: str 或 list[str]
        save_to_db: 是否将联网结果写入数据库
        conn: 可选的数据库连接
    返回:
        dict: {
            "local_standards": [...],
            "local_references": [...],
            "online_standards": [...],
            "data_source": "本地数据库" | "联网查询" | "本地 + 联网更新",
            "inserted": 0,
            "updated": 0,
            "online_available": True/False,
            "message": "...",
        }
    """
    own_conn = False
    if conn is None:
        conn = get_connection()
        own_conn = True

    result = {
        "local_standards": [],
        "local_references": [],
        "online_standards": [],
        "data_source": "本地数据库",
        "inserted": 0,
        "updated": 0,
        "online_available": False,
        "message": "",
    }

    if isinstance(keywords, str):
        keyword_str = keywords
    else:
        keyword_str = " ".join(keywords)

    # 1. 查询本地
    result["local_standards"], result["local_references"] = \
        search_local_standards_and_references(conn, keyword=keyword_str)

    # 2. 尝试联网
    try:
        from online_search import check_connectivity
        online = check_connectivity()
    except Exception:
        online = False

    if online:
        try:
            online_results = search_domestic_standards_online(keywords, max_results=10)

            if online_results:
                result["online_standards"] = online_results
                result["online_available"] = True

                # 写入数据库
                if save_to_db:
                    inserted, updated, skipped, errors = save_domestic_standards(conn, online_results)
                    result["inserted"] = inserted
                    result["updated"] = updated

                    # 同时追加到参考文献表
                    ref_inserted, ref_skipped, ref_errors = append_standards_to_references(conn, online_results)
                    logger.info(f"参考文献追加: 新增 {ref_inserted}, 跳过 {ref_skipped}")

                # 重新查询本地（包含刚写入的）
                result["local_standards"], result["local_references"] = \
                    search_local_standards_and_references(conn, keyword=keyword_str)

                result["data_source"] = "本地 + 联网更新"
                result["message"] = f"联网查询成功，新增 {inserted} 条规范记录"
            else:
                result["message"] = "联网查询未找到新的规范结果，已显示本地数据库结果"
                result["data_source"] = "本地数据库"

        except Exception as e:
            logger.error(f"联网规范检索失败: {e}")
            result["message"] = f"联网查询失败（{str(e)[:100]}），已显示本地数据库结果"
            result["data_source"] = "本地数据库"
    else:
        result["message"] = "当前无网络连接，已显示本地数据库结果"
        result["data_source"] = "本地数据库"

    if own_conn and conn:
        conn.close()

    return result


# ============================================================
# 测试入口
# ============================================================

if __name__ == "__main__":
    print("=" * 60)
    print("  国内规范检索模块 — 测试")
    print("=" * 60)

    # 测试快速入口
    print("\n📋 快速入口列表:")
    for entry in QUICK_STANDARD_ENTRIES:
        print(f"  - {entry['name']}: {len(entry['keywords'])} 个关键词")

    # 测试本地查询
    print("\n🔍 测试本地规范库查询:")
    conn = get_connection()
    results, refs = search_local_standards_and_references(conn, keyword="边坡")
    print(f"  domestic_standards: {len(results)} 条")
    print(f"  references_lib 规范: {len(refs)} 条")
    for r in results[:3]:
        print(f"    - {r.get('standard_code', '?')} {r.get('standard_name', '?')}")
    conn.close()

    # 测试联网查询（不写入数据库）
    print("\n🌐 测试联网规范检索:")
    try:
        online_results = search_domestic_standards_online(["边坡防护 设计规范"], max_results=5)
        print(f"  找到 {len(online_results)} 条结果")
        for r in online_results[:3]:
            print(f"    - {r.get('standard_code', '?')} {r.get('standard_name', '?')[:60]}")
    except Exception as e:
        print(f"  联网查询异常: {e}")

    print("\n✅ 国内规范检索模块加载完成")
