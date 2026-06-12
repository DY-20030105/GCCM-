"""
联网查询模块 — 支持多种搜索后端、本地资料库检索、自动回退
水泥毯产品-地质-案例综合数据库与适配分析系统

支持的搜索后端（通过 config.yaml 配置）:
  1. DDGS (DuckDuckGo) — 免费，无需 API Key，可能不稳定
  2. Bing Search API — 需 Azure API Key，稳定可靠
  3. Tavily Search API — 面向 AI 优化的搜索
  4. SerpAPI — 兼容 Google 搜索
  5. Local Only — 仅使用本地资料库（内网/离线模式）

功能:
  - 联网Web检索
  - Semantic Scholar 学术论文检索
  - ASTM 标准查询（内置知识库 + 在线补充）
  - 本地资料库检索（离线模式）
  - 自动回退机制（联网失败 → 本地资料库）
"""

import requests
import json
import re
import time
import os
from urllib.parse import quote
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# 尝试加载配置（如果不可用则使用默认值）
try:
    from config import (
        SEARCH_ENABLED, SEARCH_MODE, SEARCH_TIMEOUT, SEARCH_MAX_RETRIES,
        SEARCH_BACKENDS, BING_API_KEY, TAVILY_API_KEY, SERPAPI_API_KEY,
    )
except ImportError:
    SEARCH_ENABLED = True
    SEARCH_MODE = "auto"
    SEARCH_TIMEOUT = 15
    SEARCH_MAX_RETRIES = 2
    SEARCH_BACKENDS = ["ddgs"]
    BING_API_KEY = ""
    TAVILY_API_KEY = ""
    SERPAPI_API_KEY = ""

# ── HTTP 代理配置（支持企业内网代理环境）──
# 优先级: 环境变量 HTTP_PROXY / HTTPS_PROXY > config.yaml 中的 proxy 配置
_search_proxies = None
try:
    from config import SEARCH_PROXY
    if SEARCH_PROXY:
        _search_proxies = {"http": SEARCH_PROXY, "https": SEARCH_PROXY}
except ImportError:
    pass

# 环境变量代理（标准格式: http://proxy:8080）
_env_http_proxy = os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
_env_https_proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
if _env_http_proxy or _env_https_proxy:
    _search_proxies = {}
    if _env_http_proxy:
        _search_proxies["http"] = _env_http_proxy
    if _env_https_proxy:
        _search_proxies["https"] = _env_https_proxy

# ── 会话管理（复用连接）──
_session = None


def get_session():
    """获取或创建 requests 会话（复用TCP连接，支持代理）"""
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        })
        if _search_proxies:
            _session.proxies.update(_search_proxies)
    return _session


# ============================================================
# 网络连通性检测（多源、带缓存）
# ============================================================

_connectivity_cache = {"status": None, "time": 0}
_CACHE_TTL = 30  # 缓存30秒


def check_connectivity(force_refresh=False):
    """
    检查网络连通性（多源检测，带缓存）
    返回: True/False
    """
    global _connectivity_cache

    # 如果强制离线模式，直接返回 False
    if SEARCH_MODE == "offline":
        return False

    now = time.time()
    if not force_refresh and _connectivity_cache["status"] is not None:
        if now - _connectivity_cache["time"] < _CACHE_TTL:
            return _connectivity_cache["status"]

    # 多源并发检测（国内网络友好：优先使用国内可访问的站点）
    test_urls = [
        ("https://www.baidu.com", 5),                                          # 国内最快
        ("https://api.semanticscholar.org/graph/v1/paper/search?query=test&limit=1", 8),
        ("https://www.bing.com", 5),                                           # 国内通常可访问
        ("https://www.google.com", 5),                                         # 仅海外可用
    ]

    for url, timeout in test_urls:
        try:
            resp = get_session().get(url, timeout=timeout)
            if resp.status_code in (200, 301, 302, 307, 308):
                _connectivity_cache = {"status": True, "time": now}
                return True
        except Exception:
            continue

    _connectivity_cache = {"status": False, "time": now}
    return False


def get_connectivity_status_text():
    """获取网络状态的友好中文描述"""
    if SEARCH_MODE == "offline":
        return "🔴 离线模式（已配置为仅使用本地资料库）"
    online = check_connectivity()
    if online:
        return "🟢 网络连接正常 — 可进行在线查询"
    else:
        return "🟡 网络连接异常 — 在线查询可能受限，将使用本地资料库"


# ============================================================
# Bing Search API v7
# ============================================================

