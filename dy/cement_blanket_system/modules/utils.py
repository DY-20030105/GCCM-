"""
工具模块 — 日志记录、数据校验、通用辅助函数
水泥毯产品-地质-案例综合数据库与适配分析系统
"""

import os
import sys
import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path
from datetime import datetime
from functools import wraps
import time

# ── 项目根目录 ──
PROJECT_ROOT = Path(__file__).parent.parent.absolute()

# ── 日志系统 ──

_logger_initialized = False


def setup_logging(log_level="INFO", log_file=None):
    """
    初始化日志系统
    日志同时输出到控制台和文件（支持轮转）
    """
    global _logger_initialized
    if _logger_initialized:
        return

    if log_file is None:
        log_file = PROJECT_ROOT / "logs" / "system.log"

    # 确保日志目录存在
    log_file = Path(log_file)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    # 获取根日志器
    logger = logging.getLogger("cement_blanket")
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # 日志格式
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 文件处理器（轮转：10MB/文件，保留5个备份）
    file_handler = RotatingFileHandler(
        str(log_file), maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    _logger_initialized = True
    logger.info(f"日志系统已初始化，级别: {log_level}, 文件: {log_file}")
    return logger


def get_logger(name="cement_blanket"):
    """获取日志器实例"""
    return logging.getLogger(name)


# ── 数据校验函数 ──

def validate_required(value, field_name):
    """
    校验必填字段
    返回: (is_valid, error_message)
    """
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return False, f"❌ 字段「{field_name}」为必填项，不能为空。"
    return True, ""


def validate_unique(value, table_name, field_name, conn, exclude_id=None, exclude_field=None):
    """
    校验字段值唯一性
    exclude_id: 排除的记录ID（用于修改时排除自身）
    exclude_field: 主键字段名
    返回: (is_unique, error_message)
    """
    cursor = conn.execute(
        f"SELECT COUNT(*) FROM {table_name} WHERE {field_name} = ?", (value,)
    )
    count = cursor.fetchone()[0]

    if exclude_id is not None and exclude_field is not None:
        # 检查是否与自身冲突
        cursor = conn.execute(
            f"SELECT COUNT(*) FROM {table_name} WHERE {field_name} = ? AND {exclude_field} != ?",
            (value, exclude_id)
        )
        count = cursor.fetchone()[0]

    if count > 0:
        return False, f"❌ 字段「{field_name}」的值「{value}」已存在，请使用其他值。"
    return True, ""


def validate_numeric(value, field_name, min_val=None, max_val=None):
    """
    校验数值字段
    返回: (is_valid, parsed_value, error_message)
    """
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return True, None, ""  # 允许空值

    try:
        num = float(value)
    except (ValueError, TypeError):
        return False, None, f"❌ 字段「{field_name}」应为数值类型，当前值为「{value}」。"

    if min_val is not None and num < min_val:
        return False, num, f"❌ 字段「{field_name}」的值 {num} 不能小于 {min_val}。"
    if max_val is not None and num > max_val:
        return False, num, f"❌ 字段「{field_name}」的值 {num} 不能大于 {max_val}。"

    return True, num, ""


def validate_record(table_name, data_dict, conn, is_update=False, original_id=None, id_field=None):
    """
    单条记录综合校验
    返回: (is_valid, list_of_errors)
    """
    from config import VALIDATION_REQUIRED, VALIDATION_UNIQUE, VALIDATION_RANGES

    errors = []

    # 必填字段检查
    required = VALIDATION_REQUIRED.get(table_name, [])
    for field in required:
        val = data_dict.get(field)
        ok, msg = validate_required(val, field)
        if not ok:
            errors.append(msg)

    # 唯一性检查
    unique = VALIDATION_UNIQUE.get(table_name, [])
    for field in unique:
        val = data_dict.get(field)
        if val is not None and (isinstance(val, str) and val.strip() != ""):
            exclude_id = original_id if is_update else None
            exclude_fld = id_field if is_update else None
            ok, msg = validate_unique(val, table_name, field, conn, exclude_id, exclude_fld)
            if not ok:
                errors.append(msg)

    # 数值范围检查
    ranges = VALIDATION_RANGES
    for field, rule in ranges.items():
        if field in data_dict:
            ok, _, msg = validate_numeric(
                data_dict[field], field,
                min_val=rule.get("min"), max_val=rule.get("max")
            )
            if not ok:
                errors.append(msg)

    return len(errors) == 0, errors


# ── 通用辅助函数 ──

def safe_execute(func, default_return=None, log_error=True):
    """
    安全执行函数装饰器/包装器
    捕获所有异常，记录日志，返回默认值
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            if log_error:
                logger = get_logger()
                logger.error(f"函数 {func.__name__} 执行异常: {e}", exc_info=True)
            return default_return
    return wrapper


def format_timestamp(ts=None):
    """格式化时间戳"""
    if ts is None:
        ts = datetime.now()
    return ts.strftime("%Y-%m-%d %H:%M:%S")


def get_file_age_text(filepath):
    """获取文件最后修改时间的描述文字"""
    path = Path(filepath)
    if not path.exists():
        return "文件不存在"
    mtime = datetime.fromtimestamp(path.stat().st_mtime)
    delta = datetime.now() - mtime
    if delta.days > 30:
        return f"{mtime.strftime('%Y-%m-%d')}（{delta.days} 天前）"
    elif delta.days > 0:
        return f"{delta.days} 天前"
    elif delta.seconds > 3600:
        return f"{delta.seconds // 3600} 小时前"
    else:
        return f"{max(delta.seconds // 60, 1)} 分钟前"


def ensure_dir(dir_path):
    """确保目录存在"""
    Path(dir_path).mkdir(parents=True, exist_ok=True)


# ── 数据库操作日志 ──

def log_db_operation(action, table_name, details, user="管理员", success=True):
    """
    写数据库操作日志到 logs/database_ops.log

    参数:
        action: 操作类型（新增/编辑/删除/批量删除/导入/覆盖/导出）
        table_name: 目标表名
        details: 详细信息（影响记录数、主键值等）
        user: 操作用户
        success: 是否成功
    """
    log_dir = PROJECT_ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "database_ops.log"

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    status = "成功" if success else "失败"
    line = f"[{timestamp}] [{status}] 用户:{user} | {action} | 表:{table_name} | {details}\n"

    try:
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:
        pass  # 日志写入失败不影响主流程


def get_recent_db_ops(n=20):
    """
    获取最近 N 条数据库操作日志
    返回: list[str]
    """
    log_file = PROJECT_ROOT / "logs" / "database_ops.log"
    if not log_file.exists():
        return []
    try:
        with open(log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
        return lines[-n:]
    except Exception:
        return []


# ── 网络工具 ──

def get_local_ip():
    """获取本机局域网 IP"""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def check_port_available(port):
    """检查端口是否可用"""
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("0.0.0.0", port))
        sock.close()
        return True
    except OSError:
        return False


# ── 初始化日志 ──
# 注意：不在此处自动初始化日志，由 app.py 显式调用 setup_logging()
# 如果直接运行 utils.py 进行测试，才自动初始化
if __name__ == "__main__":
    setup_logging(log_level="DEBUG")
    logger = get_logger(__name__)
    logger.info("日志系统测试")
else:
    logger = get_logger(__name__)
