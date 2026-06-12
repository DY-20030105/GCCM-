"""
可视化模块 — 基于 Plotly 生成交互式图表
用于 Streamlit 前端展示

中文显示说明:
  - 所有图表通过 apply_chinese_font() 统一应用中文字体
  - 字体回退链: Microsoft YaHei → SimHei → sans-serif
  - 图例、标题、坐标轴标签均会正确显示中文
"""

import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import numpy as np
from database import get_connection
from queries import apply_level1_mapping, STANDARD_LEVEL1_SCENES

# ══════════════════════════════════════════════════════════════
# 中文字体配置
# ══════════════════════════════════════════════════════════════
CHINESE_FONT = {
    "family": "Microsoft YaHei, SimHei, PingFang SC, Noto Sans SC, sans-serif",
    "size": 14,
    "color": "#262730",
}


def apply_chinese_font(fig):
    """
    为 Plotly 图表统一应用中文字体
    修复图表中文乱码、方块等问题
    """
    fig.update_layout(
        font_family=CHINESE_FONT["family"],
        font_size=CHINESE_FONT["size"],
        font_color=CHINESE_FONT["color"],
        title_font_family=CHINESE_FONT["family"],
        title_font_size=18,
        legend_font_family=CHINESE_FONT["family"],
        legend_font_size=12,
    )
    # 更新 x/y 轴标题字体
    for axis in ["xaxis", "yaxis"]:
        if axis in fig.layout:
            fig.layout[axis].title.font.family = CHINESE_FONT["family"]
            fig.layout[axis].title.font.size = 13
    return fig


def chart_product_thickness_bar():
    """图1: 不同产品厚度对比柱状图"""
    conn = get_connection()
    df = pd.read_sql_query("""SELECT product_id, brand, model_spec, thickness_mm,
                               thickness_mm_min, thickness_mm_max
                               FROM products ORDER BY thickness_mm""", conn)
    conn.close()

    fig = go.Figure()
    fig.add_trace(go.Bar(
        name="厚度(mm)",
        x=df["product_id"] + " " + df["model_spec"],
        y=df["thickness_mm"],
        text=df["thickness_mm"].round(1),
        textposition="outside",
        marker_color="#4C72B0"
    ))
    fig.update_layout(
        title="不同产品厚度对比",
        xaxis_title="产品",
        yaxis_title="厚度 (mm)",
        height=450,
        margin=dict(b=100),
        xaxis_tickangle=-45
    )
    return apply_chinese_font(fig)


def chart_product_weight_bar():
    """图2: 不同产品单位面积质量对比"""
    conn = get_connection()
    df = pd.read_sql_query("""SELECT product_id, brand, model_spec, unit_weight_kg_m2
                               FROM products ORDER BY unit_weight_kg_m2""", conn)
    conn.close()

    fig = px.bar(
        df.dropna(subset=["unit_weight_kg_m2"]),
        x="product_id",
        y="unit_weight_kg_m2",
        color="unit_weight_kg_m2",
        text=df["unit_weight_kg_m2"].dropna().round(1),
        title="不同产品单位面积质量对比",
        labels={"product_id": "产品", "unit_weight_kg_m2": "单位面积质量 (kg/m²)"},
        color_continuous_scale="Viridis"
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(height=450, xaxis_tickangle=-45)
    return apply_chinese_font(fig)


def chart_astm_type_pie():
    """图3: ASTM类型/建议等级产品数量统计"""
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT astm_type_grade, COUNT(*) as cnt FROM products GROUP BY astm_type_grade",
        conn
    )
    conn.close()

    fig = px.pie(
        df, names="astm_type_grade", values="cnt",
        title="不同ASTM类型/建议等级的产品数量分布",
        color_discrete_sequence=px.colors.qualitative.Set2
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    fig.update_layout(height=420)
    return apply_chinese_font(fig)


def chart_scene_case_count():
    """图4: 不同应用场景的案例数量统计（使用标准化 5 大一级场景）"""
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT scene_level1 FROM engineering_cases",
        conn
    )
    conn.close()

    # 应用标准化场景映射并统计（apply_level1_mapping 直接替换 scene_level1 值）
    df = apply_level1_mapping(df)
    df = df.groupby("scene_level1", as_index=False).size()
    df.columns = ["一级场景", "案例数量"]
    df = df.sort_values("案例数量", ascending=False)

    fig = px.bar(
        df, x="一级场景", y="案例数量",
        title="标准化一级场景案例数量统计（5 大场景）",
        labels={"一级场景": "标准化一级场景", "案例数量": "案例数量"},
        color="案例数量",
        text="案例数量"
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(height=400, xaxis_tickangle=-30)
    return apply_chinese_font(fig)


def chart_strata_product_grade():
    """图5: 不同地层/基质对应的推荐产品等级统计"""
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT strata_name, recommended_grade, COUNT(*) as cnt FROM adaptation_matrix GROUP BY strata_name, recommended_grade",
        conn
    )
    conn.close()

    fig = px.bar(
        df, x="strata_name", y="cnt", color="recommended_grade",
        title="不同地层对应的推荐产品等级",
        labels={"strata_name": "地层/基质", "cnt": "规则数", "recommended_grade": "推荐等级"},
        barmode="group"
    )
    fig.update_layout(height=420, xaxis_tickangle=-45)
    return apply_chinese_font(fig)


