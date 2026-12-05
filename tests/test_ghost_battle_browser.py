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
