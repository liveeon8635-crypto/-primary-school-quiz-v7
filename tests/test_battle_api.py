from __future__ import annotations
import pytest

import importlib.util
import sys
from pathlib import Path

from tests._battle_test_clock import DAYTIME

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("battle_api_helpers", ROOT / "tests" / "test_homework_solve.py")
helpers = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = helpers
spec.loader.exec_module(helpers)


FLOW = r'''
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import insert, select, update

from changying.services import exam_sprints, math_builtin_map
from changying.web.math_arena_views import register_math_arena_tables

import app_v924 as legacy
from app import app
from changying.web.arena_wrongbook import record_arena_outcomes, register_arena_wrongbook_table
from changying.web.battle_views import register_battle_tables

with TestClient(app) as client:
    page = client.get("/v1/knowledge-battle")
    assert page.status_code == 200 and "svg" in page.text and "obtainToken" in page.text
    assert 'id="ghostDifficulty"' in page.text
    assert "difficulty:el('ghostDifficulty').value" in page.text
    training = client.get("/v1/training")
    assert training.status_code == 200 and "changying_open_window_handoff_v1" in training.text
    assert client.get("/student/battle/status").status_code == 401

    th, sh, sid, school_id = setup(client)
    assert client.get("/student/battle/status", headers=th).status_code == 403
    with legacy.SessionLocal() as db:
        db.get(legacy.User, sid).grade = 5
        db.commit()

    status = client.get("/student/battle/status", headers=sh)
    assert status.status_code == 200, status.text
    status_data = status.json()
    assert status_data["supported"] is True and status_data["dailyLimit"] == 10
    assert all(x["count"] > 0 for x in status_data["questionCounts"] if x["grade"] == 5)

    for grade in (1, 3, 4, 6, 5):
        with legacy.SessionLocal() as db:
            db.get(legacy.User, sid).grade = grade
            db.commit()
        grade_status = client.get("/student/battle/status", headers=sh).json()
        # 1–2 年级题库没有英语，但语文、数学能开局，所以低段同样 supported；英语是否可打由题库决定。
        assert grade_status["supported"] is True, grade_status
    nav = client.get("/v1/tool?page=knowledgeBattle", follow_redirects=False)
    assert nav.status_code == 307 and nav.headers["location"] == "/v1/knowledge-battle"

    assert client.get('/student/math-star-map', headers=sh).status_code == 200
    assert client.get('/student/math-sprints', headers=sh).status_code == 200
    tables = register_math_arena_tables(legacy)
    nodes = math_builtin_map.get_builtin_math_map(5)['nodes']
    active_sprints = exam_sprints.list_sprints('数学', grade=5)
    with legacy.SessionLocal() as db:
        db.execute(insert(tables['mastery']), [dict(school_id=school_id, student_id=sid,
            node_key=node['key'], attempts=20, correct=20, hard_correct=10, best_quiz_rate_pct=100,
            updated_at=datetime.utcnow()) for node in nodes])
        db.execute(insert(tables['sprints']), [dict(school_id=school_id, student_id=sid,
            slug=sprint['slug'], status='submitted', items_json='[]', time_limit_sec=60, tier_code='L4',
            started_at=datetime.utcnow()) for sprint in active_sprints])
        db.commit()
    invalid_difficulty = client.post("/student/battle/start", headers=sh,
        json={"idempotency_key":"battle-test-invalid-difficulty", "difficulty":"expert"})
    assert invalid_difficulty.status_code == 422
    first = client.post("/student/battle/start", headers=sh,
                        json={"idempotency_key":"battle-test-start-0001", "king_subject":"英语", "difficulty":"beginner"})
    assert first.status_code == 200, first.text
    first_data = first.json()
    assert first_data["difficulty"] == "beginner" and first_data["difficultyLabel"] == "初级"
    assert first_data["boards"]["p1"] and first_data["boards"]["p2"]
    assert first_data["towerSubjects"]["p1"] == {"king": "英语", "guards": ["语文", "数学"]}
    # 15 题 × 20 秒级单题代价会撞上 180 秒硬墙，实际题量必须装得进整局。
    assert first_data["roundCount"] >= 12
    assert "correctIndex" not in first_data["question"]
    assert client.post(f"/student/battle/{first_data['matchID']}/answer", headers=sh,
        json={"round_index":0, "boards":{}, "idempotency_key":"tampered-key"}).status_code == 422
    assert first_data["maxBoards"]["p1"]["king_hp"] >= first_data["boards"]["p1"]["king_hp"]
    assert first_data["maxBoards"]["p2"]["king_hp"] >= first_data["boards"]["p2"]["king_hp"]
    replay = client.post("/student/battle/start", headers=sh, json={"idempotency_key":"battle-test-start-0001"})
    assert replay.status_code == 200 and replay.json()["matchID"] == first_data["matchID"]

    matches, rounds = register_battle_tables(legacy)
    wrongbook = register_arena_wrongbook_table(legacy)
    with legacy.SessionLocal() as db:
        match_row = db.execute(select(matches).where(matches.c.id == first_data["matchID"])).first()
        assert json.loads(match_row.player_snapshot_json)["difficulty"] == "beginner"
        assert len(json.loads(match_row.ghost_script_json)) == first_data["roundCount"]
        qrow = db.execute(select(rounds).where(rounds.c.match_id == first_data["matchID"], rounds.c.round_index == 0)).first()
        prepared = [json.loads(row.question_json) for row in db.execute(select(rounds)
                    .where(rounds.c.match_id == first_data['matchID']))]
        assert len({q['text'] for q in prepared}) == len(prepared)
        assert {q['subject'] for q in prepared} == {'语文', '数学', '英语'}
        assert first_data['boards']['p1']['guards_hp'] == [1000, 2000]
        question = next(q for q in prepared if q['subject'] == '数学')
        db.execute(update(rounds).where(rounds.c.id == qrow.id).values(
            question_json=json.dumps(question), ghost_answer_json=json.dumps({'correct':False, 'elapsed':4})))
        record_arena_outcomes(legacy, db, school_id=school_id, student_id=sid,
            subject=question["subject"], source_kind="map", details=[{
                "id": question["id"], "correct": False, "nodeKey":"old", "nodeName":"旧错题",
                "questionType":"single_choice", "typeLabel":"选择题", "text":"旧错题", "answer":"A", "explanation":""}])
        db.commit()

    answer_key = "battle-test-answer-0001"
    answer_request = {"round_index":0, "selected_index":question["correctIndex"], "target":"king", "idempotency_key":answer_key}
    pending = client.post(f"/student/battle/{first_data['matchID']}/answer", headers=sh, json=answer_request)
    assert pending.status_code == 200 and pending.json()["needsTarget"] is True, pending.text
    pending_replay = client.post(f"/student/battle/{first_data['matchID']}/answer", headers=sh,
        json={**answer_request, "target":None})
    assert pending_replay.status_code == 200 and pending_replay.json()["needsTarget"] is True
    assert pending_replay.json()["idempotentReplay"] is True
    resolved = client.post(f"/student/battle/{first_data['matchID']}/answer", headers=sh,
        json={**answer_request, "target":"king"})
    assert resolved.status_code == 200 and resolved.json()["event"]["damage"] in (100, 115, 150, 172), resolved.text
    assert resolved.json()["boards"]["p2"]["king_hp"] == 2000 - resolved.json()["event"]["damage"]
    wrong_key = client.post(f"/student/battle/{first_data['matchID']}/answer", headers=sh,
        json={**answer_request, "idempotency_key":"different-key"})
    assert wrong_key.status_code == 409
    resolved_replay = client.post(f"/student/battle/{first_data['matchID']}/answer", headers=sh,
        json={**answer_request, "target":"king"})
    assert resolved_replay.status_code == 200 and resolved_replay.json().get("idempotentReplay") is True
    assert resolved_replay.json().get("event") == resolved.json().get("event")
    assert resolved_replay.json().get("match") == resolved.json().get("match")
    with legacy.SessionLocal() as db:
        item = db.execute(select(wrongbook).where(wrongbook.c.school_id == school_id,
            wrongbook.c.student_id == sid, wrongbook.c.question_id == question["id"])).first()
        assert item is not None and item.status == "active"

    with legacy.SessionLocal() as db:
        match = db.execute(select(matches).where(matches.c.id == first_data['matchID'])).first()
        peer = legacy.User(school_id=school_id, username='battle-peer', password_hash='test-only',
                           name='Hidden Peer', role='student', grade=3)
        db.add(peer)
        db.flush()
        peer_snapshot = json.loads(match.player_snapshot_json)
        peer_snapshot.update(student_id=peer.id, grade=3, nickname='测试幽灵', king_subject='语文')
        record = db.execute(insert(matches).values(school_id=school_id, student_id=peer.id,
            local_day=match.local_day, daily_slot=1, idempotency_key='test-peer-match', grade=3,
            status='finished', started_at=match.started_at, player_board_json=match.player_board_json,
            opponent_board_json=match.opponent_board_json, opponent_json='{}',
            player_snapshot_json=json.dumps(peer_snapshot), ghost_script_json='[]'))
        for index, subject in enumerate(('语文', '数学', '英语')):
            db.execute(insert(rounds).values(match_id=record.inserted_primary_key[0], round_index=index,
                question_json=json.dumps({'subject':subject}), ghost_answer_json='{}', issued_at=match.started_at,
                answered_at=match.started_at, selected_index=0, correct=int(subject == '英语'), elapsed_seconds=2))
        db.commit()
    second = client.post("/student/battle/start", headers=sh, json={"idempotency_key":"battle-test-start-0002"})
    assert second.status_code == 200, second.text
    second_data = second.json()
    assert second_data['question']['grade'] == 5
    assert second_data['difficulty'] == 'medium' and second_data['difficultyLabel'] == '中级'
    assert second_data['towerSubjects']['p2']['king'] == '语文'
    assert second_data['opponent']['nickname'] == '测试幽灵' and 'student_id' not in second_data['opponent']
    with legacy.SessionLocal() as db:
        import random
        second_match = db.execute(select(matches).where(matches.c.id == second_data['matchID'])).first()
        opponent = json.loads(second_match.opponent_json)
        saved = json.loads(second_match.player_snapshot_json)
        evidence = opponent['history_by_subject']
        assert {subj: evidence[subj]['accuracy'] for subj in ('语文', '数学', '英语')} == {
            '语文': 0.0, '数学': 0.0, '英语': 1.0,
        }
        rng = random.Random(f"{saved['seed']}|{opponent['student_id']}")
        stored_rounds = db.execute(select(rounds).where(
            rounds.c.match_id == second_data['matchID']
        ).order_by(rounds.c.round_index)).all()
        assert len(stored_rounds) == second_data['roundCount']
        for row in stored_rounds:
            q = json.loads(row.question_json)
            ghost = json.loads(row.ghost_answer_json)
            assert q['grade'] == 5 and ghost['index'] == row.round_index
            expected_accuracy = 0.95 if q['subject'] == '英语' else 0.35
            assert ghost['correct'] == (rng.random() < expected_accuracy)
            rng.random()  # the elapsed-time draw shares this seed
            assert 1 <= ghost['elapsed'] <= saved['config']['question_time_limit']
    with legacy.SessionLocal() as db:
        qrow = db.execute(select(rounds).where(rounds.c.match_id == second.json()["matchID"], rounds.c.round_index == 0)).first()
        wrong_question = json.loads(qrow.question_json)
    wrong_index = (wrong_question["correctIndex"] + 1) % len(wrong_question["options"])
    wrong_answer = client.post(f"/student/battle/{second.json()['matchID']}/answer", headers=sh,
        json={"round_index":0, "selected_index":wrong_index, "target":None, "idempotency_key":"battle-test-answer-0002"})
    assert wrong_answer.status_code == 200 and wrong_answer.json()["correct"] is False, wrong_answer.text
    with legacy.SessionLocal() as db:
        wrong_item = db.execute(select(wrongbook).where(wrongbook.c.school_id == school_id,
            wrongbook.c.student_id == sid, wrongbook.c.question_id == wrong_question["id"])).first()
        assert wrong_item is not None and wrong_item.status == "active"
        assert wrong_item.subject == wrong_question["subject"]

    with legacy.SessionLocal() as db:
        qrow = db.execute(select(rounds).where(rounds.c.match_id == second.json()['matchID'],
            rounds.c.round_index == 1)).first()
        late_question = json.loads(qrow.question_json)
        db.execute(update(rounds).where(rounds.c.id == qrow.id).values(issued_at=datetime.utcnow()-timedelta(seconds=21)))
        db.commit()
    late_round = client.post(f"/student/battle/{second.json()['matchID']}/answer", headers=sh,
        json={'round_index':1, 'selected_index':late_question['correctIndex'], 'idempotency_key':'late-round-key'})
    assert late_round.status_code == 200 and late_round.json()['timedOut'] and not late_round.json()['correct']

    finish_body = {"forfeit":True}
    finish = client.post(f"/student/battle/{first_data['matchID']}/finish", headers=sh, json=finish_body)
    finish_again = client.post(f"/student/battle/{first_data['matchID']}/finish", headers=sh, json=finish_body)
    assert finish.status_code == 200 and finish_again.status_code == 200
    assert finish.json()["result"] == "loss" and finish_again.json()["pointsAwarded"] == finish.json()["pointsAwarded"]
    with legacy.SessionLocal() as db:
        ledger = db.execute(select(legacy.PointLedger).where(
            legacy.PointLedger.idempotency_key == f"battle:{first_data['matchID']}:{sid}")).scalars().all()
        assert len(ledger) == 0  # New explicit forfeits earn no completion points.

    for n in range(3, 11):
        started = client.post("/student/battle/start", headers=sh,
            json={"idempotency_key":f"battle-test-start-{n:04d}"})
        assert started.status_code == 200, started.text
        if n == 3:
            timed_match_id = started.json()["matchID"]
            with legacy.SessionLocal() as db:
                timed_match = db.execute(select(matches).where(matches.c.id == timed_match_id)).one()
                opponent_board = json.loads(timed_match.opponent_board_json)
                # A crown lead still ends at regulation; ties are verified separately.
                opponent_board["guards_hp"][0] = 0
                db.execute(update(matches).where(matches.c.id == timed_match_id).values(
                    started_at=datetime.utcnow() - timedelta(seconds=181),
                    opponent_board_json=json.dumps(opponent_board)))
                db.commit()
            late = client.post(f"/student/battle/{timed_match_id}/answer", headers=sh,
                json={"round_index":0, "selected_index":0, "idempotency_key":"battle-timeout-answer-0003"})
            assert late.status_code == 200 and late.json()["timedOut"] is True, late.text
            assert late.json()["match"]["status"] == "finished"
            assert str(late.json()["match"]["reason"]).startswith("time_out_")
    limited = client.post("/student/battle/start", headers=sh, json={"idempotency_key":"battle-test-start-0011"})
    assert limited.status_code == 429, limited.text

    # --- 角色门禁与脱敏断言（student / teacher / parent） ---
    ph = {"Authorization": "Bearer " + login_and_change(client, "parent1", "123456", "Parent1234")}

    # 1. 角色门禁越权拦截
    # /student/battle/status: 仅 student 允许，teacher/parent 403
    assert client.get("/student/battle/status", headers=th).status_code == 403
    assert client.get("/student/battle/status", headers=ph).status_code == 403

    # /teacher/battle/overview: 仅 teacher/admin 允许，student/parent 403
    assert client.get("/teacher/battle/overview", headers=sh).status_code == 403
    assert client.get("/teacher/battle/overview", headers=ph).status_code == 403
    teacher_resp = client.get("/teacher/battle/overview", headers=th)
    assert teacher_resp.status_code == 200, teacher_resp.text

    # /parent/battle/children: 仅 parent 允许，student/teacher 403
    assert client.get("/parent/battle/children", headers=sh).status_code == 403
    assert client.get("/parent/battle/children", headers=th).status_code == 403
    parent_resp = client.get("/parent/battle/children", headers=ph)
    assert parent_resp.status_code == 200, parent_resp.text

    # 2. 脱敏断言（绝不含真实姓名/成绩明细，仅 studentId/nickname/战力/统计）
    t_data = teacher_resp.json()
    assert "items" in t_data
    for item in t_data["items"]:
        assert "studentId" in item
        assert "name" not in item
        assert "real_name" not in item
        assert "realName" not in item
        assert "score_detail" not in item

    p_data = parent_resp.json()
    assert "items" in p_data
    for ch_item in p_data["items"]:
        assert "studentId" in ch_item
        assert "name" not in ch_item
        assert "real_name" not in ch_item
        assert "realName" not in ch_item
        assert "score_detail" not in ch_item

    s_data = client.get("/student/battle/status", headers=sh).json()
    assert "summary" in s_data
    assert "real_name" not in s_data
    assert "name" not in s_data["summary"]

    # --- v4: 段位/奖杯/地图可选/攻防护盾/皇冠计分 API 契约 ---
    assert "trophies" in s_data and "tier" in s_data and "maps" in s_data and "selectedMapId" in s_data
    assert s_data["summary"]["trophies"] == s_data["trophies"]
    assert s_data["summary"]["tier"] == s_data["tier"]
    assert len(s_data["maps"]) == 4
    assert s_data["maps"][0]["id"] == "chentang" and s_data["maps"][0]["unlocked"] is True
    assert s_data["maps"][1]["id"] == "maliang"
    assert all(entry["unlocked"] for entry in s_data["maps"])
    assert first_data["map"]["id"] == "chentang"
    assert first_data["crowns"] == {"p1": 0, "p2": 0}
    assert resolved.json()["crowns"] == {"p1": 0, "p2": 0}
    assert resolved.json()["event"]["action"] == "attack"
    assert resolved.json()["event"]["lane"] == "center"
    assert "blockedByShield" in resolved.json()["event"]
    assert "healed" in resolved.json()["event"]
    assert finish.json()["trophyDelta"] == 0  # 幽灵局认输，但 0 杯受段位保底
    assert finish.json()["newTrophies"] == 0
    assert finish.json()["tier"]["tier"] == "bronze"
    assert finish.json()["crowns"] == {"p1": 0, "p2": 0}

    # 用新学生测试地图选择、防守筑盾以及 80 杯赢一局升到白银
    from changying.web.battle_views import register_battle_profile_table
    profiles = register_battle_profile_table(legacy)
    with legacy.SessionLocal() as db:
        stu2 = legacy.User(school_id=school_id, username="battle-v4-stu2",
                           password_hash=legacy.hash_password("Stu2Pass123"),
                           name="V4 Student", role="student", grade=5, active=True)
        db.add(stu2)
        db.commit()
        stu2_id = int(stu2.id)
    sh2 = {"Authorization": "Bearer " + login_and_change(client, "battle-v4-stu2", "Stu2Pass123", "Stu2Pass1234")}
    # 1) 地图不再以段位设门槛；仍拒绝未登记的地图。
    invalid_start = client.post("/student/battle/start", headers=sh2,
        json={"idempotency_key": "v4-invalid-map-001", "map_id": "not-a-map"})
    assert invalid_start.status_code == 400, invalid_start.text
    # 2) 正常开局并测试 defend 行动
    v4_start = client.post("/student/battle/start", headers=sh2,
        json={"idempotency_key": "v4-defend-test-001", "map_id": "maliang", "difficulty": "advanced"})
    assert v4_start.status_code == 200, v4_start.text
    assert v4_start.json()["map"]["id"] == "maliang"
    v4_mid = v4_start.json()["matchID"]
    with legacy.SessionLocal() as db:
        # 把 p1 guard:0 扣掉 200 血并设置幽灵答错，便于测试回血+挂盾
        m_row = db.execute(select(matches).where(matches.c.id == v4_mid)).first()
        p1b = json.loads(m_row.player_board_json)
        p1b["guards_hp"][0] = max(100, p1b["guards_hp"][0] - 200)
        db.execute(update(matches).where(matches.c.id == v4_mid).values(player_board_json=json.dumps(p1b)))
        r0 = db.execute(select(rounds).where(rounds.c.match_id == v4_mid, rounds.c.round_index == 0)).first()
        q0 = json.loads(r0.question_json)
        db.execute(update(rounds).where(rounds.c.id == r0.id).values(
            ghost_answer_json=json.dumps({"correct": False, "elapsed": 5})))
        # 预设 80 杯，高级幽灵胜利 +40 后以 120 杯升到白银段位
        db.execute(update(profiles).where(profiles.c.student_id == stu2_id).values(trophies=80))
        db.commit()
    p1_ans = client.post(f"/student/battle/{v4_mid}/answer", headers=sh2,
        json={"round_index": 0, "selected_index": q0["correctIndex"], "idempotency_key": "v4-def-ans-001"})
    assert p1_ans.status_code == 200 and p1_ans.json()["needsTarget"] is True
    p1_def = client.post(f"/student/battle/{v4_mid}/answer", headers=sh2,
        json={"round_index": 0, "selected_index": q0["correctIndex"], "action": "defend",
              "target": "guard:0", "idempotency_key": "v4-def-ans-001"})
    assert p1_def.status_code == 200, p1_def.text
    def_data = p1_def.json()
    assert def_data["event"]["action"] == "defend"
    assert def_data["event"]["lane"] == "left"
    assert def_data["event"]["healed"] == 80
    assert def_data["boards"]["p1"]["guards_shield"][0] is True
    # 3) 让对方王塔归零并 finish，验证高级胜利 +40 杯，以 120 杯升到白银段位
    with legacy.SessionLocal() as db:
        m_row = db.execute(select(matches).where(matches.c.id == v4_mid)).first()
        p2b = json.loads(m_row.opponent_board_json)
        p2b["king_hp"] = 0
        db.execute(update(matches).where(matches.c.id == v4_mid).values(opponent_board_json=json.dumps(p2b)))
        db.commit()
    v4_fin = client.post(f"/student/battle/{v4_mid}/finish", headers=sh2, json={"forfeit": False})
    assert v4_fin.status_code == 200, v4_fin.text
    fin_data = v4_fin.json()
    assert fin_data["result"] == "win"
    assert fin_data["crowns"]["p1"] == 3
    assert fin_data["difficulty"] == "advanced"
    assert fin_data["trophyDelta"] == 40
    assert fin_data["newTrophies"] == 120
    assert fin_data["tier"]["tier"] == "silver"
    assert fin_data["newlyUnlockedMap"] is not None and fin_data["newlyUnlockedMap"]["id"] == "maliang"
    # 升段后仍可选该地图
    silver_start = client.post("/student/battle/start", headers=sh2,
        json={"idempotency_key": "v4-silver-map-001", "map_id": "maliang"})
    assert silver_start.status_code == 200 and silver_start.json()["map"]["id"] == "maliang"

print("OK")
'''


