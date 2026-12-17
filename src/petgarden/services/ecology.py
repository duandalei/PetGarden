"""班级生态服务（P2）：小组栖息地、周事件、公平提醒、周五仪式荣誉。

原则：不排名、大屏无精确数值、减分不连带小组与事件、教师零配置。
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from petgarden.db import get_setting, set_setting, utcnow
from petgarden.domain.dual_track import (
    local_date_of,
    local_today,
    week_bounds_utc,
    week_monday,
)
from petgarden.domain.ecology import (
    EVENT_DAILY_CAP,
    GROUP_MEMBER_CAP,
    HABITAT_REACHED_AVG,
    MAX_SWAPS_PER_WEEK,
    TEMPLATES_BY_ID,
    habitat_stage,
    next_template,
    reason_category,
    template_for_week,
)
from petgarden.errors import AppError
from petgarden.models import (
    Class,
    GardenElement,
    Group,
    Honor,
    PetInstance,
    ScoreEvent,
    Student,
    WeeklyEvent,
)
from petgarden.services.roster import get_class_or_404, student_to_dict

GROUP_COLORS = ["moss", "clay", "honey", "sky", "rose", "plum"]


def ensure_class_writable(cls: Class) -> None:
    if cls.archived_at:
        raise AppError(409, "CLASS_ARCHIVED", "这个班级已学期归档，只读可查，不能再修改。")


def class_students(db: Session, class_id: int) -> list[Student]:
    return list(
        db.scalars(
            select(Student)
            .where(Student.class_id == class_id)
            .order_by(Student.seat_no.is_(None), Student.seat_no, Student.id)
        ).all()
    )


def week_events(
    db: Session, class_id: int, monday=None, *, positive_only: bool = False
) -> list[ScoreEvent]:
    monday = monday or week_monday()
    start, end = week_bounds_utc(monday)
    stmt = select(ScoreEvent).where(
        ScoreEvent.class_id == class_id,
        ScoreEvent.undone_at.is_(None),
        ScoreEvent.created_at >= start,
        ScoreEvent.created_at < end,
    )
    if positive_only:
        stmt = stmt.where(ScoreEvent.delta > 0)
    return list(db.scalars(stmt.order_by(ScoreEvent.id)).all())


# ---------------------------------------------------------------- 小组
def list_groups(db: Session, class_id: int) -> list[Group]:
    return list(
        db.scalars(
            select(Group)
            .where(Group.class_id == class_id)
            .order_by(Group.sort_order, Group.id)
        ).all()
    )


def _member_contributions(events: list[ScoreEvent]) -> dict[int, int]:
    """每人本周正向贡献（delta 之和，每人封顶 GROUP_MEMBER_CAP）。"""
    totals: Counter[int] = Counter()
    for e in events:
        if e.delta > 0:
            totals[e.student_id] += e.delta
    return {sid: min(GROUP_MEMBER_CAP, v) for sid, v in totals.items()}


def group_habitat(
    db: Session, group: Group, members: list[Student], contributions: dict[int, int]
) -> dict:
    count = len(members)
    avg = (sum(contributions.get(s.id, 0) for s in members) / count) if count else 0.0
    stage_index, stage_name, ratio = habitat_stage(avg)
    return {
        "id": group.id,
        "class_id": group.class_id,
        "name": group.name,
        "color": group.color,
        "sort_order": group.sort_order,
        "member_ids": [s.id for s in members],
        "member_count": count,
        # 大屏只显阶段与进度条，不显人均数值；avg 仅教师/仪式内部判定用
        "stage_index": stage_index,
        "stage_name": stage_name,
        "stage_progress": ratio,
        "reached": bool(count) and avg >= HABITAT_REACHED_AVG,
        "_avg": avg,
    }


def groups_payload(db: Session, class_id: int, monday=None, *, teacher: bool = False) -> list[dict]:
    students = class_students(db, class_id)
    contributions = _member_contributions(week_events(db, class_id, monday))
    by_group: dict[int, list[Student]] = defaultdict(list)
    for s in students:
        if s.group_id:
            by_group[s.group_id].append(s)
    payload = []
    for group in list_groups(db, class_id):
        item = group_habitat(db, group, by_group.get(group.id, []), contributions)
        if teacher:
            item["term_stars"] = _term_stars(db, group, by_group.get(group.id, []))
        item.pop("_avg", None)
        payload.append(item)
    return payload


def _term_stars(db: Session, group: Group, members: list[Student]) -> int:
    """学期达标周数（人均≥4.5 记一星）：只在教师端与仪式出现，不做组间对比。"""
    if not members:
        return 0
    member_ids = {s.id for s in members}
    events = db.scalars(
        select(ScoreEvent).where(
            ScoreEvent.class_id == group.class_id,
            ScoreEvent.delta > 0,
            ScoreEvent.undone_at.is_(None),
            ScoreEvent.student_id.in_(member_ids),
        )
    ).all()
    by_week: dict[object, Counter[int]] = defaultdict(Counter)
    current = week_monday()
    for e in events:
        day = local_date_of(e.created_at)
        monday = day - timedelta(days=day.weekday())
        if monday < current:
            by_week[monday][e.student_id] += e.delta
    stars = 0
    for totals in by_week.values():
        avg = sum(min(GROUP_MEMBER_CAP, totals.get(sid, 0)) for sid in member_ids) / len(member_ids)
        if avg >= HABITAT_REACHED_AVG:
            stars += 1
    return stars


def create_group(db: Session, class_id: int, name: str, color: str | None) -> Group:
    cls = get_class_or_404(db, class_id)
    ensure_class_writable(cls)
    existing = list_groups(db, class_id)
    now = utcnow()
    group = Group(
        class_id=class_id,
        name=name.strip()[:20] or f"第{len(existing) + 1}组",
        color=color or GROUP_COLORS[len(existing) % len(GROUP_COLORS)],
        sort_order=len(existing),
        created_at=now,
        updated_at=now,
    )
    db.add(group)
    db.flush()
    return group


def auto_group(db: Session, class_id: int, group_count: int) -> list[dict]:
    """自动分组：按座位序蛇形分配，组大小均衡；已有组先清空成员再重分。"""
    cls = get_class_or_404(db, class_id)
    ensure_class_writable(cls)
    students = class_students(db, class_id)
    if not students:
        raise AppError(409, "NO_STUDENTS", "班级还没有学生，先添加学生再分组。")
    group_count = max(1, min(group_count, len(students), 12))
    groups = list_groups(db, class_id)
    now = utcnow()
    while len(groups) < group_count:
        g = Group(
            class_id=class_id,
            name=f"第{len(groups) + 1}组",
            color=GROUP_COLORS[len(groups) % len(GROUP_COLORS)],
            sort_order=len(groups),
            created_at=now,
            updated_at=now,
        )
        db.add(g)
        db.flush()
        groups.append(g)
    groups = groups[:group_count]
    for idx, student in enumerate(students):
        round_no, pos = divmod(idx, group_count)
        col = pos if round_no % 2 == 0 else group_count - 1 - pos
        student.group_id = groups[col].id
        student.updated_at = now
    db.flush()
    return groups_payload(db, class_id, teacher=True)


# ---------------------------------------------------------------- 周事件
def ensure_weekly_event(db: Session, class_id: int, monday=None) -> WeeklyEvent:
    monday = monday or week_monday()
    row = db.scalar(
        select(WeeklyEvent).where(
            WeeklyEvent.class_id == class_id,
            WeeklyEvent.week_start == monday.isoformat(),
        )
    )
    if row is None:
        now = utcnow()
        row = WeeklyEvent(
            class_id=class_id,
            week_start=monday.isoformat(),
            template_id=template_for_week(monday)["id"],
            swaps_used=0,
            disabled=0,
            completed_at=None,
            created_at=now,
            updated_at=now,
        )
        cls = db.get(Class, class_id)
        if cls is not None and cls.archived_at:
            # 归档班只读：GET 不能写库，用内存行呈现默认事件
            return row
        db.add(row)
        db.flush()
    return row


def _capped_category_counts(events: list[ScoreEvent], category: str | None) -> tuple[int, set[int]]:
    """类别贡献（每生每日封顶 EVENT_DAILY_CAP）与 distinct 学生集合。"""
    per_day: Counter[tuple[int, object]] = Counter()
    students: set[int] = set()
    for e in events:
        if e.delta <= 0:
            continue
        if category is not None and reason_category(e.reason) != category:
            continue
        students.add(e.student_id)
        per_day[(e.student_id, local_date_of(e.created_at))] += 1
    total = sum(min(EVENT_DAILY_CAP, v) for v in per_day.values())
    return total, students


def weekly_event_progress(db: Session, class_id: int, monday=None) -> dict:
    monday = monday or week_monday()
    row = ensure_weekly_event(db, class_id, monday)
    template = TEMPLATES_BY_ID[row.template_id]
    students = class_students(db, class_id)
    events = week_events(db, class_id, monday)
    # 分母：在册且（出勤中或本周有过记录），缺席不拖全班
    active_ids = {e.student_id for e in events}
    denominator = [s for s in students if s.is_present or s.id in active_ids]
    n = max(1, len(denominator))
    groups = groups_payload(db, class_id, monday)
    group_members = {g["id"]: set(g["member_ids"]) for g in groups}

    def distinct(category: str | None) -> tuple[int, set[int]]:
        return _capped_category_counts(events, category)

    def groups_with(category: str, need: int) -> int:
        _, who = distinct(category)
        return sum(
            1
            for members in group_members.values()
            if members and len(members & who) >= min(need, len(members))
        )

    active_groups = [members for members in group_members.values() if members]

    tid = row.template_id
    if tid == "reading_flowers":
        total, who = distinct("reading")
        parts = [
            (len(who), math.ceil(0.6 * n), "朗读被表扬的同学"),
            (total, math.ceil(1.2 * n), "朗读表扬次数"),
        ]
    elif tid == "help_bridge":
        _, who = distinct("help")
        parts = [
            (len(who), math.ceil(0.5 * n), "帮助过同学的人"),
            (groups_with("help", 2), max(1, len(active_groups)), "每组都有同学互助的小组"),
        ] if active_groups else [(len(who), math.ceil(0.5 * n), "帮助过同学的人")]
    elif tid == "progress_stars":
        _, who = distinct("progress")
        parts = [(len(who), math.ceil(0.35 * n), "进步被看见的同学")]
    elif tid == "everyone_rainbow":
        _, who = distinct(None)
        parts = [(len(who), math.ceil(0.85 * n), "被表扬过的同学")]
    elif tid == "habitat_houses":
        reached = sum(1 for g in groups if g["reached"] and g["member_ids"])
        parts = (
            [(reached, max(1, len(active_groups)), "栖息地到小屋的小组")]
            if active_groups
            else [(0, 1, "先给班级分组")]
        )
    elif tid == "homework_path":
        _, who = distinct("homework")
        parts = [(len(who), math.ceil(0.6 * n), "作业优秀的同学")]
    elif tid == "focus_forest":
        total_a, who_a = distinct("active")
        total_f, who_f = distinct("focus")
        parts = [
            (total_a + total_f, math.ceil(2.5 * n), "积极与专注贡献"),
            (len(who_a | who_f), math.ceil(0.7 * n), "参与的同学"),
        ]
    else:  # teamwork_garden
        _, who = distinct("teamwork")
        parts = [
            (len(who), math.ceil(0.5 * n), "合作过的同学"),
            (
                groups_with("teamwork", 3),
                max(1, len(active_groups)),
                "每组都有同学合作的小组",
            ),
        ] if active_groups else [(len(who), math.ceil(0.5 * n), "合作过的同学")]

    ratios = [min(1.0, cur / target) if target else 1.0 for cur, target, _ in parts]
    ratio = min(ratios) if ratios else 0.0
    completed = bool(students) and ratio >= 1.0
    limiting = ratios.index(ratio) if ratios else 0
    main_cur, main_target, main_label = parts[limiting]
    return {
        "id": row.id,
        "week_start": row.week_start,
        "template_id": tid,
        "name": template["name"],
        "icon": template["icon"],
        "goal_text": template["goal_text"],
        "element": template["element"],
        "element_name": template["element_name"],
        "disabled": bool(row.disabled),
        "swaps_used": row.swaps_used,
        "swaps_left": max(0, MAX_SWAPS_PER_WEEK - row.swaps_used),
        "completed": completed or row.completed_at is not None,
        "completed_at": row.completed_at,
        "progress_ratio": round(ratio, 3),
        "current": main_cur,
        "target": main_target,
        "current_label": main_label,
        "remaining": max(0, main_target - main_cur),
        "parts": [
            {"current": c, "target": t, "label": label, "done": c >= t}
            for c, t, label in parts
        ],
        "student_count": len(students),
    }


def check_weekly_completion(db: Session, class_id: int) -> bool:
    """达成瞬间落完成记录并累积花园元素；返回是否刚刚完成（触发庆祝）。"""
    cls = db.get(Class, class_id)
    if cls is not None and cls.archived_at:
        return False
    row = ensure_weekly_event(db, class_id)
    if row.id is None or row.disabled or row.completed_at:
        return False
    progress = weekly_event_progress(db, class_id)
    if not progress["completed"]:
        return False
    row.completed_at = utcnow()
    row.updated_at = row.completed_at
    element_key = TEMPLATES_BY_ID[row.template_id]["element"]
    element = db.scalar(
        select(GardenElement).where(
            GardenElement.class_id == class_id,
            GardenElement.element_key == element_key,
        )
    )
    if element is None:
        db.add(
            GardenElement(
                class_id=class_id, element_key=element_key, level=1, updated_at=utcnow()
            )
        )
    else:
        element.level += 1
        element.updated_at = utcnow()
    db.flush()
    return True


def reconcile_weekly_completion(db: Session, class_id: int) -> None:
    """撤销后重算本周事件：若不再达标，撤回完成记录与对应花园元素。"""
    cls = db.get(Class, class_id)
    if cls is not None and cls.archived_at:
        return
    monday = week_monday()
    row = db.scalar(
        select(WeeklyEvent).where(
            WeeklyEvent.class_id == class_id,
            WeeklyEvent.week_start == monday.isoformat(),
        )
    )
    if row is None or row.completed_at is None:
        return
    progress = weekly_event_progress(db, class_id)
    if progress["completed"] and progress["progress_ratio"] >= 1.0:
        return
    row.completed_at = None
    row.updated_at = utcnow()
    element_key = TEMPLATES_BY_ID[row.template_id]["element"]
    element = db.scalar(
        select(GardenElement).where(
            GardenElement.class_id == class_id,
            GardenElement.element_key == element_key,
        )
    )
    if element is not None:
        if element.level <= 1:
            db.delete(element)
        else:
            element.level -= 1
            element.updated_at = utcnow()
    db.flush()


def garden_elements(db: Session, class_id: int) -> list[dict]:
    rows = db.scalars(
        select(GardenElement).where(GardenElement.class_id == class_id)
    ).all()
    names = {t["element"]: t["element_name"] for t in TEMPLATES_BY_ID.values()}
    return [
        {"key": r.element_key, "name": names.get(r.element_key, r.element_key), "level": r.level}
        for r in sorted(rows, key=lambda r: r.element_key)
    ]


def swap_weekly_event(db: Session, class_id: int) -> dict:
    cls = get_class_or_404(db, class_id)
    ensure_class_writable(cls)
    row = ensure_weekly_event(db, class_id)
    if row.completed_at:
        raise AppError(409, "EVENT_COMPLETED", "本周花园事件已经完成啦，下周自动换新。")
    if row.swaps_used >= MAX_SWAPS_PER_WEEK:
        raise AppError(409, "SWAP_LIMIT", "这周已经换过 2 次啦，先陪这个事件长大吧。")
    row.template_id = next_template(row.template_id)["id"]
    row.swaps_used += 1
    row.disabled = 0
    row.updated_at = utcnow()
    db.flush()
    check_weekly_completion(db, class_id)
    return weekly_event_progress(db, class_id)


def set_weekly_event_disabled(db: Session, class_id: int, disabled: bool) -> dict:
    cls = get_class_or_404(db, class_id)
    ensure_class_writable(cls)
    row = ensure_weekly_event(db, class_id)
    row.disabled = 1 if disabled else 0
    row.updated_at = utcnow()
    db.flush()
    if not disabled:
        check_weekly_completion(db, class_id)
    return weekly_event_progress(db, class_id)


def ecology_payload(db: Session, class_id: int, *, teacher: bool = False) -> dict:
    get_class_or_404(db, class_id)
    check_weekly_completion(db, class_id)
    students = class_students(db, class_id)
    return {
        "groups": groups_payload(db, class_id, teacher=teacher),
        "ungrouped_count": sum(1 for s in students if not s.group_id),
        "weekly_event": weekly_event_progress(db, class_id),
        "garden_elements": garden_elements(db, class_id),
    }


# ---------------------------------------------------------------- 公平提醒
def fairness_reminders(db: Session, class_id: int) -> dict:
    """教师私有提醒（永不上大屏）：还没被看见 / 很久没被提问 / 私下关心。"""
    get_class_or_404(db, class_id)
    monday = week_monday()
    today = local_today()
    students = class_students(db, class_id)
    events = week_events(db, class_id, monday)
    positive_ids = {e.student_id for e in events if e.delta > 0}
    negative_counts = Counter(e.student_id for e in events if e.delta < 0)
    dismissed = get_setting(db, f"fairness_dismissed_{class_id}_{monday.isoformat()}", "") or ""
    dismissed_keys = {k for k in dismissed.split(",") if k}

    last_positive: dict[int, str] = {}
    for e in db.scalars(
        select(ScoreEvent)
        .where(
            ScoreEvent.class_id == class_id,
            ScoreEvent.delta > 0,
            ScoreEvent.undone_at.is_(None),
        )
        .order_by(ScoreEvent.id)
    ).all():
        last_positive[e.student_id] = e.created_at

    items: list[dict] = []
    if today.weekday() >= 2:  # 周三后才提醒还没被看见
        unseen = [s for s in students if s.is_present and s.id not in positive_ids]
        unseen.sort(key=lambda s: last_positive.get(s.id, ""))
        for s in unseen[:3]:
            items.append(
                {
                    "key": f"unseen:{s.id}",
                    "kind": "unseen",
                    "student_id": s.id,
                    "student_name": s.name,
                    "text": f"{s.name} 这周还没被表扬过，找个机会看见他/她。",
                }
            )
    cutoff = (today - timedelta(days=14)).isoformat()
    stale = [
        s
        for s in students
        if s.is_present and (not s.last_picked_at or s.last_picked_at[:10] < cutoff)
    ]
    stale.sort(key=lambda s: s.last_picked_at or "")
    for s in stale[:3]:
        items.append(
            {
                "key": f"unpicked:{s.id}",
                "kind": "unpicked",
                "student_id": s.id,
                "student_name": s.name,
                "text": f"{s.name} 很久没被点名提问了。",
            }
        )
    for sid, count in negative_counts.most_common():
        if count >= 3:
            s = next((x for x in students if x.id == sid), None)
            if s:
                items.append(
                    {
                        "key": f"care:{sid}",
                        "kind": "care",
                        "student_id": sid,
                        "student_name": s.name,
                        "text": f"{s.name} 这周被提醒了几次，私下关心一下吧。",
                    }
                )
    items = [i for i in items if i["key"] not in dismissed_keys][:6]
    return {"week_start": monday.isoformat(), "items": items}


def dismiss_fairness(db: Session, class_id: int, key: str) -> dict:
    cls = get_class_or_404(db, class_id)
    ensure_class_writable(cls)
    monday = week_monday()
    setting_key = f"fairness_dismissed_{class_id}_{monday.isoformat()}"
    current = get_setting(db, setting_key, "") or ""
    keys = {k for k in current.split(",") if k}
    keys.add(key)
    set_setting(db, setting_key, ",".join(sorted(keys)))
    db.flush()
    return fairness_reminders(db, class_id)


# ---------------------------------------------------------------- 周五仪式
HONOR_CATEGORIES = [
    ("progress", "进步之星"),
    ("help", "助人之星"),
    ("reading", "朗读之星"),
    ("persistence", "坚持之星"),
    ("guardian", "花园守护者"),
]


def _honor_candidates(db: Session, class_id: int, monday) -> dict[str, list[tuple[int, float]]]:
    events = [e for e in week_events(db, class_id, monday) if e.delta > 0]
    by_category: dict[str, Counter[int]] = defaultdict(Counter)
    days: dict[int, set] = defaultdict(set)
    for e in events:
        by_category[reason_category(e.reason)][e.student_id] += 1
        days[e.student_id].add(local_date_of(e.created_at))
    candidates: dict[str, list[tuple[int, float]]] = {}
    for category, _title in HONOR_CATEGORIES[:3]:
        candidates[category] = [
            (sid, float(count)) for sid, count in by_category[category].most_common()
        ]
    candidates["persistence"] = sorted(
        ((sid, float(len(d))) for sid, d in days.items() if len(d) >= 3),
        key=lambda x: -x[1],
    )
    # 花园守护者：本周首次被表扬（此前 3 周无正向）优先
    start, _ = week_bounds_utc(monday - timedelta(days=21))
    week_start, _ = week_bounds_utc(monday)
    recent_before = {
        e.student_id
        for e in db.scalars(
            select(ScoreEvent).where(
                ScoreEvent.class_id == class_id,
                ScoreEvent.delta > 0,
                ScoreEvent.undone_at.is_(None),
                ScoreEvent.created_at >= start,
                ScoreEvent.created_at < week_start,
            )
        ).all()
    }
    this_week = {e.student_id for e in events}
    candidates["guardian"] = [
        (sid, 2.0) for sid in sorted(this_week - recent_before)
    ] + [(sid, 1.0) for sid in sorted(this_week & recent_before)]
    return candidates


def ritual_payload(db: Session, class_id: int) -> dict:
    cls = get_class_or_404(db, class_id)
    monday = week_monday()
    check_weekly_completion(db, class_id)
    students = {s.id: s for s in class_students(db, class_id)}
    honors_history = list(
        db.scalars(select(Honor).where(Honor.class_id == class_id)).all()
    )
    honored_ever = {h.student_id for h in honors_history}
    recent_same: dict[str, set[int]] = defaultdict(set)
    for h in honors_history:
        if h.week_start >= (monday - timedelta(days=21)).isoformat() and h.week_start < monday.isoformat():
            recent_same[h.category].add(h.student_id)
    already_this_week = [h for h in honors_history if h.week_start == monday.isoformat()]
    honored_before_week = {
        h.student_id for h in honors_history if h.week_start < monday.isoformat()
    }

    honors: list[dict] = []
    if already_this_week:
        # 本周已记录：以落库名单为准，保证仪式回放与档案一致
        order = {category: idx for idx, (category, _title) in enumerate(HONOR_CATEGORIES)}
        for h in sorted(already_this_week, key=lambda row: (order.get(row.category, 99), row.id)):
            student = students.get(h.student_id)
            if student is None:
                continue
            honors.append(
                {
                    "category": h.category,
                    "title": h.title,
                    "student": student_to_dict(db, student),
                    "first_time": h.student_id not in honored_before_week,
                    "count": 0,
                }
            )
    else:
        candidates = _honor_candidates(db, class_id, monday)
        chosen: set[int] = set()
        for category, title in HONOR_CATEGORIES:
            ranked = []
            for sid, score in candidates.get(category, []):
                if sid not in students:
                    continue
                weight = score
                if sid not in honored_ever:
                    weight += 100  # 从未上台者优先，保证学期覆盖
                if sid in recent_same.get(category, set()):
                    weight -= 50  # 近 3 周获过同类荣誉降权防垄断
                ranked.append((sid, weight, score))
            ranked.sort(key=lambda x: (-x[1], x[0]))
            pick = next(((sid, score) for sid, _w, score in ranked if sid not in chosen), None)
            if pick is None:
                continue
            sid, score = pick
            chosen.add(sid)
            s = students[sid]
            honors.append(
                {
                    "category": category,
                    "title": title,
                    "student": student_to_dict(db, s),
                    "first_time": sid not in honored_ever,
                    "count": int(score),
                }
            )

    groups = groups_payload(db, class_id, monday, teacher=True)
    graduations = []
    for s in students.values():
        pet = db.scalar(
            select(PetInstance)
            .where(PetInstance.student_id == s.id, PetInstance.status == "active")
            .order_by(PetInstance.id.desc())
            .limit(1)
        )
        if pet is not None and pet.growth >= 90:
            item = student_to_dict(db, s)
            if pet.name:
                item["pet_name"] = pet.name
            if pet.species:
                item["species"] = pet.species
            graduations.append(item)
    next_monday = monday + timedelta(days=7)
    next_event = template_for_week(next_monday)
    coverage_total = len(students)
    coverage_done = len(honored_ever & set(students))
    reached_groups = [g for g in groups if g["reached"]]
    return {
        "class": {"id": cls.id, "name": cls.name},
        "week_start": monday.isoformat(),
        "weekly_event": weekly_event_progress(db, class_id, monday),
        "garden_elements": garden_elements(db, class_id),
        "groups_reached": reached_groups,
        "reached_groups": reached_groups,
        "groups": groups,
        "honors": honors,
        "graduations": graduations,
        "next_event": {
            "template_id": next_event["id"],
            "name": next_event["name"],
            "icon": next_event["icon"],
            "goal_text": next_event["goal_text"],
        },
        "coverage": {
            "honored": coverage_done,
            "total": coverage_total,
            "ratio": round(coverage_done / coverage_total, 3) if coverage_total else 0,
        },
        "already_recorded": len(already_this_week) > 0,
    }


def complete_ritual(db: Session, class_id: int) -> dict:
    cls = get_class_or_404(db, class_id)
    ensure_class_writable(cls)
    payload = ritual_payload(db, class_id)
    monday = week_monday()
    existing = db.scalars(
        select(Honor).where(
            Honor.class_id == class_id, Honor.week_start == monday.isoformat()
        )
    ).all()
    if not existing:
        now = utcnow()
        for honor in payload["honors"]:
            db.add(
                Honor(
                    class_id=class_id,
                    student_id=honor["student"]["id"],
                    week_start=monday.isoformat(),
                    category=honor["category"],
                    title=honor["title"],
                    created_at=now,
                )
            )
        db.flush()
    return ritual_payload(db, class_id)
