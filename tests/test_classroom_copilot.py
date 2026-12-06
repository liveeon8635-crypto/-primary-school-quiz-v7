import json

import pytest

from changying.services import classroom_copilot as copilot
from changying.services.qr_svg import render_qr_svg


def test_qr_svg_has_standard_vector_elements():
    svg = render_qr_svg("http://139.199.210.135:8000/weekend/remote/ABC123?pin=12345678")
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg"')
    assert "viewBox=" in svg
    assert '<path d="' in svg and 'fill="#000"' in svg


@pytest.fixture(autouse=True)
def clear_state():
    copilot._CUE_CACHE.clear()
    copilot._ROOMS.clear()


def test_cue_preset_cached_llm_and_fallback():
    preset = copilot.resolve_teacher_cue(1, 2, 1, 1, "数学", 3, "分数", "题干", {"script": "预置"})
    assert preset["source"] == "preset"
    calls = []
    result = copilot.resolve_teacher_cue(
        1, 2, 1, 1, "数学", 3, "分数", "题干",
        llm_call=lambda prompt, timeout: calls.append(timeout) or json.dumps({
            "script": "我们先一起认真读清楚题目条件，再把每一步的想法说出来，并检查最后的结果是不是合理。",
            "pitfall": "看清单位", "promptQuestion": "你发现什么？", "suggestedSeconds": 75,
        }),
    )
    assert result["source"] == "llm" and calls == [12]
    assert copilot.resolve_teacher_cue(1, 2, 1, 1, "数学", 3, "分数", "题干")["source"] == "cache"
    fallback = copilot.resolve_teacher_cue(1, 2, 1, 2, "语文", 3, "阅读", "找关键词")
    assert fallback["source"] == "fallback"


def test_room_pin_isolation_commands_ack_and_rescue_api():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from types import SimpleNamespace
    from changying.web.classroom_copilot_views import install_classroom_copilot_views

    app = FastAPI()
    teacher = SimpleNamespace(id=7, school_id=3)
    class User:
        pass
    class FakeDb:
        def get(self, model, user_id):
            return teacher if user_id == 7 else None
    app.dependency_overrides = {}
    implementation = SimpleNamespace(
        app=app, current_user=lambda: teacher, get_db=lambda: FakeDb(), User=User,
        need=lambda user, role: None,
        _ai_call=lambda db, user, name, prompt, timeout: json.dumps({
            "answer": "先找条件，再用一个小例子验证。", "blackboardTip": "条件→关系→验证",
        }),
    )
    install_classroom_copilot_views(implementation)
    client = TestClient(app)
    room_response = client.post("/api/weekend/copilot/rooms", json={"state": {"subject": "数学"}})
    assert room_response.status_code == 200
    room = room_response.json()
    rid, pin = room["roomId"], room["pin"]
    assert len(rid) == 6 and len(pin) == 8
    qr_response = client.get(f"/api/weekend/copilot/rooms/{rid}/qr.svg?pin={pin}")
    assert qr_response.status_code == 200
    assert qr_response.headers["content-type"].startswith("image/svg+xml")
    assert qr_response.headers["cache-control"] == "no-store"
    assert client.get(f"/api/weekend/copilot/rooms/{rid}/qr.svg?pin=wrong").status_code == 403
    same_origin_qr = client.get(
        f"/api/weekend/copilot/rooms/{rid}/qr.svg?pin={pin}&url=%2Fweekend%2Fremote%2F{rid}"
    )
    assert same_origin_qr.status_code == 200
    assert client.get(
        f"/api/weekend/copilot/rooms/{rid}/qr.svg?pin={pin}&url=https%3A%2F%2Fevil.example"
    ).status_code == 400
    assert client.get(f"/api/weekend/copilot/rooms/{rid}?pin=wrong").status_code == 403
    assert client.get(f"/api/weekend/copilot/rooms/{rid}?pin={pin}").status_code == 200
    pushed = client.post(f"/api/weekend/copilot/rooms/{rid}/command?pin={pin}", json={"type": "next_page"})
    assert pushed.status_code == 200
    assert client.post(
        f"/api/weekend/copilot/rooms/{rid}/command?pin={pin}",
        json={"type": "prev_page"},
        headers={},
    ).status_code == 200
    assert client.get(f"/api/weekend/copilot/rooms/{rid}?pin={pin}").json()["commands"][0]["id"] == 1
    assert client.post(f"/api/weekend/copilot/rooms/{rid}/ack", json={"upToId": 2}).status_code == 200
    assert client.get(f"/api/weekend/copilot/rooms/{rid}?pin={pin}").json()["commands"] == []
    rescue = client.post("/api/weekend/copilot/rescue", json={
        "roomId": rid, "pin": pin, "question": "学生没听懂怎么办",
    })
    assert rescue.status_code == 200 and rescue.json()["source"] == "llm"
    remote = client.get(f"/weekend/remote/{rid}?pin={pin}")
    assert remote.status_code == 200 and "课堂遥控器" in remote.text


def test_room_school_teacher_isolation():
    room = copilot.create_room(1, 2)
    with pytest.raises(PermissionError):
        copilot.update_room_state(room["roomId"], 9, 2, {"page": 2})
    with pytest.raises(PermissionError):
        copilot.get_room_snapshot(room["roomId"], school_id_or_none=9)
