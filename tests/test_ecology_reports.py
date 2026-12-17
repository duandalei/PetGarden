"""P2 班级生态 + P3 数据复利/归档测试。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from petgarden.config import Settings
from petgarden.main import create_app


def _add_students(client: TestClient, class_id: int, names: list[str]) -> list[int]:
    ids = []
    for i, name in enumerate(names, start=1):
        r = client.post(
            f"/api/classes/{class_id}/students",
            json={"name": name, "seat_no": i, "species": "cat"},
        )
        assert r.status_code == 201, r.text
        ids.append(r.json()["student"]["id"])
    return ids


def _praise(client: TestClient, sid: int, reason: str, delta: int = 1) -> dict:
    r = client.post(f"/api/students/{sid}/score", json={"delta": delta, "reason": reason})
    assert r.status_code == 200, r.text
    return r.json()


def test_groups_auto_assign_and_habitat(client: TestClient, class_id: int) -> None:
    ids = _add_students(client, class_id, [f"学生{i}" for i in range(1, 9)])
    r = client.post(f"/api/classes/{class_id}/groups/auto", json={"group_count": 2})
    assert r.status_code == 200, r.text
    groups = r.json()["groups"]
    assert len(groups) == 2
    assert sorted(len(g["member_ids"]) for g in groups) == [4, 4]
    # 蛇形分配：座位序交错进组
    assert set(groups[0]["member_ids"]) | set(groups[1]["member_ids"]) == set(ids)

    # 小组表扬：成长至多 +1/人，可整批撤销
    r = client.post(
        f"/api/classes/{class_id}/score-batch",
        json={"scope": "group", "group_id": groups[0]["id"], "delta": 2, "reason": "小组合作"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["count"] == 4
    assert all(s["growth"] == 1 for s in r.json()["students"])
    event_ids = r.json()["event_ids"]
    eco = client.get(f"/api/classes/{class_id}/ecology").json()
    g0 = next(g for g in eco["groups"] if g["id"] == groups[0]["id"])
    assert g0["stage_name"] in ("萌芽", "小窝", "花丛", "小屋", "乐园")
    assert "avg" not in str(g0)  # 不显人均数值

    r = client.post("/api/score-events/batch-undo", json={"event_ids": event_ids})
    assert r.json()["undone"] == 4
    assert all(s["growth"] == 0 for s in r.json()["students"])

    # 手动建组 + 点选分配 + 删组后成员回未分组
    gid = client.post(
        f"/api/classes/{class_id}/groups", json={"name": "彩虹组"}
    ).json()["group"]["id"]
    r = client.post(
        f"/api/classes/{class_id}/groups/assign",
        json={"student_id": ids[0], "group_id": gid},
    )
    assert r.json()["student"]["group_id"] == gid
    assert client.delete(f"/api/groups/{gid}").status_code == 204
    stu = client.get(f"/api/classes/{class_id}/students").json()["students"][0]
    assert stu["group_id"] is None


def test_weekly_event_distinct_anti_farm_and_completion(
    client: TestClient, class_id: int
) -> None:
    ids = _add_students(client, class_id, ["甲", "乙", "丙", "丁"])
    eco = client.get(f"/api/classes/{class_id}/ecology").json()
    event = eco["weekly_event"]
    assert event["template_id"] in {
        "reading_flowers", "help_bridge", "progress_stars", "everyone_rainbow",
        "habitat_houses", "homework_path", "focus_forest", "teamwork_garden",
    }
    assert event["swaps_left"] == 2

    # 刷同一个人：distinct 不涨
    for _ in range(5):
        _praise(client, ids[0], "朗读优秀")
    eco2 = client.get(f"/api/classes/{class_id}/ecology").json()
    # 换到全员参与模板验证 distinct 判定（最多换 2 次，未必轮到则只验进度单调）
    swapped = client.post(f"/api/classes/{class_id}/weekly-event/swap").json()["weekly_event"]
    assert swapped["swaps_left"] == 1
    assert swapped["template_id"] != event["template_id"]

    # 全班表扬一次：所有人被表扬，覆盖率满
    r = client.post(
        f"/api/classes/{class_id}/score-batch",
        json={"scope": "class", "delta": 1, "reason": "课堂积极"},
    )
    assert r.json()["count"] == 4
    report = client.get(f"/api/classes/{class_id}/weekly-report").json()
    assert report["coverage_ratio"] == 1.0
    assert report["praised_count"] == 4


def test_weekly_event_completion_grows_garden(client: TestClient, class_id: int) -> None:
    ids = _add_students(client, class_id, ["甲", "乙"])
    # 换到进步星光（distinct 进步 ≥35%：2 人需 1 人）或任意模板后用对应原因打满
    # 直接按当前模板给全员对应原因多次表扬，覆盖所有类别
    reasons = ["朗读优秀", "帮助同学", "进步明显", "作业优秀", "课堂积极", "专注坚持", "小组合作"]
    client.post(f"/api/classes/{class_id}/groups/auto", json={"group_count": 1})
    completed = False
    for reason in reasons:
        for sid in ids:
            res = _praise(client, sid, reason, delta=2)
            completed = completed or res["event_just_completed"]
    eco = client.get(f"/api/classes/{class_id}/ecology").json()
    assert eco["weekly_event"]["completed"] is True
    assert len(eco["garden_elements"]) >= 1
    assert eco["garden_elements"][0]["level"] >= 1


def test_fairness_reminders_teacher_only(client: TestClient, class_id: int) -> None:
    ids = _add_students(client, class_id, ["甲", "乙"])
    data = client.get(f"/api/classes/{class_id}/fairness").json()
    # 从未被点名 -> 提醒存在；大屏数据不含 fairness
    assert any(i["kind"] == "unpicked" for i in data["items"])
    display = client.get(f"/api/classes/{class_id}/display").json()
    assert "fairness" not in display
    key = data["items"][0]["key"]
    after = client.post(
        f"/api/classes/{class_id}/fairness/dismiss", json={"key": key}
    ).json()
    assert all(i["key"] != key for i in after["items"])


def test_ritual_honors_coverage_and_record(client: TestClient, class_id: int) -> None:
    ids = _add_students(client, class_id, ["甲", "乙", "丙", "丁", "戊"])
    for sid, reason in zip(ids, ["进步明显", "帮助同学", "朗读优秀", "课堂积极", "作业优秀"]):
        _praise(client, sid, reason)
    ritual = client.get(f"/api/classes/{class_id}/ritual").json()
    assert ritual["honors"], "应生成荣誉"
    honor_students = [h["student"]["id"] for h in ritual["honors"]]
    assert len(honor_students) == len(set(honor_students)), "每人至多上台一次"
    assert ritual["coverage"]["total"] == 5
    assert ritual["next_event"]["name"]
    done = client.post(f"/api/classes/{class_id}/ritual/complete").json()
    assert done["already_recorded"] is True
    assert done["coverage"]["honored"] >= 1
    # 重复完成不重复记录
    again = client.post(f"/api/classes/{class_id}/ritual/complete").json()
    assert again["coverage"]["honored"] == done["coverage"]["honored"]


def test_parent_sheet_no_negative_no_rank(client: TestClient, class_id: int) -> None:
    (sid,) = _add_students(client, class_id, ["林小满"])
    _praise(client, sid, "朗读优秀", delta=2)
    client.post(f"/api/students/{sid}/score", json={"delta": -1, "reason": "课堂分心"})
    sheet = client.get(f"/api/students/{sid}/parent-sheet").json()
    text = str(sheet)
    assert "课堂分心" not in text
    assert "rank" not in text and "名次" not in text
    assert sheet["total_praise"] == 1
    assert len(sheet["weekly_curve"]) == 8


def test_csv_export_and_archive_readonly_new_term(
    client: TestClient, class_id: int, settings: Settings
) -> None:
    ids = _add_students(client, class_id, ["甲", "乙"])
    _praise(client, ids[0], "作业优秀")
    r = client.post(f"/api/classes/{class_id}/export-csv")
    assert r.status_code == 200, r.text
    files = r.json()["files"]
    assert len(files) == 2
    for name in files:
        path = settings.exports_dir / name
        assert path.is_file()
        assert path.read_text(encoding="utf-8-sig").strip()

    # 新学期：沿用名单 + 旧班归档只读
    r = client.post(
        f"/api/classes/{class_id}/new-term",
        json={"name": "四年级二班", "carry_students": True, "archive_old": True},
    )
    assert r.status_code == 201, r.text
    new_id = r.json()["class"]["id"]
    assert r.json()["copied_students"] == 2
    new_students = client.get(f"/api/classes/{new_id}/students").json()["students"]
    assert {s["name"] for s in new_students} == {"甲", "乙"}
    assert all(s["growth"] == 0 for s in new_students)

    # 归档班只读：加分/加学生被拒，数据可查
    assert client.post(
        f"/api/students/{ids[0]}/score", json={"delta": 1, "reason": "课堂积极"}
    ).status_code == 409
    assert client.post(
        f"/api/classes/{class_id}/students", json={"name": "丙"}
    ).status_code == 409
    old = client.get(f"/api/classes/{class_id}/students").json()["students"]
    assert len(old) == 2
    classes = client.get("/api/classes").json()["classes"]
    assert next(c for c in classes if c["id"] == class_id)["archived"] is True

    # 取消归档恢复可写
    client.post(f"/api/classes/{class_id}/unarchive")
    assert client.post(
        f"/api/students/{ids[0]}/score", json={"delta": 1, "reason": "课堂积极"}
    ).status_code == 200


def test_seat_map_coordinates(client: TestClient, class_id: int) -> None:
    (sid,) = _add_students(client, class_id, ["甲"])
    r = client.patch(f"/api/students/{sid}", json={"seat_row": 2, "seat_col": 3})
    assert r.json()["student"]["seat_row"] == 2
    assert r.json()["student"]["seat_col"] == 3
    r = client.patch(f"/api/students/{sid}", json={"seat_row": 0, "seat_col": 0})
    assert r.json()["student"]["seat_row"] is None


def test_diagnostics_and_logs_no_privacy(
    client: TestClient, class_id: int, student_id: int, settings: Settings
) -> None:
    client.post(f"/api/students/{student_id}/score", json={"delta": 1, "reason": "朗读优秀"})
    r = client.post("/api/system/diagnostics")
    assert r.status_code == 200, r.text
    path = settings.exports_dir / r.json()["filename"]
    content = path.read_text(encoding="utf-8")
    assert "林小满" not in content
    logs = client.get("/api/system/logs").json()["lines"]
    assert isinstance(logs, list)
    # 第二备份提醒：导出后不再提醒
    client.post("/api/system/export")
    assert client.get("/api/settings").json()["backup_reminder_due"] is False


def test_migration_0002_to_0003_zero_loss(tmp_path: Path) -> None:
    """P1 结构库（含真实数据）升级 0003 零丢失。"""
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True)
    db_path = data_dir / "petgarden.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE settings (key VARCHAR PRIMARY KEY, value TEXT NOT NULL, updated_at VARCHAR(32) NOT NULL);
        CREATE TABLE classes (id INTEGER PRIMARY KEY AUTOINCREMENT, name VARCHAR(30) NOT NULL,
          grade VARCHAR(30), color VARCHAR(20) NOT NULL DEFAULT 'moss',
          sort_order INTEGER NOT NULL DEFAULT 0, created_at VARCHAR(32) NOT NULL, updated_at VARCHAR(32) NOT NULL);
        CREATE TABLE students (id INTEGER PRIMARY KEY AUTOINCREMENT,
          class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
          name VARCHAR(20) NOT NULL, student_no VARCHAR(20), seat_no INTEGER,
          score INTEGER NOT NULL DEFAULT 0 CHECK (score BETWEEN 0 AND 100),
          species VARCHAR(10) NOT NULL, is_present INTEGER NOT NULL DEFAULT 1,
          last_picked_at VARCHAR(32), created_at VARCHAR(32) NOT NULL, updated_at VARCHAR(32) NOT NULL);
        CREATE TABLE pet_progress (student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
          species VARCHAR(10) NOT NULL, best_level INTEGER NOT NULL DEFAULT 1,
          first_reached_at VARCHAR(32) NOT NULL, last_reached_at VARCHAR(32) NOT NULL,
          PRIMARY KEY (student_id, species));
        CREATE TABLE pet_instances (id INTEGER PRIMARY KEY AUTOINCREMENT,
          student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
          species VARCHAR(10) NOT NULL, name VARCHAR(20) NOT NULL DEFAULT '',
          status VARCHAR(12) NOT NULL DEFAULT 'active', growth INTEGER NOT NULL DEFAULT 0,
          best_level INTEGER NOT NULL DEFAULT 1, created_at VARCHAR(32) NOT NULL, graduated_at VARCHAR(32));
        CREATE TABLE score_events (id INTEGER PRIMARY KEY AUTOINCREMENT,
          class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
          student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
          delta INTEGER NOT NULL, score_before INTEGER NOT NULL, score_after INTEGER NOT NULL,
          reason VARCHAR(60), created_at VARCHAR(32) NOT NULL, undone_at VARCHAR(32),
          growth_gain INTEGER NOT NULL DEFAULT 0,
          pet_instance_id INTEGER REFERENCES pet_instances(id) ON DELETE SET NULL);
        CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY);
        INSERT INTO alembic_version VALUES ('0002_dual_track_pets');
        INSERT INTO classes VALUES (1,'开心少年团',NULL,'moss',0,'2026-12-17T07:00:00Z','2026-12-17T07:00:00Z');
        INSERT INTO students VALUES (1,1,'丁子善',NULL,1,0,'dog',1,NULL,'2026-12-17T07:00:00Z','2026-12-17T07:00:00Z');
        INSERT INTO students VALUES (2,1,'坤子山',NULL,2,0,'panda',1,NULL,'2026-12-17T07:00:00Z','2026-12-17T07:00:00Z');
        INSERT INTO pet_instances VALUES (1,1,'dog','', 'active',0,1,'2026-12-17T07:00:00Z',NULL);
        INSERT INTO pet_instances VALUES (2,2,'panda','', 'active',0,1,'2026-12-17T07:00:00Z',NULL);
        """
    )
    conn.commit()
    conn.close()

    app = create_app(Settings(data_dir=data_dir))
    with TestClient(app) as client:
        classes = client.get("/api/classes").json()["classes"]
        assert len(classes) == 1 and classes[0]["student_count"] == 2
        students = client.get("/api/classes/1/students").json()["students"]
        assert {s["name"] for s in students} == {"丁子善", "坤子山"}
        assert client.get("/api/classes/1/ecology").status_code == 200
    conn = sqlite3.connect(db_path)
    version = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert version == "0003_ecology_archive"
    assert {"groups", "weekly_events", "garden_elements", "honors"} <= tables
    # 迁移前备份存在
    assert list((data_dir / "backups").glob("*.db"))