def chart_water_sensitivity_thickness():
    """图6: 不同水敏性条件下的推荐厚度分布"""
    conn = get_connection()

    # 解析推荐厚度范围
    df = pd.read_sql_query(
        "SELECT water_sensitivity, recommended_thickness_mm FROM adaptation_matrix",
        conn
    )
    conn.close()

    # 提取数值
    import re
    data_rows = []
    for _, row in df.iterrows():
        ws = row["water_sensitivity"]
        thick = str(row["recommended_thickness_mm"])
        nums = re.findall(r'[\d.]+', thick)
        nums_float = [float(n) for n in nums]
        if nums_float:
            data_rows.append({
                "水敏性": ws,
                "推荐厚度_mm": sum(nums_float) / len(nums_float)
            })

    df_plot = pd.DataFrame(data_rows)
    if len(df_plot) > 0:
        fig = px.box(
            df_plot, x="水敏性", y="推荐厚度_mm", color="水敏性",
            title="不同水敏性条件下的推荐厚度分布",
            labels={"推荐厚度_mm": "推荐厚度 (mm)"},
            points="all"
        )
        fig.update_layout(height=400)
        return apply_chinese_font(fig)
    return go.Figure()


def chart_cases_country_map():
    """图7: 工程案例按国家/地区分布"""
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT country_region, COUNT(*) as cnt FROM engineering_cases GROUP BY country_region",
        conn
    )
    conn.close()

    # 手动映射国家名到 ISO 代码
    country_map = {
        "美国": "USA", "英国": "GBR", "克罗地亚": "HRV",
        "阿联酋": "ARE", "新西兰": "NZL",
    }
    # 尝试匹配（支持包含关系）
    df["iso"] = df["country_region"].apply(
        lambda x: next((v for k, v in country_map.items() if k in str(x)), None)
    )

    fig = px.choropleth(
        df.dropna(subset=["iso"]),
        locations="iso",
        color="cnt",
        hover_name="country_region",
        title="工程案例按国家/地区分布",
        labels={"cnt": "案例数量"},
        color_continuous_scale="Blues"
    )
    fig.update_layout(height=400)
    return apply_chinese_font(fig)


def chart_cases_year():
    """图8: 工程案例按年份分布"""
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT year, COUNT(*) as cnt FROM engineering_cases GROUP BY year ORDER BY year",
        conn
    )
    conn.close()

    # 提取年份数字
    import re
    years = []
    for _, row in df.iterrows():
        y = str(row["year"])
        nums = re.findall(r'(\d{4})', y)
        if nums:
            years.append({"年份": int(nums[0]), "案例数量": row["cnt"]})

    df_y = pd.DataFrame(years)
    if len(df_y) > 0:
        df_y = df_y.groupby("年份")["案例数量"].sum().reset_index()
        fig = px.line(
            df_y, x="年份", y="案例数量", markers=True,
            title="工程案例按年份分布",
            labels={"案例数量": "案例数量"}
        )
        fig.update_layout(height=380)
        return apply_chinese_font(fig)
    return go.Figure()


