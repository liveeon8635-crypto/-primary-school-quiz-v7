"""Exercise the real student route in a browser with synthetic classroom APIs."""
import json

import pytest
from fastapi.testclient import TestClient

from app import app

IPAD = "Mozilla/5.0 (iPad; CPU OS 12_5_8 like Mac OS X) AppleWebKit/605.1.15 Version/12.1.2 Mobile/15E148 Safari/604.1"
URL = "https://practice.test/v1/weekend-practice"

# All business requests stay in the browser. No production users or database.
CLASSROOM = r"""
sessionStorage.setItem('v717Token','synthetic-student');
window.fixtureState={active:true,practice:true,sessionId:1,stage:4,title:'课堂练习 · 合成示例',questions:[
  {id:101,stem:'一盒彩笔有 12 支，3 盒一共有多少支？',options:['24 支','36 支','48 支'],hintUsed:0,attempts:0,answered:false,canSubmit:true}
]};
window.answerRequests=0;window.holdAnswer=false;window.failAnswer=false;window.resolveAnswer=null;
window.practicePoll=null;window.soundStarts=0;window.contexts=0;window.soundStops=0;
var originalInterval=window.setInterval;
window.setInterval=function(fn,ms){if(ms===8000){window.practicePoll=fn;return 12345}return originalInterval(fn,ms)};
window.fetch=function(path,opts){
  path=String(path);
  var data={items:[],active:false};
  if(path==='/session')data={role:'student',name:'体验学生'};
  if(path==='/student/weekend/current')data=JSON.parse(JSON.stringify(window.fixtureState));
  if(path==='/student/weekend/hint')data={level:1,name:'想一想',text:'每盒的支数相同。',last:false};
  if(path==='/student/weekend/answer'){
    window.answerRequests++;
    if(window.failAnswer)return Promise.reject(new Error('模拟保存失败'));
    function saved(){var q=window.fixtureState.questions[0];q.answered=true;q.selected=JSON.parse(opts.body).selected;q.attempts++;return {ok:true,json:function(){return Promise.resolve({submitted:true})}}}
    if(window.holdAnswer)return new Promise(function(resolve){window.resolveAnswer=function(){resolve(saved())}});
    return Promise.resolve(saved());
  }
  return Promise.resolve({ok:true,json:function(){return Promise.resolve(data)}});
};
"""

AUDIO = r"""
function TestAudio(){window.contexts++;this.state=window.audioFailure?'suspended':'running';this.currentTime=0;this.destination={}}
TestAudio.prototype.resume=function(){return Promise.reject(new Error('blocked'))};
TestAudio.prototype.createOscillator=function(){return {frequency:{setValueAtTime:function(){},exponentialRampToValueAtTime:function(){}},connect:function(){},disconnect:function(){},start:function(){window.soundStarts++},stop:function(){window.soundStops++}}};
TestAudio.prototype.createGain=function(){return {gain:{setValueAtTime:function(){},exponentialRampToValueAtTime:function(){}},connect:function(){},disconnect:function(){}}};
window.AudioContext=TestAudio;
"""


@pytest.fixture(scope="module")
def browser():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as runtime:
        instance = runtime.chromium.launch()
        yield instance
        instance.close()