@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_battle_real_routes_and_student_flow(tmp_path):
    helpers.run_isolated(tmp_path, helpers.COMMON + DAYTIME + FLOW, {"BATTLE_GHOST_G5_STUDY": "0"})


GHOST_DIFFICULTY_FLOW = r'''
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from changying.web.battle_views import register_battle_profile_table, register_battle_tables

with TestClient(app) as client:
    _, sh, sid, _ = setup(client)
    with legacy.SessionLocal() as db:
        db.get(legacy.User, sid).grade = 5
        db.commit()
    matches, _ = register_battle_tables(legacy)
    expected = [("beginner", 20), ("medium", 30), ("advanced", 40)]
    for index, (difficulty, delta) in enumerate(expected):
        started = client.post("/student/battle/start", headers=sh, json={
            "idempotency_key": f"ghost-difficulty-{difficulty}", "difficulty": difficulty,
        })
        assert started.status_code == 200, started.text
        payload = started.json()
        assert payload["difficulty"] == difficulty
        with legacy.SessionLocal() as db:
            row = db.execute(select(matches).where(matches.c.id == payload["matchID"])).first()
            opponent_board = json.loads(row.opponent_board_json)
            opponent_board["king_hp"] = 0
            db.execute(update(matches).where(matches.c.id == row.id).values(
                opponent_board_json=json.dumps(opponent_board)))
            db.commit()
        finished = client.post(f"/student/battle/{payload['matchID']}/finish", headers=sh, json={"forfeit": False})
        assert finished.status_code == 200, finished.text
        result = finished.json()
        assert result["result"] == "win" and result["trophyDelta"] == delta, result
        assert result["difficulty"] == difficulty
    profiles = register_battle_profile_table(legacy)
    for index, (before, delta, after) in enumerate(((80, -10, 70), (105, -5, 100), (100, 0, 100), (116, 0, 116))):
        with legacy.SessionLocal() as db:
            db.execute(update(profiles).where(profiles.c.student_id == sid).values(trophies=before))
            db.commit()
        started = client.post("/student/battle/start", headers=sh, json={
            "idempotency_key": f"ghost-tested-loss-{index}", "difficulty": "medium",
        })
        assert started.status_code == 200, started.text
        mid = started.json()["matchID"]
        if index == 3:  # simulate a match that started before difficulty existed
            with legacy.SessionLocal() as db:
                row = db.execute(select(matches).where(matches.c.id == mid)).first()
                snapshot = json.loads(row.player_snapshot_json)
                snapshot.pop("difficulty")
                snapshot.pop("explicit_forfeit_no_points")
                db.execute(update(matches).where(matches.c.id == mid).values(
                    player_snapshot_json=json.dumps(snapshot)))
                db.commit()
        path = f"/student/battle/{mid}/finish"
        for attempt in range(2):
            finished = client.post(path, headers=sh, json={"forfeit": True})
            assert finished.status_code == 200, finished.text
            result = finished.json()
            assert (result["result"], result["trophyDelta"], result["newTrophies"]) == ("loss", delta, after)
        with legacy.SessionLocal() as db:
            persisted = db.execute(select(profiles.c.trophies).where(profiles.c.student_id == sid)).scalar_one()
            assert persisted == after
print("GHOST_DIFFICULTY_OK")
'''