def chart_scoring_radar(scoring_row=None):
    """图9: 适配评分雷达图"""
    if scoring_row is None:
        conn = get_connection()
        df = pd.read_sql_query("""
            SELECT st.*, p.brand, p.model_spec
            FROM scoring_templates st
            LEFT JOIN products p ON st.product_id = p.product_id
            ORDER BY st.composite_score DESC
        """, conn)
        conn.close()
    else:
        df = pd.DataFrame([scoring_row])

    if len(df) == 0:
        return go.Figure()

    # 为每个方案创建叠加雷达图
    categories = ["水力/冲刷", "力学/强度", "防渗/耐久", "施工/锚固", "经济/自重"]
    score_cols = ["score_hydro_erosion", "score_mech_strength",
                  "score_impermeability_durability", "score_construction_anchor",
                  "score_economy_weight"]

    fig = go.Figure()
    colors = px.colors.qualitative.Set1

    for i, (_, row) in enumerate(df.iterrows()):
        vals = [row.get(c, 0) for c in score_cols]
        label = f"{row.get('scheme_id', '')} {row.get('product_spec', '')} ({row.get('composite_score', '')}分)"

        fig.add_trace(go.Scatterpolar(
            r=vals + [vals[0]],
            theta=categories + [categories[0]],
            name=label,
            line=dict(color=colors[i % len(colors)], width=2),
            fill="toself",
            opacity=0.3
        ))

    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 5])),
        title="适配评分雷达图",
        height=500,
        showlegend=True
    )
    return apply_chinese_font(fig)


def chart_scoring_bar():
    """图9B: 综合适配分柱状图"""
    conn = get_connection()
    df = pd.read_sql_query("""
        SELECT st.scheme_id, st.product_spec, st.strata_name,
               st.app_scenario, st.composite_score
        FROM scoring_templates st
        ORDER BY st.composite_score DESC
    """, conn)
    conn.close()

    if len(df) == 0:
        return go.Figure()

    label = df["scheme_id"] + " | " + df["product_spec"]
    fig = px.bar(
        df, x=label, y="composite_score",
        color="composite_score",
        text=df["composite_score"],
        title="综合适配分柱状图",
        labels={"composite_score": "综合适配分", "x": "方案"},
        color_continuous_scale="RdYlGn"
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(height=400, xaxis_tickangle=-30)
    return apply_chinese_font(fig)


def chart_sankey_adaptation():
    """图10: 产品—地质—场景适配桑基图"""
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT strata_name, recommended_scene, recommended_grade FROM adaptation_matrix",
        conn
    )
    conn.close()

    if len(df) == 0:
        return go.Figure()

    # 构建节点和链接
    strata_nodes = list(df["strata_name"].unique())
    scene_nodes = list(df["recommended_scene"].unique())
    grade_nodes = list(df["recommended_grade"].unique())

    all_nodes = strata_nodes + scene_nodes + grade_nodes
    node_indices = {name: i for i, name in enumerate(all_nodes)}

    sources, targets, values = [], [], []
    for _, row in df.iterrows():
        s1 = node_indices[row["strata_name"]]
        s2 = node_indices[row["recommended_scene"]]
        s3 = node_indices[row["recommended_grade"]]

        sources.append(s1)
        targets.append(s2)
        values.append(1)

        sources.append(s2)
        targets.append(s3)
        values.append(1)

    # 颜色分组
    n1, n2 = len(strata_nodes), len(scene_nodes)
    node_colors = (
        ["#4C72B0"] * n1 +
        ["#55A868"] * n2 +
        ["#C44E52"] * len(grade_nodes)
    )

    fig = go.Figure(data=[go.Sankey(
        node=dict(
            pad=15, thickness=20,
            line=dict(color="black", width=0.5),
            label=all_nodes,
            color=node_colors
        ),
        link=dict(
            source=sources, target=targets, value=values,
            color="rgba(150,150,150,0.3)"
        )
    )])

    fig.update_layout(title="产品—地质—场景适配关系桑基图", height=550)
    return apply_chinese_font(fig)


