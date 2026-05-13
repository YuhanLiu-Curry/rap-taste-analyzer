"""说唱标签引擎 v2

修复:
1. 地域 — 合并川渝/西北 + 歌手数据库校验 + 大幅提阈值
2. 听感 — 移除泛化关键词，保留强信号词
3. diss — 移除单字"骂"，需要上下文
4. 质量 — 加入"口碑佳作""人气热单"中间档 + 评论点赞信号
5. 输出 — 每首歌只取top 1-2核心标签
"""

import jieba
from collections import defaultdict
import re
from typing import Optional

# ============================================================
# 0. 歌手-地域映射库 (降噪关键)
# ============================================================
RAPPER_REGION: dict[str, str] = {}

def _load_rappers():
    """载入中文说唱歌手→地域映射。仅置信度高的歌手录入。"""
    rappers = {
        # ── 川渝 ──
        "马思唯": "川渝", "knowknow": "川渝", "Melo": "川渝", "Psy.P": "川渝",
        "更高兄弟": "川渝", "Higher Brothers": "川渝", "海尔兄弟": "川渝",
        "谢帝": "川渝", "Ty.": "川渝", "王以太": "川渝", "闪火": "川渝",
        "GAI": "川渝", "Gai": "川渝", "布瑞吉": "川渝", "Bridge": "川渝",
        "雾都": "川渝", "雾都L4WUDU": "川渝", "YOUNG": "川渝",
        "建坤": "川渝", "邓典果": "川渝", "Asen": "川渝",
        "VAVA": "川渝", "VaVa": "川渝",
        "ICE": "川渝", "Ice": "川渝", "杨长青": "川渝",
        "万妮达": "川渝", "Vinida": "川渝",
        # ── 长沙CSC ──
        "刘聪": "长沙", "KEY.L": "长沙", "功夫胖": "长沙", "大傻": "长沙",
        "盛宇": "长沙", "西奥": "长沙", "Sio": "长沙",
        "于意": "长沙", "Yee": "长沙", "C-Block": "长沙",
        "西部拉客": "长沙", "SUP": "长沙",
        # ── 西安 ──
        "派克特": "西安", "PACT": "西安", "弹壳": "西安", "丁飞": "西安",
        "贝贝": "西安", "刘柄鑫": "西安", "鱼头": "西安",
        "NOUS": "西安", "红花会": "西安", "HHH": "西安",
        # ── 新疆 ──
        "艾热": "新疆", "AIR": "新疆", "黄旭": "新疆", "艾福杰尼": "新疆",
        "那吾克热": "新疆", "福克斯": "新疆", "多雷": "新疆",
        "AThree": "新疆", "那奇沃夫": "新疆",
        # ── 北京 ──
        "小老虎": "北京", "龙胆紫": "北京", "阴三儿": "北京",
        "辉子": "北京", "秃子": "北京", "梁维嘉": "北京",
        "丹镇北京": "北京", "Saber": "北京",
        # ── 台湾 ──
        "热狗": "台湾", "MC HotDog": "台湾", "蛋堡": "台湾", "国蛋": "台湾",
        "顽童": "台湾", "瘦子": "台湾", "E.SO": "台湾",
        "熊仔": "台湾", "大渊": "台湾",
        # ── 其他 ──
        "法老": "上海", "Pharaoh": "上海",
        "AR": "广东", "刘夫阳": "广东",
        "Tizzy T": "广东", "TT": "广东",
        "Jony J": "南京", "豆芽": "南京",
        "光光": "南京", "早安": "南京", "贰万": "南京",
        "沙一汀": "上海", "某幻君": "上海",
        "GALI": "上海",
        "kkluv": "新疆",
        "吴嘉轩": "西安", "Capper": "西安",
        "邓紫棋": "香港",
    }
    RAPPER_REGION.update(rappers)
    # 也支持小写检索
    for k, v in list(RAPPER_REGION.items()):
        RAPPER_REGION[k.lower()] = v

_load_rappers()


def lookup_region(artist: str) -> Optional[str]:
    """查歌手地域，找不到返回 None。"""
    return RAPPER_REGION.get(artist) or RAPPER_REGION.get(artist.lower())


