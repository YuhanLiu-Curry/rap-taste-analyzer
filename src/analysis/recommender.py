"""推荐引擎 — 基于用户品味标签，从网易云搜索推荐未听过的好歌。"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.crawler.netease_api import search_songs, search_playlists, get_playlist_all_tracks


def _extract_keywords(profile) -> list[str]:
    """从用户画像提取搜索关键词。"""
    keywords = []

    # 最高听感标签
    if profile.vibe_dist:
        kw_map = {"旋律向": "旋律说唱", "硬核炸": "硬核说唱", "舒服chill": "chill hiphop", "上头摇": "trap"}
        top_vibe = max(profile.vibe_dist, key=profile.vibe_dist.get)
        mapped = kw_map.get(top_vibe, top_vibe)
        keywords.append(mapped)

    # 最高地域标签
    if profile.region_dist:
        region_kw = {
            "川渝说唱": "成都说唱", "长沙CSC": "CSC说唱", "西安": "西安说唱",
            "新疆": "新疆说唱", "北京": "北京说唱", "台湾": "台湾说唱",
        }
        for r in region_kw:
            if profile.region_dist.get(r, 0) > 0:
                keywords.append(region_kw[r])
                break

    # 最高内容标签
    if profile.content_dist:
        top_content = max(profile.content_dist, key=profile.content_dist.get)
        content_map = {"炫技": "flow说唱", "走心叙事": "走心说唱", "江湖中国风": "中国风说唱"}
        mapped = content_map.get(top_content)
        if mapped:
            keywords.append(mapped)

    # 去重去空
    return list(dict.fromkeys(kw for kw in keywords if kw))


def recommend(profile, existing_ids: set = None, top_n: int = 10) -> list[dict]:
    """根据品味画像推荐歌曲。"""
    if existing_ids is None:
        existing_ids = set()

    recommendations = []
    seen = set(existing_ids)

    keywords = _extract_keywords(profile)
    if not keywords:
        keywords = ["中文说唱"]

    # 用小众指数影响搜索策略
    if profile.obscurity_index > 60:
        keywords.append("冷门说唱")

    for kw in keywords[:3]:
        if len(recommendations) >= top_n:
            break

        result = search_songs(kw, limit=15)
        if not result or result.get("code") != 200:
            continue

        songs = result.get("result", {}).get("songs", [])
        for s in songs:
            sid = s.get("id")
            if sid in seen:
                continue
            seen.add(sid)

            artists = s.get("artists") or s.get("ar") or []
            artist_name = artists[0].get("name", "") if artists else ""
            album_info = s.get("album") or s.get("al") or {}
            album_name = album_info.get("name", "") if isinstance(album_info, dict) else ""

            # 过滤：排除纯beat/伴奏/非说唱
            name = s.get("name", "")
            if any(f in name for f in ["伴奏", "纯音乐", "睡觉", "轻音乐", "白噪音"]):
                continue

            recommendations.append({
                "id": sid,
                "name": name,
                "artist": artist_name,
                "album": album_name,
                "reason": f"匹配你的「{kw}」偏好",
            })

    return recommendations[:top_n]
