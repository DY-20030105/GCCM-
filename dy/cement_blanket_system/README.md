# 水泥毯产品-地质-案例综合数据库与适配分析系统

面向科研项目的**产品—地质—案例**综合数据库与可视化查询系统。

## 核心分析逻辑

```
地质工程条件 → 主控风险 → 应用场景 → 性能需求
→ 推荐产品等级 → 推荐厚度 → 工程案例证据 → 适配结论 → 风险控制措施
```

## 系统功能

| 页面 | 功能 |
|------|------|
| 🏠 首页 Dashboard | 数据库总览、KPI指标、分布图表 |
| 📦 产品性能查询 | 按厂家/规格/ASTM/厚度/强度筛选产品 |
| 🌍 地质工程条件查询 | 按地层/水敏性/风险查询地质条件 |
| ⛰️ 边坡工点风险查询 | 按合同段/里程/地层查询边坡工点 |
| 📋 工程案例查询 | 按国家/场景/年份查询国内外案例 |
| 🎯 场景需求矩阵 | 查询各场景性能需求与不适用边界 |
| 🔗 适配分析（核心） | 地质→场景→产品→案例联动分析 |
| 📊 适配评分 | 方案比选、综合评分、雷达图 |
| 📚 文献资料 | 标准/论文/产品资料管理 |
| 🌐 **联网查询（NEW）** | **在线检索最新标准、论文、产品、案例** |
| 🔍 全局搜索 | 跨表关键词搜索 |

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 放置 Excel 文件

将 `水泥毯产品-地质-案例综合数据库.xlsx` 放置在 `data/` 目录下：

```
cement_blanket_system/
├── data/
│   └── 水泥毯产品-地质-案例综合数据库.xlsx
```

### 3. 导入数据库

```bash
cd cement_blanket_system
python import_excel.py
```

该脚本会：
- 读取 Excel 所有 10 个工作表
- 检查数据质量（缺失值、重复值、异常值）
- 清洗和标准化数据（字段名英文化、数值提取等）
- 导入 SQLite 数据库

### 4. 启动系统

```bash
streamlit run app.py
```

浏览器访问 `http://localhost:8501`

### 5. 分享给团队（公网访问）

**方式一：局域网共享**（同WiFi/办公室网络）
```bash
python deploy.py
```
启动后侧边栏会显示局域网地址，其他设备直接访问即可。

**方式二：ngrok 公网隧道**（远程协作，免费）
```bash
# 先安装 ngrok: https://ngrok.com/download
python deploy.py --ngrok
```
启动后会生成临时公网URL（如 `https://xxxx.ngrok.io`），任何人可通过互联网访问。

**方式三：Cloudflare Tunnel**（更稳定）
```bash
cloudflared tunnel --url http://localhost:8501
```

## 联网查询功能

系统新增 **🌐 联网查询** 页面，支持：

- **🌍 网页搜索**: 通过 DuckDuckGo 检索水泥毯/GCCM 最新项目、产品信息
- **📄 学术论文**: 通过 Semantic Scholar API 检索学术论文（免费，无需Key）
- **📏 ASTM标准**: 内置水泥毯相关 ASTM 标准库 + 在线补充检索
- **⚡ 快速查询**: 预设常用检索词一键查询

## 项目文件结构

```
cement_blanket_system/
│
├── app.py                  # Streamlit 主应用（10个页面）
├── database.py             # SQLite 数据库连接与表结构
├── data_cleaning.py        # 数据清洗、标准化、字段映射
├── import_excel.py         # Excel → SQLite 导入主脚本
├── queries.py              # 数据库查询接口
├── visualization.py        # Plotly 可视化图表（12+图表）
├── online_search.py        # 联网检索模块（NEW）
├── deploy.py               # 公网部署工具（NEW）
├── requirements.txt        # Python 依赖
├── README.md               # 本文件
├── .streamlit/
│   └── config.toml         # Streamlit 配置（外网访问）
│
├── data/
│   └── 水泥毯产品-地质-案例综合数据库.xlsx
│
├── database/
│   └── cement_blanket.db   # SQLite 数据库文件（自动生成）
│
└── outputs/                # 查询结果导出目录
```

## 数据表结构

| 表名 | 来源Sheet | 主键 | 记录数 |
|------|-----------|------|--------|
| products | 01_产品性能库 | product_id | 16 |
| geology_conditions | 02_地质工程条件库 | strata_id | 11 |
| slope_risk_points | 03_边坡工点风险库 | slope_id | 10 |
| engineering_cases | 04_案例库_标准化 | case_id | 11 |
| scenario_requirements | 05_场景需求矩阵 | scenario_id | 5 |
| adaptation_matrix | 06_产品地质案例适配矩阵 | adaptation_id | 8 |
| scoring_templates | 07_评分模板 | scheme_id | 4 |
| references_lib | 08_资料来源与文献 | ref_id | 13 |
| field_dictionary | 09_字段字典 | id | 7 |
| field_mapping | 自动生成 | id | ~80 |

