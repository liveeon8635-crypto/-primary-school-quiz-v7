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
