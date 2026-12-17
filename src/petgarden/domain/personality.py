"""性格标签：由正向事件的原因分布生成，规则简单可解释。

每个标签对应一组原因关键词；统计该学生全部未撤销正向事件中
原因命中各标签的次数，取次数最高的前两个（至少命中 2 次才贴，
避免一次表扬就定性）。返回带依据次数，老师能向学生解释来源。
"""

from __future__ import annotations

from collections import Counter

TAG_KEYWORDS: dict[str, tuple[str, ...]] = {
    "细心认真": ("作业", "认真", "细心", "书写", "工整"),
    "爱思考": ("回答", "发言", "提问", "思考", "举手"),
    "热心伙伴": ("帮助", "合作", "分享", "友爱", "值日"),
    "坚持不懈": ("坚持", "努力", "进步", "订正", "复习"),
    "守规矩": ("纪律", "安静", "排队", "守时", "专注"),
    "小书虫": ("阅读", "朗读", "背诵", "故事"),
    "有想象力": ("创意", "想象", "绘画", "手工"),
    "活力满满": ("运动", "体育", "跑步", "跳绳"),
}

MIN_HITS = 2
MAX_TAGS = 2


def personality_tags(reasons: list[str | None]) -> list[dict]:
    counter: Counter[str] = Counter()
    for reason in reasons:
        if not reason:
            continue
        for tag, keywords in TAG_KEYWORDS.items():
            if any(kw in reason for kw in keywords):
                counter[tag] += 1
    ranked = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
    return [
        {"tag": tag, "count": count, "basis": f"有 {count} 次表扬和「{tag}」有关"}
        for tag, count in ranked[:MAX_TAGS]
        if count >= MIN_HITS
    ]
