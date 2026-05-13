"""可视化模块 — Plotly 图表生成，供 Streamlit 调用。"""
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots

# ── 配色 ──
PALETTE = {
    "vibe": ["#e94560", "#ff6b35", "#4ecdc4", "#ffe66d"],
    "region": ["#e94560", "#ff6b35", "#f7b731", "#4ecdc4", "#a55eea", "#45aaf2", "#26de81", "#778ca3"],
    "quality": ["#ffd700", "#4ecdc4", "#a55eea"],
    "content": ["#e94560", "#f7b731", "#ff6b35", "#4ecdc4", "#a55eea", "#26de81"],
    "radar_fill": "rgba(233,69,96,0.25)",
    "radar_line": "#e94560",
    "bg": "rgba(0,0,0,0)",
    "grid": "#333",
}


def radar_chart(dimension_scores: dict) -> go.Figure:
    """雷达图：各维度最高分标签。"""
    categories = []
    values = []

    dim_labels = {"听感": "🎵听感", "地域": "📍地域", "内容": "💬内容",
                  "场景": "🚗场景", "质量": "⭐质量"}

    for dim in ["听感", "地域", "内容", "场景", "质量"]:
        tags = dimension_scores.get(dim, [])
        if tags:
            top_tag, top_score = tags[0]
            categories.append(f"{dim_labels.get(dim, dim)}")
            values.append(top_score)
        else:
            categories.append(f"{dim_labels.get(dim, dim)}")
            values.append(0)

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=values + [values[0]],
        theta=categories + [categories[0]],
        fill="toself",
        fillcolor=PALETTE["radar_fill"],
        line=dict(color=PALETTE["radar_line"], width=2.5),
        marker=dict(color=PALETTE["radar_line"], size=8),
        name="你",
    ))

    fig.update_layout(
        polar=dict(
            radialaxis=dict(range=[0, 100], showticklabels=False, gridcolor=PALETTE["grid"]),
            angularaxis=dict(gridcolor=PALETTE["grid"], tickfont=dict(size=14)),
            bgcolor=PALETTE["bg"],
        ),
        showlegend=False,
        margin=dict(l=40, r=40, t=30, b=30),
        paper_bgcolor=PALETTE["bg"],
        height=420,
    )
    return fig


def region_donut(region_dist: dict) -> go.Figure:
    """地域分布环形图。"""
    labels, values = [], []
    for k, v in region_dist.items():
        if v > 0:
            display = {"川渝说唱": "川渝", "长沙CSC": "长沙"}.get(k, k)
            labels.append(display)
            values.append(v)

    fig = go.Figure()
    fig.add_trace(go.Pie(
        labels=labels, values=values,
        hole=0.55,
        marker=dict(colors=PALETTE["region"][:len(labels)]),
        textinfo="label+percent",
        textfont=dict(size=13),
        direction="clockwise",
        sort=False,
    ))
    fig.update_layout(
        showlegend=False,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor=PALETTE["bg"],
        height=380,
    )
    return fig


def horizontal_bars(data: dict, title: str, color: str = "#e94560") -> go.Figure:
    """通用横向柱状图。"""
    items = [(k, v) for k, v in data.items() if v > 0]
    if not items:
        fig = go.Figure()
        fig.add_annotation(text="暂无数据", showarrow=False,
                           font=dict(size=16, color="#666"))
        fig.update_layout(paper_bgcolor=PALETTE["bg"], plot_bgcolor=PALETTE["bg"],
                          height=200, xaxis=dict(visible=False), yaxis=dict(visible=False))
        return fig

    items.sort(key=lambda x: x[1])
    labels = [x[0] for x in items]
    values = [x[1] for x in items]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=labels, x=values,
        orientation="h",
        marker=dict(
            color=values,
            colorscale=[[0, "rgba(233,69,96,0.4)"], [1, color]],
            line=dict(width=0),
        ),
        text=[str(v) for v in values],
        textposition="outside",
        textfont=dict(size=14, color="#ccc"),
    ))
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color="#eee")),
        xaxis=dict(visible=False),
        yaxis=dict(tickfont=dict(size=14, color="#ddd"), gridcolor=PALETTE["grid"]),
        margin=dict(l=10, r=40, t=40, b=10),
        paper_bgcolor=PALETTE["bg"],
        plot_bgcolor=PALETTE["bg"],
        height=max(160, len(items) * 48),
    )
    return fig


