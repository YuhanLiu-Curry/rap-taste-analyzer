"""品味分析引擎 — 聚合标签打分，生成用户品味画像。"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from dataclasses import dataclass, field
from collections import Counter
from src.analysis.tag_engine import score_comments, normalize_scores, generate_taste_labels

# ── 地域名映射（用于饼图展示）──
REGION_DISPLAY = {
    "川渝说唱": "川渝", "长沙CSC": "长沙", "西安": "西安",
    "新疆": "新疆", "北京": "北京", "台湾": "台湾", "海外": "海外",
}

# ── 听感名映射 ──
VIBE_DISPLAY = {
    "旋律向": "旋律向", "硬核炸": "硬核炸",
    "舒服chill": "舒服Chill", "上头摇": "上头摇",
}

# ── 场景名 ──
SCENE_ORDER = ["开车", "健身", "深夜emo", "聚会", "学习"]

# ── 质量名 ──
QUALITY_ORDER = ["封神级", "口碑佳作", "冷门宝藏"]


@dataclass
class TasteProfile:
    user_id: str
    total_songs: int
    total_comments: int
    total_playlists: int

    # 每个维度的标签分布 {tag: count}
    vibe_dist: dict = field(default_factory=dict)
    region_dist: dict = field(default_factory=dict)
    content_dist: dict = field(default_factory=dict)
    scene_dist: dict = field(default_factory=dict)
    quality_dist: dict = field(default_factory=dict)

    # 聚合后的归一化分数 {dim: [(tag, score), ...]}
    dimension_scores: dict = field(default_factory=dict)

    # 个人指标
    obscurity_index: float = 0.0
    top_artists: list = field(default_factory=list)  # [(name, count), ...]
    labels: list = field(default_factory=list)  # 整体品味标签

    # 每首歌的分析结果
    song_details: list = field(default_factory=list)


class TasteAnalyzer:
    """聚合多首歌曲的标签打分，生成用户品味画像。"""

    def __init__(self, user_id: str, songs: list[dict], playlists: list[dict] = None):
        self.user_id = user_id
        self.songs = songs
        self.playlists = playlists or []

    def analyze(self) -> TasteProfile:
        profile = TasteProfile(
            user_id=self.user_id,
            total_songs=len(self.songs),
            total_comments=sum(s.get("comment_count", 0) for s in self.songs),
            total_playlists=len(self.playlists),
        )

        # ── 逐首打分 ──
        all_artists = Counter()
        vibe_counter = Counter()
        region_counter = Counter()
        content_counter = Counter()
        scene_counter = Counter()
        quality_counter = Counter()

        dim_accum = {"听感": Counter(), "地域": Counter(),
                      "内容": Counter(), "场景": Counter(), "质量": Counter()}

        for song in self.songs:
            comments = song.get("comments", [])
            artist = song.get("artist", "")
            if artist:
                all_artists[artist] += 1

            if not comments:
                profile.song_details.append({
                    "name": song.get("name", "?"),
                    "artist": artist,
                    "labels": ["🎧 暂无数据"],
                    "scores": {},
                })
                continue

            raw = score_comments(comments, artist=artist)
            norm = normalize_scores(raw)
            song_labels = generate_taste_labels(norm, artist=artist)

            # 每首歌统计top标签
            song_tags = {}
            for dim, tags in norm.items():
                for tag, sc in tags:
                    song_tags[f"{dim}|{tag}"] = sc
                    dim_accum[dim][tag] += sc

            # 记录每首歌的top标签（用于计数分布）
            for dim, tags in norm.items():
                if tags:
                    top_tag, top_sc = tags[0]
                    if dim == "听感":
                        vibe_counter[top_tag] += 1
                    elif dim == "地域":
                        region_counter[top_tag] += 1
                    elif dim == "内容":
                        content_counter[top_tag] += 1
                    elif dim == "场景":
                        scene_counter[top_tag] += 1
                    elif dim == "质量":
                        quality_counter[top_tag] += 1

            profile.song_details.append({
                "name": song.get("name", "?"),
                "artist": artist,
                "labels": song_labels,
                "scores": {dim: dict(tags) for dim, tags in norm.items() if tags},
            })

        # ── 分布计数 ──
        profile.vibe_dist = dict(vibe_counter.most_common())
        profile.region_dist = self._fill_regions(region_counter)
        profile.content_dist = dict(content_counter.most_common())
        profile.scene_dist = self._fill_scenes(scene_counter)
        profile.quality_dist = dict(quality_counter.most_common())

        # ── 归一化聚合分数 ──
        profile.dimension_scores = {}
        for dim in ["听感", "地域", "内容", "场景", "质量"]:
            total = sum(dim_accum[dim].values())
            if total > 0:
                tags = [(t, min(round(s / total * 100), 100))
                        for t, s in dim_accum[dim].most_common(5)]
                profile.dimension_scores[dim] = [(t, s) for t, s in tags if s >= 5]
            else:
                profile.dimension_scores[dim] = []

        # ── 小众指数 ──
        profile.obscurity_index = self._calc_obscurity(quality_counter)

        # ── 最爱歌手 ──
        profile.top_artists = all_artists.most_common(10)

        # ── 整体标签 ──
        all_comments = []
        for s in self.songs:
            all_comments.extend(s.get("comments", []))
        all_raw = score_comments(all_comments)
        all_norm = normalize_scores(all_raw, top_n=5)
        profile.labels = generate_taste_labels(all_norm)

        return profile

    def _fill_regions(self, counter: Counter) -> dict:
        """补全地域标签（没出现过的也给0）。"""
        result = {}
        for tag in ["川渝说唱", "长沙CSC", "西安", "新疆", "北京", "台湾", "海外"]:
            result[tag] = counter.get(tag, 0)
        other = sum(v for k, v in counter.items() if k not in result)
        if other > 0:
            result["其他"] = other
        return result

    def _fill_scenes(self, counter: Counter) -> dict:
        result = {}
        for tag in SCENE_ORDER:
            if tag in counter:
                result[tag] = counter[tag]
        return result

    def _calc_obscurity(self, quality: Counter) -> float:
        """计算小众指数 0-100。"""
        total = sum(quality.values())
        if total == 0:
            return 50.0

        treasure = quality.get("冷门宝藏", 0)
        godlike = quality.get("封神级", 0)
        mainstream = quality.get("口碑佳作", 0)

        # 冷门权重高，封神/口碑压低指数
        raw = (treasure * 80 + (total - treasure - godlike - mainstream) * 50) / max(total * 50, 1)
        raw = max(0, min(100, raw * 100))

        # 评论数越少越冷门
        avg_comments = sum(s.get("comment_count", 0) for s in self.songs) // max(len(self.songs), 1)
        comment_factor = max(0, min(20, (200 - avg_comments) / 10))
        raw = min(100, raw + comment_factor)

        return round(raw, 1)
