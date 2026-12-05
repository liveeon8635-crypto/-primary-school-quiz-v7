"""Browser checks use rendered battle HTML, no live student data."""
import pytest

playwright = pytest.importorskip("playwright.sync_api")
from changying.web.battle_pages import battle_page_html


def test_ghost_resume_cancel_retry_and_forfeit():
    replies=[]
    active={"matchID":12,"roundCount":20,"roundIndex":0,"matchSeconds":100,
            "questionSeconds":20,"secondsRemaining":20,"forfeitLossCap":10,
            "question":{"subject":"数学","text":"1+1=?","options":["1","2"]}}
    with playwright.sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(viewport={"width":390,"height":844})
        page.add_init_script("localStorage.setItem('v717Token','synthetic-test-token')")
        def route(r):
            url=r.request.url
            if url.endswith("/v1/knowledge-battle"):
                r.fulfill(content_type="text/html; charset=utf-8",body=battle_page_html())
            elif url.endswith("/student/battle/status"):
                r.fulfill(json={"grade":5,"usedToday":1,"remainingToday":4,"dailyLimit":5,
                                "supported":True,"trophies":105,"tier":{"minTrophies":100},"activeMatch":active})
            elif url.endswith("/student/battle/12/finish"):
                replies.append(r.request.post_data_json)
                if len(replies)==1:
                    r.fulfill(status=503,json={"detail":"temporary error"})
                else:
                    r.fulfill(json={"status":"finished","result":"loss","reason":"forfeit",
                                    "pointsAwarded":0,"trophyDelta":-5,"newTrophies":100})
            else:
                r.fulfill(status=404,body="")
        page.route("**/*",route)
        page.goto("http://battle.test/v1/knowledge-battle")
        expect=playwright.expect
        expect(page.locator("#ghostResume")).to_be_visible()
        expect(page.locator("#gamebox")).to_be_hidden()
        page.locator("#ghostResumeQuit").click()
        expect(page.locator("#ghostQuitText")).to_contain_text("扣 5 杯")
        page.locator("#ghostQuitCancel").click()
        assert not replies
        page.locator("#ghostContinue").click()
        expect(page.locator("#gamebox")).to_be_visible()
        page.locator("#ghostQuit").click()
        page.locator("#ghostQuitConfirm").click()
        expect(page.locator("#ghostQuitText")).to_contain_text("可重试")
        page.locator("#ghostQuitConfirm").click()
        expect(page.locator("#resultTitle")).to_have_text("已认输退出")
        assert replies==[{"forfeit":True},{"forfeit":True}]
        browser.close()

def test_ghost_study_allows_typing_early_but_does_not_submit_or_discard_draft():
    answers=[]
    active={"matchID":23,"roundCount":35,"roundIndex":0,"matchSeconds":100,
            "minimumWaitMs":800,"answerWindowMs":30000,
            "question":{"subject":"数学","text":"写出 0.5 的等值分数","options":[],"questionType":"fill_blank"}}
    with playwright.sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(viewport={"width":390,"height":844})
        page.clock.install()
        page.add_init_script("localStorage.setItem('v717Token','synthetic-test-token')")
        def route(r):
            url=r.request.url
            if url.endswith("/v1/knowledge-battle"):
                r.fulfill(content_type="text/html; charset=utf-8",body=battle_page_html())
            elif url.endswith("/student/battle/status"):
                r.fulfill(json={"grade":5,"usedToday":0,"remainingToday":5,"dailyLimit":5,"supported":True})
            elif url.endswith("/student/battle/start"):
                assert r.request.post_data_json["study_mix"] is True
                r.fulfill(json=active)
            elif url.endswith("/student/battle/23/answer"):
                answers.append(r.request.post_data_json)
                if len(answers)==1:
                    r.fulfill(json={"tooEarly":True,"retryAfterMs":400,"roundIndex":0})
                else:
                    r.fulfill(json={"needsTarget":True,"targetSeconds":5})
            else:
                r.fulfill(status=404,body="")
        page.route("**/*",route)
        page.goto("http://battle.test/v1/knowledge-battle")
        page.locator("#start").click()
        expect=playwright.expect
        field=page.get_by_role("textbox",name="简答填空")
        expect(field).to_be_visible()
        field.fill("1/2")
        expect(page.locator("#submit")).to_be_disabled()
        assert not answers
        page.clock.run_for(1000)
        page.locator("#submit").click()
        expect(page.locator("#submit")).to_be_disabled()
        expect(field).to_have_value("1/2")
        page.clock.run_for(650)
        page.locator("#submit").click()
        expect(page.locator("#targetArea")).to_be_visible()
        assert len(answers)==2 and all(a["answer_text"]=="1/2" and a["selected_index"] is None for a in answers)
        assert answers[0]["idempotency_key"]==answers[1]["idempotency_key"]
        browser.close()