def search_bing(query, max_results=10):
    """
    使用 Bing Search API v7 进行搜索
    需要 BING_API_KEY（Azure Cognitive Services）
    文档: https://learn.microsoft.com/en-us/bing/search-apis/
    """
    if not BING_API_KEY:
        return [{"title": "⚠️ Bing Search API Key 未配置", "url": "",
                 "snippet": "请在 config.yaml 中设置 bing_api_key，或设置环境变量 BING_API_KEY。"}]

    endpoint = "https://api.bing.microsoft.com/v7.0/search"
    headers = {"Ocp-Apim-Subscription-Key": BING_API_KEY}
    params = {"q": query, "count": max_results, "mkt": "zh-CN", "textFormat": "Raw"}

    try:
        resp = get_session().get(endpoint, headers=headers, params=params, timeout=SEARCH_TIMEOUT)
        if resp.status_code == 200:
            data = resp.json()
            results = []
            for item in data.get("webPages", {}).get("value", []):
                results.append({
                    "title": item.get("name", ""),
                    "url": item.get("url", ""),
                    "snippet": item.get("snippet", ""),
                })
            if not results:
                return [{"title": "未找到结果", "url": "",
                         "snippet": f"关键词 '{query}' 在 Bing 中未找到匹配结果，请尝试其他关键词。"}]
            return results
        elif resp.status_code == 401:
            return [{"title": "⚠️ Bing API Key 无效", "url": "",
                     "snippet": "Bing Search API Key 未通过验证，请检查配置。"}]
        elif resp.status_code == 403:
            return [{"title": "⚠️ Bing API 访问被拒绝", "url": "",
                     "snippet": "可能超出配额或未启用服务，请检查 Azure 订阅状态。"}]
        else:
            return [{"title": f"Bing API 返回状态码 {resp.status_code}", "url": "",
                     "snippet": f"服务暂时不可用，请稍后重试。"}]
    except requests.exceptions.Timeout:
        return [{"title": "⚠️ Bing 搜索超时", "url": "",
                 "snippet": f"搜索请求超时（{SEARCH_TIMEOUT}秒），请检查网络或增加超时时间。"}]
    except Exception as e:
        return [{"title": "Bing 搜索异常", "url": "", "snippet": f"错误: {str(e)[:200]}"}]


# ============================================================
# Tavily Search API
# ============================================================

def search_tavily(query, max_results=10):
    """
    使用 Tavily Search API
    需要 TAVILY_API_KEY
    文档: https://docs.tavily.com/
    """
    if not TAVILY_API_KEY:
        return [{"title": "⚠️ Tavily API Key 未配置", "url": "",
                 "snippet": "请在 config.yaml 中设置 tavily_api_key，或设置环境变量 TAVILY_API_KEY。"}]

    endpoint = "https://api.tavily.com/search"
    payload = {
        "api_key": TAVILY_API_KEY,
        "query": query,
        "max_results": max_results,
        "include_answer": True,
    }

    try:
        resp = get_session().post(endpoint, json=payload, timeout=SEARCH_TIMEOUT)
        if resp.status_code == 200:
            data = resp.json()
            results = []
            for item in data.get("results", []):
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "snippet": item.get("content", ""),
                })
            if not results:
                return [{"title": "未找到结果", "url": "",
                         "snippet": f"关键词 '{query}' 在 Tavily 中未找到匹配结果。"}]
            return results
        else:
            return [{"title": f"Tavily API 返回状态码 {resp.status_code}", "url": "",
                     "snippet": f"服务暂时不可用，请稍后重试。"}]
    except requests.exceptions.Timeout:
        return [{"title": "⚠️ Tavily 搜索超时", "url": "",
                 "snippet": f"搜索请求超时（{SEARCH_TIMEOUT}秒），请检查网络。"}]
    except Exception as e:
        return [{"title": "Tavily 搜索异常", "url": "", "snippet": f"错误: {str(e)[:200]}"}]


# ============================================================
# SerpAPI
# ============================================================