RAP_COMMENT_KW = [
    "flow", "punchline", "押韵", "韵脚", "beat", "说唱", "rap",
    "hiphop", "hip-hop", "trap", "boombap", "diss", "freestyle",
    "battle", "cypher", "mixtape", "verse", "hook", "采样",
    "腔调", "verse", "drill", "boom bap", "gangsta",
    "rapper", "说唱歌手", "中文说唱", "cdc", "csc", "红花会",
]

RAP_SONG_EXCLUDE = [
    "伴奏", "纯音乐", "轻音乐", "白噪音", "睡觉", "冥想",
    "instrumental", "beat", "练习", "背景音乐",
]


def is_likely_rap(artist: str = "", song_name: str = "", comments: list[str] = None) -> tuple[bool, str]:
    """判断一首歌是否是说唱。

    Returns:
        (is_rap, reason) — is_rap 为 True 表示大概率是说唱，
        reason 说明判断依据或不确定原因。
    """
    reasons = []

    # 过滤1: 歌名黑名单
    name_lower = song_name.lower()
    for kw in RAP_SONG_EXCLUDE:
        if kw.lower() in name_lower:
            return False, f"歌名含「{kw}」"

    # 过滤2: 歌手在rapper数据库
    if artist and lookup_region(artist):
        return True, f"已知rapper: {artist}"

    # 过滤3: 评论含说唱关键词
    if comments:
        full_text = " ".join(comments).lower()
        hits = [kw for kw in RAP_COMMENT_KW if kw.lower() in full_text]
        if hits:
            return True, f"评论含说唱术语: {', '.join(hits[:3])}"

    return False, "未匹配到说唱特征（非已知rapper且评论无说唱关键词）"


# ============================================================
# 1. 标签词库 v2
# ============================================================