def grouped_dimension_bars(dimension_scores: dict) -> go.Figure:
    """多维度标签分组柱状图 — 展示每个维度下的细分标签。"""
    dim_labels = {"听感": "🎵听感", "地域": "📍地域", "内容": "💬内容",
                  "场景": "🚗场景", "质量": "⭐质量"}

    rows = []
    for dim in ["听感", "地域", "内容", "场景", "质量"]:
        for tag, score in dimension_scores.get(dim, []):
            rows.append({"维度": dim_labels.get(dim, dim), "标签": tag, "分数": score})

    if not rows:
        fig = go.Figure()
        fig.update_layout(paper_bgcolor=PALETTE["bg"], plot_bgcolor=PALETTE["bg"],
                          height=200)
        return fig

    import pandas as pd
    df = pd.DataFrame(rows)

    colors = {"🎵听感": "#e94560", "📍地域": "#ff6b35", "💬内容": "#f7b731",
              "🚗场景": "#4ecdc4", "⭐质量": "#a55eea"}

    fig = go.Figure()
    for dim_name in df["维度"].unique():
        sub = df[df["维度"] == dim_name]
        fig.add_trace(go.Bar(
            name=dim_name,
            y=sub["标签"],
            x=sub["分数"],
            orientation="h",
            marker=dict(color=colors.get(dim_name, "#e94560")),
            text=[f"{v}" for v in sub["分数"]],
            textposition="outside",
            textfont=dict(size=13, color="#ccc"),
        ))

    fig.update_layout(
        title=dict(text="你的品味基因图谱", font=dict(size=18, color="#eee")),
        barmode="group",
        xaxis=dict(visible=False, range=[0, 105]),
        yaxis=dict(tickfont=dict(size=13, color="#ddd"), gridcolor=PALETTE["grid"]),
        legend=dict(font=dict(size=12, color="#ccc"), orientation="h",
                    yanchor="bottom", y=1.02, xanchor="center", x=0.5),
        margin=dict(l=10, r=50, t=60, b=10),
        paper_bgcolor=PALETTE["bg"],
        plot_bgcolor=PALETTE["bg"],
        height=max(300, len(rows) * 42),
    )
    return fig


def obscurity_gauge(value: float) -> go.Figure:
    """小众指数仪表盘。"""
    fig = go.Figure()
    fig.add_trace(go.Indicator(
        mode="gauge+number",
        value=value,
        number=dict(font=dict(size=48, color="#e94560"), suffix="分"),
        title=dict(text="小众指数", font=dict(size=16, color="#aaa")),
        gauge=dict(
            axis=dict(range=[0, 100], tickfont=dict(color="#888"), tickcolor="#555"),
            bar=dict(color="#e94560", thickness=0.2),
            bgcolor="rgba(255,255,255,0.05)",
            borderwidth=0,
            steps=[
                {"range": [0, 30], "color": "rgba(78,205,196,0.3)"},
                {"range": [30, 60], "color": "rgba(247,183,49,0.3)"},
                {"range": [60, 100], "color": "rgba(233,69,96,0.3)"},
            ],
            threshold=dict(line=dict(color="#ff6b35", width=2), value=value),
        ),
    ))
    fig.update_layout(
        margin=dict(l=20, r=20, t=60, b=10),
        paper_bgcolor=PALETTE["bg"],
        height=300,
    )
    return fig


def song_tags_timeline(song_details: list) -> go.Figure:
    """歌曲标签概览散点图 — 每首歌按主要标签着色。"""
    if not song_details:
        fig = go.Figure()
        fig.update_layout(paper_bgcolor=PALETTE["bg"], plot_bgcolor=PALETTE["bg"], height=200)
        return fig

    names = [s["name"][:12] for s in song_details]
    labels = [s["labels"][0] if s["labels"] else "未分类" for s in song_details]

    # 用不同标签分组着色
    unique_labels = list(dict.fromkeys(labels))
    color_map = {lab: PALETTE["region"][i % len(PALETTE["region"])]
                 for i, lab in enumerate(unique_labels)}

    fig = go.Figure()
    for lab in unique_labels:
        indices = [i for i, l in enumerate(labels) if l == lab]
        fig.add_trace(go.Scatter(
            x=[i + 1 for i in indices],
            y=[lab] * len(indices),
            mode="markers",
            name=lab,
            marker=dict(size=12, color=color_map.get(lab, "#e94560"), line=dict(width=1, color="#222")),
            text=[names[i] for i in indices],
            hovertemplate="%{text}<extra></extra>",
        ))

    fig.update_layout(
        title=dict(text="歌曲标签分布", font=dict(size=16, color="#eee")),
        xaxis=dict(title="歌曲序号", gridcolor=PALETTE["grid"], tickfont=dict(color="#888")),
        yaxis=dict(gridcolor=PALETTE["grid"], tickfont=dict(size=12, color="#ddd")),
        margin=dict(l=10, r=10, t=40, b=40),
        paper_bgcolor=PALETTE["bg"],
        plot_bgcolor=PALETTE["bg"],
        height=max(300, len(unique_labels) * 60 + 100),
        showlegend=False,
    )
    return fig