def test_battle_ghost_difficulty_route_and_trophy_rewards(tmp_path):
    out = helpers.run_isolated(tmp_path, helpers.COMMON + DAYTIME + GHOST_DIFFICULTY_FLOW)
    assert "GHOST_DIFFICULTY_OK" in out


GHOST_FORFEIT_OVERTIME = r"""
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from changying.web.battle_views import register_battle_tables, register_battle_profile_table
with TestClient(app) as client:
    _, sh, sid, _ = setup(client)
    matches, _ = register_battle_tables(legacy)
    profiles = register_battle_profile_table(legacy)
    client.get("/student/battle/status", headers=sh)
    with legacy.SessionLocal() as db:
        db.execute(update(profiles).where(profiles.c.student_id==sid).values(trophies=105))
        db.commit()
    start = client.post("/student/battle/start", headers=sh, json={"idempotency_key":"ghost-forfeit-in-overtime"})
    assert start.status_code == 200, start.text
    mid = start.json()["matchID"]
    now = datetime.utcnow()
    with legacy.SessionLocal() as db:
        row = db.execute(select(matches).where(matches.c.id==mid)).first()
        ext = json.loads(row.ext_json)
        ext.update(inOvertime=True, overtimeStartedAt=now.isoformat(), overtimeStartCrowns={"p1":0,"p2":0})
        db.execute(update(matches).where(matches.c.id==mid).values(started_at=now-timedelta(seconds=185),ext_json=json.dumps(ext)))
        db.commit()
    state = client.get("/student/battle/status", headers=sh).json()["activeMatch"]
    assert state["matchID"]==mid and state["inOvertime"] is True and state["overtimeSeconds"]>0
    for _ in range(2):
        response = client.post(f"/student/battle/{mid}/finish", headers=sh, json={"forfeit":True})
        assert response.status_code == 200, response.text
        out=response.json()
        assert (out["status"],out["reason"],out["newTrophies"],out["pointsAwarded"])==("finished","forfeit",100,0),out
    assert client.get("/student/battle/status", headers=sh).json()["activeMatch"] is None
print("GHOST_FORFEIT_OVERTIME_OK")
"""