TAG_DICT = {
    # ── 听感维度 (精简了泛化词) ──
    "听感": {
        "旋律向": {
            "keywords": {
                "旋律": 5, "副歌": 4, "hook": 4, "唱功": 3,
                "嗓音": 3, "声线": 3, "丝滑": 3,
                "旋律线": 6, "抓耳": 4, "洗脑": 3,
            },
        },
        "硬核炸": {
            "keywords": {
                "炸裂": 6, "硬核": 6, "狂暴": 5, "火力全开": 6,
                "炸": 5, "燃": 4, "狠": 3, "凶": 3, "顶": 3, "爆": 3,
            },
        },
        "舒服chill": {
            "keywords": {
                "chill": 6, "慵懒": 5, "治愈": 4, "惬意": 4,
                "舒服": 4, "放松": 4, "懒": 3, "柔": 2,
                "温暖": 3, "清新": 3, "温柔": 3, "轻快": 3,
            },
        },
        "上头摇": {
            "keywords": {
                "上头": 7, "抖腿": 6, "摇": 5, "晃": 4, "蹦": 4,
                "停不下来": 6,
            },
        },
    },

    # ── 地域维度 v2 (合并后) ──
    "地域": {
        "川渝说唱": {
            "keywords": {
                "cdc": 7, "成都": 5, "川渝": 6, "重庆": 3,
                "郫县": 5, "成都集团": 7,
            },
        },
        "长沙CSC": {
            "keywords": {
                "csc": 7, "长沙": 4, "c-block": 7, "cblock": 6,
                "西部拉客": 5, "sup": 4,
            },
        },
        "西安": {
            "keywords": {
                "西安": 4, "红花会": 7, "hhh": 5, "nous": 6,
            },
        },
        "新疆": {
            "keywords": {
                "新疆": 5,
            },
        },
        "北京": {
            "keywords": {
                "北京": 3, "京味": 7, "龙胆紫": 7, "阴三儿": 7, "in3": 7, "丹镇": 7,
            },
        },
        "台湾": {
            "keywords": {
                "台湾": 5, "台湾腔": 4,
            },
        },
        "海外": {
            "keywords": {
                "kanye": 6, "kendrick": 6, "drake": 5, "eminem": 5,
                "travis scott": 5, "j cole": 5, "jay-z": 5,
                "lil wayne": 5, "21 savage": 5, "megan": 5,
                "nujabes": 5, "shing02": 5,
            },
        },
    },

    # ── 内容维度 (diss去除了单字"骂" + "怼") ──
    "内容": {
        "走心叙事": {
            "keywords": {
                "故事": 4, "感动": 3, "真实": 4, "经历": 3,
                "人生": 3, "叙事": 5, "走心": 5, "戳": 3, "共鸣": 4,
                "深度": 4, "思考": 3, "写实": 5,
            },
        },
        "炫技": {
            "keywords": {
                "快嘴": 6, "押韵": 5, "flow": 6, "技术": 5,
                "技巧": 5, "punchline": 7, "韵脚": 5,
                "嘴快": 5, "基本功": 4, "编排": 4, "炫技": 8,
            },
        },
        "爱情": {
            "keywords": {
                "爱情": 5, "恋爱": 5, "分手": 4, "情侣": 5,
                "浪漫": 4, "情歌": 5, "暗恋": 4, "表白": 4, "甜蜜": 4,
            },
        },
        "江湖中国风": {
            "keywords": {
                "江湖": 6, "中国风": 6, "武侠": 5, "侠": 4,
                "山河": 4, "天地": 3, "中国风说唱": 8,
            },
        },
        "diss": {
            "keywords": {
                "diss": 8, "beef": 7, "火药味": 6, "回击": 5, "battle": 5,
            },
        },
        "生活日常": {
            "keywords": {
                "日常": 3, "生活": 3, "朋友": 3, "工作": 2,
                "梦想": 3, "奋斗": 3, "成长": 3, "青春": 3,
            },
        },
    },

    # ── 场景维度 ──
    "场景": {
        "开车": {
            "keywords": {
                "开车": 7, "驾驶": 6, "车载": 7, "兜风": 6, "路上": 4, "自驾": 6,
            },
        },
        "健身": {
            "keywords": {
                "健身": 7, "跑步": 6, "运动": 5, "健身房": 7, "锻炼": 5, "力量": 4,
            },
        },
        "深夜emo": {
            "keywords": {
                "深夜": 7, "emo": 7, "失眠": 5, "一个人": 4,
                "孤独": 4, "凌晨": 4, "夜里": 4, "今晚": 3,
            },
        },
        "聚会": {
            "keywords": {
                "聚会": 6, "party": 5, "派对": 6, "蹦迪": 6,
                "livehouse": 5, "ktv": 4,
            },
        },
        "学习": {
            "keywords": {
                "学习": 4, "写作业": 5, "自习": 5, "赶due": 6,
                "复习": 4, "码代码": 5, "工作": 2,
            },
        },
    },

    # ── 质量维度 v2 (三档) ──
    "质量": {
        "封神级": {
            "keywords": {
                "封神": 8, "神作": 7, "艺术品": 6, "神专": 7,
                "天花板": 6, "顶级": 5, "巅峰": 5, "代表作": 5,
                "最强": 4, "无敌": 3,
            },
            "min_likes_ratio": 0.6,  # 点赞需在评论中排前列
        },
        "口碑佳作": {
            "keywords": {
                "好听": 3, "不错": 2, "佳作": 5, "良心": 4,
                "用心": 3, "精品": 5, "值得听": 5, "推荐": 2,
                "质量": 3, "不错": 2,
            },
        },
        "冷门宝藏": {
            "keywords": {
                "宝藏": 6, "冷门": 5, "小众": 5, "被低估": 6,
                "遗珠": 6, "为什么没火": 5, "没人知道": 5, "私藏": 5,
            },
        },
    },
}


# ============================================================
# 2. 打分引擎
# ============================================================

def tokenize(text: str) -> list[str]:
    raw = jieba.lcut(text)
    return [w.strip() for w in raw if w.strip() and not re.fullmatch(r"[\W_]+", w)]


