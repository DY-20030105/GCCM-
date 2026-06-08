"""
在线查询模块 — 联网检索水泥毯相关标准、论文、产品信息
支持: DDGS 网页搜索、Semantic Scholar 学术检索、ASTM 标准查询
内置离线知识库，断网时也可使用
"""

import requests
import json
import re
import time
from urllib.parse import quote

# ============================================================
# 网络连通性检测
# ============================================================


def check_connectivity():
    """检查网络连通性（多源检测）"""
    test_urls = [
        "https://www.google.com",
        "https://api.semanticscholar.org/graph/v1/paper/search?query=test&limit=1",
        "https://www.bing.com",
    ]
    for url in test_urls:
        try:
            resp = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code in (200, 301, 302, 307, 308):
                return True
        except Exception:
            continue
    return False


# ============================================================
# DDGS 网页搜索（新版库）
# ============================================================

def search_web(query, max_results=10):
    """
    使用 DDGS (新版 DuckDuckGo 封装) 搜索网页
    返回: list[dict] — [{"title", "url", "snippet"}, ...]
    """
    # 先检查网络
    if not check_connectivity():
        return [{"title": "⚠️ 当前无网络连接", "url": "", "snippet": "无法进行在线网页搜索。请检查网络后重试。离线ASTM标准库仍可使用。"}]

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
            return [{"title": "未找到结果", "url": "", "snippet": f"关键词 '{query}' 未找到匹配结果，请尝试其他关键词。"}]
        return results
    except ImportError:
        # ddgs 也未安装时的回退
        return [{"title": "⚠️ 搜索库未安装", "url": "", "snippet": "请运行: pip install ddgs 安装搜索依赖。离线ASTM标准库仍可使用。"}]
    except Exception as e:
        msg = str(e)
        if "timeout" in msg.lower() or "connect" in msg.lower():
            return [{"title": "⚠️ 网络连接超时", "url": "", "snippet": "网络不稳定或无法访问搜索服务，请稍后重试。"}]
        return [{"title": f"搜索出错", "url": "", "snippet": f"错误详情: {msg[:200]}"}]


# ============================================================
# Semantic Scholar 学术论文检索（免费 API，无需 Key）
# ============================================================

def search_papers(query, max_results=10, year_from=None):
    """使用 Semantic Scholar API 检索学术论文"""
    if not check_connectivity():
        return [{"title": "⚠️ 当前无网络连接", "authors": "", "year": "", "venue": "",
                  "abstract": "无法访问学术论文数据库。请检查网络后重试。", "doi": "", "url": "", "citations": 0}]

    base_url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "limit": min(max_results, 100),
        "fields": "title,authors,year,venue,abstract,externalIds,url,publicationTypes,citationCount"
    }
    if year_from:
        params["year"] = f"{year_from}-"

    try:
        resp = requests.get(base_url, params=params, timeout=15, headers={"User-Agent": "CementBlanketDB/1.0"})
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
        return [{"title": f"API返回状态码 {resp.status_code}", "authors": "", "year": "", "venue": "",
                  "abstract": "Semantic Scholar 服务暂时不可用，请稍后重试。", "doi": "", "url": "", "citations": 0}]
    except Exception as e:
        return [{"title": "学术搜索请求失败", "authors": "", "year": "", "venue": "",
                  "abstract": f"错误: {str(e)[:200]}", "doi": "", "url": "", "citations": 0}]


# ============================================================
# ASTM 标准库（内置 + 在线补充）
# ============================================================