@pytest.mark.parametrize(("kind", "wait_ms"), [
    ("single_choice", 3000), ("true_false", 2000), ("fill_blank", 5000), ("legacy", None),
])
def test_ghost_submit_explains_unavailable_and_restores_primary_action(kind, wait_ms):
    answers = []
    active = {"matchID": 42, "roundCount": 12, "roundIndex": 0, "matchSeconds": 100,
              "questionSeconds": 20, "secondsRemaining": 20,
              "question": {"subject": "数学", "text": "测试题", "options": ["一", "二"]}}
    if wait_ms is not None:
        active.update(minimumWaitMs=wait_ms, answerWindowMs=20000)
        active["question"]["questionType"] = kind
    if kind == "fill_blank":
        active["question"]["options"] = []
    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.clock.install()
        page.add_init_script("localStorage.setItem('v717Token','synthetic-test-token')")

        def route(r):
            url = r.request.url
            if url.endswith("/v1/knowledge-battle"):
                r.fulfill(content_type="text/html; charset=utf-8", body=battle_page_html())
            elif url.endswith("/student/battle/status"):
                r.fulfill(json={"grade": 5, "usedToday": 0, "remainingToday": 5,
                                "dailyLimit": 5, "supported": True})
            elif url.endswith("/student/battle/start"):
                r.fulfill(json=active)
            elif url.endswith("/student/battle/42/answer"):
                answers.append(r.request.post_data_json)
                r.fulfill(json={"needsTarget": True, "targetSeconds": 5})
            else:
                r.fulfill(status=404, body="")

        page.route("**/*", route)
        page.goto("http://battle.test/v1/knowledge-battle")
        page.locator("#start").click()
        expect = playwright.expect
        submit = page.locator("#submit")
        field = page.locator("#ghostAnswerText")
        first = page.locator(".option").first
        prompt = "请先填写答案" if kind == "fill_blank" else "请先选择答案"
        expect(submit).to_be_disabled()
        expect(submit).to_have_text(prompt)
        expect(submit).to_have_css("opacity", "1")
        expect(submit).to_have_css("background-color", "rgb(233, 239, 255)")

        if kind == "fill_blank":
            field.fill("   ")
            expect(submit).to_have_text(prompt)
            field.fill("1/2")
        else:
            first.click()
            expect(first).to_have_class("option selected")

        if wait_ms is not None:
            expect(submit).to_have_text(f"{wait_ms//1000} 秒后可提交")
            expect(submit).to_be_disabled()
            assert not answers
            page.clock.run_for(wait_ms + 150)
        expect(submit).to_have_text("提交答案")
        expect(submit).to_be_enabled()
        assert "linear-gradient" in submit.evaluate("el => getComputedStyle(el).backgroundImage")
        if kind == "fill_blank":
            field.fill("")
            expect(submit).to_have_text(prompt)
            expect(submit).to_be_disabled()
            field.fill("1/2")
        submit.click()
        expect(submit).to_have_text("选择目标出招")
        expect(submit).to_be_disabled()
        if kind != "fill_blank":
            page.locator(".option").nth(1).click()
            expect(first).to_have_class("option selected")
            expect(submit).to_be_disabled()
        assert len(answers) == 1
        if kind == "fill_blank":
            assert answers[0]["answer_text"] == "1/2"
        else:
            assert answers[0]["selected_index"] == 0
        browser.close()


@pytest.mark.parametrize("state", ["ready", "daily_limit", "resume", "curfew"])
def test_ghost_start_button_keeps_readable_style_under_production_theme(state):
    active = {"matchID": 42, "roundCount": 12, "roundIndex": 0, "matchSeconds": 100,
              "questionSeconds": 20, "secondsRemaining": 20,
              "question": {"subject": "数学", "text": "测试题", "options": ["一", "二"]}}
    status = {"grade": 5, "usedToday": 0, "remainingToday": 5,
              "dailyLimit": 5, "supported": True}
    if state == "daily_limit":
        status.update(usedToday=5, remainingToday=0)
    elif state == "resume":
        status["activeMatch"] = active
    elif state == "curfew":
        status["curfew"] = {"active": True, "message": "夜间休息保护中"}
    starts = []
    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page.add_init_script("localStorage.setItem('v717Token','synthetic-test-token')")

        def route(r):
            url = r.request.url
            if url.endswith("/v1/knowledge-battle"):
                r.fulfill(content_type="text/html; charset=utf-8", body=battle_page_html())
            elif url.endswith("/student/battle/status"):
                r.fulfill(json=status)
            elif url.endswith("/student/battle/start"):
                starts.append(r.request.post_data_json)
                r.fulfill(json=active)
            else:
                r.fulfill(status=404, body="")

        page.route("**/*", route)
        page.goto("http://battle.test/v1/knowledge-battle")
        expect = playwright.expect
        start = page.locator("#start")
        # Ensure this is the real server-rendered theme that used to override the button.
        assert "--cy-tactile-hi" in page.locator("#cy-mythology-ui-css").text_content()
        if state == "ready":
            expect(start).to_have_text("开始对战")
            expect(start).to_be_enabled()
            expect(start).to_have_css("background-color", "rgb(65, 104, 220)")
            assert "rgb(118, 88, 216)" in start.evaluate("el => getComputedStyle(el).backgroundImage")
            start.click()
            expect(page.locator("#gamebox")).to_be_visible()
            page.locator(".option").first.click()
            submit = page.locator("#submit")
            expect(submit).to_be_enabled()
            expect(submit).to_have_css("background-color", "rgb(65, 104, 220)")
            assert "rgb(118, 88, 216)" in submit.evaluate("el => getComputedStyle(el).backgroundImage")
            assert len(starts) == 1
        else:
            if state == "daily_limit":
                expect(start).to_have_text("今日场次已用完")
            elif state == "resume":
                expect(page.locator("#ghostContinue")).to_be_visible()
            else:
                expect(start).to_contain_text("夜间休息保护中")
            expect(start).to_be_disabled()
            expect(start).to_have_css("opacity", "1")
            expect(start).to_have_css("background-color", "rgb(233, 239, 255)")
            expect(start).to_have_css("color", "rgb(36, 69, 157)")
            assert not starts
        browser.close()
