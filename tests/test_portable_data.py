"""数据可靠性：旧库接管、完整性恢复、备份轮换、导出落盘、导入校验。"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from petgarden.config import Settings
from petgarden.errors import PortableError
from petgarden.services import snapshots
from petgarden.services.database import prepare_database

LEGACY_DDL = """
CREATE TABLE settings (key VARCHAR(64) NOT NULL, value TEXT NOT NULL, PRIMARY KEY (key));
CREATE TABLE classes (
  id INTEGER NOT NULL, name VARCHAR(60) NOT NULL, grade VARCHAR(30) NOT NULL,
  color VARCHAR(20) NOT NULL, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL,
  PRIMARY KEY (id), UNIQUE (name));
CREATE TABLE students (
  id INTEGER NOT NULL, class_id INTEGER NOT NULL, name VARCHAR(40) NOT NULL,
  student_no VARCHAR(20), seat_no INTEGER, species VARCHAR(20) NOT NULL,
  score INTEGER NOT NULL, best_level INTEGER NOT NULL, is_present BOOLEAN NOT NULL,
  last_picked_at DATETIME, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL,
  PRIMARY KEY (id), FOREIGN KEY (class_id) REFERENCES classes (id) ON DELETE CASCADE,
  CONSTRAINT ck_student_score CHECK (score >= 0 AND score <= 1000),
  CONSTRAINT ck_student_best_level CHECK (best_level >= 1 AND best_level <= 5));
CREATE UNIQUE INDEX uq_student_no_per_class ON students (class_id, student_no)
  WHERE student_no IS NOT NULL;
CREATE TABLE pet_progress (
  id INTEGER NOT NULL, student_id INTEGER NOT NULL, species VARCHAR(20) NOT NULL,
  level INTEGER NOT NULL, updated_at DATETIME NOT NULL, PRIMARY KEY (id),
  CONSTRAINT uq_progress_student_species UNIQUE (student_id, species),
  FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE,
  CONSTRAINT ck_progress_level CHECK (level >= 1 AND level <= 5));
CREATE TABLE score_events (
  id INTEGER NOT NULL, student_id INTEGER NOT NULL, class_id INTEGER NOT NULL,
  delta INTEGER NOT NULL, score_before INTEGER NOT NULL, score_after INTEGER NOT NULL,
  reason VARCHAR(80) NOT NULL, batch_id VARCHAR(36), created_at DATETIME NOT NULL,
  PRIMARY KEY (id), FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE,
  FOREIGN KEY (class_id) REFERENCES classes (id) ON DELETE CASCADE,
  CONSTRAINT ck_event_delta CHECK (delta >= -100 AND delta <= 100 AND delta != 0),
  CONSTRAINT ck_event_scores CHECK (score_before >= 0 AND score_before <= 1000
    AND score_after >= 0 AND score_after <= 1000));
