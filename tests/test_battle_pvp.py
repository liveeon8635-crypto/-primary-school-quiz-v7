"""Tests for real-time 1v1 PvP knowledge battle rooms."""
from __future__ import annotations

from tests import test_homework_solve as helpers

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

    # 3. Poll state works and includes serverTime (UTC ms)
    st = client.get(f"/student/battle/pvp/{d1['roomId']}/state", headers=sh1)
    assert st.status_code == 200 and st.json()["roomCode"] == d1["roomCode"]
    st_data = st.json()
    assert isinstance(st_data.get("serverTime"), int) and st_data["serverTime"] > 1_700_000_000_000
    assert st_data.get("questionDeadlineMs") is None
    assert st_data.get("matchDeadlineMs") is None

    # 3b. Active 2v2 room includes questionDeadlineMs & matchDeadlineMs calibrated to serverTime
    r2v2 = client.post("/student/battle/pvp/create", headers=sh1, json={"room_type": "coop_2v2", "king_subject": "数学"})
    assert r2v2.status_code == 200, r2v2.text
    rid_2v2 = r2v2.json()["roomId"]
    st_active = client.post(f"/student/battle/pvp/{rid_2v2}/start-2v2", headers=sh1, json={})
    assert st_active.status_code == 200, st_active.text
    act_data = st_active.json()
    assert act_data["status"] == "active"
    assert isinstance(act_data["serverTime"], int) and act_data["serverTime"] > 1_700_000_000_000
    assert isinstance(act_data["questionDeadlineMs"], int) and act_data["questionDeadlineMs"] > act_data["serverTime"]
    assert 15_000 <= (act_data["questionDeadlineMs"] - act_data["serverTime"]) <= 21_000
    assert isinstance(act_data["matchDeadlineMs"], int) and act_data["matchDeadlineMs"] > act_data["serverTime"]
    assert 1 <= act_data["questionSecondsRemaining"] <= 20

    # 3c. Frontend page includes repair buttons and PvP clock sync / reconnect hooks
    battle_html = client.get("/v1/knowledge-battle").text
    assert "去星图修补" in battle_html and "去错题本专项练" in battle_html
    assert "pvpClockOffsetMs" in battle_html and "visibilitychange" in battle_html and "changying_pvp_room_id" in battle_html

    # 4. Cancel room works
    cn = client.post(f"/student/battle/pvp/{d1['roomId']}/cancel", headers=sh1, json={})
    assert cn.status_code == 200 and cn.json()["status"] == "cancelled"

    # 5. Ranked room auto-falls back to ghost after 10s timeout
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
    out = helpers.run_isolated(tmp_path, helpers.COMMON + PVP_FLOW)
    assert "PVP_OK" in out