def search_serpapi(query, max_results=10):
    """
    使用 SerpAPI
    需要 SERPAPI_API_KEY
    文档: https://serpapi.com/
    """
    if not SERPAPI_API_KEY:
        return [{"title": "⚠️ SerpAPI Key 未配置", "url": "",
                 "snippet": "请在 config.yaml 中设置 serpapi_api_key，或设置环境变量 SERPAPI_API_KEY。"}]

    endpoint = "https://serpapi.com/search"
    params = {
        "api_key": SERPAPI_API_KEY,
        "q": query,
        "engine": "google",
        "num": max_results,
    }

    try:
        resp = get_session().get(endpoint, params=params, timeout=SEARCH_TIMEOUT)
        if resp.status_code == 200:
            data = resp.json()
            results = []
            for item in data.get("organic_results", []):
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("link", ""),
                    "snippet": item.get("snippet", ""),
                })
            if not results:
                return [{"title": "未找到结果", "url": "",
                         "snippet": f"关键词 '{query}' 在 SerpAPI 中未找到匹配结果。"}]
            return results
        else:
            return [{"title": f"SerpAPI 返回状态码 {resp.status_code}", "url": "",
                     "snippet": f"服务暂时不可用，请稍后重试。"}]
    except requests.exceptions.Timeout:
        return [{"title": "⚠️ SerpAPI 搜索超时", "url": "",
                 "snippet": f"搜索请求超时（{SEARCH_TIMEOUT}秒），请检查网络。"}]
    except Exception as e:
        return [{"title": "SerpAPI 搜索异常", "url": "", "snippet": f"错误: {str(e)[:200]}"}]


# ============================================================
# DDGS (DuckDuckGo) 搜索
# ============================================================

def search_ddgs(query, max_results=10):
    """
    使用 DDGS 搜索网页（免费，无需 API Key）
    注意: DDGS 为 DuckDuckGo 非官方封装，可能不稳定
    返回: list[dict] — [{"title", "url", "snippet"}, ...]
    """
    if not check_connectivity():
        return [{"title": "⚠️ 当前无网络连接", "url": "",
                 "snippet": "无法进行在线网页搜索。请检查网络后重试，或使用本地资料库检索。"}]

    try:
        from ddgs import DDGS
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append({
                    "title": r.get("title", ""),
                    "url": r.get("href", ""),
                    "snippet": r.get("body", ""),
                })
        if not results:
            return [{"title": "未找到结果", "url": "",
                     "snippet": f"关键词 '{query}' 未找到匹配结果，请尝试其他关键词。"}]
        return results
    except ImportError:
        return [{"title": "⚠️ DDGS 搜索库未安装", "url": "",
                 "snippet": (
                     "DuckDuckGo 搜索依赖未安装。请运行: pip install ddgs\n\n"
                     "替代方案：\n"
                     "1. 在 config.yaml 中切换 search_backends 为 bing/tavily/serpapi\n"
                     "2. 使用 local_only 模式仅搜索本地数据库\n"
                     "3. 在系统管理页面查看搜索状态"
                 )}]
    except Exception as e:
        msg = str(e)
        if "timeout" in msg.lower() or "connect" in msg.lower():
            return [{"title": "⚠️ 网络连接超时", "url": "",
                     "snippet": (
                         "网络不稳定或 DDGS 搜索服务不可用。\n"
                         "建议：1) 检查网络代理设置  2) 切换搜索后端（config.yaml）\n"
                         "3) 使用本地资料库检索（离线可用）"
                     )}]
        if "403" in msg or "ratelimit" in msg.lower():
            return [{"title": "⚠️ DDGS 请求被限制", "url": "",
                     "snippet": "DDGS 搜索频率过高被暂时限制，请稍后重试或切换搜索后端（config.yaml）。"}]
        # 记录详细错误到日志
        try:
            from modules.utils import get_logger
            get_logger("online_search").warning(f"DDGS 搜索异常: {msg[:300]}")
        except Exception:
            pass
        return [{"title": f"DDGS 搜索出错", "url": "", "snippet": f"错误详情: {msg[:200]}"}]


# ============================================================
# 本地资料库检索
# ============================================================

