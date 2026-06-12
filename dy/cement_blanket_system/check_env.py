#!/usr/bin/env python
"""
环境检测脚本 — 诊断运行环境的各项问题
运行: python check_env.py

检测项目:
  1. Python 版本
  2. 关键依赖库是否安装
  3. 配置文件完整性
  4. 数据库状态
  5. Excel 数据文件状态
  6. 网络连通性
  7. 端口可用性
  8. 文件编码健康检查
"""

import sys
import os
from pathlib import Path

# ⭐ 处理 Windows 终端 GBK 编码问题
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# 添加项目根目录
sys.path.insert(0, os.path.dirname(__file__))

PROJECT_ROOT = Path(__file__).parent
PASS = "[OK]"
FAIL = "[FAIL]"
WARN = "[WARN]"
INFO = "[INFO]"


def banner():
    print("=" * 65)
    print("  水泥毯综合数据库系统 — 环境检测工具")
    print("  Cement Blanket DB System — Environment Check")
    print("=" * 65)
    print()


def check_python_version():
    """检测 Python 版本"""
    print("📌 1. Python 版本检测")
    ver = sys.version_info
    ver_str = f"{ver.major}.{ver.minor}.{ver.micro}"
    if (3, 9) <= ver < (3, 13):
        print(f"  {PASS} Python {ver_str} — 版本兼容")
        return True
    elif ver >= (3, 13):
        print(f"  {WARN} Python {ver_str} — 版本较新，部分依赖可能未适配")
        return True
    else:
        print(f"  {FAIL} Python {ver_str} — 需要 Python >= 3.9")
        return False
    print()


def check_dependencies():
    """检测关键依赖库"""
    print("📦 2. 依赖库检测")
    deps = {
        "pandas": "核心数据处理",
        "numpy": "数值计算",
        "openpyxl": "Excel 读写",
        "yaml": "配置文件解析",
        "streamlit": "Web 前端框架",
        "plotly": "可视化图表",
        "requests": "HTTP 网络请求",
    }
    optional_deps = {
        "ddgs": "DuckDuckGo 联网搜索（免费）",
    }

    all_ok = True
    for lib, desc in deps.items():
        try:
            __import__(lib)
            print(f"  {PASS} {lib} — {desc}")
        except ImportError:
            print(f"  {FAIL} {lib} — {desc} [未安装]")
            all_ok = False

    for lib, desc in optional_deps.items():
        try:
            __import__(lib)
            print(f"  {PASS} {lib} — {desc}")
        except ImportError:
            print(f"  {WARN} {lib} — {desc} [未安装，联网搜索受限]")

    print()
    return all_ok


def check_config():
    """检测配置文件"""
    print("⚙️ 3. 配置文件检测")
    config_file = PROJECT_ROOT / "config.yaml"

    if config_file.exists():
        print(f"  {PASS} config.yaml — 已找到")
        try:
            import yaml
            with open(config_file, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
            # 检查关键配置项
            checks = [
                ("system.name", cfg.get("system", {}).get("name")),
                ("server.port", cfg.get("server", {}).get("port")),
                ("database.sqlite.path", cfg.get("database", {}).get("sqlite", {}).get("path")),
                ("online_search.enabled", cfg.get("online_search", {}).get("enabled")),
            ]
            for key, val in checks:
                status = PASS if val is not None else FAIL
                print(f"  {status} {key} = {val}")
        except Exception as e:
            print(f"  {FAIL} config.yaml 解析失败: {e}")
    else:
        print(f"  {FAIL} config.yaml — 文件不存在")
        print(f"    预期位置: {config_file}")

    print()


def check_database():
    """检测数据库状态"""
    print("🗄️ 4. 数据库检测")
    try:
        from config import DB_PATH
    except ImportError:
        DB_PATH = PROJECT_ROOT / "database" / "cement_blanket.db"

    db_path = Path(DB_PATH)
    if db_path.exists():
        size_kb = db_path.stat().st_size / 1024
        print(f"  {PASS} 数据库文件 — {db_path}")
        print(f"  {INFO} 文件大小: {size_kb:.1f} KB")

        # 检查表和数据
        try:
            import sqlite3
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
            tables = [row[0] for row in cursor.fetchall()]
            print(f"  {INFO} 数据表数量: {len(tables)}")

            for t in tables:
                cursor.execute(f"SELECT COUNT(*) FROM {t}")
                count = cursor.fetchone()[0]
                print(f"    - {t}: {count} 条记录")
            conn.close()
        except Exception as e:
            print(f"  {FAIL} 数据库读取失败: {e}")
    else:
        print(f"  {WARN} 数据库未初始化 — {db_path}")
        print(f"    请运行: python import_excel.py")

    print()


def check_excel_data():
    """检测 Excel 数据文件"""
    print("📖 5. Excel 数据文件检测")
    excel_path = PROJECT_ROOT / "data" / "水泥毯产品-地质-案例综合数据库.xlsx"

    if excel_path.exists():
        size_kb = excel_path.stat().st_size / 1024
        print(f"  {PASS} Excel 数据文件 — {excel_path}")
        print(f"  {INFO} 文件大小: {size_kb:.1f} KB")

        # 检查 Sheet 内容
        try:
            import pandas as pd
            xl = pd.ExcelFile(excel_path)
            print(f"  {INFO} Sheet 数量: {len(xl.sheet_names)}")
            for s in xl.sheet_names:
                df = pd.read_excel(excel_path, sheet_name=s)
                print(f"    - {s}: {len(df)} 行 × {len(df.columns)} 列")
        except Exception as e:
            print(f"  {FAIL} Excel 读取失败: {e}")
    else:
        print(f"  {WARN} Excel 数据文件不存在")
        print(f"    预期位置: {excel_path}")

    print()


def check_network():
    """检测网络连通性"""
    print("🌐 6. 网络连通性检测")
    from config import SEARCH_ENABLED, SEARCH_MODE

    print(f"  {INFO} 联网查询: {'已启用' if SEARCH_ENABLED else '已禁用'}")
    print(f"  {INFO} 搜索模式: {SEARCH_MODE}")

    if not SEARCH_ENABLED or SEARCH_MODE == "offline":
        print(f"  {INFO} 当前离线模式，跳过网络检测")
        print()
        return

    # 检测多个站点
    import requests
    test_urls = [
        ("百度 (国内)", "https://www.baidu.com", 5),
        ("必应 (Bing)", "https://www.bing.com", 5),
        ("学术搜索 (Semantic Scholar)", "https://api.semanticscholar.org/graph/v1/paper/search?query=test&limit=1", 8),
    ]

    for name, url, timeout in test_urls:
        try:
            resp = requests.get(url, timeout=timeout)
            status = PASS if resp.status_code < 400 else WARN
            print(f"  {status} {name} — HTTP {resp.status_code}")
        except requests.exceptions.Timeout:
            print(f"  {WARN} {name} — 连接超时")
        except Exception as e:
            print(f"  {FAIL} {name} — {str(e)[:60]}")

    # 代理检测
    proxy = os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
    if proxy:
        print(f"  {INFO} HTTP 代理: {proxy}")
    else:
        print(f"  {INFO} 未配置 HTTP 代理（直接连接）")

    print()


def check_port():
    """检测端口可用性"""
    print("🔌 7. 端口检测")
    try:
        from config import SERVER_PORT
    except ImportError:
        SERVER_PORT = 8501

    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("0.0.0.0", SERVER_PORT))
        sock.close()
        print(f"  {PASS} 端口 {SERVER_PORT} — 可用")
    except OSError:
        print(f"  {WARN} 端口 {SERVER_PORT} — 已被占用")
        # 检测是哪个进程
        try:
            import subprocess
            result = subprocess.run(
                ["netstat", "-ano"], capture_output=True, text=True, timeout=5
            )
            for line in result.stdout.split("\n"):
                if f":{SERVER_PORT}" in line and "LISTENING" in line:
                    print(f"    占用进程: {line.strip()}")
        except Exception:
            pass

    # 局域网IP
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        print(f"  {INFO} 局域网 IP: {local_ip}")
        print(f"  {INFO} 局域网访问: http://{local_ip}:{SERVER_PORT}")
    except Exception:
        print(f"  {INFO} 本机访问: http://localhost:{SERVER_PORT}")

    print()