# 内置完整水泥毯相关标准知识库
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
        "description": "GCCM专用三点弯曲抗折强度测试方法，强调用GCCM专用试验而非普适混凝土试验。",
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
        "description": "压缩强度应基于接近现场水化条件的水胶比测试，而非标准混凝土试件。",
    },
    {
        "id": "ASTM D4595-17",
        "title": "Standard Test Method for Tensile Properties of Geotextiles by the Wide-Width Strip Method",
        "url": "https://www.astm.org/d4595-17.html",
        "category": "测试方法",
        "description": "土工织物宽条拉伸试验方法（GCCM抗拉强度可参考此方法）。",
    },
    {
        "id": "ASTM D4355/D4355M-21",
        "title": "Standard Test Method for Deterioration of Geotextiles by Exposure to Light, Moisture and Heat",
        "url": "https://www.astm.org/d4355_d4355m-21.html",
        "category": "耐久性",
        "description": "土工合成材料紫外/湿热老化试验（GCCM耐候性评估参考）。",
    },
    {
        "id": "ASTM D6241-22a",
        "title": "Standard Test Method for Static Puncture Strength of Geotextiles and Related Products",
        "url": "https://www.astm.org/d6241-22a.html",
        "category": "测试方法",
        "description": "土工合成材料静态穿刺强度测试（GCCM穿刺抗力参考）。",
    },
    {
        "id": "ASTM D4884/D4884M-22",
        "title": "Standard Test Method for Strength of Sewn or Thermally Bonded Seams of Geotextiles",
        "url": "https://www.astm.org/d4884_d4884m-22.html",
        "category": "测试方法",
        "description": "土工织物缝合/热粘接缝强度测试（GCCM搭接接缝设计参考）。",
    },
    {
        "id": "ASTM D2487-17e1",
        "title": "Standard Practice for Classification of Soils for Engineering Purposes (USCS)",
        "url": "https://www.astm.org/d2487-17e01.html",
        "category": "地质分类",
        "description": "土工工程土壤统一分类系统USCS（边坡地层分类和工程特性评估依据）。",
    },
    {
        "id": "ASTM D6913/D6913M-17",
        "title": "Standard Test Methods for Particle-Size Distribution of Soils",
        "url": "https://www.astm.org/d6913_d6913m-17.html",
        "category": "测试方法",
        "description": "土的颗粒级配试验（边坡土体渗透和稳定性分析基础）。",
    },
    {
        "id": "ASTM D3080/D3080M-23",
        "title": "Standard Test Method for Direct Shear Test of Soils Under Consolidated Drained Conditions",
        "url": "https://www.astm.org/d3080_d3080m-23.html",
        "category": "测试方法",
        "description": "土的固结排水直剪试验（边坡稳定分析c/φ参数获取）。",
    },
    {
        "id": "ASTM D5084-16a",
        "title": "Standard Test Methods for Measurement of Hydraulic Conductivity of Saturated Porous Materials",
        "url": "https://www.astm.org/d5084-16a.html",
        "category": "测试方法",
        "description": "饱和多孔材料渗透系数测试（边坡水力计算和排水设计基础）。",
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
# 内置离线知识库 — 水泥毯核心知识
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
# 综合检索函数
# ============================================================

def search_cement_blanket_online(topic, search_type="all"):
    """水泥毯专题联网检索（自动回退离线知识库）"""
    results = {}
    online = check_connectivity()

    if search_type in ("web", "all"):
        if online:
            q = f"cement blanket GCCM {topic}"
            results["网页"] = search_web(q, max_results=8)
        else:
            # 离线回退
            kb = search_knowledge_base(topic)
            if kb:
                results["离线知识库"] = [
                    {"title": k["title"], "url": "", "snippet": k["content"]}
                    for k in kb
                ]
            else:
                results["网页"] = [{"title": "⚠️ 离线模式", "url": "",
                                    "snippet": "当前无网络连接，且内置知识库中未找到匹配内容。请联网后重试，或尝试搜索 ASTM 标准。"}]

    if search_type in ("paper", "all"):
        if online:
            q = f"geosynthetic cementitious composite mat {topic} slope erosion"
            results["学术论文"] = search_papers(q, max_results=10)
        else:
            results["学术论文"] = [{"title": "⚠️ 离线模式", "authors": "", "year": "", "venue": "",
                                    "abstract": "学术搜索需要网络连接。", "doi": "", "url": "", "citations": 0}]

    if search_type in ("standard", "all"):
        results["ASTM标准"] = search_astm_standards(keyword=topic)

    return results


# ============================================================
# 联网检查最新动态
# ============================================================

def check_latest_info():
    """联网检查GCCM/水泥毯最新动态（在线时使用）"""
    if not check_connectivity():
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
# 测试入口
# ============================================================

if __name__ == "__main__":
    online = check_connectivity()
    print(f"网络状态: {'在线' if online else '离线'}")

    print("\n🔍 测试网页搜索:")
    r = search_web("cement blanket GCCM slope protection", max_results=3)
    for item in r:
        print(f"  - {item['title'][:80]}")

    print("\n📄 测试论文搜索:")
    r = search_papers("geosynthetic cementitious composite mat", max_results=3)
    for p in r:
        print(f"  - [{p.get('year','')}] {p['title'][:80]}")

    print(f"\n📏 ASTM标准库: {len(search_astm_standards())} 条标准")

    print("\n📖 离线知识库:")
    r = search_knowledge_base("红黏土")
    for k in r:
        print(f"  - {k['title']}")

    print("\n✅ 模块加载完成")