## 可视化图表

1. 不同产品厚度对比柱状图
2. 不同产品单位面积质量对比图
3. 不同ASTM类型产品数量统计（饼图）
4. 不同应用场景案例数量统计
5. 不同地层对应的推荐产品等级
6. 不同水敏性条件下的推荐厚度分布
7. 工程案例按国家/地区分布（地图）
8. 工程案例按年份分布（折线图）
9. 适配评分雷达图 / 柱状图
10. 产品—地质—场景适配桑基图 / 网络关系图
11. 产品厚度范围图（含min/max）
12. 主控风险分布统计

## 数据标准化说明

### 字段名规范

- **数据库底层**: 英文 snake_case（如 `thickness_mm`, `compressive_strength_mpa`）
- **前端显示**: 中文名称（如 `厚度_mm`, `抗压强度_MPa`）
- **映射表**: `field_mapping` 表记录中英对应关系

### 数值提取

对半结构化字段（如 `≥1.1`, `8~10`, `约35–40`），同时保留原始字段和计算字段：
- `thickness_mm`（均值）
- `thickness_mm_min`（最小值）
- `thickness_mm_max`（最大值）

### 名称标准化

- 地层名称: 统一格式 `填筑土(Qml)`, `残积层(Qel)` 等
- 场景名称: 去除换行和多余空格

## 技术栈

- **Python 3.10+**
- **Streamlit**: Web 前端框架
- **SQLite**: 本地数据库
- **Pandas**: 数据处理
- **Plotly**: 交互式图表
- **OpenPyXL**: Excel 读取
- **Docker**: 容器化部署

---

## 🚀 三种部署方式

### 方式一：Docker 一键部署（推荐）

适合：团队服务器、云服务器、NAS

```bash
# 1. 构建并启动
docker-compose up -d

# 2. 查看状态
docker-compose ps

# 3. 查看日志
docker-compose logs -f

# 4. 停止
docker-compose down
```

访问 `http://服务器IP:8501`。

**启用密码保护**：

```bash
# 设置环境变量
export APP_PASSWORD=mypassword123
export AUTH_MODE=single
docker-compose up -d
```

**生产环境（带 Nginx 反向代理 + 80端口）**：

```bash
docker-compose --profile production up -d
```

访问 `http://服务器IP`（无需加端口号）。

---

### 方式二：云服务器部署

适合：阿里云、腾讯云等国内云服务器

```bash
# 1. SSH 登录服务器
# 2. 安装 Docker
curl -fsSL https://get.docker.com | bash

# 3. 上传项目文件夹到服务器
scp -r cement_blanket_system/ user@server:/opt/

# 4. 在服务器上启动
cd /opt/cement_blanket_system
docker-compose up -d

# 5. 配置安全组开放 8501（或 80）端口
# 6. （可选）配置域名 DNS 解析到服务器 IP
# 7. （可选）用 Let's Encrypt 配置 HTTPS
```

---

### 方式三：本地 Python 直接运行

适合：个人使用、开发调试

```bash
pip install -r requirements.txt
python import_excel.py
streamlit run app.py
```

---

## 🔐 用户认证

系统支持三种认证模式（通过环境变量 `AUTH_MODE` 控制）：

| 模式 | 配置 | 适用 |
|------|------|------|
| 无密码 | `AUTH_MODE=none`（默认） | 内网可信环境 |
| 单密码 | `AUTH_MODE=single` + `APP_PASSWORD=xxx` | 小团队共享 |
| 多用户 | `AUTH_MODE=multi`（修改 auth.py 中用户列表） | 课题组分级管理 |

启用认证后，打开系统会先显示登录页面。

---

## 后续可扩展建议

1. **移动端适配**: 使用 Streamlit 的 responsive 特性优化移动端布局
2. **权限管理**: 添加用户登录和权限分级
3. **AI 推荐引擎**: 基于历史评分数据训练产品推荐模型
4. **3D 地质可视化**: 使用 PyDeck/Deck.gl 展示边坡三维模型
5. **在线部署**: 部署到 Streamlit Cloud 或自建服务器
6. **API 接口**: 使用 FastAPI 提供 RESTful API
7. **实时数据同步**: 对接野外采集数据的自动入库
8. **报告生成**: 自动生成适配分析报告（PDF/Word）
9. **BIM 集成**: 导出 IFC 格式用于 BIM 平台
