"""用户数据爬取：歌单列表 → 说唱歌单筛选 → 歌曲+评论爬取。

支持独立运行，也支持从 Streamlit 按步骤调用。
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import time
import json
from pathlib import Path

from src.crawler.netease_api import (
    get_user_playlists,
    get_playlist_songs,
    get_song_comments,
    save_cache,
)
from src.analysis.tag_engine import is_likely_rap

DATA_DIR = Path(__file__).parent.parent.parent / "data"
CACHE_DIR = DATA_DIR / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

RAP_KEYWORDS = [
    "说唱", "rap", "嘻哈", "hiphop", "hip-hop", "trap", "boombap",
    "diss", "freestyle", "flow", "CDC", "CSC", "红花会",
]

SKIP_PLAYLIST_KEYWORDS = ["伴奏", "beat", "练习", "Beat", "纯音乐", "睡觉", "轻音乐", "白噪音"]


def fetch_playlists(uid: int) -> list[dict]:
    """获取用户所有歌单（原始列表）。"""
    data = get_user_playlists(uid, limit=50)
    if not data:
        return []
    return data.get("playlist", [])


def filter_rap_playlists(all_playlists: list[dict]) -> list[dict]:
    """筛选说唱歌单 + 过滤掉伴奏类歌单。"""
    rap = []
    for pl in all_playlists:
        name = pl.get("name", "")
        desc = pl.get("description", "") or ""
        text = f"{name} {desc}".lower()
        is_rap = any(kw.lower() in text for kw in RAP_KEYWORDS)
        is_skip = any(kw.lower() in name.lower() for kw in SKIP_PLAYLIST_KEYWORDS)
        if is_rap and not is_skip:
            rap.append(pl)
    return rap


def fetch_songs(playlists: list[dict], max_songs: int = 100) -> dict:
    """从歌单列表中获取歌曲（去重），返回 {song_id: info}。"""
    all_songs = {}
    for pl in playlists:
        if len(all_songs) >= max_songs:
            break

        pl_id = pl["id"]
        data = get_playlist_songs(pl_id)
        if not data or data.get("code") != 200:
            continue

        result = data.get("result") or data.get("playlist") or {}
        tracks = result.get("tracks", [])
        for t in tracks:
            sid = t["id"]
            if sid not in all_songs:
                artists = t.get("artists") or t.get("ar") or []
                artist_name = artists[0].get("name", "未知") if artists else "未知"
                album_info = t.get("album") or t.get("al") or {}
                album_name = album_info.get("name", "") if isinstance(album_info, dict) else ""
                all_songs[sid] = {
                    "id": sid,
                    "name": t["name"],
                    "artist": artist_name,
                    "album": album_name,
                    "duration": t.get("dt", 0) // 1000,
                    "from_playlist": pl.get("name", ""),
                }
        time.sleep(0.3)

    return all_songs


def fetch_comments(songs_dict: dict) -> list[dict]:
    """为每首歌获取评论并验证是否为说唱，返回 [{...song, comments, comment_count, is_rap, rap_reason}, ...]"""
    result = []
    items = list(songs_dict.items())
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

        result.append(info)
        time.sleep(0.3)

    return result


def save_user_data(user_id: int, songs: list[dict], playlists: list[dict]):
    """保存用户抓取数据到缓存文件。"""
    save_cache(f"user_{user_id}_songs.json", songs)
    save_cache(f"user_{user_id}_playlists.json", playlists)


def run_crawl(uid: int, max_songs: int = 100) -> tuple[list[dict], list[dict]]:
    """全流程爬取，返回 (songs, playlists)。"""
    all_pl = fetch_playlists(uid)
    rap_pl = filter_rap_playlists(all_pl)

    if not rap_pl:
        rap_pl = all_pl[:5]

    songs_dict = fetch_songs(rap_pl, max_songs)
    songs = fetch_comments(songs_dict)
    save_user_data(uid, songs, rap_pl)

    return songs, rap_pl


# ── 兼容旧入口 ──
if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")

    uid = 504920562
    print(f"=== 爬取用户 {uid} 的歌单 ===\n")
    songs, playlists = run_crawl(uid)
    print(f"\n=== 爬取完成 ===")
    print(f"歌单: {len(playlists)} 个")
    print(f"歌曲: {len(songs)} 首")
    total_comments = sum(s.get("comment_count", 0) for s in songs)
    print(f"评论: {total_comments} 条")