def score_comments(
    comments: list[str],
    artist: str = "",
    song_likes: list[int] = None,  # 每条评论的点赞数
) -> dict:
    """对一组评论做标签打分，结合歌手地域校验和点赞数据。"""
    scores: dict[str, dict[str, int]] = {}
    for dim, tags in TAG_DICT.items():
        scores[dim] = {tag: 0 for tag in tags}

    full_text = " ".join(comments)
    words = tokenize(full_text)
    word_freq: dict[str, int] = defaultdict(int)
    for w in words:
        word_freq[w] += 1

    # ── 关键词匹配打分 ──
    for dim, tags in TAG_DICT.items():
        for tag_name, tag_info in tags.items():
            score = 0
            for kw, weight in tag_info.get("keywords", {}).items():
                if len(kw) <= 3 and kw in words:
                    score += word_freq.get(kw, 0) * weight
                elif len(kw) > 3 and kw in full_text:
                    score += full_text.count(kw) * weight
            scores[dim][tag_name] = score

    # ── 地域校验: 如果歌手在数据库中，加强对应地域信号 ──
    region = lookup_region(artist) if artist else None
    if region:
        region_tags = {
            "川渝": "川渝说唱", "长沙": "长沙CSC", "西安": "西安",
            "新疆": "新疆", "北京": "北京", "台湾": "台湾",
        }
        matched_region = region_tags.get(region, "")
        if matched_region and matched_region in scores.get("地域", {}):
            # 已知地域拉高该标签，并压低其他地域
            scores["地域"][matched_region] += 20
            for k in scores["地域"]:
                if k != matched_region and k != "海外":
                    scores["地域"][k] = max(0, scores["地域"][k] - 15)

    # ── 海外歌手: 如果不是中文rapper且commits里有大量英文歌名，触发"海外" ──
    if artist and not region:
        # 检查评论中是否包含海外关键词
        overseas_score = scores.get("地域", {}).get("海外", 0)
        if overseas_score >= 5:
            scores["地域"]["海外"] += 15
            # 压低中国地域
            for k in scores["地域"]:
                if k != "海外":
                    scores["地域"][k] = max(0, scores["地域"][k] - 20)

    # ── 评论点赞信号 ──
    if song_likes:
        avg_likes = sum(song_likes) / max(len(song_likes), 1)
        high_like_threshold = 1000  # 千赞以上算热门评论
        high_like_count = sum(1 for l in song_likes if l >= high_like_threshold)
        hot_ratio = high_like_count / max(len(song_likes), 1)

        if hot_ratio > 0.3:
            scores.setdefault("质量", {})["口碑佳作"] += 15
        if hot_ratio > 0.5:
            scores.setdefault("质量", {})["封神级"] += 20

    return scores


def normalize_scores(
    scores: dict[str, dict[str, int]],
    top_n: int = 2,
) -> dict[str, list[tuple[str, int]]]:
    """归一化到0-100，每个维度只返回Top N，且低于最小阈值的丢弃。"""
    # 各维度最低阈值 (低于此分的标签不出)
    MIN_THRESHOLDS = {
        "听感": 15,
        "地域": 30,   # 大幅提高 — 地域需要强信号
        "内容": 12,
        "场景": 15,
        "质量": 10,
    }

    result = {}
    for dim, tags in scores.items():
        total = sum(tags.values())
        if total == 0:
            result[dim] = []
            continue
        min_t = MIN_THRESHOLDS.get(dim, 10)
        normalized = [(tag, min(round(s / total * 100), 100)) for tag, s in tags.items()]
        normalized = [(t, s) for t, s in sorted(normalized, key=lambda x: -x[1]) if s >= min_t]
        result[dim] = normalized[:top_n]
    return result


# ============================================================
# 3. 标签生成 (每首歌只出1-2个核心标签)
# ============================================================