def search_local_database(keyword):
    """
    在本地 SQLite 数据库中检索资料
    搜索范围：文献表 + 案例表 + 适配矩阵 + 产品表
    返回: list[dict]
    """
    results = []

    try:
        from database import get_connection

        conn = get_connection()

        # 搜索文献
        try:
            cursor = conn.execute(
                "SELECT ref_id, ref_type, title, usage_in_doc, link_source, verify_status "
                "FROM references_lib WHERE title LIKE ? OR usage_in_doc LIKE ?",
                (f"%{keyword}%", f"%{keyword}%")
            )
            for row in cursor.fetchall():
                results.append({
                    "title": f"[{row['ref_type']}] {row['title']}",
                    "url": row["link_source"] or "",
                    "snippet": f"用于本文: {row['usage_in_doc']} | 核实状态: {row['verify_status']}",
                    "source_type": "本地文献资料"
                })
        except Exception:
            pass

        # 搜索案例
        try:
            cursor = conn.execute(
                "SELECT case_id, case_name, country_region, scene_level1, achieved_effect, adaptation_insight "
                "FROM engineering_cases WHERE case_name LIKE ? OR main_eng_problem LIKE ? OR achieved_effect LIKE ?",
                (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%")
            )
            for row in cursor.fetchall():
                results.append({
                    "title": f"[📋 案例] {row['case_name']} ({row['country_region']}, {row['scene_level1']})",
                    "url": "",
                    "snippet": f"取得效果: {row['achieved_effect']} | 适配启示: {row['adaptation_insight']}",
                    "source_type": "本地案例库"
                })
        except Exception:
            pass

        # 搜索适配矩阵
        try:
            cursor = conn.execute(
                "SELECT strata_name, recommended_scene, recommended_grade, adaptation_conclusion "
                "FROM adaptation_matrix WHERE strata_name LIKE ? OR typical_risk LIKE ? OR recommended_scene LIKE ?",
                (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%")
            )
            for row in cursor.fetchall():
                results.append({
                    "title": f"[🔗 适配] {row['strata_name']} → {row['recommended_scene']} → {row['recommended_grade']}",
                    "url": "",
                    "snippet": f"适配结论: {row['adaptation_conclusion']}",
                    "source_type": "本地适配矩阵"
                })
        except Exception:
            pass

        # 搜索产品
        try:
            cursor = conn.execute(
                "SELECT product_id, brand, model_spec, astm_type_grade, priority_scenarios "
                "FROM products WHERE brand LIKE ? OR model_spec LIKE ? OR priority_scenarios LIKE ?",
                (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%")
            )
            for row in cursor.fetchall():
                results.append({
                    "title": f"[📦 产品] {row['brand']} {row['model_spec']} ({row['astm_type_grade']})",
                    "url": "",
                    "snippet": f"适宜场景: {row['priority_scenarios']}",
                    "source_type": "本地产品库"
                })
        except Exception:
            pass

        # 搜索国内规范库
        try:
            cursor = conn.execute(
                "SELECT standard_code, standard_name, standard_type, issuing_authority, "
                "related_scene, key_content, source_url, verification_status "
                "FROM domestic_standards "
                "WHERE standard_name LIKE ? OR key_content LIKE ? OR related_scene LIKE ? "
                "   OR standard_code LIKE ? OR issuing_authority LIKE ?",
                (f"%{keyword}%",) * 5
            )
            for row in cursor.fetchall():
                results.append({
                    "title": f"[📏 {row['standard_type']}] {row['standard_code']} {row['standard_name']}",
                    "url": row["source_url"] or "",
                    "snippet": f"发布单位: {row['issuing_authority']} | 适用场景: {row['related_scene']} | {row['key_content'] or ''}",
                    "source_type": "国内规范库",
                })
        except Exception:
            pass

        conn.close()

    except Exception as e:
        results.append({
            "title": "本地数据库检索异常",
            "url": "",
            "snippet": f"数据库未初始化或查询出错: {str(e)[:200]}",
            "source_type": "错误"
        })

    return results


# ============================================================
# 内置离线知识库
# ============================================================

CEMENT_BLANKET_KNOWLEDGE = {
    "gccm": {
        "title": "GCCM（水泥毯）概述",
        "content": """Geosynthetic Cementitious Composite Mat (GCCM) 中文称水泥毯/混凝土帆布，
是一种柔性水泥基复合材料。由三层结构组成：
• 表层：纤维织物（吸水保护层）
• 芯层：干混水泥基材料（高早强水泥+细骨料）
• 底层：PVC或类似防水背衬
施工时铺设后在表面喷水水化，24小时后即形成坚固的混凝土层。
核心优势：快速施工、无需模板、柔顺贴合地形、低碳排放。"""
    },
    "slope protection": {
        "title": "边坡防护应用",
        "content": """水泥毯在边坡防护中的主要应用场景：
1. 表层防冲刷 — 替代喷射混凝土或浆砌片石，用于缓坡防雨蚀
2. 排水沟/急流槽衬砌 — 替代预制混凝土构件，施工快
3. 平台硬化 — 边坡平台、检修便道硬化
4. 既有护坡修复 — 覆盖老化浆砌石/混凝土护坡
5. 受限空间修复 — 桥下、涵洞等难以进大型机械处
适用边界：仅用于表层防护，不替代支挡结构、深层锚固和稳定验算。"""
    },
    "红黏土": {
        "title": "红黏土边坡水泥毯应用",
        "content": """高液限红黏土特性：遇水软化、失水开裂、干湿循环强度衰减严重。
水泥毯适用方案：
• 缓坡（<1:1.5）：Type I-II，5-8mm，以表层封闭防入渗为主
• 陡坡（1:0.75-1:1.5）：Type II，8-10mm，必须配合锚固、截排水
• 必须配套：坡顶截水沟、平台排水、坡脚反滤、加密U形钉
• 不适用：深层滑移、高地下水位未处理、坡脚失稳
关键参数：液限/塑性指数、裂缝发育程度、坡率"""
    },
    "花岗岩残积土": {
        "title": "花岗岩残积土/全风化花岗岩边坡",
        "content": """花岗岩风化壳边坡特点：遇水崩解软化、抗冲刷能力弱、土岩界面明显。
水泥毯方案：
• 坡面封闭：Type II，8-10mm，配合挂网喷播或框架梁
• 排水沟衬砌：Type II-III，≥10mm，需消能设计
• 关键：截排水优先于封闭，深层排水+坡面防护并行
• 不解决：土岩界面滑移需单独加固（锚杆框架/锚索）"""
    },
    "排水沟": {
        "title": "排水沟/急流槽衬砌技术要点",
        "content": """水泥毯用于排水设施的关键设计参数：
• 厚度：一般≥10mm，高流速/含砂≥13mm
• 等级：Type II/III，优先核查抗冲刷和抗磨耗
• 搭接：顺水流方向，≥100mm，不锈钢螺钉+密封胶
• 锚固：边缘锚固沟，顶部防掀起
• 消能：高坡降须设置跌水/消能池
• 出口：必须有防冲措施
参考案例：I-25高速公路排水沟（美国）、A11高速排水沟（克罗地亚）"""
    },
}


def search_knowledge_base(keyword):
    """搜索内置离线知识库"""
    results = []
    kw_lower = keyword.lower()
    for key, info in CEMENT_BLANKET_KNOWLEDGE.items():
        if kw_lower in key.lower() or kw_lower in info["title"].lower() or kw_lower in info["content"].lower():
            results.append(info)
    return results


# ============================================================
# Semantic Scholar 学术论文检索（免费 API）
# ============================================================

def search_papers(query, max_results=10, year_from=None):
    """使用 Semantic Scholar API 检索学术论文（免费，无需 Key）"""
    if not check_connectivity():
        return [{"title": "⚠️ 当前无网络连接", "authors": "", "year": "", "venue": "",
                  "abstract": "无法访问学术论文数据库。请检查网络后重试，或使用本地资料库。",
                  "doi": "", "url": "", "citations": 0}]

    base_url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "limit": min(max_results, 100),
        "fields": "title,authors,year,venue,abstract,externalIds,url,publicationTypes,citationCount"
    }
    if year_from:
        params["year"] = f"{year_from}-"

    for attempt in range(SEARCH_MAX_RETRIES + 1):
        try:
            resp = get_session().get(base_url, params=params, timeout=SEARCH_TIMEOUT)
            if resp.status_code == 200:
                data = resp.json()
                papers = []
                for p in data.get("data", []):
                    authors = [a.get("name", "") for a in p.get("authors", [])[:5]]
                    papers.append({
                        "title": p.get("title", ""),
                        "authors": ", ".join(authors),
                        "year": p.get("year", ""),
                        "venue": p.get("venue", ""),
                        "abstract": (p.get("abstract") or "")[:500],
                        "doi": p.get("externalIds", {}).get("DOI", ""),
                        "url": p.get("url", ""),
                        "citations": p.get("citationCount", 0),
                    })
                if not papers:
                    return [{"title": "未找到匹配论文", "authors": "", "year": "", "venue": "",
                              "abstract": f"在学术数据库中未找到与 '{query}' 匹配的论文。", "doi": "", "url": "", "citations": 0}]
                return papers
            elif resp.status_code == 429:
                if attempt < SEARCH_MAX_RETRIES:
                    time.sleep(2 ** attempt)
                    continue
                return [{"title": "API 请求频率超限", "authors": "", "year": "", "venue": "",
                          "abstract": "Semantic Scholar API 请求过于频繁，请稍后重试。", "doi": "", "url": "", "citations": 0}]
            else:
                return [{"title": f"API返回状态码 {resp.status_code}", "authors": "", "year": "", "venue": "",
                          "abstract": "Semantic Scholar 服务暂时不可用，请稍后重试。", "doi": "", "url": "", "citations": 0}]
        except requests.exceptions.Timeout:
            if attempt < SEARCH_MAX_RETRIES:
                continue
            return [{"title": "学术搜索请求超时", "authors": "", "year": "", "venue": "",
                      "abstract": f"请求超时（{SEARCH_TIMEOUT}秒），请检查网络。", "doi": "", "url": "", "citations": 0}]
        except Exception as e:
            if attempt < SEARCH_MAX_RETRIES:
                continue
            return [{"title": "学术搜索请求失败", "authors": "", "year": "", "venue": "",
                      "abstract": f"错误: {str(e)[:200]}", "doi": "", "url": "", "citations": 0}]

    return [{"title": "学术搜索失败", "authors": "", "year": "", "venue": "",
              "abstract": "多次重试后仍失败，请稍后重试。", "doi": "", "url": "", "citations": 0}]


# ============================================================
# ASTM 标准库
# ============================================================

KNOWN_STANDARDS = [
    {
        "id": "ASTM D8364 / D8364M-21",
        "title": "Standard Specification for Geosynthetic Cementitious Composite Mat (GCCM) Materials",
        "url": "https://www.astm.org/d8364_d8364m-21.html",
        "category": "产品规范",
        "description": "GCCM材料规格，定义Type I/II/III分类和性能指标体系。核心标准。",
    },
    {
        "id": "ASTM D8058-25",
        "title": "Standard Test Method for Flexural Strength of GCCM Using Three-Point Bending Test",
        "url": "https://www.astm.org/d8058-25.html",
        "category": "测试方法",
        "description": "GCCM专用三点弯曲抗折强度测试方法。",
    },
    {
        "id": "ASTM D8173-23",
        "title": "Standard Guide for Site Preparation, Layout, Installation, and Hydration of GCCM",
        "url": "https://www.astm.org/d8173-23.html",
        "category": "施工指南",
        "description": "现场清表、铺设、搭接、锚固和水化施工要求。关键施工标准。",
    },
    {
        "id": "ASTM D8329-21",
        "title": "Standard Test Method for Water/Cementitious Materials Ratio and Compressive Strength of GCCM",
        "url": "https://www.astm.org/d8329-21.html",
        "category": "测试方法",
        "description": "基于接近现场水化条件的水胶比测试压缩强度。",
    },
    {
        "id": "ASTM D4595-17",
        "title": "Standard Test Method for Tensile Properties of Geotextiles by the Wide-Width Strip Method",
        "url": "https://www.astm.org/d4595-17.html",
        "category": "测试方法",
        "description": "土工织物宽条拉伸试验方法（GCCM抗拉强度可参考）。",
    },
    {
        "id": "ASTM D4355/D4355M-21",
        "title": "Standard Test Method for Deterioration of Geotextiles by Exposure to Light, Moisture and Heat",
        "url": "https://www.astm.org/d4355_d4355m-21.html",
        "category": "耐久性",
        "description": "土工合成材料紫外/湿热老化试验（GCCM耐候性参考）。",
    },
    {
        "id": "ASTM D6241-22a",
        "title": "Standard Test Method for Static Puncture Strength of Geotextiles and Related Products",
        "url": "https://www.astm.org/d6241-22a.html",
        "category": "测试方法",
        "description": "土工合成材料静态穿刺强度测试（GCCM穿刺抗力参考）。",
    },
    {
        "id": "ASTM D2487-17e1",
        "title": "Standard Practice for Classification of Soils for Engineering Purposes (USCS)",
        "url": "https://www.astm.org/d2487-17e01.html",
        "category": "地质分类",
        "description": "土工工程土壤统一分类系统USCS（边坡地层分类依据）。",
    },
    {
        "id": "ASTM D6913/D6913M-17",
        "title": "Standard Test Methods for Particle-Size Distribution of Soils",
        "url": "https://www.astm.org/d6913_d6913m-17.html",
        "category": "测试方法",
        "description": "土的颗粒级配试验（边坡渗透和稳定性分析基础）。",
    },
    {
        "id": "ASTM D3080/D3080M-23",
        "title": "Standard Test Method for Direct Shear Test of Soils Under Consolidated Drained Conditions",
        "url": "https://www.astm.org/d3080_d3080m-23.html",
        "category": "测试方法",
        "description": "土的固结排水直剪试验（边坡稳定c/φ参数获取）。",
    },
    {
        "id": "ASTM D5084-16a",
        "title": "Standard Test Methods for Measurement of Hydraulic Conductivity of Saturated Porous Materials",
        "url": "https://www.astm.org/d5084-16a.html",
        "category": "测试方法",
        "description": "饱和多孔材料渗透系数测试（边坡水力计算和排水设计）。",
    },
]


def search_astm_standards(keyword="", standard_id=""):
    """检索 ASTM 标准信息（离线可用，有网时可在线补充）"""
    results = []
    query_lower = (keyword + " " + standard_id).lower().strip()

    for s in KNOWN_STANDARDS:
        search_text = " ".join([s["id"], s["title"], s["category"], s["description"]]).lower()
        if not query_lower:
            results.append(s)
        elif any(term in search_text for term in query_lower.split() if term):
            results.append(s)

    return results if results else KNOWN_STANDARDS


# ============================================================
# 多后端搜索路由
# ============================================================

# 搜索后端调度表
SEARCH_BACKEND_FUNCTIONS = {
    "bing": search_bing,
    "tavily": search_tavily,
    "serpapi": search_serpapi,
    "ddgs": search_ddgs,
}


def search_web(query, max_results=10, backend=None):
    """
    智能路由搜索（按配置的后端优先级尝试）
    参数:
        query: 搜索关键词
        max_results: 最大结果数
        backend: 强制使用指定后端（跳过自动选择）
    返回: list[dict]
    """
    # 如果指定了后端，直接使用
    if backend:
        func = SEARCH_BACKEND_FUNCTIONS.get(backend)
        if func:
            return func(query, max_results)
        return [{"title": f"未知搜索后端: {backend}", "url": "", "snippet": ""}]

    # 检查是否启用联网搜索
    if not SEARCH_ENABLED:
        # 直接使用本地资料库
        local_results = search_local_database(query)
        if local_results:
            return [{"title": "📋 本地资料库检索结果（联网查询已禁用）", "url": "", "snippet": ""}] + local_results
        kb_results = search_knowledge_base(query)
        if kb_results:
            return [{"title": "📖 内置知识库结果（联网查询已禁用）", "url": "", "snippet": ""}] + [
                {"title": k["title"], "url": "", "snippet": k["content"]} for k in kb_results
            ]
        return [{"title": "⚠️ 联网查询已禁用", "url": "",
                 "snippet": "请在 config.yaml 中设置 online_search.enabled=true 启用联网查询，或使用本地资料库检索。"}]

    # 检查网络
    if not check_connectivity():
        local_results = search_local_database(query)
        if local_results:
            return [{"title": "⚠️ 无网络连接，以下为本地资料库检索结果", "url": "", "snippet": ""}] + local_results
        return [{"title": "⚠️ 当前无网络连接，且本地资料库无匹配结果", "url": "",
                 "snippet": "请检查网络后重试。离线 ASTM 标准库仍可使用。"}]

    # 按配置顺序尝试各搜索后端
    last_error = None
    for backend_name in SEARCH_BACKENDS:
        if backend_name == "local_only":
            local_results = search_local_database(query)
            if local_results:
                return [{"title": "📋 本地资料库检索结果", "url": "", "snippet": ""}] + local_results
            continue

        func = SEARCH_BACKEND_FUNCTIONS.get(backend_name)
        if not func:
            continue

        results = func(query, max_results)
        # 检查是否返回了错误结果
        if results and not any("⚠️" in r.get("title", "") for r in results):
            return results
        last_error = results

    # 所有后端都失败，回退到本地资料库
    local_results = search_local_database(query)
    if local_results:
        return [{"title": "⚠️ 所有联网搜索后端均失败，以下为本地资料库检索结果",
                 "url": "", "snippet": "建议检查搜索后端配置或网络连接。"}] + local_results

    # 彻底失败时的提示
    return [{"title": "⚠️ 搜索失败", "url": "",
             "snippet": "所有搜索后端均无法使用。可能原因：\n"
                       "1. 网络连接异常\n2. 搜索 API Key 未配置或已过期\n"
                       "3. 搜索服务暂时不可用\n\n"
                       "建议: 检查 config.yaml 中的 online_search 配置，\n"
                       "或使用本地资料库检索功能（系统左侧导航栏）。"}]


# ============================================================
# 综合检索函数
# ============================================================

def search_cement_blanket_online(topic, search_type="all"):
    """
    水泥毯专题联网检索（自动回退本地资料库）
    参数:
        topic: 搜索话题/关键词
        search_type: "all" | "web" | "paper" | "standard"
    返回: dict — {"网页": [...], "学术论文": [...], "ASTM标准": [...], ...}
    """
    results = {}
    online = check_connectivity()
    # 如果是强制离线模式
    if SEARCH_MODE == "offline":
        online = False

    # ── Web 搜索 ──
    if search_type in ("web", "all"):
        if online:
            q = f"cement blanket GCCM {topic}"
            web_results = search_web(q, max_results=8)
            results["网页"] = web_results
        else:
            # 离线回退：本地资料库 + 内置知识库
            local_results = search_local_database(topic)
            kb_results = search_knowledge_base(topic)

            if local_results:
                results["本地资料库"] = local_results
            if kb_results:
                results["内置知识库"] = [
                    {"title": k["title"], "url": "", "snippet": k["content"]}
                    for k in kb_results
                ]
            if not local_results and not kb_results:
                results["网页"] = [{"title": "⚠️ 离线模式", "url": "",
                                    "snippet": "当前无网络连接，且本地资料库中未找到匹配内容。\n"
                                              "建议：1. 联网后重试  2. 搜索 ASTM 标准  3. 在本地资料库中补充相关资料"}]

    # ── 学术论文 ──
    if search_type in ("paper", "all"):
        if online:
            q = f"geosynthetic cementitious composite mat {topic} slope erosion"
            results["学术论文"] = search_papers(q, max_results=10)
        else:
            results["学术论文"] = [{"title": "⚠️ 离线模式", "authors": "", "year": "", "venue": "",
                                    "abstract": "学术搜索需要网络连接。请联网后重试，或使用本地资料库检索。",
                                    "doi": "", "url": "", "citations": 0}]

    # ── ASTM 标准 ──
    if search_type in ("standard", "all"):
        results["ASTM标准"] = search_astm_standards(keyword=topic)

    return results


# ============================================================
# 联网检查最新动态
# ============================================================

def check_latest_info():
    """联网检查GCCM/水泥毯最新动态"""
    if not check_connectivity() or SEARCH_MODE == "offline":
        return {"状态": "离线", "提示": "无法检查最新动态，请联网后重试。"}

    queries = [
        "Concrete Canvas GCCM new project 2025 2026",
        "geosynthetic cementitious composite mat research 2025",
        "cement blanket slope protection case study",
    ]

    latest = {}
    for q in queries:
        results = search_web(q, max_results=3)
        if results and "⚠️" not in results[0].get("title", ""):
            latest[q] = results
        time.sleep(0.5)

    return latest if latest else {"状态": "无新结果", "提示": "未检索到最新动态。"}


# ============================================================
# 获取搜索状态信息（用于首页Dashboard）
# ============================================================

def get_search_status():
    """获取搜索系统状态摘要"""
    online = check_connectivity()

    available_backends = []
    for b in SEARCH_BACKENDS:
        if b == "local_only":
            available_backends.append("本地资料库")
        elif b == "ddgs":
            available_backends.append("DuckDuckGo" + (" (在线)" if online else " (离线)"))
        elif b == "bing":
            available_backends.append("Bing" + (" ✅" if BING_API_KEY else " ⚠️ 未配置Key"))
        elif b == "tavily":
            available_backends.append("Tavily" + (" ✅" if TAVILY_API_KEY else " ⚠️ 未配置Key"))
        elif b == "serpapi":
            available_backends.append("SerpAPI" + (" ✅" if SERPAPI_API_KEY else " ⚠️ 未配置Key"))

    return {
        "联网查询状态": "已启用" if SEARCH_ENABLED else "已禁用",
        "搜索模式": SEARCH_MODE,
        "网络连接": "在线" if online else "离线",
        "可用搜索后端": ", ".join(available_backends) if available_backends else "无",
        "内置标准库": f"{len(KNOWN_STANDARDS)} 条 ASTM 标准",
        "内置知识库": f"{len(CEMENT_BLANKET_KNOWLEDGE)} 个知识条目",
        "本地文献": "可搜索",
    }


# ============================================================
# 测试入口
# ============================================================

if __name__ == "__main__":
    print(f"网络状态: {get_connectivity_status_text()}")
    print(f"\n搜索后端: {SEARCH_BACKENDS}")
    print(f"\n搜索状态: {get_search_status()}")

    print("\n🔍 测试 Web 搜索:")
    r = search_web("cement blanket GCCM slope protection", max_results=3)
    for item in r:
        print(f"  - {item['title'][:80]}")

    print("\n📏 ASTM 标准库:")
    for s in KNOWN_STANDARDS[:3]:
        print(f"  - {s['id']}: {s['category']}")

    print("\n📋 本地资料库测试:")
    r = search_local_database("边坡")
    for item in r[:3]:
        print(f"  - {item['title'][:80]}")

    print("\n✅ 联网查询模块加载完成")
