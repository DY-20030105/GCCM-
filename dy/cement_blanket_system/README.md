# 🏗️ 水泥毯产品-地质-案例综合数据库与适配分析系统

面向科研与工程项目的 **产品—地质—案例** 综合数据库与可视化查询系统。

## 核心分析逻辑

```
地质工程条件 → 主控风险 → 应用场景 → 性能需求
→ 推荐产品等级 → 推荐厚度 → 工程案例证据 → 适配结论 → 风险控制措施
```

---

## 📋 目录

1. [系统功能](#系统功能)
2. [用户角色说明](#用户角色说明)
3. [本地运行方式](#本地运行方式)
4. [甲方服务器部署方式](#甲方服务器部署方式)
5. [Docker 部署方式](#docker-部署方式)
6. [数据库维护方式](#数据库维护方式)
7. [联网查询配置方式](#联网查询配置方式)
8. [用户权限说明](#用户权限说明)
9. [配置文件说明](#配置文件说明)
10. [项目文件结构](#项目文件结构)
11. [后续扩展建议](#后续扩展建议)

---

## 系统功能

| 页面 | 功能 | 权限 |
|------|------|------|
| 🏠 首页 Dashboard | 数据库总览、KPI指标、系统状态、图表 | 所有人 |
| 📦 产品性能查询 | 按厂家/规格/ASTM/厚度/强度筛选产品 | 所有人 |
| 🌍 地质工程条件查询 | 按地层/水敏性/风险查询地质条件 | 所有人 |
| ⛰️ 边坡工点风险查询 | 按合同段/里程/地层查询边坡工点 | 所有人 |
| 📋 工程案例查询 | 按国家/场景/年份查询国内外案例 | 所有人 |
| 🎯 场景需求矩阵 | 查询各场景性能需求与不适用边界 | 所有人 |
| 🔗 适配分析（核心） | 地质→场景→产品→案例联动分析 | 所有人 |
| 📊 适配评分 | 方案比选、综合评分、雷达图 | 所有人 |
| 📚 文献资料 | 标准/论文/产品资料管理 | 所有人 |
| 🌐 联网查询 | 在线检索最新标准、论文、产品、案例 | 所有人 |
| 🔍 全局搜索 | 跨表关键词搜索 | 所有人 |
| ✏️ 数据编辑管理 | 在线增删改查数据、导入导出 Excel | **仅管理员** |
| ⚙️ 系统管理 | 系统状态、数据库维护、配置查看 | **仅管理员** |

## 用户角色说明

| 角色 | 权限 | 默认账号 |
|------|------|----------|
| 管理员 (admin) | 增删改查、导入导出、系统配置、数据编辑 | `admin` / `cement2026` |
| 普通用户 (viewer) | 查询、筛选、查看图表、导出结果 | `viewer` / `viewer2026` |

> 角色配置在 `config.yaml` 的 `auth.multi_users` 部分，可直接修改密码。

---

## 本地运行方式

### 1. 环境要求

- Python 3.10+
- 操作系统：Windows / macOS / Linux

### 2. 安装依赖

```bash
cd cement_blanket_system
pip install -r requirements.txt
```

### 3. 导入数据

将 `水泥毯产品-地质-案例综合数据库.xlsx` 放置在 `data/` 目录下，然后运行：

```bash
python import_excel.py
```

该脚本会：
- 读取 Excel 所有工作表的原始数据
- 执行数据清洗（字段名英文化、数值提取、标准化）
- 创建 SQLite 数据库并导入所有数据
- 生成数据质量报告

### 4. 启动系统

```bash
streamlit run app.py
```

浏览器访问 `http://localhost:8501`

### 5. 局域网共享（同 WiFi/办公室）

直接分享侧边栏显示的局域网地址即可，例如 `http://192.168.1.100:8501`。

或使用部署工具：

```bash
python deploy.py            # 局域网共享模式
python deploy.py --ngrok    # 生成公网隧道（需安装 ngrok）
```

---

## 甲方服务器部署方式

### 前提条件

- 一台 Linux/Windows 服务器（内网即可，无需公网）
- 安装 Docker 和 Docker Compose
- 开放服务器防火墙上对应端口

### 部署步骤

#### 第 1 步：安装 Docker

```bash
# Linux (Ubuntu/Debian)
curl -fsSL https://get.docker.com | bash
sudo apt install docker-compose -y

# Windows Server
# 下载 Docker Desktop: https://www.docker.com/products/docker-desktop
```

#### 第 2 步：上传项目文件

将 `cement_blanket_system/` 整个文件夹上传到服务器：

```bash
# 示例：上传到 /opt/
scp -r cement_blanket_system/ user@服务器IP:/opt/
```

或者使用 U盘、共享文件夹等方式拷贝。

#### 第 3 步：修改配置文件

在服务器上编辑 `config.yaml`：

```bash
cd /opt/cement_blanket_system
nano config.yaml
```

**必须修改的配置**：

```yaml
# 端口（如果 8501 已被占用）
server:
  port: 8501

# 认证模式（建议启用密码）
auth:
  mode: "multi"          # 改为 multi 启用多用户
  multi_users:
    admin:
      password: "你的管理密码"      # ⚠️ 请修改！
      role: "admin"
      display_name: "管理员"
    viewer:
      password: "你的查看密码"      # ⚠️ 请修改！
      role: "viewer"
      display_name: "查看用户"

# 联网查询（如果服务器无公网）
online_search:
  enabled: false         # 设置为 false 关闭联网查询
  mode: "offline"
  search_backends:
    - "local_only"       # 仅使用本地资料库
```

#### 第 4 步：启动系统

```bash
cd /opt/cement_blanket_system

# 基础模式（8501端口访问）
docker-compose up -d

# 生产模式（带 Nginx 反向代理，80端口）
docker-compose --profile production up -d
```

#### 第 5 步：访问系统

- **基础模式**: `http://服务器内网IP:8501`
- **生产模式**: `http://服务器内网IP`（无需端口号）

#### 第 6 步：开放防火墙端口（如需要）

```bash
# Linux (firewalld)
sudo firewall-cmd --add-port=8501/tcp --permanent
sudo firewall-cmd --reload

# Linux (iptables)
sudo iptables -A INPUT -p tcp --dport 8501 -j ACCEPT

# Windows
# 控制面板 → Windows Defender 防火墙 → 高级设置 → 入站规则 → 新建规则 → 端口 TCP 8501
```

---

## Docker 部署方式

### 快速启动

```bash
# 1. 确保 data/ 目录下有 Excel 文件（首次启动时导入）
# 2. 构建并启动
docker-compose up -d

# 3. 查看状态
docker-compose ps

# 4. 查看日志
docker-compose logs -f cement-blanket-app

# 5. 停止
docker-compose down
```

### 启用密码保护

```bash
# 方式1：通过环境变量
export AUTH_MODE=single
export APP_PASSWORD=my_password_123
docker-compose up -d

# 方式2：修改 docker-compose.yml 中的 environment 部分
```

### 生产环境（带 Nginx 80端口）

```bash
docker-compose --profile production up -d
```

访问 `http://服务器IP` 即可（80端口，无需加端口号）。

### 自定义端口

```bash
# 通过环境变量指定端口
export PORT=8080
docker-compose up -d
# 访问: http://服务器IP:8080
```

---

## 数据库维护方式

### 备份数据库

**方式 1：通过系统界面**

管理员登录 → ⚙️ 系统管理 → 数据库维护 → 点击"创建备份"

备份文件保存在 `outputs/backups/` 目录。

**方式 2：命令行**

```bash
# 直接复制数据库文件
cp database/cement_blanket.db outputs/backups/cement_blanket_backup_$(date +%Y%m%d).db
```

**方式 3：导出 Excel**

管理员登录 → ✏️ 数据编辑管理 → 导入导出 → 下载完整数据库 Excel

### 导入 Excel

**方式 1：通过系统界面（推荐）**

管理员登录 → ⚙️ 系统管理 → 数据库维护 → 上传 Excel → 开始批量导入

**方式 2：命令行**

```bash
python import_excel.py
```

### 导出 Excel

**方式 1：通过系统界面**

管理员登录 → ✏️ 数据编辑管理 → 导入导出 → 导出当前表/完整数据库

**方式 2：命令行**

```bash
python -c "from modules.import_export import export_db_to_excel; export_db_to_excel('outputs/数据库导出.xlsx')"
```

### 恢复数据

```bash
# 1. 停止系统
docker-compose down

# 2. 恢复备份
cp outputs/backups/cement_blanket_backup_20260610.db database/cement_blanket.db

# 3. 重启系统
docker-compose up -d
```

---

## 联网查询配置方式

### 方案 1：使用免费搜索（默认，无需 API Key）

系统默认使用 **DuckDuckGo** 搜索（通过 `ddgs` 库），免费无需 API Key。

> ⚠️ DuckDuckGo 搜索在国内可能不稳定。如果搜索频繁失败，建议切换到方案 2 或方案 3。

### 方案 2：配置 Bing Search API（推荐）

1. 创建 Azure 账号：https://portal.azure.com
2. 创建 Bing Search v7 资源
3. 获取 API Key

配置方式（选其一）：

```bash
# 方式 A：环境变量
export BING_API_KEY=your_azure_key_here

# 方式 B：修改 config.yaml
online_search:
  search_backends:
    - "bing"
  bing_api_key: "your_azure_key_here"
```

### 方案 3：配置 Tavily Search API

1. 注册 Tavily：https://tavily.com
2. 获取 API Key（有免费额度）

```bash
export TAVILY_API_KEY=your_tavily_key
```

### 方案 4：无公网环境（仅本地资料库）

如果甲方服务器**无法访问公网**（内网隔离），配置：

```yaml
# config.yaml
online_search:
  enabled: false
  mode: "offline"
  search_backends:
    - "local_only"
```

此时系统：
- 联网查询页面仅显示内置知识库和本地资料库
- 联网搜索区域显示"联网查询已禁用"提示
- 系统不会尝试发起网络请求
- 用户仍可使用本地数据库中的文献、案例、适配规则进行检索

### 方案 5：自动模式（推荐默认）

```yaml
online_search:
  mode: "auto"   # 自动检测网络，在线时联网搜索，离线时回退本地
```

系统会：
1. 尝试调用配置的搜索后端
2. 如果全部失败，自动回退到本地资料库检索
3. 显示清晰的提示："当前网络不可用，以下为本地资料库检索结果"

---

## 用户权限说明

### 默认账号

| 用户名 | 密码 | 角色 |
|--------|------|------|
| admin | cement2026 | 管理员 |
| viewer | viewer2026 | 普通用户（只读） |

> ⚠️ **请立即修改默认密码！** 编辑 `config.yaml` 中 `auth.multi_users` 部分。

### 修改密码

编辑 `config.yaml`：

```yaml
auth:
  mode: "multi"
  multi_users:
    admin:
      password: "新密码"       # 修改这里
      role: "admin"
      display_name: "管理员"
    viewer:
      password: "新密码"       # 修改这里
      role: "viewer"
      display_name: "查看用户"
```

修改后重启系统生效。

### 管理员权限

- ✅ 查询所有数据
- ✅ 新增、修改、删除数据
- ✅ 批量导入 Excel
- ✅ 导出数据
- ✅ 系统配置查看
- ✅ 数据库备份
- ✅ 所有图表和可视化

### 普通用户权限

- ✅ 查询所有数据
- ✅ 筛选和排序
- ✅ 查看所有图表
- ✅ 导出查询结果
- ❌ 不能修改数据
- ❌ 不能访问数据编辑页面
- ❌ 不能访问系统管理页面

### 使用单密码模式

适合小团队，所有人共用一个密码：

```yaml
auth:
  mode: "single"
  single_password: "your_shared_password"
```

或环境变量：

```bash
export AUTH_MODE=single
export APP_PASSWORD=your_shared_password
```

---

## 导入数据常见问题修复

### `line 0: near ")": syntax error` 问题

**2026-06-12 已修复。** 该错误通常由以下原因引起：

1. **Excel 中存在空列/Unnamed 列**：pandas 读取 Excel 时，空列会被自动命名为 `Unnamed: 0`、`Unnamed: 1` 等，这些列名在导入时导致 SQL 拼接异常
2. **字段名包含特殊符号**：空格、括号、斜杠、百分号、中文标点等会导致 SQL 语法错误
3. **重复字段名**：多个列同名导致 SQL 混乱
4. **全空行被插入**：DataFrame 中的全 NaN 行生成 `INSERT INTO table () VALUES ()` 语句

**修复方案**（已实施）：

| 功能 | 文件 | 函数 |
|------|------|------|
| 列名清洗 | `data_cleaning.py` | `clean_column_names()` |
| SQL 安全转义 | `data_cleaning.py` | `quote_identifier()` |
| DataFrame 清洗 | `data_cleaning.py` | `clean_and_validate_dataframe()` |
| 安全建表 | `data_cleaning.py` | `safe_create_table_sql()` |
| 安全插入 | `data_cleaning.py` | `safe_insert_to_table()` |
| 安全导入（带备份） | `modules/import_export.py` | `import_excel_to_db_safe()` |

**使用方式**：

```bash
# 方式 1：通过系统界面导入（推荐）
# 管理员登录 → ⚙️ 系统管理 → 数据库维护 → 上传 Excel → 开始批量导入
# 界面导入已自动使用安全模式

# 方式 2：命令行安全导入
python -c "
from modules.import_export import import_excel_to_db_safe
import_excel_to_db_safe('data/水泥毯产品-地质-案例综合数据库.xlsx')
"

# 方式 3：命令行普通导入（已修复，仍可用）
python import_excel.py
```

**安全导入特性**：
- ✅ 导入前自动备份数据库（`outputs/backups/`）
- ✅ 自动清洗字段名（空格、特殊符号、Unnamed、重复）
- ✅ 自动删除全空行和全空列
- ✅ 自动跳过空 sheet
- ✅ 事务保护，失败自动回滚
- ✅ 详细导入日志（显示 sheet 名称、字段列表、错误详情）

---

## 中国国内规范查询

### 功能概述

联网查询页面（🌐 联网查询）新增"**中国国内规范快速入口**"模块，支持：

1. **13 个快速入口**：水泥毯规范、边坡防护规范、公路/水利/电力/铁路行业标准、地方标准、团体标准、施工工法等
2. **两种检索模式**：
   - **仅本地数据库**：查询 `domestic_standards` 和 `references_lib` 表中的已有规范
   - **本地 + 联网查询**：联网检索公开规范信息并自动更新本地规范库
3. **联网自动去重写入**：按 `standard_code + standard_name` 去重，重复数据不重复插入
4. **数据来源标识**：明确显示结果来自"本地数据库"、"联网查询"还是"本地 + 联网更新"
5. **结果导出**：支持 CSV/Excel 导出
6. **详细摘要展开**：查看规范的完整字段信息

### 快速入口关键词

| 快速入口 | 包含的检索关键词 |
|---------|---------------|
| 水泥毯相关规范 | 水泥毯 工程应用、边坡防护、施工工法 |
| 边坡防护相关规范 | 边坡防护 设计规范、施工技术规范、JTG |
| 排水沟/截水沟/急流槽相关规范 | 排水沟 截水沟 急流槽 施工规范 |
| 水土保持相关规范 | 水土保持 工程措施 规范 |
| 防渗/防冲刷相关规范 | 防渗 工程材料、防冲刷 施工规范 |
| 国家标准 GB/GB/T | GB 土工合成材料、GB/T 边坡工程 |
| 公路行业标准 JTG | JTG 公路 边坡 防护 规范 |
| 水利行业标准 SL | SL 水利 边坡 防护 规范 |
| 电力行业标准 DL/DL/T | DL 电力 边坡 防护 规范 |
| 铁路行业标准 TB/TB/T | TB 铁路 边坡 防护 规范 |
| 地方标准 DB | DB 边坡 防护 施工 规程 |
| 团体标准 T/CECS | T/CECS 边坡 防护 技术 规程 |
| 施工工法 | 水泥毯 铺设施工 质量控制 |

### 重要说明

- ⚠️ 系统只从公开搜索结果中提取可核实的信息，**不会编造**任何规范名称、编号或条文内容
- ⚠️ 如果只查到规范目录而未查到正文，`key_content` 中会注明"仅核实到标准名称/编号，正文内容待核实"
- ⚠️ 与水泥毯非直接相关但与边坡防护、排水、防渗等场景相关的规范也可收录，在 `remarks` 中注明关联依据
- ⚠️ 每条规范记录保留 `source_url`（来源链接）和 `search_time`（检索时间）
- ⚠️ 规范详细信息需要人工核实，系统自动检索结果标记为"待核实"

### 规范记录字段说明

| 字段 | 说明 | 示例 |
|------|------|------|
| standard_id | 系统内部编号 | STD_GB/T_50290 |
| standard_code | 规范编号 | GB/T 50290-2014 |
| standard_name | 规范名称 | 土工合成材料应用技术规范 |
| standard_type | 规范类型 | 国家标准/行业标准/地方标准/团体标准 |
| issuing_authority | 发布单位 | 住房和城乡建设部 |
| issue_date | 发布日期 | 2014 |
| implementation_date | 实施日期 | 2015-04-01 |
| applicable_scope | 适用范围 | 适用于边坡防护、排水工程等 |
| related_scene | 关联应用场景 | 边坡防护、排水沟衬砌 |
| related_risk | 关联风险 | 冲刷、水敏性 |
| related_index | 关联性能指标 | 抗压强度、抗冲刷 |
| key_content | 与水泥毯相关的摘要 | 规范正文中关于…的规定 |
| source_url | 资料来源链接 | https://... |
| search_keyword | 检索关键词 | 水泥毯 边坡防护 规范 |
| search_time | 检索时间 | 2026-06-12 14:30:00 |
| verification_status | 核实状态 | 待核实/已核实/信息不完整 |
| remarks | 备注 | 关联依据说明 |

---

## 配置文件说明（更新）

所有配置集中在 `config.yaml` 中。以下是关键配置说明：

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `server.port` | 服务端口 | 8501 |
| `server.host` | 监听地址 | 0.0.0.0（所有接口） |
| `database.sqlite.path` | 数据库文件路径 | database/cement_blanket.db |
| `auth.mode` | 认证模式 | none |
| `auth.multi_users` | 多用户账号密码 | 见上方 |
| `online_search.enabled` | 启用联网查询 | true |
| `online_search.mode` | 搜索模式 | auto |
| `online_search.search_backends` | 搜索后端优先级 | ["ddgs"] |
| `online_search.bing_api_key` | Bing 搜索 Key | （空） |
| `online_search.tavily_api_key` | Tavily 搜索 Key | （空） |
| `logging.level` | 日志级别 | INFO |
| `logging.file` | 日志文件路径 | logs/system.log |
| `domestic_standards.auto_update` | 联网查询自动更新规范库 | true |
| `domestic_standards.save_to_database` | 规范结果写入数据库 | true |
| `domestic_standards.max_results_per_keyword` | 每关键词最大检索数 | 10 |
| `domestic_standards.quick_entries` | 快速入口配置 | 13个入口 |

**环境变量覆盖**：所有配置都可以通过环境变量覆盖，环境变量名见 `config.py`。

---

## 项目文件结构

```
cement_blanket_system/
│
├── app.py                      # Streamlit 主应用入口
├── config.py                   # 配置加载模块
├── config.yaml                 # 集中配置文件
├── database.py                 # SQLite 数据库连接与表结构
├── data_cleaning.py            # 数据清洗、标准化、字段映射
├── import_excel.py             # Excel → SQLite 导入主脚本
├── queries.py                  # 数据库查询接口
├── visualization.py            # Plotly 可视化图表
├── online_search.py            # 联网检索模块（多后端支持）
├── auth.py                     # 认证模块（备选方案）
├── deploy.py                   # 公网/局域网部署工具
├── requirements.txt            # Python 依赖
├── README.md                   # 本文档
│
├── modules/                    # 业务模块
│   ├── db.py                   # 数据 CRUD 操作
│   ├── import_export.py        # Excel 导入导出（安全模式）
│   ├── domestic_standard_search.py  # 国内规范联网查询模块
│   └── utils.py                # 日志、校验、工具函数
│
├── data/                       # 数据文件
│   └── 水泥毯产品-地质-案例综合数据库.xlsx
│
├── database/                   # SQLite 数据库
│   └── cement_blanket.db
│
├── outputs/                    # 导出结果
│   ├── 导出结果/
│   └── backups/
│
├── logs/                       # 运行日志
│   └── system.log
│
├── Dockerfile                  # Docker 镜像构建文件
├── docker-compose.yml          # Docker Compose 编排
├── nginx.conf                  # Nginx 反向代理配置
├── entrypoint.sh               # Docker 容器启动脚本
├── start_and_share.bat         # Windows 一键启动脚本
│
└── .streamlit/
    └── config.toml             # Streamlit 运行时配置
```

---

## 后续扩展建议

1. **升级 PostgreSQL**：当使用人数超过 15 人时，将 `database.type` 改为 `postgresql`，提升并发性能
2. **FastAPI 后端**：如需移动端 API 或第三方系统集成，可用 FastAPI 封装数据库操作
3. **用户管理界面**：在系统管理中增加 Web UI 管理用户账号
4. **自动报告生成**：基于适配分析结果自动生成 Word/PDF 报告
5. **3D 边坡可视化**：使用 PyDeck/Deck.gl 展示边坡工点三维模型
6. **数据同步**：对接野外数据采集系统，自动入库
7. **AI 推荐引擎**：基于历史评分数据训练产品推荐模型
8. **BIM 集成**：导出 IFC 格式用于 BIM 设计平台

---

## 技术栈

- **Python 3.10+** — 开发语言
- **Streamlit** — Web 前端框架
- **SQLite** — 本地数据库（可升级到 PostgreSQL）
- **Pandas** — 数据处理
- **Plotly** — 交互式图表
- **OpenPyXL** — Excel 读写
- **DDGS / Bing API / Tavily** — 联网搜索
- **Docker** — 容器化部署

---

## 问题反馈

如遇问题，请检查：
1. `logs/system.log` 日志文件
2. `config.yaml` 配置是否正确
3. 数据库文件是否存在（`database/cement_blanket.db`）
4. Python 版本是否 ≥ 3.10
