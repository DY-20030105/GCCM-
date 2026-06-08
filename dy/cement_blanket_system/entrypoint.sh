#!/bin/bash
# Docker 容器启动脚本
set -e

echo "============================================"
echo "  水泥毯产品-地质-案例综合数据库系统"
echo "  Cement Blanket Integrated Database System"
echo "============================================"

# 检查数据库是否已初始化
if [ ! -f /app/database/cement_blanket.db ]; then
    echo "📦 首次运行，正在初始化数据库..."
    python import_excel.py
    echo "✅ 数据库初始化完成"
else
    echo "✅ 数据库已就绪"
fi

# 启动 Streamlit
echo "🚀 启动系统..."
exec python -m streamlit run app.py \
    --server.port=${PORT:-8501} \
    --server.address=0.0.0.0 \
    --server.headless=true \
    --server.enableCORS=false \
    --server.enableXsrfProtection=false \
    --browser.gatherUsageStats=false
