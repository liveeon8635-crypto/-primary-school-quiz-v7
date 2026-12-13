"""Real-time 1v1 PvP knowledge battle rooms (4-digit friend code & ranked lobby, 1s HTTP polling)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import random
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Column, DateTime, Integer, String, Table, Text, insert, select, update

from changying.services import battle_analytics as analytics
from changying.services import battle_power as power
from changying.services import battle_rules as rules
from changying.web import battle_maps as bmaps

PVP_ROOM_EXPIRE_SECONDS = 300
RANKED_WAIT_TIMEOUT_SECONDS = 10
PVP_MAX_ROUNDS = 72


class PvpCreateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_type: Literal["friend", "ranked", "coop_2v2"] = "friend"
    king_subject: str = Field(default="数学", max_length=12)
    map_id: str | None = Field(default=None, max_length=32)


class PvpJoinBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    room_code: str = Field(min_length=4, max_length=8)
    king_subject: str = Field(default="数学", max_length=12)


class PvpAnswerBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    round_index: int = Field(ge=0, le=PVP_MAX_ROUNDS - 1)
    selected_index: int | None = Field(default=None, ge=-1, le=20)
    answer_text: str | None = Field(default=None, max_length=200)
    action: Literal["attack", "defend", "skill"] = "attack"
    target: str | None = Field(default=None, max_length=16)
    skill_subject: str | None = Field(default=None, max_length=12)


def register_pvp_table(implementation: Any) -> Table:
    metadata = implementation.Base.metadata
    if "battle_pvp_rooms" in metadata.tables:
        return metadata.tables["battle_pvp_rooms"]
    return Table(
        "battle_pvp_rooms",
        metadata,
        Column("id", Integer, primary_key=True, autoincrement=True),
        Column("school_id", Integer, nullable=False, index=True),
        Column("room_code", String(8), nullable=True, index=True),
        Column("room_type", String(16), nullable=False, default="friend"),
        Column("grade", Integer, nullable=False, default=5),
        Column("host_student_id", Integer, nullable=False, index=True),
        Column("guest_student_id", Integer, nullable=True, index=True),
        Column("host_king_subject", String(12), nullable=False, default="数学"),
        Column("guest_king_subject", String(12), nullable=True),
        Column("map_id", String(32), nullable=False, default=bmaps.DEFAULT_MAP_ID),
        Column("status", String(16), nullable=False, default="waiting", index=True),
        Column("match_state_json", Text, nullable=False, default="{}"),
        Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
        Column("updated_at", DateTime, nullable=False, default=datetime.utcnow),
    )


def _load_json(raw: Any, fallback: Any) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except Exception:
        return fallback


def _gen_room_code(db: Any, table: Table) -> str:
    for _ in range(20):
        code = f"{random.randint(1000, 9999)}"
        exists = db.execute(
            select(table.c.id).where(table.c.room_code == code, table.c.status.in_(["waiting", "active"]))
        ).first()
        if exists is None:
            return code
    return f"{random.randint(1000, 9999)}"


def _norm_board(raw: dict[str, Any]) -> dict[str, Any]:
    gh = list(raw.get("guards_hp") or [1000, 1000])
    gs = list(raw.get("guards_shield") or [False] * len(gh))
    if len(gs) < len(gh):
        gs.extend([False] * (len(gh) - len(gs)))
    return {
        "king_hp": int(raw.get("king_hp", 2000)),
        "guards_hp": gh,
        "king_shield": bool(raw.get("king_shield", False)),
        "guards_shield": gs[: len(gh)],
    }


def _viewer_state(room: Any, user_id: int, now: datetime) -> dict[str, Any]:
    state = _load_json(room.match_state_json, {})
    is_host = int(room.host_student_id) == int(user_id)
    my_key = "host" if is_host else "guest"
    foe_key = "guest" if is_host else "host"
    boards = state.get("boards") or {}
    max_boards = state.get("maxBoards") or {}
    my_board = boards.get(my_key) or _norm_board({})
    foe_board = boards.get(foe_key) or _norm_board({})
    my_max = max_boards.get(my_key) or my_board
    foe_max = max_boards.get(foe_key) or foe_board
    crowns = {"p1": rules.count_crowns(foe_board), "p2": rules.count_crowns(my_board)}
    questions = state.get("questions") or []
    r_idx = int(state.get("currentRound") or 0)
    cur_q = questions[r_idx] if r_idx < len(questions) else None
    public_q = None
    if cur_q:
        public_q = {
            k: cur_q.get(k)
            for k in ("id", "index", "grade", "subject", "knowledge", "text", "options", "questionType")
        }
        for media_key in ("passage", "audioText", "figure"):
            if cur_q.get(media_key):
                public_q[media_key] = cur_q[media_key]
    last_ev = state.get("lastEvent")
    mapped_ev = None
    if isinstance(last_ev, dict):
        mapped_ev = dict(last_ev)
        if mapped_ev.get("attacker") == my_key:
            mapped_ev["attacker"] = "p1"
            mapped_ev["defender"] = "p2"
        elif mapped_ev.get("attacker") == foe_key:
            mapped_ev["attacker"] = "p2"
            mapped_ev["defender"] = "p1"
    ts = state.get("towerSubjects") or {}
    started_raw = state.get("startedAt")
    elapsed = (now - datetime.fromisoformat(started_raw)).total_seconds() if started_raw else 0.0
    in_ot = bool(state.get("inOvertime"))
    rem_sec = max(0, int(180 - elapsed)) if not in_ot else max(0, int(rules.OVERTIME_SECONDS - float(state.get("otElapsed", 0))))
    server_time_ms = int(now.replace(tzinfo=timezone.utc).timestamp() * 1000)
    match_deadline_ms: int | None = None
    question_deadline_ms: int | None = None
    question_rem_sec = 0
    if room.status == "active":
        if not in_ot and started_raw:
            match_deadline_ms = int(datetime.fromisoformat(started_raw).replace(tzinfo=timezone.utc).timestamp() * 1000) + 180 * 1000
        else:
            match_deadline_ms = server_time_ms + rem_sec * 1000
        if cur_q:
            q_limit_sec = 30 if (in_ot and (cur_q.get("subject") == "英语" or cur_q.get("questionType") in ("fill_blank", "listening"))) else 20
            round_started_raw = state.get("roundStartedAt") or started_raw
            if round_started_raw:
                round_started_ms = int(datetime.fromisoformat(round_started_raw).replace(tzinfo=timezone.utc).timestamp() * 1000)
                question_deadline_ms = round_started_ms + q_limit_sec * 1000
            else:
                question_deadline_ms = server_time_ms + q_limit_sec * 1000
            question_rem_sec = max(0, int((question_deadline_ms - server_time_ms + 999) // 1000))
    pending = state.get("pendingPicker")
    needs_target = bool(room.status == "active" and pending == my_key)
    return {
        "roomId": int(room.id),
        "roomCode": room.room_code,
        "roomType": room.room_type,
        "status": room.status,
        "role": my_key,
        "map": bmaps.get_map_by_id(room.map_id, 500),
        "opponent": {"nickname": (state.get("nicknames") or {}).get(foe_key, "等待对手加入...")},
        "boards": {"p1": my_board, "p2": foe_board},
        "maxBoards": {"p1": my_max, "p2": foe_max},
        "towerSubjects": {"p1": ts.get(my_key) or {}, "p2": ts.get(foe_key) or {}},
        "crowns": crowns,
        "roundCount": len(questions),
        "roundIndex": r_idx,
        "question": public_q,
        "serverTime": server_time_ms,
        "matchDeadlineMs": match_deadline_ms,
        "questionDeadlineMs": question_deadline_ms,
        "questionSecondsRemaining": question_rem_sec,
        "matchSecondsRemaining": rem_sec,
        "inOvertime": in_ot,
        "needsTarget": needs_target,
        "targetSeconds": 5 if needs_target else 0,
        "eventSeq": int(state.get("eventSeq") or 0),
        "lastEvent": mapped_ev,
        "result": (state.get("resultBySide") or {}).get(my_key),
        "trophyDelta": (state.get("trophyDeltaBySide") or {}).get(my_key, 0),
        "usedSkills": (state.get("usedSkills") or {}).get(my_key, []),
        "fallbackToGhost": bool(state.get("fallbackToGhost")),
        "waitTimeoutSeconds": RANKED_WAIT_TIMEOUT_SECONDS,
    }


def install_battle_pvp_routes(
    router: APIRouter,
    implementation: Any,
    *,
    profiles: Table,
    arena_tables: dict[str, Any],
    check_student: Any,
    ensure_fn: Any,
    get_profile_fn: Any,
    sample_questions_fn: Any,
    is_answer_correct_fn: Any = None,
) -> Table:
    rooms = register_pvp_table(implementation)
    current_user = implementation.current_user
    get_db = implementation.get_db

    def _ensure_rooms(db: Any) -> None:
        ensure_fn(db)
        rooms.create(bind=db.get_bind(), checkfirst=True)

    def _activate_room(db: Any, room: Any, guest_user: Any, guest_king: str, now: datetime) -> dict[str, Any]:
        host_user = db.get(implementation.User, int(room.host_student_id))
        host_grade = int(getattr(host_user, "grade", room.grade) or room.grade)
        guest_grade = int(getattr(guest_user, "grade", room.grade) or room.grade)
        q_grade = min(host_grade, guest_grade)
        host_snap = power.arena_snapshot(db, host_user, host_grade, arena_tables, room.host_king_subject)
        guest_snap = power.arena_snapshot(db, guest_user, guest_grade, arena_tables, guest_king)
        questions = sample_questions_fn(q_grade, room.host_king_subject)
        host_board = _norm_board(host_snap["towers"])
        guest_board = _norm_board(guest_snap["towers"])
        subjs_all = ["数学", "语文"] if q_grade <= 2 else ["数学", "语文", "英语"]
        host_guards = [s for s in subjs_all if s != room.host_king_subject]
        guest_guards = [s for s in subjs_all if s != guest_king]
        state = {
            "startedAt": now.isoformat(),
            "roundStartedAt": now.isoformat(),
            "currentRound": 0,
            "eventSeq": 0,
            "lastEvent": None,
            "inOvertime": False,
            "questions": questions,
            "roundAnswers": {},
            "pendingPicker": None,
            "boards": {"host": host_board, "guest": guest_board},
            "maxBoards": {"host": dict(host_board), "guest": dict(guest_board)},
            "towerSubjects": {
                "host": {"king": room.host_king_subject, "guards": host_guards},
                "guest": {"king": guest_king, "guards": guest_guards},
            },
            "nicknames": {
                "host": power.nickname_for(int(room.host_student_id)),
                "guest": power.nickname_for(int(guest_user.id)),
            },
            "snapshots": {"host": host_snap, "guest": guest_snap},
            "usedSkills": {"host": [], "guest": []},
        }
        db.execute(
            update(rooms)
            .where(rooms.c.id == int(room.id))
            .values(
                guest_student_id=int(guest_user.id),
                guest_king_subject=guest_king,
                status="active",
                match_state_json=json.dumps(state, ensure_ascii=False),
                updated_at=now,
            )
        )
        db.commit()
        fresh = db.execute(select(rooms).where(rooms.c.id == int(room.id))).first()
        return _viewer_state(fresh, int(guest_user.id), now)

    @router.post("/student/battle/pvp/create")
    def pvp_create(body: PvpCreateBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        from changying.services.minor_protection import enforce_student_battle_curfew
        enforce_student_battle_curfew(user)
        _ensure_rooms(db)
        now = datetime.utcnow()
        grade = int(getattr(user, "grade", 5) or 5)
        cutoff = now - timedelta(seconds=60)
        if body.room_type == "ranked":
            waiting = db.execute(
                select(rooms)
                .where(
                    rooms.c.school_id == int(user.school_id),
                    rooms.c.room_type == "ranked",
                    rooms.c.status == "waiting",
                    rooms.c.host_student_id != int(user.id),
                    rooms.c.updated_at >= cutoff,
                )
                .order_by(rooms.c.created_at.asc())
            ).first()
            if waiting is not None:
                return _activate_room(db, waiting, user, body.king_subject, now)

        profile = get_profile_fn(db, profiles, int(user.school_id), int(user.id), now=now)
        trophies = int(profile.trophies or 0) if profile is not None else 0
        chosen_map = body.map_id or (str(profile.selected_map_id) if profile and profile.selected_map_id else bmaps.DEFAULT_MAP_ID)
        m_info = bmaps.get_map_by_id(chosen_map, trophies)
        if m_info is None or not m_info.get("unlocked"):
            chosen_map = bmaps.DEFAULT_MAP_ID
        code = _gen_room_code(db, rooms) if body.room_type in ("friend", "coop_2v2") else None
        # 运维加固：顺手清理超过 1 小时的僵尸 waiting 房间，防表膨胀
        try:
            stale_cut = now - timedelta(hours=1)
            db.execute(update(rooms).where(rooms.c.status == "waiting", rooms.c.updated_at < stale_cut).values(status="cancelled"))
        except Exception:
            pass
        created = db.execute(
            insert(rooms).values(
                school_id=int(user.school_id),
                room_code=code,
                room_type=body.room_type,
                grade=grade,
                host_student_id=int(user.id),
                guest_student_id=None,
                host_king_subject=body.king_subject,
                guest_king_subject=None,
                map_id=chosen_map,
                status="waiting",
                match_state_json=json.dumps({"nicknames": {"host": power.nickname_for(int(user.id))}}, ensure_ascii=False),
                created_at=now,
                updated_at=now,
            )
        )
        db.commit()
        room = db.execute(select(rooms).where(rooms.c.id == int(created.inserted_primary_key[0]))).first()
        return _viewer_state(room, int(user.id), now)

    @router.post("/student/battle/pvp/join")
    def pvp_join(body: PvpJoinBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        from changying.services.minor_protection import enforce_student_battle_curfew
        enforce_student_battle_curfew(user)
        _ensure_rooms(db)
        now = datetime.utcnow()
        room = db.execute(
            select(rooms)
            .where(
                rooms.c.school_id == int(user.school_id),
                rooms.c.room_code == body.room_code.strip(),
                rooms.c.status == "waiting",
            )
            .order_by(rooms.c.id.desc())
        ).first()
        if room is None:
            raise HTTPException(404, "房间码不存在或已开战")
        if int(room.host_student_id) == int(user.id):
            raise HTTPException(400, "不能加入自己创建的房间")
        return _activate_room(db, room, user, body.king_subject, now)

    @router.post("/student/battle/pvp/{room_id}/start-2v2")
    def pvp_start_2v2(room_id: int, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        """Start a 2v2 co-op room immediately against dual ghosts (boosted 4000/2000 HP)."""
        check_student(user)
        from changying.services.minor_protection import enforce_student_battle_curfew
        enforce_student_battle_curfew(user)
        _ensure_rooms(db)
        now = datetime.utcnow()
        room = db.execute(select(rooms).where(rooms.c.id == room_id, rooms.c.school_id == int(user.school_id))).first()
        if room is None:
            raise HTTPException(404, "房间不存在")
        if int(room.host_student_id) != int(user.id):
            raise HTTPException(403, "仅房主可开启 2v2 对战")
        if room.status != "waiting":
            return _viewer_state(room, int(user.id), now)
        q_grade = int(room.grade or 5)
        questions = sample_questions_fn(q_grade, room.host_king_subject)
        subjs_all = ["数学", "语文"] if q_grade <= 2 else ["数学", "语文", "英语"]
        guards = [s for s in subjs_all if s != room.host_king_subject]
        coop_board = {"king_hp": 4000, "guards_hp": [2000] * len(guards), "king_shield": False, "guards_shield": [False] * len(guards)}
        state = {
            "startedAt": now.isoformat(),
            "roundStartedAt": now.isoformat(),
            "currentRound": 0,
            "eventSeq": 0,
            "lastEvent": None,
            "inOvertime": False,
            "is2v2": True,
            "questions": questions,
            "roundAnswers": {},
            "pendingPicker": None,
            "boards": {"host": dict(coop_board), "guest": dict(coop_board)},
            "maxBoards": {"host": dict(coop_board), "guest": dict(coop_board)},
            "towerSubjects": {
                "host": {"king": room.host_king_subject, "guards": guards},
                "guest": {"king": room.host_king_subject, "guards": guards},
            },
            "nicknames": {"host": power.nickname_for(int(user.id)) + " 蓝队", "guest": "双幽灵红队"},
            "snapshots": {"host": {}, "guest": {}},
            "usedSkills": {"host": [], "guest": []},
        }
        db.execute(
            update(rooms)
            .where(rooms.c.id == room_id)
            .values(status="active", match_state_json=json.dumps(state, ensure_ascii=False), updated_at=now)
        )
        db.commit()
        fresh = db.execute(select(rooms).where(rooms.c.id == room_id)).first()
        return _viewer_state(fresh, int(user.id), now)

    @router.post("/student/battle/pvp/{room_id}/cancel")
    def pvp_cancel(room_id: int, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        _ensure_rooms(db)
        room = db.execute(select(rooms).where(rooms.c.id == room_id, rooms.c.school_id == int(user.school_id))).first()
        if room is None:
            raise HTTPException(404, "房间不存在")
        if int(room.host_student_id) != int(user.id):
            raise HTTPException(403, "无权取消他人房间")
        if room.status == "waiting":
            db.execute(update(rooms).where(rooms.c.id == room_id).values(status="cancelled", updated_at=datetime.utcnow()))
            db.commit()
        return {"ok": True, "status": "cancelled"}

    @router.get("/student/battle/pvp/{room_id}/state")
    def pvp_state(room_id: int, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        _ensure_rooms(db)
        now = datetime.utcnow()
        room = db.execute(select(rooms).where(rooms.c.id == room_id, rooms.c.school_id == int(user.school_id))).first()
        if room is None:
            raise HTTPException(404, "房间不存在")
        if int(user.id) not in (int(room.host_student_id), int(room.guest_student_id or -1)):
            raise HTTPException(403, "无权查看该对战房间")
        if (
            room.room_type == "ranked"
            and room.status == "waiting"
            and room.created_at is not None
            and (now - room.created_at).total_seconds() >= RANKED_WAIT_TIMEOUT_SECONDS
        ):
            state = _load_json(room.match_state_json, {})
            state["fallbackToGhost"] = True
            db.execute(
                update(rooms)
                .where(rooms.c.id == room_id, rooms.c.status == "waiting")
                .values(status="cancelled", match_state_json=json.dumps(state, ensure_ascii=False), updated_at=now)
            )
            db.commit()
            room = db.execute(select(rooms).where(rooms.c.id == room_id)).first()
        return _viewer_state(room, int(user.id), now)

    @router.post("/student/battle/pvp/{room_id}/answer")
    def pvp_answer(room_id: int, body: PvpAnswerBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        from changying.services.minor_protection import enforce_student_battle_curfew
        enforce_student_battle_curfew(user)
        _ensure_rooms(db)
        now = datetime.utcnow()
        room = db.execute(select(rooms).where(rooms.c.id == room_id, rooms.c.school_id == int(user.school_id))).first()
        if room is None or room.status != "active":
            raise HTTPException(409, "对战房间未在进行中")
        if int(user.id) not in (int(room.host_student_id), int(room.guest_student_id or -1)):
            raise HTTPException(403, "无权操作该对战房间")
        my_key = "host" if int(room.host_student_id) == int(user.id) else "guest"
        foe_key = "guest" if my_key == "host" else "host"
        state = _load_json(room.match_state_json, {})
        r_idx = int(state.get("currentRound") or 0)
        if body.round_index != r_idx:
            return _viewer_state(room, int(user.id), now)
        questions = state.get("questions") or []
        q = questions[r_idx] if r_idx < len(questions) else None
        if q is None:
            raise HTTPException(409, "题目已结束")

        # 阶段 2：先答对者提交攻防/大招目标
        if state.get("pendingPicker") == my_key and body.target is not None:
            snaps = state.get("snapshots") or {}
            q_subj = q.get("subject", "数学")
            my_snap = snaps.get(my_key) or {}
            res = rules.resolve_round(
                {
                    my_key: {
                        "correct": True, "elapsed": 1.0, "target": body.target, "action": body.action,
                        "skill_subject": body.skill_subject or q_subj,
                        "sprint_completion": (my_snap.get("sprint_by_subject") or {}).get(q_subj, 0),
                        "map_completion": (my_snap.get("completion_by_subject") or {}).get(q_subj, 0),
                    },
                    foe_key: {"correct": False, "elapsed": 20.0, "target": None},
                },
                state["boards"],
                max_boards=state.get("maxBoards"),
            )
            state["boards"] = res["boards"]
            state["pendingPicker"] = None
            state["roundAnswers"] = {}
            state["eventSeq"] = int(state.get("eventSeq") or 0) + 1
            state["lastEvent"] = {k: v for k, v in res.items() if k != "boards"}
            state["currentRound"] = r_idx + 1
            state["roundStartedAt"] = now.isoformat()
            started_at = datetime.fromisoformat(state["startedAt"])
            elapsed = (now - started_at).total_seconds()
            judg = rules.judge_winner(state["boards"], elapsed if state["currentRound"] < len(questions) else 180)
            new_status = "active"
            if judg["result"] != "ongoing":
                new_status = "finished"
                winner = judg["winner"]
                state["resultBySide"] = {
                    "host": "draw" if winner is None else ("win" if winner == "host" else "loss"),
                    "guest": "draw" if winner is None else ("win" if winner == "guest" else "loss"),
                }
                if room.room_type == "ranked":
                    deltas = {}
                    for side_k, sid in (("host", int(room.host_student_id)), ("guest", int(room.guest_student_id))):
                        prof = get_profile_fn(db, profiles, int(room.school_id), sid, now=now, lock=True)
                        old_t = int(prof.trophies or 0) if prof is not None else 0
                        new_t, d_t = bmaps.apply_trophy_delta(old_t, state["resultBySide"][side_k])
                        deltas[side_k] = d_t
                        if prof is not None:
                            db.execute(update(profiles).where(profiles.c.id == int(prof.id)).values(trophies=new_t, updated_at=now))
                    state["trophyDeltaBySide"] = deltas
                else:
                    state["trophyDeltaBySide"] = {"host": 0, "guest": 0}
            db.execute(
                update(rooms)
                .where(rooms.c.id == room_id)
                .values(status=new_status, match_state_json=json.dumps(state, ensure_ascii=False), updated_at=now)
            )
            db.commit()
            fresh = db.execute(select(rooms).where(rooms.c.id == room_id)).first()
            return _viewer_state(fresh, int(user.id), now)

        # 阶段 1：抢答判对错
        if is_answer_correct_fn is not None:
            is_correct = bool(is_answer_correct_fn(q, body.selected_index, body.answer_text))
        else:
            is_correct = body.selected_index is not None and int(body.selected_index) == int(q.get("correctIndex", -1))
        if is_correct and state.get("pendingPicker") is None:
            state["pendingPicker"] = my_key
            db.execute(update(rooms).where(rooms.c.id == room_id).values(match_state_json=json.dumps(state, ensure_ascii=False), updated_at=now))
            db.commit()
        elif not is_correct:
            q_node = str(q.get("knowledge") or "")[:24]
            if q_node:
                analytics.mark_battle_wrong_node_for_repair(
                    implementation, db, school_id=int(user.school_id), student_id=int(user.id),
                    subject=q.get("subject", "数学"), node_key=q_node,
                )
            ra = state.get("roundAnswers") or {}
            ra[my_key] = False
            state["roundAnswers"] = ra
            if ra.get("host") is False and ra.get("guest") is False:
                state["roundAnswers"] = {}
                state["currentRound"] = r_idx + 1
                state["roundStartedAt"] = now.isoformat()
                state["eventSeq"] = int(state.get("eventSeq") or 0) + 1
                state["lastEvent"] = {"voided": True}
            db.execute(update(rooms).where(rooms.c.id == room_id).values(match_state_json=json.dumps(state, ensure_ascii=False), updated_at=now))
            db.commit()
        fresh = db.execute(select(rooms).where(rooms.c.id == room_id)).first()
        return _viewer_state(fresh, int(user.id), now)

    return rooms


__all__ = ["install_battle_pvp_routes", "register_pvp_table"]