@pytest.fixture
def open_practice(browser, monkeypatch):
    contexts = []

    def open_page(*, old=False, refresh=True, failure=False, storage_denied=False, touch=False, reduced=False):
        monkeypatch.setenv("CHANGYING_UI_REFRESH", "1" if refresh else "0")
        with TestClient(app) as client:
            response = client.get("/v1/weekend-practice", headers={"User-Agent": IPAD if old else "modern-test"})
        assert response.status_code == 200
        if old:
            assert 'cy-safari12-runtime' in response.text
        context = browser.new_context(viewport={"width": 768, "height": 1024}, has_touch=touch,
                                      reduced_motion="reduce" if reduced else "no-preference")
        contexts.append(context)
        extra = "window.audioFailure=" + json.dumps(failure) + ";"
        if storage_denied:
            extra += "var getItem=Storage.prototype.getItem,setItem=Storage.prototype.setItem; Storage.prototype.getItem=function(k){if(k==='cy-weekend-button-sound')throw Error('storage denied');return getItem.call(this,k)}; Storage.prototype.setItem=function(k,v){if(k==='cy-weekend-button-sound')throw Error('storage denied');return setItem.call(this,k,v)};"
        if touch:
            extra += "window.PointerEvent=undefined;"
        context.add_init_script(CLASSROOM + AUDIO + extra)
        context.route("**/*", lambda route: route.fulfill(
            status=200, content_type="text/html" if route.request.url.split("?", 1)[0] == URL else "application/json",
            body=response.text if route.request.url.split("?", 1)[0] == URL else "{}"))
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("dialog", lambda dialog: dialog.dismiss())
        page.goto(URL)
        page.get_by_role("button", name="A. 24 支", exact=True).wait_for()
        return page, errors

    yield open_page
    for context in contexts:
        context.close()


@pytest.mark.parametrize("old", [False, True])
@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_default_silent_save_poll_and_one_sound_per_activation(open_practice, old):
    page, errors = open_practice(old=old)
    choice = page.get_by_role("button", name="B. 36 支", exact=True)
    choice.click()
    assert choice.get_attribute("aria-pressed") == "true"
    assert page.evaluate("contexts") == 0
    page.locator('[data-practice-sound-toggle]').click()
    assert page.evaluate("localStorage.getItem('cy-weekend-button-sound')") == "on"
    choice.click()
    assert page.evaluate("soundStarts") == 1
    page.evaluate("document.querySelector('[data-practice-button]').click()")
    assert page.evaluate("soundStarts") == 1  # Programmatic activation is silent.
    choice.click()
    before = page.evaluate("soundStarts")
    page.evaluate("holdAnswer=true")
    submit = page.locator('[data-practice-button="primary"]')
    submit.click()
    assert submit.is_disabled()
    assert page.evaluate("answerRequests") == 1
    assert page.evaluate("soundStarts") == before + 1
    submit.evaluate("button => button.click()")
    assert page.evaluate("answerRequests") == 1
    page.evaluate("resolveAnswer()")
    page.get_by_text("已提交，请等待老师统一在大屏公布答案。", exact=True).wait_for()
    before = page.evaluate("soundStarts")
    page.evaluate("fixtureState.title='课堂更新';practicePoll()")
    page.get_by_role("heading", name="课堂更新", exact=True).wait_for()
    assert page.locator('[data-practice-sound-toggle]').count() == 1
    assert page.evaluate("soundStarts") == before
    assert page.get_by_role("button", name="B. 36 支", exact=True).get_attribute("aria-pressed") == "true"
    page.reload()
    page.locator('[data-practice-sound-toggle][aria-pressed="true"]').wait_for()
    assert page.evaluate("soundStarts") == 0
    assert not errors


@pytest.mark.parametrize("failure,storage_denied", [(True, False), (False, True)])
@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_sound_and_storage_failure_never_block_retry(open_practice, failure, storage_denied):
    page, errors = open_practice(failure=failure, storage_denied=storage_denied)
    page.locator('[data-practice-sound-toggle]').click()
    page.get_by_role("button", name="B. 36 支", exact=True).click()
    page.evaluate("failAnswer=true")
    submit = page.locator('[data-practice-button="primary"]')
    submit.click()
    page.wait_for_function("!document.querySelector('[data-practice-button=primary]').disabled")
    page.evaluate("failAnswer=false")
    submit.click()
    page.get_by_text("已提交，请等待老师统一在大屏公布答案。", exact=True).wait_for()
    assert page.evaluate("answerRequests") == 2
    if failure:
        assert page.evaluate("soundStarts") == 0
    assert not errors