def test_ghost_forfeit_resumes_overtime_and_settles_once(tmp_path):
    out = helpers.run_isolated(tmp_path, helpers.COMMON + DAYTIME + GHOST_FORFEIT_OVERTIME)
    assert "GHOST_FORFEIT_OVERTIME_OK" in out


GHOST_STUDY_FLOW = r"""
from collections import Counter
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from changying.services import ghost_study
from changying.web.battle_views import register_battle_tables
with TestClient(app) as client:
    _, sh, sid, _=setup(client)
    with legacy.SessionLocal() as db:
        db.get(legacy.User, sid).grade = 5
        db.commit()
    matches, rounds=register_battle_tables(legacy)
    start=client.post("/student/battle/start",headers=sh,json={"idempotency_key":"ghost-study-five-approved","study_mix":False})
    assert start.status_code==200,start.text
    state=start.json()
    mid=state["matchID"]
    with legacy.SessionLocal() as db:
        deck=db.execute(select(rounds).where(rounds.c.match_id==mid).order_by(rounds.c.round_index)).all()
    question_data=[json.loads(x.question_json) for x in deck]
    assert len(deck)==35 and len({x["id"] for x in question_data})==len(deck), (state["grade"], len(deck))
    assert {x["subject"] for x in question_data}=={"语文","数学","英语"}
    for i in range(0,len(deck),5):
        assert Counter(x["questionType"] for x in question_data[i:i+5])=={"fill_blank":3,"single_choice":1,"true_false":1}
    for r,q in zip(deck,question_data):
        assert json.loads(r.ghost_answer_json)["elapsed"]>=ghost_study.MIN_SECONDS[q["questionType"]]
    assert {"answer","accepted","correctIndex"}.isdisjoint(state["question"])
    path=f"/student/battle/{mid}/answer"
    for i,q in enumerate(question_data[:5]):
        kind=q["questionType"]
        candidate={"round_index":i,"idempotency_key":f"study-new-round-{i}"}
        if kind=="fill_blank":
            candidate["answer_text"]=q["answer"]
        else:
            candidate["selected_index"]=q["correctIndex"]
        with legacy.SessionLocal() as db:
            db.execute(update(rounds).where(rounds.c.id==deck[i].id).values(issued_at=datetime.utcnow(),
              ghost_answer_json=json.dumps({"correct":False,"elapsed":10})))
            db.commit()
        early=client.post(path,headers=sh,json=candidate)
        assert early.status_code==200 and early.json()["tooEarly"] and early.json()["retryAfterMs"]>0,early.text
        status=client.get("/student/battle/status",headers=sh).json()["activeMatch"]
        assert status["roundIndex"]==i,status
        with legacy.SessionLocal() as db:
            db.execute(update(rounds).where(rounds.c.id==deck[i].id).values(
                issued_at=datetime.utcnow()-timedelta(seconds=ghost_study.MIN_SECONDS[kind]+1)))
            db.commit()
        if i==0 and kind=="fill_blank":
            mismatch=client.post(path,headers=sh,json={**candidate,"selected_index":0})
            assert mismatch.status_code==422,mismatch.text
        result=client.post(path,headers=sh,json=candidate)
        assert result.status_code==200 and result.json()["correct"] and result.json()["needsTarget"],result.text
        resolved=client.post(path,headers=sh,json={"round_index":i,"target":"king","idempotency_key":candidate["idempotency_key"]})
        assert resolved.status_code==200,resolved.text
    finish=client.post(f"/student/battle/{mid}/finish",headers=sh,json={"forfeit":True})
    assert finish.status_code==200 and finish.json()["pointsAwarded"]==0,finish.text
print("GHOST_STUDY_FLOW_OK")
"""


