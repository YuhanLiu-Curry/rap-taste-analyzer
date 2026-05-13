"""快速验证 API 连通性。"""
import sys
sys.stdout.reconfigure(encoding="utf-8")

import requests
from pathlib import Path

BASE = "https://music.163.com"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://music.163.com/",
}

session = requests.Session()
# 先访问首页拿 Cookie（关键一步）
session.get(BASE, headers=HEADERS, timeout=10)
print(f"Cookie: {dict(session.cookies)}\n")

# 1. 获取歌单
# 用搜索到的真实说唱歌单ID
pid = 2240792884  # "中文说唱排行榜（评论2w+" 311首
resp = session.get(f"{BASE}/api/playlist/detail", params={"id": pid}, headers=HEADERS, timeout=15)
data = resp.json()
pl = data.get("playlist") or data.get("result", {})
print(f"歌单: {pl.get('name')}")
print(f"歌曲数: {pl.get('trackCount')}")
print(f"播放量: {pl.get('playCount'):,}")
tracks = pl.get("tracks", [])
for t in tracks[:5]:
    ar = t.get("ar", [{}])[0].get("name", "?")
    print(f"  {t['name']} - {ar}")

# 2. 获取第一首歌的评论
song = tracks[0]
print(f"\n评论: {song['name']} (id={song['id']})")
resp = session.get(
    f"{BASE}/api/v1/resource/comments/R_SO_4_{song['id']}",
    params={"limit": 5},
    headers=HEADERS,
    timeout=15,
)
cdata = resp.json()
hot = cdata.get("hotComments") or cdata.get("comments", [])
for c in hot[:3]:
    print(f"  [{c.get('likedCount',0)}赞] {c['content'][:80]}")
print(f"总评论数: {cdata.get('total', '?')}")

# 缓存到 data/cache/
cache_dir = Path("data/cache")
cache_dir.mkdir(parents=True, exist_ok=True)
import json
with open(cache_dir / "test_playlist.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
with open(cache_dir / "test_comments.json", "w", encoding="utf-8") as f:
    json.dump(cdata, f, ensure_ascii=False, indent=2)
print(f"\n缓存已保存到 data/cache/")
