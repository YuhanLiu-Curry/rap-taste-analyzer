"""用户数据爬取：歌单列表 → 说唱歌单筛选 → 歌曲+评论爬取。"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import requests
import time
import json
from pathlib import Path

BASE = "https://music.163.com"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://music.163.com/",
}

DATA_DIR = Path(__file__).parent.parent.parent / "data"
CACHE_DIR = DATA_DIR / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


class UserCrawler:
    def __init__(self, user_id: int):
        self.user_id = user_id
        self.session = requests.Session()
        self.session.get(BASE, headers=HEADERS, timeout=10)

    def _get(self, path: str, params: dict = None) -> dict:
        resp = self.session.get(f"{BASE}{path}", params=params, headers=HEADERS, timeout=15)
        if resp.status_code == 200:
            return resp.json()
        print(f"  [HTTP {resp.status_code}] {path}")
        return {}

    def get_playlists(self) -> list[dict]:
        """获取用户创建+收藏的歌单列表。"""
        data = self._get("/api/user/playlist", {"uid": self.user_id, "limit": 50})
        return data.get("playlist", [])

    def get_playlist_songs(self, playlist_id: int) -> dict:
        """获取歌单详情（含歌曲列表）。"""
        return self._get("/api/playlist/detail", {"id": playlist_id})

    def get_comments(self, song_id: int, limit: int = 50) -> list[str]:
        """获取歌曲热门评论，返回纯文本列表。"""
        data = self._get(
            f"/api/v1/resource/comments/R_SO_4_{song_id}",
            {"limit": limit},
        )
        hot = data.get("hotComments") or []
        top = data.get("comments") or []
        all_comments = hot + [c for c in top if c not in hot]
        return [c.get("content", "") for c in all_comments[:limit]]

    def save_data(self, filename: str, data):
        path = CACHE_DIR / filename
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"  [已保存] {filename}")

    def run(self):
        print(f"=== 爬取用户 {self.user_id} 的歌单 ===\n")

        # Step 1: 获取所有歌单
        playlists = self.get_playlists()
        print(f"共 {len(playlists)} 个歌单\n")

        # Step 2: 筛选说唱相关歌单
        rap_keywords = ["说唱", "rap", "嘻哈", "hiphop", "hip-hop", "trap", "boombap",
                        "diss", "freestyle", "flow", "说唱", "CDC", "CSC", "红花会"]
        rap_playlists = []
        for pl in playlists:
            name = pl.get("name", "")
            desc = pl.get("description", "") or ""
            text = f"{name} {desc}".lower()
            if any(kw.lower() in text for kw in rap_keywords):
                rap_playlists.append(pl)
                print(f"  [说唱] {name} ({pl.get('trackCount', '?')}首) ID={pl['id']}")

        if not rap_playlists:
            # 没有明确说唱歌单，用所有歌单
            print("\n  未发现说唱歌单，取前5个歌单作为样本")
            rap_playlists = playlists[:5]

        print(f"\n筛选出 {len(rap_playlists)} 个说唱歌单\n")

        # Step 3: 爬取每个说唱歌单的歌曲（跳过纯beat/伴奏歌单）
        skip_keywords = ["伴奏", "beat", "练习", "Beat"]
        all_songs = {}  # song_id -> song_info (去重)
        max_songs = 60   # 目标歌曲数
        crawled_count = 0

        for pl in rap_playlists:
            if len(all_songs) >= max_songs:
                break

            name = pl.get("name", "")
            if any(kw.lower() in name.lower() for kw in skip_keywords):
                print(f"跳过(伴奏类): {name}")
                continue

            pl_id = pl["id"]
            crawled_count += 1
            print(f"获取歌单: {name} (ID={pl_id}, {pl.get('trackCount', '?')}首)")
            detail = self.get_playlist_songs(pl_id)
            result = detail.get("result") or detail.get("playlist") or {}
            tracks = result.get("tracks", [])
            print(f"  获得 {len(tracks)} 首歌")

            for t in tracks:
                sid = t["id"]
                if sid not in all_songs:
                    artists = t.get("artists") or t.get("ar") or []
                    artist_name = artists[0].get("name", "未知") if artists else "未知"
                    if not artist_name:
                        artist_name = "未知"
                    all_songs[sid] = {
                        "id": sid,
                        "name": t["name"],
                        "artist": artist_name,
                        "album": (t.get("al") or {}).get("name", ""),
                        "duration": t.get("dt", 0) // 1000,
                        "from_playlist": name,
                    }
            time.sleep(0.5)

        print(f"\n共 {len(all_songs)} 首去重歌曲（爬了 {crawled_count} 个歌单）\n")

        # Step 4: 爬取评论（每首歌 Top 50 评论）
        print("开始爬取评论...")
        song_data = []
        for i, (sid, info) in enumerate(all_songs.items()):
            print(f"  [{i+1}/{len(all_songs)}] {info['name']} - {info['artist']}")
            comments = self.get_comments(sid)
            info["comments"] = comments
            info["comment_count"] = len(comments)
            song_data.append(info)
            time.sleep(0.3)  # 控制频率

        # Step 5: 保存
        # 记录实际使用的歌单
        used = [pl for pl in rap_playlists if not any(
            kw.lower() in pl.get("name", "").lower() for kw in skip_keywords
        )][:crawled_count]

        self.save_data(f"user_{self.user_id}_songs.json", song_data)
        self.save_data(f"user_{self.user_id}_playlists.json", used)

        print(f"\n=== 爬取完成 ===")
        print(f"歌单: {len(used)} 个")
        print(f"歌曲: {len(song_data)} 首")
        total_comments = sum(s["comment_count"] for s in song_data)
        print(f"评论: {total_comments} 条")

        return song_data


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")

    crawler = UserCrawler(504920562)
    crawler.run()