def chart_network_graph():
    """图10B: 适配关系网络图（替代桑基图）"""
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT strata_name, recommended_scene, recommended_grade FROM adaptation_matrix",
        conn
    )
    conn.close()

    if len(df) == 0:
        return go.Figure()

    # 构建边和节点
    nodes = set()
    edges = []
    for _, row in df.iterrows():
        s, sc, g = row["strata_name"], row["recommended_scene"], row["recommended_grade"]
        nodes.add(s)
        nodes.add(sc)
        nodes.add(g)
        edges.append((s, sc))
        edges.append((sc, g))

    node_list = list(nodes)
    node_idx = {n: i for i, n in enumerate(node_list)}

    # 简单力导向布局（环形布局）
    n = len(node_list)
    angles = [2 * np.pi * i / n for i in range(n)]
    x_pos = [np.cos(a) for a in angles]
    y_pos = [np.sin(a) for a in angles]

    # 分类节点颜色
    strata_set = set(df["strata_name"].unique())
    scene_set = set(df["recommended_scene"].unique())
    colors = []
    for node in node_list:
        if node in strata_set:
            colors.append("#4C72B0")
        elif node in scene_set:
            colors.append("#55A868")
        else:
            colors.append("#C44E52")

    fig = go.Figure()

    # 边
    for src, tgt in edges:
        i1, i2 = node_idx[src], node_idx[tgt]
        fig.add_trace(go.Scatter(
            x=[x_pos[i1], x_pos[i2]],
            y=[y_pos[i1], y_pos[i2]],
            mode="lines",
            line=dict(color="gray", width=0.8),
            hoverinfo="none",
            showlegend=False
        ))

    # 节点
    fig.add_trace(go.Scatter(
        x=x_pos, y=y_pos, mode="markers+text",
        text=node_list,
        textposition="top center",
        marker=dict(size=20, color=colors, line=dict(width=1, color="white")),
        hoverinfo="text",
        showlegend=False
    ))

    fig.update_layout(
        title="产品—地质—场景适配关系网络图",
        height=550,
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False)
    )
    return apply_chinese_font(fig)


def chart_thickness_range():
    """产品厚度范围图（含 min/max）"""
    conn = get_connection()
    df = pd.read_sql_query("""SELECT product_id, model_spec, thickness_mm_min,
                               thickness_mm, thickness_mm_max
                               FROM products ORDER BY thickness_mm""", conn)
    conn.close()

    df_plot = df.dropna(subset=["thickness_mm"])

    fig = go.Figure()
    label = df_plot["product_id"] + " " + df_plot["model_spec"]

    # 误差棒
    fig.add_trace(go.Scatter(
        x=label, y=df_plot["thickness_mm"],
        error_y=dict(
            type="data",
            symmetric=False,
            arrayminus=df_plot["thickness_mm"] - df_plot["thickness_mm_min"].fillna(df_plot["thickness_mm"]),
            array=df_plot["thickness_mm_max"].fillna(df_plot["thickness_mm"]) - df_plot["thickness_mm"]
        ),
        mode="markers",
        marker=dict(size=10, color="#E74C3C"),
        name="厚度范围"
    ))

    fig.update_layout(
        title="产品厚度及范围（含min/max）",
        xaxis_title="产品",
        yaxis_title="厚度 (mm)",
        height=450,
        xaxis_tickangle=-45
    )
    return apply_chinese_font(fig)


def chart_risk_distribution():
    """主控风险分布统计"""
    conn = get_connection()
    df1 = pd.read_sql_query(
        "SELECT primary_risk FROM geology_conditions", conn
    )
    df2 = pd.read_sql_query(
        "SELECT primary_risk FROM slope_risk_points", conn
    )
    conn.close()

    # 合并统计
    risks = []
    for _, row in df1.iterrows():
        risks.append({"来源": "地质条件库", "风险": row["primary_risk"]})
    for _, row in df2.iterrows():
        risks.append({"来源": "边坡工点库", "风险": row["primary_risk"]})

    df_r = pd.DataFrame(risks)
    if len(df_r) == 0:
        return go.Figure()

    df_cnt = df_r.groupby("风险").size().reset_index(name="计数")
    df_cnt = df_cnt.sort_values("计数", ascending=False)

    fig = px.bar(
        df_cnt, x="风险", y="计数",
        title="主控风险分布统计",
        labels={"风险": "主控风险", "计数": "出现次数"},
        color="计数",
        text="计数"
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(height=400, xaxis_tickangle=-45)
    return apply_chinese_font(fig)
