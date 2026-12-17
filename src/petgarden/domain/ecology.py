"""班级生态领域规则（P2）：小组栖息地阶段、周事件 8 模板、原因分类。

合作型、无淘汰、无组间对抗；目标按班级规模比例缩放；
distinct 学生数为主判定，刷同一个人无效；减分不连带小组/事件。
"""

from __future__ import annotations

# 原因 -> 行为类别（与前端原因气泡文案对齐，关键词匹配兼容教师自填）
CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "reading": ("朗读", "阅读", "背诵"),
    "help": ("帮助", "友爱", "分享"),
    "progress": ("进步", "订正", "改错"),
    "homework": ("作业", "书写", "工整"),
    "active": ("课堂积极", "发言", "回答", "举手", "提问"),
    "focus": ("专注", "坚持", "认真听讲", "安静"),
    "teamwork": ("合作", "小组", "团队", "值日"),
}

CATEGORY_NAMES = {
    "reading": "朗读",
    "help": "互助",
    "progress": "进步",
    "homework": "作业",
    "active": "课堂参与",
    "focus": "专注坚持",
    "teamwork": "小组合作",
    "other": "其他表扬",
}


def reason_category(reason: str | None) -> str:
    if not reason:
        return "other"
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in reason for kw in keywords):
            return category
    return "other"


# 小组栖息地阶段：人均本周正向贡献（每人封顶 10）阈值
HABITAT_STAGES: list[tuple[float, str]] = [
    (0.0, "萌芽"),
    (1.5, "小窝"),
    (3.0, "花丛"),
    (4.5, "小屋"),
    (6.0, "乐园"),
]
GROUP_MEMBER_CAP = 10
HABITAT_REACHED_AVG = 4.5


def habitat_stage(avg: float) -> tuple[int, str, float]:
    """返回 (阶段序号1-5, 阶段名, 到下一阶段进度0-1)。只显阶段不显人均数值。"""
    idx = 0
    for i, (threshold, _name) in enumerate(HABITAT_STAGES):
        if avg >= threshold:
            idx = i
    if idx >= len(HABITAT_STAGES) - 1:
        return idx + 1, HABITAT_STAGES[idx][1], 1.0
    cur = HABITAT_STAGES[idx][0]
    nxt = HABITAT_STAGES[idx + 1][0]
    ratio = 0.0 if nxt <= cur else max(0.0, min(1.0, (avg - cur) / (nxt - cur)))
    return idx + 1, HABITAT_STAGES[idx][1], round(ratio, 3)


# 周事件 8 模板（设计 §2.3）：element 为完成累积的花园场景元素
WEEKLY_TEMPLATES: list[dict] = [
    {
        "id": "reading_flowers",
        "name": "朗读花开",
        "element": "flowers",
        "element_name": "花丛",
        "icon": "🌸",
        "goal_text": "让朗读被表扬的同学遍布全班，花就会开",
    },
    {
        "id": "help_bridge",
        "name": "互助小桥",
        "element": "bridge",
        "element_name": "小桥",
        "icon": "🌉",
        "goal_text": "每个小组都有同学帮助别人，小桥就能搭好",
    },
    {
        "id": "progress_stars",
        "name": "进步星光",
        "element": "star_lamp",
        "element_name": "星光灯",
        "icon": "🏮",
        "goal_text": "让更多同学的进步被看见，星光灯会亮起来",
    },
    {
        "id": "everyone_rainbow",
        "name": "全员参与",
        "element": "rainbow_gate",
        "element_name": "彩虹门",
        "icon": "🌈",
        "goal_text": "每个人都被表扬一次，彩虹门就会出现",
    },
    {
        "id": "habitat_houses",
        "name": "栖息地建设周",
        "element": "houses",
        "element_name": "小屋群",
        "icon": "🏡",
        "goal_text": "每个小组的栖息地都长到小屋，小屋群就建成了",
    },
    {
        "id": "homework_path",
        "name": "作业小径",
        "element": "stone_path",
        "element_name": "石板路",
        "icon": "🪨",
        "goal_text": "作业优秀的同学足够多，石板路就会铺好",
    },
    {
        "id": "focus_forest",
        "name": "专注森林",
        "element": "forest",
        "element_name": "树林",
        "icon": "🌳",
        "goal_text": "积极发言和专注坚持攒够了，森林就会长出来",
    },
    {
        "id": "teamwork_garden",
        "name": "合作花园",
        "element": "flowerbed",
        "element_name": "花坛",
        "icon": "🌷",
        "goal_text": "每个小组都有同学合作，花坛就会开花",
    },
]

TEMPLATES_BY_ID = {t["id"]: t for t in WEEKLY_TEMPLATES}
MAX_SWAPS_PER_WEEK = 2
EVENT_DAILY_CAP = 3  # 每生每日对事件贡献封顶


def template_for_week(monday) -> dict:
    """按周确定性轮换（教师零配置）：同周同模板，逐周推进。"""
    iso_year, iso_week, _ = monday.isocalendar()
    idx = (iso_year * 53 + iso_week) % len(WEEKLY_TEMPLATES)
    return WEEKLY_TEMPLATES[idx]


def next_template(current_id: str) -> dict:
    idx = next(
        (i for i, t in enumerate(WEEKLY_TEMPLATES) if t["id"] == current_id), -1
    )
    return WEEKLY_TEMPLATES[(idx + 1) % len(WEEKLY_TEMPLATES)]