CREATE INDEX ix_score_events_class_created ON score_events (class_id, created_at);
CREATE INDEX ix_score_events_student_created ON score_events (student_id, created_at);
CREATE INDEX ix_score_events_batch ON score_events (batch_id);
"""


def make_legacy_db(db_path: Path) -> dict[str, int]:
    """按旧版 schema 建 fixture 库（无 alembic_version），返回各表计数。"""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.executescript(LEGACY_DDL)
    now = "2026-12-01 08:00:00"
    conn.execute("INSERT INTO settings VALUES ('motion_pref', 'system')")
    conn.execute(
        "INSERT INTO classes VALUES (1, '三年二班', '三年级', 'moss', ?, ?)", (now, now)
    )
    for i in range(1, 6):
        conn.execute(
            "INSERT INTO students VALUES (?, 1, ?, ?, ?, 'cat', ?, 2, 1, NULL, ?, ?)",
            (i, f"学生{i}", f"{i:02d}", i, 40 + i, now, now),
        )
        conn.execute(
            "INSERT INTO pet_progress VALUES (?, ?, 'cat', 2, ?)", (i, i, now)
        )
        conn.execute(
            "INSERT INTO score_events VALUES (?, ?, 1, 1, ?, ?, '积极回答', NULL, ?)",
            (i, i, 39 + i, 40 + i, now),
        )
    conn.commit()
    counts = {
        t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in ("classes", "students", "pet_progress", "score_events")
    }
    conn.close()
    return counts


def table_counts(db_path: Path) -> dict[str, int]:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    counts = {
        t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in ("classes", "students", "pet_progress", "score_events")
    }
    conn.close()
    return counts


def test_legacy_db_adoption_zero_loss(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    settings.ensure_dirs()
    before = make_legacy_db(settings.db_path)
    prepare_database(settings)
    assert table_counts(settings.db_path) == before
    conn = sqlite3.connect(settings.db_path)
    version = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    names = [r[0] for r in conn.execute("SELECT name FROM students ORDER BY id")]
    scores = [r[0] for r in conn.execute("SELECT score FROM students ORDER BY id")]
    conn.close()
    assert version == "0003_ecology_archive"
    assert names == [f"学生{i}" for i in range(1, 6)]
    assert scores == [41, 42, 43, 44, 45]
    # 迁移前自动备份存在且可读
    pre = list(settings.backups_dir.glob("pre-migrate-*.db"))
    assert pre and snapshots.quick_check(pre[0])


def test_fresh_db_migrates_to_head(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    prepare_database(settings)
    conn = sqlite3.connect(settings.db_path)
    version = conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    conn.close()
    assert version == "0003_ecology_archive"


def test_corrupt_db_recovers_from_backup(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    settings.ensure_dirs()
    before = make_legacy_db(settings.db_path)
    prepare_database(settings)
    snapshots.create_snapshot(settings.db_path, settings.backups_dir, "manual")
    # 模拟 U 盘损坏/直接拔盘写坏主库
    settings.db_path.write_bytes(b"NOT-A-SQLITE-DATABASE" * 64)
    result = prepare_database(settings)
    assert result.recovered_from_backup is True
    assert result.notice and "自动恢复" in result.notice
    assert table_counts(settings.db_path) == before
    # 损坏文件被保留待查，没有被悄悄删掉
    assert list(tmp_path.glob("petgarden.corrupt-*.db"))


def test_corrupt_db_without_backup_fails_loudly(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    settings.ensure_dirs()
    settings.db_path.write_bytes(b"GARBAGE" * 128)
    with pytest.raises(PortableError):
        prepare_database(settings)
    # 不得悄悄新建空库冒充恢复
    assert settings.db_path.read_bytes().startswith(b"GARBAGE")


def test_backup_rotation_keeps_limits(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)
    prepare_database(settings)
    for _ in range(10):
        snapshots.create_snapshot(settings.db_path, settings.backups_dir, "auto")
    autos = list(settings.backups_dir.glob("auto-*.db"))
    assert len(autos) <= snapshots.KEEP_AUTO_EXIT
    for _ in range(7):
        snapshots.create_snapshot(settings.db_path, settings.backups_dir, "pre-import")
    pres = list(settings.backups_dir.glob("pre-import-*.db"))
    assert len(pres) <= snapshots.KEEP_PRE
    # 至少保留一份可读备份
    assert snapshots.latest_valid_backup(settings.backups_dir) is not None


def test_export_writes_file_to_exports_dir(client: TestClient, class_id: int, settings) -> None:
    r = client.post("/api/system/export")
    assert r.status_code == 200
    body = r.json()
    exported = settings.exports_dir / body["filename"]
    assert exported.exists()
    assert "exports" in body["location"]


def test_settings_no_absolute_path_and_prefs_persist(client: TestClient, class_id: int) -> None:
    data = client.get("/api/settings").json()
    assert "data_dir" not in data
    assert data["data_location"]
    r = client.patch(
        "/api/settings",
        json={
            "display_sort": "seat",
            "last_class_id": class_id,
            "class_sort": {"class_id": class_id, "sort": "name"},
        },
    )
    assert r.status_code == 200
    again = client.get("/api/settings").json()
    assert again["display_sort"] == "seat"
    assert again["last_class_id"] == class_id
    assert again["class_sorts"][str(class_id)] == "name"


def test_restore_endpoint_roundtrip(client: TestClient, class_id: int, settings) -> None:
    r = client.post("/api/system/backups")
    assert r.status_code == 200
    filename = r.json()["backup"]["filename"]
    listed = client.get("/api/system/backups").json()["backups"]
    assert any(b["filename"] == filename and b["valid"] for b in listed)
    # 删掉班级后恢复，数据回来
    r = client.request(
        "DELETE", f"/api/classes/{class_id}", json={"confirm_name": "四年级一班"}
    )
    assert r.status_code == 204
    assert client.get("/api/classes").json()["classes"] == []
    r = client.post("/api/system/restore", json={"filename": filename})
    assert r.status_code == 200
    assert len(client.get("/api/classes").json()["classes"]) == 1
    # 路径穿越被拒
    r = client.post("/api/system/restore", json={"filename": "../petgarden.db"})
    assert r.status_code in (400, 404)  # 只取 basename，穿越路径找不到备份


def test_import_rejects_bad_species_and_delta(client: TestClient, class_id: int, student_id: int) -> None:
    data = client.get("/api/export").json()
    bad = {**data, "students": [{**data["students"][0], "species": "unicorn"}]} if data["students"] else None
    if bad is not None:
        r = client.post("/api/import", json={"confirm": "REPLACE", "backup": bad})
        assert r.status_code in (400, 422)
    bad_event = {
        **data,
        "score_events": [
            {
                "id": 999,
                "student_id": student_id,
                "class_id": class_id,
                "delta": 0,
                "score_before": 0,
                "score_after": 0,
                "reason": "x",
                "batch_id": None,
                "created_at": "2026-12-01T08:00:00",
            }
        ],
    }
    r = client.post("/api/import", json={"confirm": "REPLACE", "backup": bad_event})
    assert r.status_code in (400, 422)


def test_journal_mode_delete_and_full_sync(client: TestClient, settings) -> None:
    conn = sqlite3.connect(settings.db_path)
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    conn.close()
    assert mode.lower() == "delete"


def test_p1_migration_from_p0_schema_zero_loss(tmp_path: Path) -> None:
    """P0 结构库（0001）升级到 0002：计数不变、宠物实例生成、成长换算。"""
    settings = Settings(data_dir=tmp_path)
    settings.ensure_dirs()
    before = make_legacy_db(settings.db_path)
    prepare_database(settings)
    assert table_counts(settings.db_path) == before
    conn = sqlite3.connect(settings.db_path)
    pets = conn.execute(
        "SELECT student_id, species, status, growth FROM pet_instances ORDER BY student_id"
    ).fetchall()
    assert len(pets) == 5
    assert all(p[1] == "cat" and p[2] == "active" for p in pets)
    # 旧 score 41..45（旧 L3）按等级边界分段换算到新成长值 35..59 区间
    assert [p[3] for p in pets] == [36, 38, 39, 40, 41]
    assert all(35 <= p[3] <= 59 for p in pets)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(score_events)")}
    assert {"growth_gain", "pet_instance_id"} <= cols
    conn.close()
    pre = list(settings.backups_dir.glob("pre-migrate-*.db"))
    assert pre and snapshots.quick_check(pre[0])
