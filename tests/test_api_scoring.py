"""双轨积分 API：成长只涨、本周表现、撤销、校验。"""

from fastapi.testclient import TestClient


def _score(client: TestClient, sid: int, delta: int, reason: str | None = None):
    return client.post(f"/api/students/{sid}/score", json={"delta": delta, "reason": reason})


def test_score_plus_minus(client: TestClient, student_id: int) -> None:
    r = _score(client, student_id, 1, "课堂积极")
    assert r.status_code == 200
    data = r.json()
    assert data["student"]["weekly_score"] == 1
    assert data["student"]["growth"] == 1
    assert data["event"]["score_before"] == 0
    assert data["event"]["score_after"] == 1
    assert data["event"]["growth_gain"] == 1
    assert data["level_up"] is False
    assert data["can_undo"] is True

    r = _score(client, student_id, -1)
    assert r.status_code == 200
    assert r.json()["student"]["weekly_score"] == 0
    assert r.json()["student"]["growth"] == 1  # 减分不扣成长


def test_daily_growth_cap(client: TestClient, student_id: int) -> None:
    r = _score(client, student_id, 5)
    assert r.json()["student"]["growth"] == 5
    r = _score(client, student_id, 5)
    assert r.status_code == 200  # 不再 409，上限只限制成长
    assert r.json()["growth_gain"] == 0
    assert r.json()["student"]["growth"] == 5
    assert r.json()["student"]["weekly_score"] == 10


def test_level_up_by_growth(client: TestClient, student_id: int) -> None:
    # 直接把成长设到 14，再表扬 +1 跨 15 阈值升级
    from sqlalchemy import select

    from petgarden.models import PetInstance

    factory = client.app.state.session_factory
    with factory() as db:
        pet = db.scalar(select(PetInstance).where(PetInstance.student_id == student_id))
        pet.growth = 14
        db.commit()
    r = _score(client, student_id, 1)
    data = r.json()
    assert data["student"]["growth"] == 15
    assert data["student"]["level"] == 2
    assert data["student"]["stage"] == "相伴"
    assert data["level_up"] is True
    assert data["student"]["pet_state"] == "happy"


def test_undo_rolls_back_growth(client: TestClient, student_id: int) -> None:
    r = _score(client, student_id, 3)
    eid = r.json()["event"]["id"]
    assert r.json()["student"]["growth"] == 3
    r = client.post(f"/api/score-events/{eid}/undo")
    assert r.status_code == 200
    assert r.json()["student"]["growth"] == 0
    assert r.json()["student"]["weekly_score"] == 0
    assert r.json()["event"]["undone_at"] is not None


def test_undo_twice(client: TestClient, student_id: int) -> None:
    r = _score(client, student_id, 1)
    eid = r.json()["event"]["id"]
    client.post(f"/api/score-events/{eid}/undo")
    r = client.post(f"/api/score-events/{eid}/undo")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "EVENT_ALREADY_UNDONE"


def test_undo_not_latest(client: TestClient, student_id: int) -> None:
    r1 = _score(client, student_id, 1)
    eid1 = r1.json()["event"]["id"]
    _score(client, student_id, 1)
    r = client.post(f"/api/score-events/{eid1}/undo")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "EVENT_NOT_LATEST"


def test_undo_event_not_found(client: TestClient) -> None:
    r = client.post("/api/score-events/999/undo")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "EVENT_NOT_FOUND"


def test_invalid_delta(client: TestClient, student_id: int) -> None:
    assert _score(client, student_id, 0).status_code == 422
    assert _score(client, student_id, 6).status_code == 422