def test_ghost_study_mixes_three_types_and_enforces_minimum_server_time(tmp_path):
    out = helpers.run_isolated(tmp_path, helpers.COMMON + DAYTIME + GHOST_STUDY_FLOW, {"BATTLE_GHOST_G5_STUDY": "1"})
    assert "GHOST_STUDY_FLOW_OK" in out


def test_ghost_study_short_answer_equivalence_without_guess_options():
    from changying.services.ghost_study import correct_short, short_specs
    from changying.services.builtin_question_bank import built_in_question_specs
    q={"subject":"数学","text":"把这个数写成等值分数：0.5","answer":"0.5"}
    assert correct_short(q,"1/2")
    assert correct_short(q,"50%")
    assert not correct_short(q,"0.6")
    assert not correct_short(q,"0.5kg")
    for subject in ("数学","语文","英语"):
        items=short_specs(subject,built_in_question_specs(5,subject))
        assert items and all(not x["options"] and "备选答案" not in x["text"] for x in items)
GHOST_CHEST_PROGRESS = r"""
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from changying.web.battle_views import register_battle_tables
with TestClient(app) as client:
    _, sh, _, _=setup(client)
    matches,_=register_battle_tables(legacy)
    def start(key):
        r=client.post("/student/battle/start",headers=sh,json={"idempotency_key":key})
        assert r.status_code==200,r.text
        return r.json()["matchID"]
    def status():
        return client.get("/student/battle/status",headers=sh).json()
    def finish(mid,forfeit):
        r=client.post(f"/student/battle/{mid}/finish",headers=sh,json={"forfeit":forfeit})
        assert r.status_code==200,r.text
        return r.json()
    for i in range(3):
        mid=start(f"chest-surrender-{i}")
        assert status()["chestProgress"]==0
        assert finish(mid,True)["pointsAwarded"]==0
    assert status()["usedToday"]==3 and status()["chestProgress"]==0
    assert client.post("/student/battle/claim-chest",headers=sh).status_code==400
    old=start("chest-legacy-eligible")
    with legacy.SessionLocal() as db:
        row=db.execute(select(matches).where(matches.c.id==old)).first()
        snapshot=json.loads(row.player_snapshot_json)
        snapshot.pop("explicit_forfeit_no_points")
        db.execute(update(matches).where(matches.c.id==old).values(player_snapshot_json=json.dumps(snapshot)))
        db.commit()
    assert status()["chestProgress"]==1
    assert finish(old,True)["pointsAwarded"]==3  # Legacy match keeps its original reward.
    for i in range(2):
        mid=start(f"chest-normal-win-{i}")
        assert status()["chestProgress"]==i+1
        with legacy.SessionLocal() as db:
            row=db.execute(select(matches).where(matches.c.id==mid)).first()
            board=json.loads(row.opponent_board_json)
            board["king_hp"]=0
            db.execute(update(matches).where(matches.c.id==mid).values(opponent_board_json=json.dumps(board)))
            db.commit()
        assert finish(mid,False)["result"]=="win"
    assert status()["chestProgress"]==3
    one=client.post("/student/battle/claim-chest",headers=sh)
    two=client.post("/student/battle/claim-chest",headers=sh)
    # One legacy loss (3) and two wins (20) leave 7 points of the existing 30-point cap.
    assert one.status_code==two.status_code==200 and one.json()["pointsAwarded"]==7 and two.json()["pointsAwarded"]==0,(one.text,two.text)
print("GHOST_CHEST_PROGRESS_OK")
"""


