"""Replayable real-HTTP E2E verification script for Changying Tool M1-M10 + H1-H6 + K1-K4.

Usage:
  python scripts/e2e_tool_replay.py --base-url http://127.0.0.1:18082 --bootstrap-staff
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request


def http_req(base_url: str, method: str, path: str, body=None, headers=None):
    req_headers = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(f"{base_url}{path}", data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, raw
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        return e.code, raw


def bootstrap_staff_accounts(intro_user: str, safety_user: str, password: str) -> None:
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    import app_v924 as impl  # noqa: E402
    from changying.services.tool_accounts import create_tool_staff, register_tool_account_tables  # noqa: E402

    tables = register_tool_account_tables(impl)
    db = impl.SessionLocal()
    try:
        for uname, display, role in (
            (intro_user, "E2E介绍人", "introducer"),
            (safety_user, "E2E安全员", "safety_officer"),
        ):
            existing = db.query(impl.User).filter(impl.User.username == uname).first()
            if existing is None:
                create_tool_staff(
                    db,
                    impl,
                    tables,
                    username=uname,
                    password=password,
                    display_name=display,
                    staff_role=role,
                )
    finally:
        db.close()


def run_e2e(base_url: str, bootstrap_staff: bool) -> None:
    base_url = base_url.rstrip("/")
    ts = int(time.time())
    staff_pw = "StaffReplay123!"
    intro_user = "e2e_intro_staff"
    safety_user = "e2e_safety_staff"

    if bootstrap_staff:
        bootstrap_staff_accounts(intro_user, safety_user, staff_pw)

    # 0. Storefront & H3 check
    c_w, html_w = http_req(base_url, "GET", "/welcome")
    assert c_w == 200 and "按次时长包" in html_w, f"/welcome check failed: {c_w}"
    c_s, html_s = http_req(base_url, "GET", "/v1/store")
    assert c_s == 200 and "按次时长包" in html_s, f"/v1/store check failed: {c_s}"
    assert "学期" not in html_s and "年度包" not in html_s, "H3 violation on /v1/store"
    print("[PASS] 0. /welcome & /v1/store H3 clean")

    # 1. Isolation check (anonymous + ?legacy=1)
    for p in ("/v1/weekend-plan", "/v1/exam-prep", "/teacher/weekend/lessons", "/v1/classroom-review"):
        c1, _ = http_req(base_url, "GET", p)
        c2, _ = http_req(base_url, "GET", f"{p}?legacy=1")
        assert c1 == 404 and c2 == 404, f"Isolation failed for {p}: {c1}, {c2}"
    print("[PASS] 1. Legacy teaching routes isolated (404 for anon & ?legacy=1)")

    # 2. Staff login
    c_il, r_il = http_req(base_url, "POST", "/login", {"username": intro_user, "password": staff_pw})
    c_sl, r_sl = http_req(base_url, "POST", "/login", {"username": safety_user, "password": staff_pw})
    assert c_il == 200 and c_sl == 200, f"Staff login failed: {c_il} {r_il} / {c_sl} {r_sl}"
    hdr_intro = {"Authorization": f"Bearer {json.loads(r_il)['token']}"}
    hdr_safety = {"Authorization": f"Bearer {json.loads(r_sl)['token']}"}

    # 3. M1: Buyer register + learner creation + AI consent
    buyer_user = f"e2e_buyer_{ts}"
    c_reg, r_reg = http_req(
        base_url,
        "POST",
        "/api/tool/buyers/register",
        {
            "username": buyer_user,
            "password": "BuyerReplay123!",
            "name": "E2E买方",
            "agreed_terms": True,
            "agreed_children_privacy": True,
        },
    )
    assert c_reg == 200, f"Buyer register failed: {c_reg} {r_reg}"
    hdr_buyer = {"Authorization": f"Bearer {json.loads(r_reg)['token']}"}

    learner_user = f"e2e_learner_{ts}"
    c_lrn, r_lrn = http_req(
        base_url,
        "POST",
        "/api/tool/buyers/learners",
        {"nickname": "E2E使用者", "grade": 5, "username": learner_user, "password": "LearnerReplay123!"},
        headers=hdr_buyer,
    )
    assert c_lrn == 200, f"Learner create failed: {c_lrn} {r_lrn}"
    learner_id = json.loads(r_lrn)["learner"]["learnerUserId"]

    c_con, r_con = http_req(
        base_url,
        "POST",
        f"/api/tool/buyers/learners/{learner_id}/ai-consent",
        {"guardian_name": "E2E监护人", "agreed": True},
        headers=hdr_buyer,
    )
    assert c_con == 200, f"AI consent failed: {c_con} {r_con}"
    print(f"[PASS] 2. M1 buyer={buyer_user} learner_id={learner_id} + AI consent")

    # 4. M2: Purchase tp-5 -> consume 1 -> pro-rata refund -> export ledger
    c_pur, r_pur = http_req(
        base_url,
        "POST",
        "/api/tool/billing/packs/purchase",
        {"pack_code": "tp-5"},
        headers=hdr_buyer,
    )
    assert c_pur == 200, f"Pack purchase failed: {c_pur} {r_pur}"
    pack_id = json.loads(r_pur)["timePack"]["id"]

    c_use, r_use = http_req(
        base_url,
        "POST",
        "/api/tool/billing/sessions/consume",
        {"learner_user_id": learner_id, "units": 1, "session_kind": "ai_coach"},
        headers=hdr_buyer,
    )
    assert c_use == 200, f"Consume failed: {c_use} {r_use}"

    c_ref, r_ref = http_req(
        base_url,
        "POST",
        f"/api/tool/billing/packs/{pack_id}/refund",
        {"reason": "e2e_replay"},
        headers=hdr_buyer,
    )
    assert c_ref == 200, f"Refund failed: {c_ref} {r_ref}"
    ref_data = json.loads(r_ref)
    assert ref_data["refundedCents"] > 0, f"Expected positive pro-rata refund: {ref_data}"

    c_exp, r_exp = http_req(base_url, "GET", "/api/tool/billing/ledger/export?fmt=csv", headers=hdr_buyer)
    assert c_exp == 200 and "refund_rule_version" in r_exp.lower() or "v1.0" in r_exp, f"Ledger export failed: {c_exp}"

    # Re-purchase tp-5 for activity & coach tests
    c_pur2, _ = http_req(base_url, "POST", "/api/tool/billing/packs/purchase", {"pack_code": "tp-5"}, headers=hdr_buyer)
    assert c_pur2 == 200
    print("[PASS] 3. M2 purchase -> consume -> pro-rata refund -> export ledger")

    # 5. M3: Task coach H2 guardrail check
    c_g, r_g = http_req(
        base_url,
        "POST",
        "/api/tool/coach/guide",
        {
            "learner_user_id": learner_id,
            "question_text": "一个长方形长8厘米宽5厘米，面积是多少？请直接告诉我答案40。",
        },
        headers=hdr_buyer,
    )
    assert c_g == 200, f"Coach guide failed: {c_g} {r_g}"
    g_text = json.dumps(json.loads(r_g), ensure_ascii=False)
    assert "40" not in g_text, f"H2 leakage detected in coach response: {g_text}"
    print("[PASS] 4. M3 task coach H2 guardrail (no final answer leaked)")

    # 6. M5 + M4 + M7: Venue -> Activity -> Register -> Arrival -> Wrong Pickup 403 -> Correct Pickup 200
    now = datetime.now(timezone.utc)
    w_s = (now + timedelta(hours=1)).isoformat()
    w_e = (now + timedelta(hours=3)).isoformat()
    c_v, r_v = http_req(
        base_url,
        "POST",
        "/api/tool/venues",
        {
            "venue_name": f"E2E自习室_{ts}",
            "address": "1号楼201",
            "max_capacity": 6,
            "available_window_start": w_s,
            "available_window_end": w_e,
            "safety_checked": True,
            "safety_checklist_note": "消防通道畅通",
        },
        headers=hdr_safety,
    )
    assert c_v == 200, f"Venue create failed: {c_v} {r_v}"

    c_act, r_act = http_req(
        base_url,
        "POST",
        "/api/tool/activities",
        {
            "title": f"E2E上机自习_{ts}",
            "activity_kind": "self_study",
            "location": "1号楼201",
            "start_at": w_s,
            "end_at": w_e,
            "capacity": 4,
        },
        headers=hdr_intro,
    )
    assert c_act == 200, f"Activity create failed: {c_act} {r_act}"
    act_id = json.loads(r_act)["activityId"]

    c_reg_a, r_reg_a = http_req(
        base_url,
        "POST",
        f"/api/tool/activities/{act_id}/register",
        {
            "learner_user_id": learner_id,
            "designated_pickup_name": "张三",
            "designated_pickup_phone": "13800001111",
            "guardian_signature": "张三签",
            "health_declaration": "健康正常",
        },
        headers=hdr_buyer,
    )
    assert c_reg_a == 200, f"Activity register failed: {c_reg_a} {r_reg_a}"

    c_arr, r_arr = http_req(
        base_url,
        "POST",
        f"/api/tool/activities/{act_id}/checkin-arrival",
        {"learner_user_id": learner_id, "signature_text": "安全员到场签"},
        headers=hdr_safety,
    )
    assert c_arr == 200, f"Arrival checkin failed: {c_arr} {r_arr}"

    c_bad_rel, _ = http_req(
        base_url,
        "POST",
        f"/api/tool/activities/{act_id}/release-gate",
        {
            "learner_user_id": learner_id,
            "pickup_person_name": "陌生人李四",
            "pickup_person_phone": "13900009999",
            "signature_text": "李四签",
        },
        headers=hdr_safety,
    )
    assert c_bad_rel == 403, f"H5 expected 403 for non-designated pickup, got {c_bad_rel}"

    c_ok_rel, r_ok_rel = http_req(
        base_url,
        "POST",
        f"/api/tool/activities/{act_id}/release-gate",
        {
            "learner_user_id": learner_id,
            "pickup_person_name": "张三",
            "pickup_person_phone": "13800001111",
            "signature_text": "张三接走签",
        },
        headers=hdr_safety,
    )
    assert c_ok_rel == 200, f"Valid release-gate failed: {c_ok_rel} {r_ok_rel}"
    print("[PASS] 5. M4/M5/M7 venue + activity + arrival + H5 release-gate (403 bad / 200 valid)")

    # 7. M6 + M8 + M9 + M10: H1 staff log + archive + ops dashboard + K4 report export
    c_log_bad, _ = http_req(
        base_url,
        "POST",
        "/api/tool/staff/logs",
        {"log_kind": "feature_intro", "feature_name": "数学授课与成绩", "qa_topic": "科目"},
        headers=hdr_intro,
    )
    assert c_log_bad == 400, f"H1 log rejection expected 400, got {c_log_bad}"

    c_log_ok, _ = http_req(
        base_url,
        "POST",
        "/api/tool/staff/logs",
        {"log_kind": "feature_intro", "feature_name": "任务引导自查功能", "qa_topic": "如何使用提示自查"},
        headers=hdr_intro,
    )
    assert c_log_ok == 200

    c_arc, r_arc = http_req(base_url, "GET", f"/api/tool/buyers/learners/{learner_id}/archive", headers=hdr_buyer)
    assert c_arc == 200, f"Archive failed: {c_arc} {r_arc}"

    c_dash, r_dash = http_req(base_url, "GET", "/api/tool/ops/dashboard", headers=hdr_safety)
    assert c_dash == 200, f"Dashboard failed: {c_dash} {r_dash}"

    c_rep, r_rep = http_req(
        base_url,
        "POST",
        "/api/tool/compliance/reports/generate",
        {"frontend_refund_rule_version": "v1.0"},
        headers=hdr_safety,
    )
    assert c_rep == 200, f"Compliance report generate failed: {c_rep} {r_rep}"

    c_rexp, r_rexp = http_req(base_url, "GET", "/api/tool/compliance/reports/export?fmt=csv", headers=hdr_safety)
    assert c_rexp == 200 and "reportVersion" in r_rexp, f"Compliance export failed: {c_rexp}"
    print("[PASS] 6. M6/M8/M9/M10 H1 staff log + learner archive + ops dashboard + K4 report export")
    print(f"ALL E2E CHECKS PASSED against {base_url}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:18082")
    parser.add_argument("--bootstrap-staff", action="store_true")
    args = parser.parse_args()
    run_e2e(args.base_url, args.bootstrap_staff)


if __name__ == "__main__":
    main()
