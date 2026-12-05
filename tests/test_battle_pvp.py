"""Tests for real-time 1v1 PvP knowledge battle rooms."""
from __future__ import annotations

from tests import test_homework_solve as helpers
from tests._battle_test_clock import DAYTIME

PVP_FLOW = r'''
with TestClient(app) as client:
    sh1 = {"Authorization": "Bearer " + login_and_change(client, "student1", "123456", "Student1234")}
    # 1. Create friend room -> 4-digit roomCode
    r1 = client.post("/student/battle/pvp/create", headers=sh1, json={"room_type": "friend", "king_subject": "数学"})
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert d1["status"] == "waiting" and d1["roomType"] == "friend" and len(d1["roomCode"]) == 4

    # 2. Cannot join own room
    self_join = client.post("/student/battle/pvp/join", headers=sh1, json={"room_code": d1["roomCode"], "king_subject": "语文"})
    assert self_join.status_code == 400

    # 3. Poll state works
    st = client.get(f"/student/battle/pvp/{d1['roomId']}/state", headers=sh1)
    assert st.status_code == 200 and st.json()["roomCode"] == d1["roomCode"]

    # 4. Cancel room works
    cn = client.post(f"/student/battle/pvp/{d1['roomId']}/cancel", headers=sh1, json={})
    assert cn.status_code == 200 and cn.json()["status"] == "cancelled"

    # 5. A wrong answer followed by the opponent's correct answer must not leak
    #    into the next round and make the next double-wrong question stall.
    from sqlalchemy import select, update
    import json
    import app_v924 as impl
    pvp_tbl = impl.Base.metadata.tables["battle_pvp_rooms"]
    guest_id = None
    with impl.SessionLocal() as db:
        host = db.query(impl.User).filter_by(username="student1").first()
        host_class = db.query(impl.ClassStudent).filter_by(student_id=host.id).first()
        guest = impl.User(school_id=host.school_id, username="pvp-peer", password_hash=impl.hash_password("123456"),
            name="测试对手", role="student", grade=5)
        db.add(guest)
        db.flush()
        db.add(impl.ClassStudent(class_id=host_class.class_id, student_id=guest.id))
        guest_id = guest.id
        db.commit()
    guest_login = client.post("/login", json={"username": "pvp-peer", "password": "123456", "remember": False})
    assert guest_login.status_code == 200, guest_login.text
    guest_changed = client.post("/change-password", headers={"Authorization": "Bearer " + guest_login.json()["token"]},
        json={"current_password": "123456", "new_password": "Student2345", "remember": False})
    assert guest_changed.status_code == 200, guest_changed.text
    sh2 = {"Authorization": "Bearer " + guest_changed.json()["token"]}
    room_create = client.post("/student/battle/pvp/create", headers=sh1,
        json={"room_type": "friend", "king_subject": "数学"})
    assert room_create.status_code == 200, room_create.text
    room_join = client.post("/student/battle/pvp/join", headers=sh2,
        json={"room_code": room_create.json()["roomCode"], "king_subject": "数学"})
    assert room_join.status_code == 200 and room_join.json()["status"] == "active", room_join.text
    room_id = room_create.json()["roomId"]
    with impl.SessionLocal() as db:
        room = db.execute(select(pvp_tbl).where(pvp_tbl.c.id == room_id)).first()
        state = json.loads(room.match_state_json)
        state["questions"] = [
            {"id": f"pvp-q{idx + 1}", "index": idx, "grade": 5, "subject": "数学", "knowledge": "测试", "text": f"第{idx + 1}题", "options": ["A", "B"], "questionType": "single_choice", "correctIndex": 0}
            for idx in range(12)
        ]
        db.execute(update(pvp_tbl).where(pvp_tbl.c.id == room_id).values(match_state_json=json.dumps(state, ensure_ascii=False)))
        db.commit()
    wrong = client.post(f"/student/battle/pvp/{room_id}/answer", headers=sh1,
        json={"round_index": 0, "selected_index": 1})
    assert wrong.status_code == 200 and wrong.json()["roundIndex"] == 0, wrong.text
    correct = client.post(f"/student/battle/pvp/{room_id}/answer", headers=sh2,
        json={"round_index": 0, "selected_index": 0})
    assert correct.status_code == 200 and correct.json()["needsTarget"] is True, correct.text
    resolved = client.post(f"/student/battle/pvp/{room_id}/answer", headers=sh2,
        json={"round_index": 0, "selected_index": None, "target": "king", "action": "attack"})
    assert resolved.status_code == 200 and resolved.json()["roundIndex"] == 1, resolved.text
    next_wrong_host = client.post(f"/student/battle/pvp/{room_id}/answer", headers=sh1,
        json={"round_index": 1, "selected_index": 1})
    assert next_wrong_host.status_code == 200 and next_wrong_host.json()["roundIndex"] == 1, next_wrong_host.text
    next_wrong_guest = client.post(f"/student/battle/pvp/{room_id}/answer", headers=sh2,
        json={"round_index": 1, "selected_index": 1})
    assert next_wrong_guest.status_code == 200 and next_wrong_guest.json()["roundIndex"] == 2, next_wrong_guest.text
    next_state = client.get(f"/student/battle/pvp/{room_id}/state", headers=sh1)
    assert next_state.status_code == 200 and next_state.json()["question"]["text"] == "第3题", next_state.text

    # The last question can also end with both players answering incorrectly.
    # Exercise both settlement modes and reject repeated answers after settlement.
    for room_type in ("friend", "ranked"):
        created = client.post("/student/battle/pvp/create", headers=sh1,
            json={"room_type": "friend", "king_subject": "数学"})
        assert created.status_code == 200, created.text
        joined = client.post("/student/battle/pvp/join", headers=sh2,
            json={"room_code": created.json()["roomCode"], "king_subject": "数学"})
        assert joined.status_code == 200, joined.text
        final_id = created.json()["roomId"]
        with impl.SessionLocal() as db:
            room = db.execute(select(pvp_tbl).where(pvp_tbl.c.id == final_id)).first()
            final_state = json.loads(room.match_state_json)
            final_state["questions"] = [{"id": "last", "subject": "数学", "knowledge": "测试", "text": "最后一题", "options": ["A", "B"], "correctIndex": 0}]
            final_state["currentRound"] = 0
            db.execute(update(pvp_tbl).where(pvp_tbl.c.id == final_id).values(
                room_type=room_type, match_state_json=json.dumps(final_state, ensure_ascii=False)))
            db.commit()
        for headers in (sh1, sh2):
            answer = client.post(f"/student/battle/pvp/{final_id}/answer", headers=headers,
                json={"round_index": 0, "selected_index": 1})
            assert answer.status_code == 200, answer.text
        for headers in (sh1, sh2):
            finished = client.get(f"/student/battle/pvp/{final_id}/state", headers=headers)
            assert finished.status_code == 200, finished.text
            assert finished.json()["status"] == "finished" and finished.json()["question"] is None, finished.text
            assert finished.json()["result"] == "draw", finished.text
            if room_type == "friend":
                assert finished.json()["trophyDelta"] == 0
        with impl.SessionLocal() as db:
            settled = db.execute(select(pvp_tbl).where(pvp_tbl.c.id == final_id)).first().match_state_json
        again = client.post(f"/student/battle/pvp/{final_id}/answer", headers=sh2,
            json={"round_index": 0, "selected_index": 1})
        assert again.status_code == 409
        with impl.SessionLocal() as db:
            assert db.execute(select(pvp_tbl).where(pvp_tbl.c.id == final_id)).first().match_state_json == settled

    # 6. Ranked room auto-falls back to ghost after 10s timeout
    rk = client.post("/student/battle/pvp/create", headers=sh1, json={"room_type": "ranked", "king_subject": "数学"})
    assert rk.status_code == 200, rk.text
    rk_data = rk.json()
    assert rk_data["status"] == "waiting" and rk_data["waitTimeoutSeconds"] == 10 and rk_data["fallbackToGhost"] is False

    from datetime import datetime, timedelta
    from sqlalchemy import update
    import app_v924 as impl
    pvp_tbl = impl.Base.metadata.tables["battle_pvp_rooms"]
    with impl.SessionLocal() as db:
        db.execute(
            update(pvp_tbl)
            .where(pvp_tbl.c.id == rk_data["roomId"])
            .values(created_at=datetime.utcnow() - timedelta(seconds=12))
        )
        db.commit()

    st_timeout = client.get(f"/student/battle/pvp/{rk_data['roomId']}/state", headers=sh1)
    assert st_timeout.status_code == 200, st_timeout.text
    to_data = st_timeout.json()
    assert to_data["fallbackToGhost"] is True and to_data["status"] == "cancelled"

print("PVP_OK")
'''


def test_battle_pvp_room_lifecycle(tmp_path):
    out = helpers.run_isolated(tmp_path, helpers.COMMON + DAYTIME + PVP_FLOW)
    assert "PVP_OK" in out
