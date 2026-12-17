"""P1 双轨：成长只涨/每日上限/减分不上屏口径/性格/历史/起名毕业。"""

from fastapi.testclient import TestClient

from petgarden.domain.dual_track import growth_gain, level_from_growth, pet_state
from petgarden.domain.personality import personality_tags


def _score(client, sid, delta, reason=None):
    return client.post(f"/api/students/{sid}/score", json={"delta": delta, "reason": reason})


def test_growth_gain_rules() -> None:
    assert growth_gain(-1, 0, 10) == 0
    assert growth_gain(5, 0, 0) == 5
    assert growth_gain(5, 3, 0) == 2  # 每日上限 5
    assert growth_gain(5, 5, 0) == 0
    assert growth_gain(5, 0, 88) == 2  # 满级封顶 90
    assert [level_from_growth(g) for g in (0, 15, 35, 60, 90)] == [1, 2, 3, 4, 5]


def test_pet_state_never_sad() -> None:
    assert pet_state(is_present=False, today_positive=True, is_new=False) == "sleepy"
    assert pet_state(is_present=True, today_positive=True, is_new=False) == "happy"
    assert pet_state(is_present=True, today_positive=False, is_new=True) == "curious"
    assert pet_state(is_present=True, today_positive=False, is_new=False) == "idle"


def test_personality_tags_explainable() -> None:
    tags = personality_tags(["作业认真", "书写工整", "积极回答", None, "作业认真"])
    assert tags[0]["tag"] == "细心认真"
    assert tags[0]["count"] == 3
    assert "3 次" in tags[0]["basis"]
    assert personality_tags(["积极回答"]) == []  # 至少 2 次才贴


def test_dual_track_flow(client: TestClient, student_id: int) -> None:
    r = _score(client, student_id, 5, "作业认真")
    data = r.json()
    assert data["growth_gain"] == 5
    assert data["student"]["growth"] == 5
    assert data["student"]["weekly_score"] == 5
    assert data["student"]["pet_state"] == "happy"
    # 当日成长已达上限：本周表现继续涨，成长不再涨
    r = _score(client, student_id, 3, "积极回答")
    assert r.json()["growth_gain"] == 0
    assert r.json()["daily_cap_reached"] is True
    assert r.json()["student"]["growth"] == 5
    assert r.json()["student"]["weekly_score"] == 8
    # 减分：成长不扣，状态不变 sad
    r = _score(client, student_id, -2, "需要提醒")
    stu = r.json()["student"]
    assert stu["growth"] == 5
    assert stu["weekly_score"] == 6
    assert stu["pet_state"] != "sad"
    assert stu["mood"] != "sad"


def test_negative_weekly_allowed(client: TestClient, student_id: int) -> None:
    r = _score(client, student_id, -1)
    assert r.status_code == 200  # 不再有 0 分下限拦截
    assert r.json()["student"]["weekly_score"] == -1
    assert r.json()["student"]["growth"] == 0


def test_history_pagination_and_filter(client: TestClient, student_id: int) -> None:
    for i in range(25):
        _score(client, student_id, 1, "作业认真")
    _score(client, student_id, -1, "需要提醒")
    r = client.get(f"/api/students/{student_id}/history?page=1&page_size=20")
    data = r.json()
    assert data["total"] == 26
    assert len(data["events"]) == 20
    assert data["has_more"] is True
    r = client.get(f"/api/students/{student_id}/history?kind=negative")
    assert r.json()["total"] == 1
    assert r.json()["events"][0]["delta"] == -1
    r = client.get(f"/api/students/{student_id}/history?kind=positive&page=2&page_size=20")
    assert len(r.json()["events"]) == 5


def test_pet_naming_and_personality(client: TestClient, class_id: int) -> None:
    r = client.post(
        f"/api/classes/{class_id}/students",
        json={"name": "小雨", "species": "rabbit", "pet_name": "跳跳"},
    )
    stu = r.json()["student"]
    assert stu["pet_name"] == "跳跳"
    sid = stu["id"]
    r = client.post(f"/api/students/{sid}/rename-pet", json={"name": "团团"})
    assert r.json()["student"]["pet_name"] == "团团"
    _score(client, sid, 1, "作业认真")
    _score(client, sid, 1, "书写工整")
    r = client.get(f"/api/students/{sid}/collection")
    data = r.json()
    assert data["current_pet"]["name"] == "团团"
    assert data["graduated_pets"] == []
    assert data["personality_tags"][0]["tag"] == "细心认真"


def test_display_has_no_ranking_sort(client: TestClient, class_id: int, student_id: int) -> None:
    r = client.get(f"/api/classes/{class_id}/students?sort=score")
    assert r.status_code == 422  # 按分排序已删除
    r = client.patch("/api/settings", json={"display_sort": "score"})
    assert r.status_code == 422
