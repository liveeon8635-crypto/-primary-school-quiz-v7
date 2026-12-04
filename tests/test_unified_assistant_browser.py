"""Real Chromium interactions with application-rendered HTML and isolated API fixtures.

Network fixtures deliberately delay responses and ignore abort to exercise ownership,
not merely AbortController. Server authorization is covered separately.
"""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
playwright = pytest.importorskip('playwright.sync_api', reason='local Chromium acceptance requires Playwright')
sync_playwright, expect = playwright.sync_playwright, playwright.expect

from app import app


@pytest.fixture
def browser_page():
    client = TestClient(app)
    pending, calls, errors = [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.set_default_timeout(8000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script("""
          localStorage.setItem('v717Token','fixture-A');
          localStorage.setItem('v717User',JSON.stringify({id:101,role:'student',name:'测试学生A'}));
          window.state={childID:201,classID:301,courseID:401};
          const originalFetch=window.fetch;
          window.fetch=(url,options)=>{if(String(url).includes('/product-assistant/query')){
            options={...options};delete options.signal;
          }return originalFetch(url,options)};
        """)

        def route(request_route):
            request = request_route.request
            path = request.url.split('http://assistant.test', 1)[-1]
            calls.append(path)
            if 'freeman' in request.url:
                request_route.abort(); return
            if path == '/v1/product-assistant/query':
                pending.append((request_route, request.post_data_json)); return
            if path == '/v1/product-feedback/mine':
                request_route.fulfill(json={"ok": True,"records":[{"id":1,"canConfirm":True,"message":"测试反馈"}],"rewardSummary":{}}); return
            if path == '/session':
                request_route.fulfill(json={"role":"student","userID":101,"name":"测试学生A","grade":3}); return
            if path.startswith('/student/') or path.startswith('/teacher/') or path.startswith('/parent/'):
                request_route.fulfill(json={"items":[],"domains":[],"modules":[],"nodes":[],"sprints":[],"ok":True}); return
            response = client.get(path)
            request_route.fulfill(status=response.status_code, body=response.content,
                                  content_type=response.headers.get('content-type','text/plain'))

        page.route('**/*', route)
        page.goto('http://assistant.test/v1/math-star-map')
        page.wait_for_function('Boolean(window.ChangyingAssistant)')
        # Identity fixture is explicit; business HTML and assistant code are real.
        page.evaluate("""() => {let chip=document.getElementById('identityChip');
          if(!chip){chip=document.createElement('span');chip.id='identityChip';document.body.prepend(chip)}
          chip.textContent='测试学生A · 学生';window.ChangyingAssistant.invalidate()}""")
        yield page, pending, calls, errors
        browser.close()


@pytest.mark.parametrize('role,label', [('student','学生'),('teacher','教师'),('parent','家长')])
def test_roles_open_same_panel_without_feedback_or_freeman(browser_page, role, label):
    page, pending, calls, errors = browser_page
    page.evaluate("""([role,label])=>{localStorage.setItem('v717User',JSON.stringify({id:101,role}));
      document.getElementById('identityChip').textContent='测试账号 · '+label;
      window.ChangyingAssistant.invalidate()}""", [role,label])
    page.locator('#cy-product-assistant-fab').click()
    expect(page.locator('#cy-product-assistant-panel')).to_be_visible()
    assert page.locator('#cy-product-assistant-fab').count() == 1
    assert page.locator('#cy-product-assistant-panel').count() == 1
    if role == 'student':
        folder = Path('artifacts/p1a')
        folder.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(folder / 'after-fixture-mobile.png'), full_page=True)
    page.locator('#cy-pa-input').fill('这个页面怎么用？')
    page.locator('#cy-pa-send').click()
    page.wait_for_function("document.getElementById('cy-pa-send').disabled")
    assert pending
    route, payload = pending.pop()
    assert payload['page'].startswith('/v1/math-star-map')
    route.fulfill(json={'ok':True,'reply':'当前页面的真实路由响应测试','cards':[],'context':{'capability':'navigation'}})
    expect(page.locator('#cy-pa-chat')).to_contain_text('真实路由响应测试')
    page.locator('#cy-pa-collapse').click()
    page.evaluate('window.ChangyingAssistant.open()')
    page.evaluate('window.ChangyingAssistant.close()')
    assert not [c for c in calls if 'product-feedback' in c or 'freeman' in c]
    assert not errors


@pytest.mark.parametrize('change', ['account','question','child','course','class','page'])
def test_late_response_is_discarded_after_scope_change(browser_page, change):
    page, pending, calls, errors = browser_page
    page.evaluate("""()=>{const root=document.getElementById('page')||document.body;
      const card=document.createElement('div');card.className='ma-q-card';
      card.innerHTML='<p class="ma-q-stem">题目A</p><button class="ma-opt">选项A</button>';
      root.appendChild(card)}""")
    page.wait_for_function("document.documentElement.classList.contains('cy-pa-quiz-busy')")
    page.evaluate('window.ChangyingAssistant.open()')
    page.locator('#cy-pa-input').fill('请提示当前题目的第一步')
    page.locator('#cy-pa-send').click()
    page.wait_for_function("document.getElementById('cy-pa-send').disabled")
    assert pending
    route, payload = pending.pop()
    assert payload['active_question_text'] == '题目A'
    changes = {
      'account': "localStorage.removeItem('v717Token');window.ChangyingAssistant.invalidate();localStorage.setItem('v717Token','fixture-B');localStorage.setItem('v717User',JSON.stringify({id:102,role:'student'}));document.getElementById('identityChip').textContent='测试学生B · 学生'",
      'question': "document.querySelector('.ma-q-stem').textContent='题目B'",
      'child': 'state.childID=202',
      'course': 'state.courseID=402',
      'class': 'state.classID=302',
      'page': "history.pushState({},'', '/v1/math-star-map?module=next')",
    }
    page.evaluate('()=>{'+changes[change]+';window.ChangyingAssistant.invalidate()}')
    route.fulfill(json={'ok':True,'reply':'旧范围秘密内容','cards':[]})
    page.wait_for_timeout(500)
    page.evaluate('window.ChangyingAssistant.open()')
    expect(page.locator('#cy-pa-chat')).not_to_contain_text('旧范围秘密内容')
    expect(page.locator('#cy-pa-send')).to_be_enabled()
    assert not [c for c in calls if 'product-feedback' in c or 'freeman' in c]


def test_explicit_feedback_retains_pending_acceptance_notice(browser_page):
    page, pending, calls, errors = browser_page
    page.evaluate('window.ChangyingAssistant.open()')
    assert not [c for c in calls if 'product-feedback' in c]
    page.locator('#cy-pa-feedback-menu-button').click()
    expect(page.locator('#cy-pa-feedback-dropdown-records')).to_contain_text('测试反馈')
    page.locator('#cy-pa-collapse').click()
    expect(page.locator('#cy-pa-processed-notice')).to_be_visible()
    expect(page.locator('#cy-pa-processed-notice')).to_contain_text('反馈待验收')
    assert calls.count('/v1/product-feedback/mine') == 1


def test_page_shortcut_uses_public_context_and_mobile_layout(browser_page):
    page, pending, calls, errors = browser_page
    # The actual shared arena helper is mounted by the page's runtime function.
    page.evaluate("""()=>{const root=document.getElementById('page')||document.body;
      root.appendChild(maOverviewHelper('已有学习建议','长缨助手'))}""")
    shortcut=page.locator('[data-cy-assistant-open]').last
    shortcut.click()
    expect(page.locator('#cy-product-assistant-panel')).to_be_visible()
    expect(page.locator('#cy-pa-input')).to_have_value('结合当前页面，下一步建议先练什么？')
    page.locator('#cy-pa-send').click()
    page.wait_for_function("document.getElementById('cy-pa-send').disabled")
    route,payload=pending.pop()
    assert payload['class_id']=='301' and payload['course_id']=='401'
    route.fulfill(json={'ok':True,'reply':'先选择当前模块，再开始练习。','context':{'capability':'navigation'}})
    expect(page.locator('#cy-pa-chat')).to_contain_text('先选择当前模块')
    box=page.locator('#cy-product-assistant-panel').bounding_box()
    assert box and box['x']>=0 and box['x']+box['width']<=391
    page.locator('#cy-pa-input').focus()
    page.set_viewport_size({'width':390,'height':520})
    expect(page.locator('#cy-pa-input')).to_be_in_viewport()
    folder=Path('artifacts/p1a');folder.mkdir(parents=True,exist_ok=True)
    page.screenshot(path=str(folder/'after-mobile.png'),full_page=True)
    assert not [c for c in calls if 'product-feedback' in c or 'freeman' in c]
