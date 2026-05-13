"""品味报告页面 — 分析结果 + 可视化 + 推荐。"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import json
from pathlib import Path

from src.analysis.taste_analyzer import TasteAnalyzer
from src.analysis.visualizer import (
    radar_chart, region_donut, horizontal_bars,
    grouped_dimension_bars, obscurity_gauge, song_tags_timeline,
)
from src.analysis.recommender import recommend

# ── 页面配置 ──
st.set_page_config(
    page_title="品味报告",
    page_icon="📊",
    layout="wide",
)

DATA_DIR = Path(__file__).parent.parent / "data" / "cache"

# ── 加载数据 ──
def load_cached_songs(user_id: str) -> list[dict]:
    path = DATA_DIR / f"user_{user_id}_songs.json"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def load_cached_playlists(user_id: str) -> list[dict]:
    path = DATA_DIR / f"user_{user_id}_playlists.json"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


# ── 路由守卫 ──
if "analysis_started" not in st.session_state:
    st.warning("请先在首页输入用户ID开始分析", icon="⚠️")
    if st.button("← 返回首页"):
        st.switch_page("main.py")
    st.stop()

user_id = st.session_state.get("user_id", "")
demo_mode = st.session_state.get("demo_mode", False)

# ── 加载 + 分析 ──
with st.spinner("🔍 正在分析你的说唱品味..."):
    if demo_mode:
        songs = load_cached_songs("504920562")
        playlists = load_cached_playlists("504920562")
        if not songs:
            st.error("Demo 缓存数据不存在，请先运行爬虫采集数据。")
            st.stop()
    else:
        songs = load_cached_songs(user_id)
        playlists = load_cached_playlists(user_id)

    if not songs:
        st.warning(f"未找到用户 {user_id} 的缓存数据。", icon="📭")
        col_info1, col_info2 = st.columns(2)
        with col_info1:
            st.markdown("""
            **手动采集数据：**
            ```bash
            cd D:\\projects\\rap_taste_analyzer
            python -m src.crawler.user_crawler
            ```
            """)
        with col_info2:
            if st.button("🎲 试试 Demo 数据"):
                st.session_state["demo_mode"] = True
                st.rerun()
        st.stop()

    # 分析
    analyzer = TasteAnalyzer(user_id, songs, playlists)
    profile = analyzer.analyze()

# ── 报告头部 ──
st.title("📊 你的说唱品味报告")

if demo_mode:
    st.caption("🎲 Demo 模式 — 展示示例数据")

# 品味标签
if profile.labels:
    labels_html = "&nbsp;&nbsp;".join(
        f'<span style="font-size:1.4em;padding:6px 16px;border-radius:20px;'
        f'background:linear-gradient(135deg,#e94560,#ff6b35);color:#fff;">{lb}</span>'
        for lb in profile.labels
    )
    st.markdown(f"<div style='text-align:center;margin:16px 0;'>{labels_html}</div>",
                unsafe_allow_html=True)

st.markdown("---")

# ── 关键指标 ──
col_m1, col_m2, col_m3, col_m4, col_m5 = st.columns(5)
with col_m1:
    st.metric("📀 分析歌曲", f"{profile.total_songs} 首")
with col_m2:
    top_region = max(profile.region_dist, key=profile.region_dist.get) if profile.region_dist else "—"
    display_region = {"川渝说唱": "川渝", "长沙CSC": "长沙"}.get(top_region, top_region)
    st.metric("📍 口味属地", display_region)
with col_m3:
    top_vibe = max(profile.vibe_dist, key=profile.vibe_dist.get) if profile.vibe_dist else "—"
    st.metric("🎵 听感偏好", top_vibe)
with col_m4:
    st.metric("🔎 小众指数", f"{profile.obscurity_index}分")
with col_m5:
    st.metric("💬 评论总量", f"{profile.total_comments}条")

st.markdown("---")

# ── 第1行：雷达图 + 小众指数 ──
st.subheader("🎯 品味雷达")

col_left, col_right = st.columns([3, 2])
with col_left:
    fig_radar = radar_chart(profile.dimension_scores)
    st.plotly_chart(fig_radar, use_container_width=True)

with col_right:
    # 小众指数
    fig_obscurity = obscurity_gauge(profile.obscurity_index)
    st.plotly_chart(fig_obscurity, use_container_width=True)

    # 解读
    if profile.obscurity_index >= 60:
        st.success("🕶️ 你是**冷门挖掘机**，听的歌很多不在主流视野里。")
    elif profile.obscurity_index >= 35:
        st.info("👂 口味**有主见**，热门冷门都有涉猎。")
    else:
        st.warning("🔥 你偏好**流行热度**较高的说唱。")

st.markdown("---")

# ── 第2行：地域 + 听感 ──
st.subheader("📍 地域属性 & 🎵 听感偏好")

col_r1, col_r2 = st.columns(2)
with col_r1:
    fig_region = region_donut(profile.region_dist)
    st.plotly_chart(fig_region, use_container_width=True)

with col_r2:
    fig_vibe = horizontal_bars(profile.vibe_dist, "听感偏好", color="#e94560")
    st.plotly_chart(fig_vibe, use_container_width=True)

# ── 第3行：内容 & 场景 ──
col_c1, col_c2 = st.columns(2)
with col_c1:
    fig_content = horizontal_bars(profile.content_dist, "内容偏好", color="#f7b731")
    st.plotly_chart(fig_content, use_container_width=True)

with col_c2:
    fig_scene = horizontal_bars(profile.scene_dist, "听歌场景", color="#4ecdc4")
    st.plotly_chart(fig_scene, use_container_width=True)

st.markdown("---")

# ── 品味基因图谱 ──
st.subheader("🧬 品味基因图谱")
fig_grouped = grouped_dimension_bars(profile.dimension_scores)
st.plotly_chart(fig_grouped, use_container_width=True)

# ── 最爱歌手 ──
if profile.top_artists:
    st.subheader("🎤 你的说唱阵容")
    cols = st.columns(min(len(profile.top_artists), 10))
    for i, (artist, count) in enumerate(profile.top_artists[:10]):
        with cols[i]:
            st.metric(artist, f"{count}首")

st.markdown("---")

# ── 歌曲分析详情 ──
st.subheader("🎧 歌曲标签详情")
st.caption("每首歌的品味标签 — 核心标签不超过2个")

# 过滤有标签的歌曲
tagged = [s for s in profile.song_details if s.get("labels")]
if tagged:
    cols_per_row = 4
    for i in range(0, len(tagged), cols_per_row):
        row_songs = tagged[i:i + cols_per_row]
        cols = st.columns(cols_per_row)
        for j, song in enumerate(row_songs):
            with cols[j]:
                labels_str = " | ".join(song["labels"])
                st.markdown(f"""
                <div style="background:#1e1e2e;padding:12px;border-radius:10px;margin-bottom:8px;
                            border-left:3px solid #e94560;">
                    <div style="color:#eee;font-weight:bold;font-size:0.9em;">{song['name']}</div>
                    <div style="color:#888;font-size:0.75em;">{song['artist']}</div>
                    <div style="color:#e94560;font-size:0.8em;margin-top:6px;">{labels_str}</div>
                </div>
                """, unsafe_allow_html=True)
else:
    st.info("暂无标签数据")

st.markdown("---")

# ── 推荐 ──
st.subheader("🎁 你可能还想听")
st.caption("基于你的品味标签，为你推荐没听过的歌")

existing_ids = {s.get("id") for s in songs}
with st.spinner("正在为你搜寻好歌..."):
    recs = recommend(profile, existing_ids)

if recs:
    cols = st.columns(min(len(recs), 5))
    for i, rec in enumerate(recs[:10]):
        with cols[i % 5]:
            st.markdown(f"""
            <div style="background:#1e1e2e;padding:14px;border-radius:10px;margin-bottom:8px;
                        border-top:3px solid #ff6b35;">
                <div style="color:#eee;font-weight:bold;font-size:0.9em;">{rec['name']}</div>
                <div style="color:#888;font-size:0.75em;">{rec['artist']}</div>
                <div style="color:#ff6b35;font-size:0.7em;margin-top:6px;">{rec['reason']}</div>
                <div style="margin-top:8px;">
                    <a href="https://music.163.com/song?id={rec['id']}" target="_blank"
                       style="color:#4ecdc4;text-decoration:none;font-size:0.75em;">
                        🎧 网易云试听
                    </a>
                </div>
            </div>
            """, unsafe_allow_html=True)
else:
    st.info("暂无推荐数据，尝试搜索更多关键词。")

st.markdown("---")

# ── 底部操作 ──
col_back, col_share, col_empty = st.columns([1, 1, 3])
with col_back:
    if st.button("← 返回首页"):
        st.switch_page("main.py")
with col_share:
    st.button("📸 保存分享卡片", disabled=True, help="功能开发中")

st.caption("Made with ❤️ by 中文说唱爱好者 | 数据来源：网易云音乐")
