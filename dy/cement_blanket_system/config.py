"""
配置加载模块 — 从 config.yaml 读取所有配置
支持环境变量覆盖（环境变量优先级高于配置文件）
"""

import os
import sys
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.absolute()

# 配置文件路径
CONFIG_FILE = PROJECT_ROOT / "config.yaml"

# ── 尝试加载 YAML 配置 ──
_config = {}

try:
    import yaml
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            _config = yaml.safe_load(f) or {}
except ImportError:
    # 如果没有 PyYAML，使用简易配置
    _config = {}


def _get_nested(d, *keys, default=None):
    """从嵌套字典中安全获取值"""
    for key in keys:
        if isinstance(d, dict):
            d = d.get(key, {})
        else:
            return default
    return d if d != {} else default


# ── 系统配置 ──
SYSTEM_NAME = os.environ.get("APP_NAME", _get_nested(_config, "system", "name", default="水泥毯综合数据库系统"))
SYSTEM_VERSION = _get_nested(_config, "system", "version", default="2026-06-10")
DEBUG = os.environ.get("DEBUG", str(_get_nested(_config, "system", "debug", default=False))).lower() == "true"

# ── 服务器配置 ──
SERVER_HOST = os.environ.get("SERVER_HOST", _get_nested(_config, "server", "host", default="0.0.0.0"))
SERVER_PORT = int(os.environ.get("PORT", _get_nested(_config, "server", "port", default=8501)))
ENABLE_CORS = os.environ.get("ENABLE_CORS", str(_get_nested(_config, "server", "enable_cors", default=False))).lower() == "true"
ENABLE_XSRF = os.environ.get("ENABLE_XSRF", str(_get_nested(_config, "server", "enable_xsrf", default=False))).lower() == "true"

# ── 数据库配置 ──
DB_TYPE = os.environ.get("DB_TYPE", _get_nested(_config, "database", "type", default="sqlite"))
DB_PATH = PROJECT_ROOT / _get_nested(_config, "database", "sqlite", "path", default="database/cement_blanket.db")
DB_PATH = Path(os.environ.get("DB_PATH", str(DB_PATH)))
DB_WAL_MODE = _get_nested(_config, "database", "sqlite", "wal_mode", default=True)

# ── 联网查询配置 ──
SEARCH_ENABLED = os.environ.get("SEARCH_ENABLED", str(_get_nested(_config, "online_search", "enabled", default=True))).lower() == "true"
SEARCH_MODE = os.environ.get("SEARCH_MODE", _get_nested(_config, "online_search", "mode", default="auto"))
SEARCH_TIMEOUT = int(os.environ.get("SEARCH_TIMEOUT", _get_nested(_config, "online_search", "timeout", default=15)))
SEARCH_MAX_RETRIES = int(os.environ.get("SEARCH_MAX_RETRIES", _get_nested(_config, "online_search", "max_retries", default=2)))
SEARCH_BACKENDS = _get_nested(_config, "online_search", "search_backends", default=["ddgs"])
SEARCH_PROXY = os.environ.get("HTTP_PROXY", _get_nested(_config, "online_search", "proxy", default=""))

# API Keys（优先从环境变量读取）
BING_API_KEY = os.environ.get("BING_API_KEY", _get_nested(_config, "online_search", "bing_api_key", default=""))
TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY", _get_nested(_config, "online_search", "tavily_api_key", default=""))
SERPAPI_API_KEY = os.environ.get("SERPAPI_API_KEY", _get_nested(_config, "online_search", "serpapi_api_key", default=""))

# ── 认证配置 ──
AUTH_MODE = os.environ.get("AUTH_MODE", _get_nested(_config, "auth", "mode", default="none"))
APP_PASSWORD = os.environ.get("APP_PASSWORD", _get_nested(_config, "auth", "single_password", default=""))
SESSION_TIMEOUT = int(os.environ.get("SESSION_TIMEOUT", _get_nested(_config, "auth", "session_timeout", default=86400)))
MULTI_USERS = _get_nested(_config, "auth", "multi_users", default={})

# ── 导入导出配置 ──
EXCEL_FILE = PROJECT_ROOT / _get_nested(_config, "import_export", "excel_file", default="data/水泥毯产品-地质-案例综合数据库.xlsx")
EXPORT_DIR = PROJECT_ROOT / _get_nested(_config, "import_export", "export_dir", default="outputs")
SHEET_TABLE_MAP = _get_nested(_config, "import_export", "sheet_table_mapping", default={})

# ── 日志配置 ──
LOG_LEVEL = os.environ.get("LOG_LEVEL", _get_nested(_config, "logging", "level", default="INFO"))
LOG_FILE = PROJECT_ROOT / _get_nested(_config, "logging", "file", default="logs/system.log")

# ── 国内规范配置 ──
DOMESTIC_STANDARDS_AUTO_UPDATE = _get_nested(_config, "domestic_standards", "auto_update", default=True)
DOMESTIC_STANDARDS_SAVE_TO_DB = _get_nested(_config, "domestic_standards", "save_to_database", default=True)
DOMESTIC_STANDARDS_TABLE = _get_nested(_config, "domestic_standards", "table_name", default="domestic_standards")
DOMESTIC_STANDARDS_MAX_RESULTS = int(_get_nested(_config, "domestic_standards", "max_results_per_keyword", default=10))
DOMESTIC_STANDARDS_QUICK_ENTRIES = _get_nested(_config, "domestic_standards", "quick_entries", default=[])

# ── 数据校验配置 ──
VALIDATION_REQUIRED = _get_nested(_config, "validation", "required_fields", default={})
VALIDATION_UNIQUE = _get_nested(_config, "validation", "unique_fields", default={})
VALIDATION_RANGES = _get_nested(_config, "validation", "numeric_ranges", default={})


def get_config_summary():
    """获取配置摘要（用于系统管理页面展示）"""
    return {
        "系统名称": SYSTEM_NAME,
        "版本": SYSTEM_VERSION,
        "数据库类型": DB_TYPE,
        "数据库路径": str(DB_PATH),
        "服务器地址": f"{SERVER_HOST}:{SERVER_PORT}",
        "联网查询": "已启用" if SEARCH_ENABLED else "已禁用",
        "搜索模式": SEARCH_MODE,
        "搜索后端": ", ".join(SEARCH_BACKENDS),
        "认证模式": AUTH_MODE if AUTH_MODE != "none" else "无认证（开放访问）",
        "日志级别": LOG_LEVEL,
        "日志文件": str(LOG_FILE),
        "国内规范自动更新": "已启用" if DOMESTIC_STANDARDS_AUTO_UPDATE else "已禁用",
        "国内规范快速入口数": len(DOMESTIC_STANDARDS_QUICK_ENTRIES) if DOMESTIC_STANDARDS_QUICK_ENTRIES else "使用默认",
    }


def get_online_search_config():
    """获取联网查询配置"""
    return {
        "enabled": SEARCH_ENABLED,
        "mode": SEARCH_MODE,
        "timeout": SEARCH_TIMEOUT,
        "max_retries": SEARCH_MAX_RETRIES,
        "backends": SEARCH_BACKENDS,
        "bing_key": BING_API_KEY,
        "tavily_key": TAVILY_API_KEY,
        "serpapi_key": SERPAPI_API_KEY,
    }
