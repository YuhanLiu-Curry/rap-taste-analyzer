"""品味报告页面 — 数据抓取 + 分析 + 可视化 + 推荐。"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import json, time
from pathlib import Path

from src.analysis.taste_analyzer import TasteAnalyzer
from src.analysis.visualizer import (
    radar_chart, region_donut, horizontal_bars,
    grouped_dimension_bars, obscurity_gauge, song_tags_timeline,
)
from src.analysis.recommender import recommend
from src.crawler.user_crawler import (
    fetch_playlists, filter_rap_playlists, fetch_songs, fetch_comments,
    save_user_data, run_crawl,
)
from src.crawler.netease_api import get_playlist_songs, get_song_comments
from src.analysis.tag_engine import is_likely_rap

st.set_page_config(page_title="品味报告", page_icon="📊", layout="wide")

DATA_DIR = Path(__file__).parent.parent / "data" / "cache"

# ── 路由守卫 ──
if "analysis_started" not in st.session_state:
    st.warning("请先在首页输入用户ID开始分析", icon="⚠️")
    if st.button("← 返回首页"):
        st.switch_page("main.py")
    st.stop()

user_id = st.session_state.get("user_id", "")
demo_mode = st.session_state.get("demo_mode", False)

# ── 缓存加载 ──
def load_cache(filename: str):
    path = DATA_DIR / filename
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def has_cache(uid: str) -> bool:
    return (DATA_DIR / f"user_{uid}_songs.json").exists()

# ── 阶段1：获取数据（缓存 or 实时爬取）──
songs = []
playlists = []

if demo_mode:
    songs = load_cache("user_504920562_songs.json") or []
    playlists = load_cache("user_504920562_playlists.json") or []
    if not songs:
        st.error("Demo 缓存数据不存在，请先运行爬虫采集数据。")
        st.stop()
else:
    uid_int = int(user_id)

    if has_cache(user_id):
        # 已有缓存，直接加载；给用户重新抓取的选项
        songs = load_cache(f"user_{user_id}_songs.json") or []
        playlists = load_cache(f"user_{user_id}_playlists.json") or []

        if songs:
            st.info(f"📦 加载了 {len(songs)} 首已缓存的歌曲数据", icon="💾")
            if st.button("🔄 重新抓取最新数据", use_container_width=False):
                st.session_state["force_recrawl"] = True
                st.rerun()
    else:
        st.session_state["force_recrawl"] = True

    # 实时抓取流程
    if not songs or st.session_state.get("force_recrawl"):
        force = st.session_state.pop("force_recrawl", None)
        uid_int = int(user_id)

        # ── 进度容器 ──
        progress_placeholder = st.empty()
        status_placeholder = st.empty()

        with status_placeholder.container():
            st.markdown("### 🔍 正在从网易云获取你的数据...")

            # Step 1 — 获取歌单
            step1_col, _ = st.columns([3, 2])
            with step1_col:
                st.markdown("📋 正在获取你的歌单列表...")
            all_pl = fetch_playlists(uid_int)

            if not all_pl:
                st.error(f"❌ 无法获取用户 {user_id} 的歌单数据。")
                st.markdown("""
                可能的原因：
                - 用户的歌单设置了隐私保护
                - 网易云API暂时受限
                - 用户ID不正确

                [返回首页](/)重新尝试
                """)
                st.stop()

            st.success(f"✅ 获取到 {len(all_pl)} 个歌单")

            # Step 2 — 筛选说唱歌单
            rap_pl = filter_rap_playlists(all_pl)
            st.info(f"🎤 筛选出 {len(rap_pl)} 个说唱相关歌单")

            if not rap_pl:
                rap_pl = all_pl[:5]
                st.warning("未发现说唱歌单，取前5个歌单作为样本")

            # Step 3 — 获取歌曲
            st.markdown("🎵 正在获取歌曲列表...")
            progress_bar = st.progress(0)
            songs_dict = {}
            for i, pl in enumerate(rap_pl):
                if len(songs_dict) >= 100:
                    break
                st.text(f"  [{i+1}/{len(rap_pl)}] {pl.get('name', '?')}")
                data = get_playlist_songs(pl["id"])
                if data and data.get("code") == 200:
                    result = data.get("result") or data.get("playlist") or {}
                    tracks = result.get("tracks", [])
                    for t in tracks:
                        sid = t["id"]
                        if sid not in songs_dict:
                            artists = t.get("artists") or t.get("ar") or []
                            artist_name = artists[0].get("name", "未知") if artists else "未知"
                            album_info = t.get("album") or t.get("al") or {}
                            album_name = album_info.get("name", "") if isinstance(album_info, dict) else ""
                            songs_dict[sid] = {
                                "id": sid,
                                "name": t["name"],
                                "artist": artist_name,
                                "album": album_name,
                                "duration": t.get("dt", 0) // 1000,
                                "from_playlist": pl.get("name", ""),
                            }
                progress_bar.progress(min((i + 1) / len(rap_pl), 1.0))
                time.sleep(0.3)

            st.success(f"✅ 获取 {len(songs_dict)} 首去重歌曲")

            # Step 4 — 获取评论（最慢的步骤）
            st.markdown("💬 正在获取歌曲评论...")
            comment_bar = st.progress(0)
            items = list(songs_dict.items())
            songs = []
            for i, (sid, info) in enumerate(items):
                data = get_song_comments(sid, limit=50)
                comments_raw = []
                if data and data.get("code") == 200:
                    hot = data.get("hotComments") or []
                    top = data.get("comments") or []
                    combined = hot + [c for c in top if c not in hot]
                    comments_raw = [c.get("content", "") for c in combined[:50]]
                info["comments"] = comments_raw
                info["comment_count"] = len(comments_raw)

                # 说唱验证
                artist = info.get("artist", "")
                song_name = info.get("name", "")
                is_rap, reason = is_likely_rap(artist=artist, song_name=song_name, comments=comments_raw)
                info["is_rap"] = is_rap
                info["rap_reason"] = reason

                songs.append(info)
                comment_bar.progress(min((i + 1) / len(items), 1.0))
                if (i + 1) % 5 == 0:
                    st.text(f"  [{i+1}/{len(items)}] 已获取 {i+1} 首歌曲的评论")
                time.sleep(0.2)

            # Step 5 — 保存
            playlists = rap_pl
            save_user_data(uid_int, songs, playlists)
            st.success(f"✅ 数据获取完成！共 {len(songs)} 首歌，{sum(s.get('comment_count', 0) for s in songs)} 条评论")

        # 清除进度 UI
        progress_placeholder.empty()
        status_placeholder.empty()

if not songs:
    st.warning(f"未找到用户 {user_id} 的数据。")
    if st.button("← 返回首页"):
        st.switch_page("main.py")
    st.stop()

# ── 阶段2：分析 ──
with st.spinner("🔍 正在分析你的说唱品味..."):
    analyzer = TasteAnalyzer(user_id, songs, playlists)
    profile = analyzer.analyze()

# ══════════════════════════════════════════════════════════
# ── 报告头部 ──
st.title("📊 你的说唱品味报告")

if demo_mode:
    st.caption("🎲 Demo 模式 — 展示示例数据")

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

# ── 数据来源 ──
if playlists:
    with st.expander("📂 数据来源 & 说唱验证 — 点击展开"):
        st.caption("以下歌单用于生成你的品味报告（系统筛选了你的说唱相关歌单）：")
        for pl in playlists:
            track_count = pl.get("trackCount", pl.get("track_count", "?"))
            st.markdown(f"- 🎵 **{pl.get('name', '?')}**（{track_count} 首）")

        st.markdown("---")
        st.markdown("**🔍 说唱验证方式：**")
        st.markdown("""
        1. 🎤 **歌手库校验** — 歌手在 100+ 中文说唱歌手数据库中
        2. 💬 **评论关键词** — 评论中出现 flow / punchline / 押韵 / 说唱 等术语
        3. 🚫 **歌名黑名单** — 排除伴奏、纯音乐、白噪音等
        """)

        rap_count = sum(1 for s in songs if s.get("is_rap", True))
        non_rap = [s for s in songs if not s.get("is_rap", True)]
        st.markdown(f"**验证结果：{rap_count}/{len(songs)} 首确认为说唱**")

        if non_rap:
            st.warning(f"⚠️ {len(non_rap)} 首未匹配到说唱特征，可能是流行/其他曲风混入，已在报告中弱化。")
            st.caption("未匹配歌曲：" + "、".join(
                f"{s.get('name','?')} - {s.get('artist','?')}" for s in non_rap[:8]
            ))

st.markdown("---")

# ── 第1行：雷达图 + 小众指数 ──
st.subheader("🎯 品味雷达")

col_left, col_right = st.columns([3, 2])
with col_left:
    fig_radar = radar_chart(profile.dimension_scores)
    st.plotly_chart(fig_radar, use_container_width=True)

with col_right:
    fig_obscurity = obscurity_gauge(profile.obscurity_index)
    st.plotly_chart(fig_obscurity, use_container_width=True)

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

# 构建歌名+歌手→rap状态映射
song_rap_map = {}
for s in songs:
    song_rap_map[s.get("name", "") + s.get("artist", "")] = s.get("is_rap", True)

tagged = [s for s in profile.song_details if s.get("labels")]
if tagged:
    cols_per_row = 4
    for i in range(0, len(tagged), cols_per_row):
        row_songs = tagged[i:i + cols_per_row]
        cols = st.columns(cols_per_row)
        for j, song in enumerate(row_songs):
            with cols[j]:
                labels_str = " | ".join(song["labels"])
                key = song.get("name", "") + song.get("artist", "")
                is_rap = song_rap_map.get(key, True)
                icon = "" if is_rap else " ⚠️"
                border = "#e94560" if is_rap else "#f7b731"
                st.markdown(f"""
                <div style="background:#1e1e2e;padding:12px;border-radius:10px;margin-bottom:8px;
                            border-left:3px solid {border};">
                    <div style="color:#eee;font-weight:bold;font-size:0.9em;">{song['name']}{icon}</div>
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
col_back, _, _ = st.columns([1, 1, 3])
with col_back:
    if st.button("← 返回首页"):
        st.switch_page("main.py")

st.caption("Made with ❤️ by 中文说唱爱好者 | 数据来源：网易云音乐")