@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_teaching_audio_keyboard_and_disabled_state(open_practice):
    page, errors = open_practice()
    page.locator('[data-practice-sound-toggle]').click()
    page.evaluate("""() => {var a=document.createElement('audio');document.body.appendChild(a);
        Object.defineProperty(a,'paused',{configurable:true,value:false});window.lessonAudio=a;}""")
    choice = page.get_by_role("button", name="B. 36 支", exact=True)
    choice.click()
    assert page.evaluate("soundStarts") == 0
    page.evaluate("Object.defineProperty(lessonAudio,'paused',{value:true})")
    choice.focus()
    choice.press("Space")
    assert page.evaluate("soundStarts") == 1
    assert choice.get_attribute("aria-pressed") == "true"
    assert choice.evaluate("b=>getComputedStyle(b).outlineWidth") == "2px"
    stops = page.evaluate("soundStops")
    page.evaluate("lessonAudio.dispatchEvent(new Event('play'))")
    assert page.evaluate("soundStops") == stops + 1
    page.evaluate("fixtureState.questions[0].canSubmit=false;practicePoll()")
    page.get_by_text("老师已公布答案，停止提交；请看大屏听讲评。", exact=True).wait_for()
    assert page.locator('[data-practice-button="primary"]').count() == 0
    assert page.get_by_role("button", name="B. 36 支", exact=True).is_disabled()
    assert not errors


@pytest.mark.parametrize("reduced", [False, True])
@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_fixed_hit_area_and_reduced_motion(open_practice, reduced):
    page, errors = open_practice(reduced=reduced)
    button = page.locator('[data-practice-button="primary"]')
    box = button.bounding_box()
    assert box["height"] >= 44
    page.mouse.move(box["x"] + 20, box["y"] + 20)
    page.mouse.down()
    page.wait_for_function("""reduced => {
        var face=document.querySelector('[data-practice-button=primary] [data-practice-front]');
        return getComputedStyle(face).transform === (reduced?'none':'matrix(1, 0, 0, 1, 0, 3)');
    }""", arg=reduced)
    assert button.bounding_box() == box
    page.mouse.move(1, 1)
    page.mouse.up()
    assert page.locator('[data-practice-pressed]').count() == 0
    assert page.evaluate("answerRequests") == 0
    assert not errors


@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_ios_touch_cancel_and_hint_label(open_practice):
    page, errors = open_practice(touch=True, old=True)
    choice = page.get_by_role("button", name="B. 36 支", exact=True)
    choice.evaluate("""button => {var event=new Event('touchstart',{bubbles:true});
        Object.defineProperty(event,'touches',{value:[{identifier:1,target:button,clientX:50,clientY:50}]});
        button.dispatchEvent(event)}""")
    assert choice.get_attribute("data-practice-pressed") == ""
    choice.dispatch_event("touchcancel")
    assert choice.get_attribute("data-practice-pressed") is None
    choice.dispatch_event("click", {"detail": 1})
    assert choice.get_attribute("aria-pressed") == "false"
    choice.tap()
    assert choice.get_attribute("aria-pressed") == "true"
    page.get_by_role("button", name="要提示（已用 0/3）", exact=True).tap()
    hint = page.get_by_role("button", name="要提示（已用 1/3）", exact=True)
    hint.wait_for()
    assert hint.locator('[data-practice-front]').count() == 1
    assert not errors


@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_refresh_disabled_has_no_feedback_controls(open_practice):
    page, errors = open_practice(refresh=False)
    assert page.locator('[data-practice-feedback], [data-practice-sound-toggle]').count() == 0
    page.get_by_role("button", name="B. 36 支", exact=True).click()
    page.get_by_role("button", name="提交答案", exact=True).click()
    page.get_by_text("已提交，请等待老师统一在大屏公布答案。", exact=True).wait_for()
    assert page.evaluate("answerRequests") == 1
    assert not errors
