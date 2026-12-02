"""Tests for CY-BOARD-2026-001 Tranche 1 P0 compliance fixes."""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
import subprocess
import sys

from changying.services.content_safety import assert_safe_text, check_text_safety


def test_prelaunch_compliance_gate_passes():
    root = Path(__file__).resolve().parent.parent
    proc = subprocess.run(
        [sys.executable, str(root / "scripts" / "prelaunch_compliance_gate.py")],
        cwd=str(root),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "PASSED" in proc.stdout


def test_content_safety_local_filter():
    assert check_text_safety("小学五年级小数乘法练习")["safe"] is True
    bad_severe = check_text_safety("包含暴力血腥内容")
    assert bad_severe["safe"] is False and bad_severe["severity"] == "blocked"
    bad_ad = check_text_safety("基础版永久免费，百分百提分", check_ad_law=True)
    assert bad_ad["safe"] is False and bad_ad["severity"] == "ad_warning"
    try:
        assert_safe_text("周末补课押题保分", field_label="宣传标语", check_ad_law=True)
        raise AssertionError("should have raised ValueError")
    except ValueError as exc:
        assert "宣传标语" in str(exc)


def test_ai_guard_outermost_order(tmp_path):
    root = Path(__file__).resolve().parent.parent
    env = {
        **__import__("os").environ,
        "DATABASE_URL": f"sqlite:///{tmp_path / 'guard.sqlite3'}",
        "PYTHONPATH": str(root),
    }
    proc = subprocess.run(
        [sys.executable, "-c", "import app, app_v924 as impl; assert impl._ai_call.__name__ == 'guarded_ai_call', impl._ai_call.__name__; print('GUARD_OK')"],
        cwd=str(root),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0 and "GUARD_OK" in proc.stdout, proc.stdout + proc.stderr


def test_tranche1_runtime_routes_and_ai_guard_order(tmp_path):
    from tests import test_homework_solve as helpers

    script = r'''
with TestClient(app) as client:
    # 1. GET /login 不再返回 405，而是 302 重定向至 /v1
    r_login = client.get("/login", follow_redirects=False)
    assert r_login.status_code == 302 and r_login.headers.get("location") == "/v1"

    # 3. /public/compliance-meta 包含运营主体与联系字段
    meta = client.get("/public/compliance-meta").json()
    assert "operatorName" in meta and "supportContact" in meta and "businessLicenseUrl" in meta

    # 4. /welcome 不含“永久免费”且包含明码标价与 AI 标识
    wel = client.get("/welcome").text
    assert "永久免费" not in wel
    assert "AI 生成合成" in wel
    assert "¥39 / ¥99 / ¥299" in wel

    # 5. 学生端 /student/brand-profile 禁止展示商业招生二维码与标语
    sh = {"Authorization": "Bearer " + login_and_change(client, "student1", "123456", "Student1234")}
    bp = client.get("/student/brand-profile", headers=sh).json()
    assert bp["disabledForStudent"] is True and bp["qrImageDataUrl"] == "" and bp["slogan"] == ""

    # 6. 教师端 /teacher/brand-profile 拦截广告法违禁词
    th = {"Authorization": "Bearer " + login_and_change(client, "teacher1", "123456", "Teacher1234")}
    bad_bp = client.put("/teacher/brand-profile", headers=th, json={"brand_name": "测试机构", "slogan": "永久免费保分押题"})
    assert bad_bp.status_code == 400

    # 7. Sprint 0.5: /v1 页面移除 8 班截断与家长端“不会”焦虑标签
    v1_html = client.get("/v1").text
    assert "classes.slice(0,8)" not in v1_html
    assert "待积累数据" in v1_html
    assert "当前为 V1 展示规则，尚未作为智能诊断结论" not in v1_html

    # 8. Sprint 0.5: 全班学情报告批处理路由就绪
    bp_resp = client.post("/teacher/weekend/reports/batch-publish", headers=th, json={"sessionIds": [999999]})
    assert bp_resp.status_code == 400

    # 9. Tranche 1 收口: SSR 亮照备案页脚与协议 SLA 补全
    assert 'id="cy-compliance-footer"' in wel
    legal_cp = client.get("/legal/children-privacy").text
    assert "未配置" not in legal_cp and "15 个工作日" in legal_cp

    # 10. Tranche 1 收口: 学生端去实名排行榜 + 题目机审拦截
    lb_stu = client.get("/leaderboard", headers=sh).json()
    assert lb_stu == []
    bad_q = client.post("/questions", headers=th, json={"grade": 3, "subject": "数学", "textbook": "人教版", "semester": "上册", "unit": "U1", "knowledge": "加法", "text": "包含暴力血腥内容的测试题", "options": ["A", "B"], "correct_index": 0})
    assert bad_q.status_code == 400

    # 11. Sprint 1: /welcome 演示沙箱入口 + 错因过滤参数 + 知识对战去惩罚化
    assert "3 分钟免注册演示沙箱" in wel
    wq = client.get("/student/wrong-questions?reason=粗心", headers=sh).json()
    assert wq["reason"] == "粗心"

    # 12. Sprint 2: 机构分级留资 + 版权避风港声明
    assert "copyrightSafeHarbor" in meta
    assert "cyLeadForm" in wel
    lead_ok = client.post("/public/leads", json={"orgName": "明德晚托中心", "contact": "13800000000", "tier": "studio"})
    assert lead_ok.status_code == 200 and lead_ok.json()["ok"] is True

print("TRANCHE1_OK")
'''
    out = helpers.run_isolated(tmp_path, helpers.COMMON + script)
    assert "TRANCHE1_OK" in out
