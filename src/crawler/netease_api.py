"""网易云音乐 API 封装。

GET 接口直接请求，需要加密的 POST 接口走 weapi 加密层。
"""

import requests
import time
import json
from pathlib import Path
from typing import Optional

try:
    from .weapi import encrypt_request
except ImportError:
    from weapi import encrypt_request

BASE_URL = "https://music.163.com"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Referer": "https://music.163.com/",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

CACHE_DIR = Path(__file__).parent.parent.parent / "data" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _get(url: str, params: dict = None, retry: int = 3) -> Optional[dict]:
    """GET 请求（明文参数）。"""
    for attempt in range(retry):
        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=15)
            if resp.status_code == 200:
                return resp.json()
            print(f"  [HTTP {resp.status_code}] GET {url[:80]}")
            time.sleep(1)
        except requests.RequestException as e:
            print(f"  [请求失败] {e}")
            time.sleep(2 ** attempt)
    return None


def _weapi_post(url: str, payload: dict, retry: int = 3) -> Optional[dict]:
    """POST 请求（weapi 加密参数）。"""
    encrypted = encrypt_request(payload)
    data = {
        "params": encrypted["params"],
        "encSecKey": encrypted["encSecKey"],
    }
    headers = {**HEADERS, "Content-Type": "application/x-www-form-urlencoded"}
    for attempt in range(retry):
        try:
            resp = requests.post(url, headers=headers, data=data, timeout=15)
            if resp.status_code == 200:
                try:
                    return resp.json()
                except Exception:
                    print(f"  [JSON解析失败] 返回内容前200字: {resp.text[:200]}")
                    return None
            print(f"  [HTTP {resp.status_code}] POST {url[:80]}: {resp.text[:100]}")
            time.sleep(1)
        except requests.RequestException as e:
            print(f"  [请求失败] {e}")
            time.sleep(2 ** attempt)
    return None


# ── 歌单相关 ──

def get_playlist_detail(playlist_id: int) -> Optional[dict]:
    """获取歌单详情（含歌曲列表）— weapi 加密接口。"""
    url = f"{BASE_URL}/weapi/v6/playlist/detail"
    return _weapi_post(url, {"id": playlist_id, "n": 100000, "s": 8})


def get_playlist_all_tracks(playlist_id: int, limit: int = 500) -> Optional[dict]:
    """获取歌单全部歌曲（支持分页）— 明文接口。"""
    url = f"{BASE_URL}/api/playlist/track/all"
    return _get(url, params={"id": playlist_id, "limit": limit, "offset": 0})


def get_playlist_songs(playlist_id: int) -> Optional[dict]:
    """获取歌单歌曲列表（明文接口，返回前10首）。"""
    url = f"{BASE_URL}/api/playlist/detail"
    return _get(url, params={"id": playlist_id})


# ── 歌曲相关 ──

def get_song_detail(song_ids: list[int]) -> Optional[dict]:
    """批量获取歌曲详情 — 明文接口。"""
    url = f"{BASE_URL}/api/v3/song/detail"
    ids_str = ",".join(str(i) for i in song_ids)
    return _get(url, params={"c": ids_str})


def get_song_comments(song_id: int, limit: int = 50, offset: int = 0) -> Optional[dict]:
    """获取歌曲热门评论 — 明文接口。"""
    url = f"{BASE_URL}/api/v1/resource/comments/R_SO_4_{song_id}"
    return _get(url, params={"limit": limit, "offset": offset})


# ── 搜索 ──

def search_playlists(keyword: str, limit: int = 20) -> Optional[dict]:
    """搜索歌单 — 明文接口。"""
    url = f"{BASE_URL}/api/search/get"
    return _get(url, params={"s": keyword, "type": 1000, "limit": limit})


def search_songs(keyword: str, limit: int = 10) -> Optional[dict]:
    """搜索歌曲 — 明文接口。"""
    url = f"{BASE_URL}/api/search/get"
    return _get(url, params={"s": keyword, "type": 1, "limit": limit})


def search_users(keyword: str, limit: int = 10) -> Optional[dict]:
    """搜索用户（按昵称匹配）— 明文接口。"""
    url = f"{BASE_URL}/api/search/get"
    return _get(url, params={"s": keyword, "type": 1002, "limit": limit})


# ── 用户相关 ──

def get_user_playlists(uid: int, limit: int = 50) -> Optional[dict]:
    """获取用户创建+收藏的歌单列表 — 明文接口。"""
    url = f"{BASE_URL}/api/user/playlist"
    return _get(url, params={"uid": uid, "limit": limit})


# ── 缓存工具 ──

def save_cache(filename: str, data: dict):
    path = CACHE_DIR / filename
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    size = len(json.dumps(data, ensure_ascii=False))
    print(f"  [缓存] {filename} ({size:,} bytes)")


def load_cache(filename: str) -> Optional[dict]:
    path = CACHE_DIR / filename
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


# ============================================================
# 连通性测试
# ============================================================
if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")

    tracks = []
    print("=== 测试网易云API连通性 ===\n")

    # 测试1: 搜索说唱歌单
    print("1. 搜索「中文说唱」歌单")
    result = search_playlists("中文说唱")
    if result and result.get("code") == 200:
        playlists = result.get("result", {}).get("playlists", [])
        print(f"   OK - {len(playlists)} 个结果")
        for pl in playlists[:3]:
            print(f"   - {pl['name']} ({pl['trackCount']}首, ID={pl['id']})")
    else:
        print(f"   FAIL: {result}")

    time.sleep(0.5)

    # 测试2: 用 weapi 获取歌单详情
    test_pid = 6680839
    print(f"\n2. weapi 获取歌单 {test_pid}")
    result = get_playlist_detail(test_pid)
    if result and result.get("code") == 200:
        playlist = result.get("result", {})
        print(f"   OK - 名称: {playlist.get('name')}")
        print(f"   歌曲数: {playlist.get('trackCount')}")
        print(f"   播放量: {playlist.get('playCount'):,}")
        tracks = playlist.get("tracks", [])
        if tracks:
            t = tracks[0]
            print(f"   第一首: {t.get('name')} - {t.get('ar', [{}])[0].get('name', '?')}")
            save_cache("test_playlist.json", result)
        else:
            print("   (没有track数据)")
    else:
        print(f"   FAIL: {result}")

    if tracks:
        time.sleep(0.5)

        # 测试3: 获取歌曲评论
        song_id = tracks[0].get("id")
        song_name = tracks[0].get("name")
        print(f"\n3. 获取评论: {song_name} (ID={song_id})")
        result = get_song_comments(song_id, limit=20)
        if result and result.get("code") == 200:
            hot = result.get("hotComments") or []
            comments = hot if hot else result.get("comments", [])
            print(f"   OK - {len(comments)} 条评论")
            for c in comments[:3]:
                text = c.get("content", "")[:80].replace("\n", " ")
                likes = c.get("likedCount", 0)
                print(f"   [{likes}赞] {text}")
            save_cache("test_comments.json", result)
        else:
            print(f"   FAIL: {result}")

    print("\n=== 测试完成 ===")