def generate_taste_labels(
    scores: dict[str, list[tuple[str, int]]],
    artist: str = "",
) -> list[str]:
    """生成趣味品味标签 — 严格控制每首歌1-2个。"""
    all_tags = {tag: score for dim in scores.values() for tag, score in dim}

    # 按分数排序所有带emoji的标签
    candidates = []

    # 听感标签
    vibe = all_tags.get("上头摇", 0)
    hard = all_tags.get("硬核炸", 0)
    melody = all_tags.get("旋律向", 0)
    chill = all_tags.get("舒服chill", 0)

    vibe_tags = [
        (vibe, "💥 摇就完了"),
        (hard, "🔥 硬核战士"),
        (melody, "🎵 旋律上头怪"),
        (chill, "🍃 Chill哲学家"),
    ]
    best_vibe = max(vibe_tags, key=lambda x: x[0])
    if best_vibe[0] >= 20:
        candidates.append((best_vibe[0], best_vibe[1]))

    # 内容标签 (只取最高分的一个)
    content_tags = [
        (all_tags.get("炫技", 0), "🎤 技术流"),
        (all_tags.get("走心叙事", 0), "📖 故事收藏家"),
        (all_tags.get("diss", 0), "🥊 吃瓜前线"),
        (all_tags.get("江湖中国风", 0), "⚔️ 江湖侠客"),
        (all_tags.get("爱情", 0), "💕 情歌雷达"),
    ]
    best_content = max(content_tags, key=lambda x: x[0])
    if best_content[0] >= 18:
        candidates.append((best_content[0], best_content[1]))

    # 地域标签 (只在有rapper数据库支撑时显示，且分数≥30)
    if artist and lookup_region(artist):
        region_top = max(
            all_tags.get("川渝说唱", 0), all_tags.get("长沙CSC", 0),
            all_tags.get("西安", 0), all_tags.get("新疆", 0),
            all_tags.get("北京", 0), all_tags.get("台湾", 0),
        )
        if region_top >= 30:
            for r in ["川渝说唱", "长沙CSC", "西安", "新疆", "北京", "台湾"]:
                if all_tags.get(r, 0) >= 30:
                    candidates.append((all_tags[r], f"📍 {r}代表"))
                    break

    # 质量标签 (取最高分的一个)
    quality_tags = [
        (all_tags.get("封神级", 0), "👑 品味封神"),
        (all_tags.get("冷门宝藏", 0), "💎 宝藏猎人"),
        (all_tags.get("口碑佳作", 0), "👍 口碑之选"),
    ]
    best_quality = max(quality_tags, key=lambda x: x[0])
    if best_quality[0] >= 20:
        candidates.append((best_quality[0], best_quality[1]))

    # 按分数排序，取top 2
    candidates.sort(key=lambda x: -x[0])
    labels = [label for _, label in candidates[:2]]

    return labels if labels else ["🎧 杂食听众"]


# ============================================================
# 4. 快速测试
# ============================================================
if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")

    # 场景1: 中文说唱
    cn_comments = [
        "马思唯这flow真的丝滑 旋律太上头了",
        "CDC yyds！开车听这首太爽了",
        "深夜emo单曲循环 歌词写得太好了 走心",
        "这beat绝了 健身必备 炸裂",
        "宝藏歌曲！为什么这首没火？被低估了",
        "摇就完了兄弟们 成都集团顶满",
        "这个punchline太狠了技术流天花板",
        "一个人晚上听哭了 太有共鸣",
    ]
    cn_likes = [8500, 6200, 4300, 2100, 900, 800, 600, 400]

    # 场景2: lofi chill
    lofi_comments = [
        "好舒服的beat 适合学习的时候听",
        "太治愈了这个旋律 温柔的感觉",
        "晚上一个人听特别放松",
        "适合码代码时候循环 轻快又不吵",
        "好听的 很清新的感觉",
    ]
    lofi_likes = [200, 150, 100, 80, 50]

    # 场景3: diss/硬核
    diss_comments = [
        "这diss太狠了 火力全开",
        "beef拉满了 火药味十足",
        "flow变换太炫了 技术拉满",
        "快嘴天花板 punchline一个接一个",
        "硬核 炸！燃爆了！",
    ]
    diss_likes = [3000, 2500, 1800, 1200, 900]

    print("=" * 50)
    print("场景1: 中文说唱 + 已知rapper + 高赞")
    raw = score_comments(cn_comments, artist="马思唯", song_likes=cn_likes)
    norm = normalize_scores(raw)
    labels = generate_taste_labels(norm, artist="马思唯")
    for dim, tags in norm.items():
        if tags:
            print(f"  {dim}: {', '.join(f'{t}({s})' for t,s in tags)}")
    print(f"  标签: {' | '.join(labels)}")

    print("\n场景2: Lofi chill + 未知歌手")
    raw = score_comments(lofi_comments, artist="Pandrezz")
    norm = normalize_scores(raw)
    labels = generate_taste_labels(norm, artist="Pandrezz")
    for dim, tags in norm.items():
        if tags:
            print(f"  {dim}: {', '.join(f'{t}({s})' for t,s in tags)}")
    print(f"  标签: {' | '.join(labels)}")

    print("\n场景3: Diss/硬核")
    raw = score_comments(diss_comments, artist="法老")
    norm = normalize_scores(raw)
    labels = generate_taste_labels(norm, artist="法老")
    for dim, tags in norm.items():
        if tags:
            print(f"  {dim}: {', '.join(f'{t}({s})' for t,s in tags)}")
    print(f"  标签: {' | '.join(labels)}")
