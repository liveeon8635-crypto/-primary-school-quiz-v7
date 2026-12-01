"""Tests for public personal edition signup readiness: terms consent, invite code,
global daily cap, no forced password reset right after signup, recovery code password reset,
and operator stats."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("signup_helpers", ROOT / "tests" / "test_homework_solve.py")
helpers = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = helpers
spec.loader.exec_module(helpers)

FLOW = r'''
import os
import re

with TestClient(app) as client:
    legacy.COMMERCIAL_ADMIN_KEY = "signup-test-op-key"
    os.environ["PERSONAL_SIGNUP_INVITE_CODE"] = "BETA2026,VIP88"
    os.environ["SIGNUP_GLOBAL_DAY_MAX"] = "2"

    # 1. GET /signup HTML & challenge includes inviteRequired=True
    page = client.get("/signup")
    assert page.status_code == 200 and "/legal/terms" in page.text and "/legal/privacy" in page.text
    ch = client.get("/signup/challenge").json()
    assert ch["inviteRequired"] is True
    m = re.match(r"(\d+)\s*\+\s*(\d+)", ch["question"])
    ans = str(int(m.group(1)) + int(m.group(2)))

    # 2. Must agree to terms
    r_no_terms = client.post("/signup", json={
        "name": "张老师", "username": "zhang01", "password": "Password1",
        "workspace_name": "张老师工作室", "invite_code": "BETA2026",
        "agreed_terms": False, "challenge_id": ch["challengeId"], "challenge_answer": ans,
    })
    assert r_no_terms.status_code == 400

    # 3. Wrong invite code rejected
    r_bad_inv = client.post("/signup", json={
        "name": "张老师", "username": "zhang01", "password": "Password1",
        "workspace_name": "张老师工作室", "invite_code": "WRONG",
        "agreed_terms": True, "agreed_children_privacy": True, "challenge_id": ch["challengeId"], "challenge_answer": ans,
    })
    assert r_bad_inv.status_code == 403

    # 4. Successful signup: returns 8-char recoveryCode & no forced password change on /login
    r_ok = client.post("/signup", json={
        "name": "张老师", "username": "zhang01", "password": "Password1",
        "workspace_name": "张老师工作室", "invite_code": "BETA2026",
        "agreed_terms": True, "agreed_children_privacy": True, "challenge_id": ch["challengeId"], "challenge_answer": ans,
    })
    assert r_ok.status_code == 200, r_ok.text
    body = r_ok.json()
    rec_code = body["recoveryCode"]
    assert len(rec_code) == 8

    lg = client.post("/login", json={"username": "zhang01", "password": "Password1"})
    assert lg.status_code == 200 and lg.json()["mustChangePassword"] is False

    # 5. Self-service password recovery rotates recovery code & invalidates old one
    r_bad_rec = client.post("/signup/recover-password", json={
        "username": "zhang01", "recovery_code": "BADCODE1", "new_password": "Password2",
    })
    assert r_bad_rec.status_code == 400

    r_rec = client.post("/signup/recover-password", json={
        "username": "zhang01", "recovery_code": rec_code, "new_password": "Password2",
    })
    assert r_rec.status_code == 200, r_rec.text
    new_code = r_rec.json()["recoveryCode"]
    assert len(new_code) == 8 and new_code != rec_code

    # Old recovery code cannot be reused
    assert client.post("/signup/recover-password", json={
        "username": "zhang01", "recovery_code": rec_code, "new_password": "Password3",
    }).status_code == 400

    # New password logs in directly
    lg2 = client.post("/login", json={"username": "zhang01", "password": "Password2"})
    assert lg2.status_code == 200 and lg2.json()["mustChangePassword"] is False

    # 6. Second signup fills global daily cap=2; third signup hits 429
    ch2 = client.get("/signup/challenge").json()
    m2 = re.match(r"(\d+)\s*\+\s*(\d+)", ch2["question"])
    ans2 = str(int(m2.group(1)) + int(m2.group(2)))
    assert client.post("/signup", json={
        "name": "李老师", "username": "li02", "password": "Password1",
        "workspace_name": "李老师工作室", "invite_code": "VIP88",
        "agreed_terms": True, "agreed_children_privacy": True, "challenge_id": ch2["challengeId"], "challenge_answer": ans2,
    }).status_code == 200

    ch3 = client.get("/signup/challenge").json()
    m3 = re.match(r"(\d+)\s*\+\s*(\d+)", ch3["question"])
    ans3 = str(int(m3.group(1)) + int(m3.group(2)))
    assert client.post("/signup", json={
        "name": "王老师", "username": "wang03", "password": "Password1",
        "workspace_name": "王老师工作室", "invite_code": "VIP88",
        "agreed_terms": True, "agreed_children_privacy": True, "challenge_id": ch3["challengeId"], "challenge_answer": ans3,
    }).status_code == 429

    # 7. Operator stats
    st = client.get("/operator/personal-signup/stats", headers={"X-Commercial-Key": "signup-test-op-key"})
    assert st.status_code == 200
    assert st.json()["todaySignups"] == 2 and st.json()["globalDayMax"] == 2 and st.json()["inviteRequired"] is True
    print("OK")
'''


def test_personal_signup_readiness_end_to_end(tmp_path: Path):
    helpers.run_isolated(tmp_path, helpers.COMMON + FLOW, {"SIGNUP_HOUR_MAX": "50"})
