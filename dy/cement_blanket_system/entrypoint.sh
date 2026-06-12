#!/bin/bash
# Docker 容器启动脚本
# 水泥毯产品-地质-案例综合数据库与适配分析系统
set -e

# ⭐ 强制 UTF-8 编码（防止中文乱码）
export LANG=C.UTF-8
export LC_ALL=C.UTF-8
export PYTHONIOENCODING=utf-8

echo "============================================"
echo "  水泥毯产品-地质-案例综合数据库系统"
echo "  Cement Blanket Integrated Database System"
echo "============================================"
echo "  编码: $LANG"

# 获取端口配置
PORT=${PORT:-8501}
echo "📍 服务端口: $PORT"

# 检查数据库是否已初始化
if [ ! -f /app/database/cement_blanket.db ]; then
    echo "📦 数据库未初始化，正在检查 Excel 文件..."
    # 查找 Excel 文件
    EXCEL_FILE=$(find /app/data -name "*.xlsx" -type f 2>/dev/null | head -1)
    if [ -n "$EXCEL_FILE" ]; then
        echo "📖 找到 Excel 文件: $EXCEL_FILE"
        echo "⏳ 正在导入数据到 SQLite..."
        python import_excel.py
        echo "✅ 数据库初始化完成"
    else
        echo "⚠️ 未找到 Excel 文件，仅创建空数据库"
        python -c "from database import create_tables; create_tables()"
    fi
else
    echo "✅ 数据库已就绪"
fi

# 确保目录存在
mkdir -p /app/outputs /app/logs

# 显示配置信息
echo "🔐 认证模式: ${AUTH_MODE:-none}"
echo "🌐 联网查询: ${SEARCH_ENABLED:-true}"
if [ -n "${HTTP_PROXY}" ]; then
    echo "🔗 HTTP 代理: ${HTTP_PROXY}"
fi
echo ""

# 启动 Streamlit
echo "🚀 启动系统..."
exec python -m streamlit run app.py \
    --server.port=${PORT} \
    --server.address=0.0.0.0 \
    --server.headless=true \
    --server.enableCORS=${ENABLE_CORS:-false} \
    --server.enableXsrfProtection=${ENABLE_XSRF:-false} \
    --browser.gatherUsageStats=false