def test_ghost_forfeit_cannot_unlock_daily_chest(tmp_path):
    out=helpers.run_isolated(tmp_path, helpers.COMMON + DAYTIME + GHOST_CHEST_PROGRESS, {"BATTLE_DAILY_LIMIT":"10"})
    assert "GHOST_CHEST_PROGRESS_OK" in out

GHOST_OVERTIME_DEADLINE = r"""
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from changying.web.battle_views import register_battle_tables
with TestClient(app) as client:
    _, sh, sid, _=setup(client)
    with legacy.SessionLocal() as db:
        db.get(legacy.User, sid).grade=5
        db.commit()
    matches, rounds=register_battle_tables(legacy)
    for answer_first in (False, True):
        start=client.post("/student/battle/start",headers=sh,json={"idempotency_key":f"ghost-ot-deadline-{answer_first}","difficulty":"advanced"})
        assert start.status_code==200,start.text
        mid=start.json()["matchID"]
        finish_path=f"/student/battle/{mid}/finish"
        answer_path=f"/student/battle/{mid}/answer"
        last=start.json()["roundCount"]-1
        now=datetime.utcnow()
        with legacy.SessionLocal() as db:
            m=db.execute(select(matches).where(matches.c.id==mid)).one()
            player=json.loads(m.player_board_json)
            player["king_hp"]=100
            db.execute(update(matches).where(matches.c.id==mid).values(
                started_at=now-timedelta(seconds=181),current_round=last,player_board_json=json.dumps(player)))
            db.execute(update(rounds).where(rounds.c.match_id==mid,rounds.c.round_index==last).values(
                issued_at=now-timedelta(seconds=6),ghost_answer_json='{"correct":false,"elapsed":4}'))
            db.commit()
        if answer_first:
            late=client.post(answer_path,headers=sh,json={"round_index":last,"idempotency_key":f"overtime-transition-{mid}"})
            assert late.status_code==200,late.text
            transition=late.json()
            assert transition["timedOut"] and transition["match"]["status"]=="active",transition
            assert transition["nextQuestion"]["roundIndex"]==last and transition["nextQuestion"]["overtimeSeconds"]==120,transition
            with legacy.SessionLocal() as db:
                db.execute(update(rounds).where(rounds.c.match_id==mid,rounds.c.round_index==last).values(
                    issued_at=datetime.utcnow()-timedelta(seconds=6)))
                db.commit()
        else:
            open_ot=client.post(finish_path,headers=sh,json={"forfeit":False})
            assert open_ot.status_code==200 and open_ot.json()["inOvertime"] and open_ot.json()["overtimeSeconds"]==120,open_ot.text
        req={"round_index":last,"idempotency_key":f"overtime-final-deck-{mid}"}
        playing=client.post(answer_path,headers=sh,json=req)
        assert playing.status_code==200,playing.text
        out=playing.json()
        assert out["match"]["status"]=="active" and out["crowns"]=={"p1":0,"p2":0},out
        assert out["nextQuestion"]["roundIndex"]==last+1 and out["nextQuestion"]["inOvertime"] is True,out
        status=client.get("/student/battle/status",headers=sh).json()["activeMatch"]
        assert status["roundIndex"]==last+1 and status["roundCount"]==last+2 and status["overtimeSeconds"]>110,status
        still_live=client.post(finish_path,headers=sh,json={"forfeit":False}).json()
        assert still_live["status"]=="active" and still_live["overtimeSeconds"]>110,still_live
        with legacy.SessionLocal() as db:
            db.execute(update(rounds).where(rounds.c.match_id==mid,rounds.c.round_index==last+1).values(
                issued_at=datetime.utcnow()-timedelta(seconds=6),ghost_answer_json='{"correct":false,"elapsed":4}'))
            db.commit()
        extended=client.post(answer_path,headers=sh,json={"round_index":last+1,"idempotency_key":f"overtime-extended-deck-{mid}"})
        assert extended.status_code==200 and extended.json()["nextQuestion"]["roundIndex"]==last+2,extended.text
        with legacy.SessionLocal() as db:
            m=db.execute(select(matches).where(matches.c.id==mid)).one()
            ext=json.loads(m.ext_json)
            ext["overtimeStartedAt"]=(datetime.utcnow()-timedelta(seconds=121)).isoformat()
            db.execute(update(matches).where(matches.c.id==mid).values(ext_json=json.dumps(ext)))
            db.commit()
        expired=client.post(answer_path,headers=sh,json={"round_index":last+2,"idempotency_key":f"overtime-really-ended-{mid}"})
        assert expired.status_code==200,expired.text
        ended=expired.json()["match"]
        assert ended["status"]=="finished" and ended["reason"]=="tiebreaker_weakest_tower" and ended["result"]=="loss",ended
print("GHOST_OVERTIME_DEADLINE_OK")
"""


def test_ghost_overtime_keeps_playing_after_regular_clock_and_deck_end(tmp_path):
    out=helpers.run_isolated(tmp_path,helpers.COMMON + DAYTIME + GHOST_OVERTIME_DEADLINE,{"BATTLE_GHOST_G5_STUDY":"1"})
    assert "GHOST_OVERTIME_DEADLINE_OK" in out


def test_battle_start_respects_night_curfew(tmp_path):
    helpers.run_isolated(tmp_path, helpers.COMMON + r'''
from tests._battle_test_clock import pin_curfew_clock
pin_curfew_clock(22)

with TestClient(app) as client:
    headers = {"Authorization": "Bearer " + login_and_change(client, "student1", "123456", "Student1234")}
    status = client.get("/student/battle/status", headers=headers)
    assert status.status_code == 200, status.text
    assert status.json()["curfew"]["active"] is True
    response = client.post("/student/battle/start", headers=headers, json={"idempotency_key": "night-curfew-test"})
    assert response.status_code == 403, response.text
    assert status.json()["curfew"]["window"] in response.json()["detail"]
print("NIGHT_CURFEW_OK")
''')
