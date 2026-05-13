"""用爬取到的真实数据跑一遍标签引擎 v2。"""
import sys
sys.stdout.reconfigure(encoding="utf-8")

import json
from pathlib import Path
from src.analysis.tag_engine import score_comments, normalize_scores, generate_taste_labels

data_file = Path("data/cache/user_504920562_songs.json")
with open(data_file, "r", encoding="utf-8") as f:
    songs = json.load(f)

print(f"分析 {len(songs)} 首歌\n")

# 把每首歌过一遍标签引擎
for i, song in enumerate(songs):
    comments = song.get("comments", [])
    if not comments:
        continue

    artist = song.get("artist", "")

    # 提取评论点赞数（如果有的话）
    # 当前缓存JSON里存的是纯文本，暂不包含点赞数据
    # song_likes = [c.get("likedCount", 0) for c in raw_comments]

    raw = score_comments(comments, artist=artist)
    normalized = normalize_scores(raw)
    labels = generate_taste_labels(normalized, artist=artist)

    print(f"[{i+1}] {song['name']} - {artist}")
    print(f"    评论: {len(comments)} 条")

    parts = []
    for dim, tags in normalized.items():
        if tags:
            parts.append(f"{dim}: {', '.join(f'{t}({s})' for t, s in tags)}")
    if parts:
        for p in parts:
            print(f"    {p}")

    if labels:
        print(f"    标签: {' | '.join(labels)}")
    print()

# 汇总
print("=" * 50)
print("汇总统计\n")

all_comments = []
all_artists = set()
for s in songs:
    all_comments.extend(s.get("comments", []))
    if s.get("artist"):
        all_artists.add(s["artist"])

print(f"总评论数: {len(all_comments)}")
print(f"歌手数: {len(all_artists)}")

all_raw = score_comments(all_comments)
all_norm = normalize_scores(all_raw, top_n=5)
# 全局汇总不传单个artist
all_labels = generate_taste_labels(all_norm)

print("\n全局标签画像:")
for dim, tags in all_norm.items():
    if tags:
        print(f"  【{dim}】{' | '.join(f'{t}({s})' for t, s in tags)}")

print(f"\n品味标签: {' | '.join(all_labels)}")