def check_encoding():
    """检测文件编码"""
    print("🔤 8. 文件编码检测")
    # 检查关键 Python 文件是否包含中文且编码正确
    py_files = ["app.py", "config.py", "database.py"]
    for fname in py_files:
        fpath = PROJECT_ROOT / fname
        if fpath.exists():
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    content = f.read()
                has_chinese = any('一' <= c <= '鿿' for c in content)
                if has_chinese:
                    print(f"  {PASS} {fname} — UTF-8 编码，含中文注释")
                else:
                    print(f"  {PASS} {fname} — UTF-8 编码")
            except UnicodeDecodeError:
                print(f"  {FAIL} {fname} — 非 UTF-8 编码！可能导致乱码")

    # 检查系统默认编码
    print(f"  {INFO} 系统默认编码: {sys.getdefaultencoding()}")
    print(f"  {INFO} 控制台编码: {sys.stdout.encoding}")

    print()


def main():
    banner()
    results = []

    results.append(("Python 版本", check_python_version()))
    results.append(("依赖库", check_dependencies()))
    check_config()
    check_database()
    check_excel_data()
    check_network()
    check_port()
    check_encoding()

    # ── 总结 ──
    print("=" * 65)
    print("  📊 检测总结")
    print("=" * 65)

    # 关键检查
    critical_checks = []

    # 数据库存在性
    try:
        from config import DB_PATH
    except ImportError:
        DB_PATH = PROJECT_ROOT / "database" / "cement_blanket.db"
    db_exists = Path(DB_PATH).exists()
    critical_checks.append(("数据库", db_exists))

    # Excel 文件
    excel_exists = (PROJECT_ROOT / "data" / "水泥毯产品-地质-案例综合数据库.xlsx").exists()
    critical_checks.append(("Excel 数据文件", excel_exists))

    # 配置文件
    config_exists = (PROJECT_ROOT / "config.yaml").exists()
    critical_checks.append(("配置文件", config_exists))

    for name, ok in critical_checks:
        status = PASS if ok else FAIL
        print(f"  {status} {name}: {'正常' if ok else '缺失'}")

    all_critical = all(ok for _, ok in critical_checks)

    print()
    if all_critical:
        print(f"  {PASS} 环境检测通过！可以启动系统:")
        print(f"     streamlit run app.py")
        print(f"     python deploy.py")
    elif not db_exists:
        print(f"  {WARN} 数据库未初始化，请先导入数据:")
        print(f"     python import_excel.py")
    else:
        print(f"  {FAIL} 存在关键问题，请根据上述提示修复后重试。")

    print()
    print("=" * 65)


if __name__ == "__main__":
    main()
