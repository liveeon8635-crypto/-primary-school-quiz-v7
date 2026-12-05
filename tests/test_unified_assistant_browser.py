"""Real Chromium interactions with application-rendered HTML and isolated API fixtures.

Network fixtures deliberately delay responses and ignore abort to exercise ownership,
not merely AbortController. Server authorization is covered separately.
"""
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
playwright = pytest.importorskip('playwright.sync_api', reason='local Chromium acceptance requires Playwright')
sync_playwright, expect = playwright.sync_playwright, playwright.expect

from app import app


@pytest.fixture
def browser_page(monkeypatch, request):
    import app_v924 as legacy
    from tests.test_guardian_ai_consent import _setup_personal_family, COMMERCIAL_KEY
    monkeypatch.setattr(legacy, 'COMMERCIAL_ADMIN_KEY', COMMERCIAL_KEY)
    client = TestClient(app)
    client.__enter__()
    request.addfinalizer(lambda: client.__exit__(None, None, None))
    family = _setup_personal_family(client)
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
                response = client.get(path, headers=family[2])
                request_route.fulfill(status=response.status_code, body=response.content,
                                      content_type=response.headers.get('content-type','application/json')); return
            response = client.get(path)
            request_route.fulfill(status=response.status_code, body=response.content,
                                  content_type=response.headers.get('content-type','text/plain'))

        page.route('**/*', route)
        page.goto('http://assistant.test/v1/math-star-map')
        page.wait_for_function('Boolean(window.ChangyingAssistant)')
        expect(page.locator('.ma-helper-inline')).to_be_visible()
        page.wait_for_timeout(500)
        # Identity fixture is explicit; business HTML and assistant code are real.
        page.evaluate("""() => {let chip=document.getElementById('identityChip');
          if(!chip){chip=document.createElement('span');chip.id='identityChip';document.body.prepend(chip)}
          chip.textContent='测试学生A · 学生';window.ChangyingAssistant.invalidate()}""")
        yield page, pending, calls, errors
        browser.close()


@pytest.mark.parametrize('role,label', [('student','学生'),('teacher','教师'),('parent','家长')])
def test_roles_open_same_panel_without_feedback_or_freeman(browser_page, role, label):
    page, pending, calls, errors = browser_page
    page.evaluate("""([role,label])=>{localStorage.setItem('v717User',JSON.stringify({id:101,role,name:'测试账号'}));
      window.__CY_ARENA_USER__={userID:101,role,name:'测试账号'};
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
      card.appendChild(maBuildStemRow({text:'题目A',options:['选项A']},{}));
      card.appendChild(el('button',{class:'ma-opt picked',text:'选项A'}));
      root.appendChild(card)}""")
    page.wait_for_function("document.documentElement.classList.contains('cy-pa-quiz-busy')")
    page.evaluate('window.ChangyingAssistant.open()')
    page.locator('#cy-pa-input').fill('请提示当前题目的第一步')
    page.locator('#cy-pa-send').click()
    page.wait_for_function("document.getElementById('cy-pa-send').disabled")
    assert pending
    route, payload = pending.pop()
    assert payload['active_question_text'] == '题目A'
    assert payload['active_question_response'] == '选项A'
    changes = {
      'account': "localStorage.removeItem('v717Token');window.ChangyingAssistant.invalidate();localStorage.setItem('v717Token','fixture-B');localStorage.setItem('v717User',JSON.stringify({id:102,role:'student'}));document.getElementById('identityChip').textContent='测试学生B · 学生'",
      'question': "document.querySelector('.ma-q-text').textContent='题目B'",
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
    # Use the shortcut mounted by the real map loading flow.
    shortcut=page.locator('[data-cy-assistant-open]').first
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


@pytest.mark.parametrize('tab', ['ask', 'feedback', 'feedback-records'])
def test_explicit_url_tab_stays_open_after_initial_scope(browser_page, tab):
    page, pending, calls, errors = browser_page
    page.goto('http://assistant.test/v1/math-star-map?tab=' + tab)
    expect(page.locator('#cy-product-assistant-panel')).to_be_visible()
    page.wait_for_timeout(700)
    expect(page.locator('#cy-product-assistant-panel')).to_be_visible()
    target = 'records' if tab == 'feedback-records' else tab
    expect(page.locator('#cy-pa-' + target)).to_be_visible()
    if tab != 'feedback-records':
        assert not [c for c in calls if 'product-feedback' in c]
    assert not errors


def test_scope_reset_returns_records_to_ask_without_refetch(browser_page):
    page, pending, calls, errors = browser_page
    page.evaluate('window.ChangyingAssistant.open()')
    page.locator('#cy-pa-feedback-menu-button').click()
    page.locator('[data-pa-tab="records"]').click()
    expect(page.locator('#cy-pa-history')).to_contain_text('测试反馈')
    count = calls.count('/v1/product-feedback/mine')
    page.evaluate('state.childID=202;window.ChangyingAssistant.invalidate()')
    page.locator('#cy-product-assistant-fab').click()
    expect(page.locator('#cy-pa-ask')).to_be_visible()
    expect(page.locator('#cy-pa-history')).to_be_empty()
    assert calls.count('/v1/product-feedback/mine') == count


def test_feedback_attachment_is_not_sent_under_switched_account(browser_page):
    page, pending, calls, errors = browser_page
    page.evaluate('window.ChangyingAssistant.open()')
    page.locator('#cy-pa-feedback-menu-button').click()
    page.locator('[data-pa-tab="feedback"]').click()
    page.locator('#cy-pa-feedback-text').fill('本地隔离反馈草稿，不应发送')
    page.evaluate("""() => {
      window.delayedFileReads=[];
      window.FileReader=class {
        readAsDataURL(){window.delayedFileReads.push(()=>{
          this.result='data:image/png;base64,dGVzdA==';this.onload();
        })}
      };
    }""")
    page.locator('#cy-pa-feedback-file').set_input_files({
        'name':'fixture.png','mimeType':'image/png','buffer':b'test'})
    page.locator('#cy-pa-submit-feedback').click()
    page.wait_for_function('window.delayedFileReads.length === 1')
    page.evaluate("""()=>{localStorage.setItem('v717Token','fixture-B');
      localStorage.setItem('v717User',JSON.stringify({id:102,role:'student'}));
      window.ChangyingAssistant.invalidate();window.delayedFileReads[0]()}""")
    page.wait_for_timeout(300)
    assert '/v1/product-feedback' not in calls
    expect(page.locator('#cy-pa-feedback-text')).to_have_value('')
    expect(page.locator('#cy-pa-submit-feedback')).to_be_enabled()


def test_placeholder_identity_does_not_consume_initial_url_tab(browser_page):
    page, pending, calls, errors = browser_page
    page.goto('http://assistant.test/v1/math-star-map?tab=ask')
    page.evaluate("""()=>{let chip=document.getElementById('identityChip');
      if(!chip){chip=document.createElement('span');chip.id='identityChip';document.querySelector('header').appendChild(chip)}
      chip.textContent='检查登录状态';window.ChangyingAssistant.invalidate();
      if(!document.getElementById('cy-product-assistant-panel').hidden)throw new Error('placeholder consumed URL intent');
      chip.textContent='测试学生A · 学生';window.ChangyingAssistant.invalidate()}""")
    expect(page.locator('#cy-product-assistant-panel')).to_be_visible()
    assert not [c for c in calls if 'product-feedback' in c]


def test_feedback_completion_is_independent_of_question_channel(browser_page):
    page, pending, calls, errors = browser_page
    page.route('**/v1/product-feedback', lambda route: route.fulfill(json={'ok':True,'freemanSynced':False}))
    page.evaluate('window.ChangyingAssistant.open()')
    page.locator('#cy-pa-feedback-menu-button').click()
    page.locator('[data-pa-tab="feedback"]').click()
    page.locator('#cy-pa-feedback-text').fill('隔离 fixture 反馈')
    page.locator('#cy-pa-submit-feedback').click()
    expect(page.locator('#cy-pa-submit-feedback')).to_contain_text('反馈已收到')
    page.locator('[data-pa-tab="ask"]').click()
    page.locator('#cy-pa-input').fill('这个页面怎么用？')
    page.locator('#cy-pa-send').click()
    page.wait_for_function("document.getElementById('cy-pa-send').disabled")
    page.wait_for_timeout(2300)
    expect(page.locator('#cy-pa-submit-feedback')).to_be_enabled()
    route, payload = pending.pop()
    route.fulfill(json={'ok':True,'reply':'本地 fixture 响应'})


@pytest.mark.parametrize('kind', ['menu', 'records'])
def test_late_feedback_read_is_discarded_on_scope_reset(browser_page, kind):
    page, pending, calls, errors = browser_page
    reads=[]
    page.route('**/v1/product-feedback/mine', lambda route: reads.append(route))
    page.evaluate('window.ChangyingAssistant.open()')
    page.locator('#cy-pa-feedback-menu-button').click()
    if kind == 'records':
        page.locator('[data-pa-tab="records"]').click()
    page.wait_for_timeout(100)
    assert reads
    page.evaluate('state.childID=202;window.ChangyingAssistant.invalidate()')
    for route in reads:
        route.fulfill(json={'ok':True,'records':[{'id':1,'canConfirm':True,'message':'旧范围反馈内容'}]})
    page.wait_for_timeout(200)
    expect(page.locator('#cy-pa-history')).not_to_contain_text('旧范围反馈内容')
    expect(page.locator('#cy-pa-feedback-dropdown-records')).not_to_contain_text('旧范围反馈内容')
    expect(page.locator('#cy-pa-processed-notice')).to_be_hidden()


@pytest.mark.parametrize('surface', ['menu', 'records', 'center'])
def test_feedback_content_is_text_and_actions_remain_wired(browser_page, surface):
    page, pending, calls, errors = browser_page
    unsafe = '<img src=x onerror="window.feedbackInjected=true">'
    record = {'id': 81, 'canConfirm': True, 'canFollowUp': True,
              'message': unsafe, 'category': unsafe, 'receipt': unsafe,
              'submittedBy': unsafe, 'createdAt': unsafe,
              'followUps': [{'message': unsafe, 'at': unsafe}]}
    writes = []
    page.route('**/v1/product-feedback/mine', lambda route: route.fulfill(
        json={'ok': True, 'records': [record], 'rewardSummary': {}}))

    def record_write(route):
        writes.append((route.request.url, route.request.post_data_json))
        route.fulfill(json={'ok': True})

    page.route('**/v1/product-feedback/mine/81/follow-up', record_write)
    if surface == 'center':
        page.evaluate('window.ChangyingFeedbackCenter.open()')
        host = page.locator('#cy-fc-body')
    else:
        page.evaluate('window.ChangyingAssistant.open()')
        page.locator('#cy-pa-feedback-menu-button').click()
        if surface == 'records':
            page.locator('[data-pa-tab="records"]').click()
        host = page.locator('#cy-pa-history' if surface == 'records'
                            else '#cy-pa-feedback-dropdown-records')
    expect(host).to_contain_text(unsafe)
    assert host.locator('img, script').count() == 0
    assert page.evaluate('Boolean(window.feedbackInjected)') is False
    if surface == 'center':
        expect(host.locator('[data-cy-fc-ack="81"]')).to_be_visible()
        expect(host.locator('a.cy-fc-review')).to_have_attribute('href', re.compile(r'^/v1\?'))
        host.locator('[data-cy-fc-followup-toggle="81"]').click()
        host.locator('[data-cy-fc-followup-input="81"]').fill('隔离环境追加内容')
        host.locator('[data-cy-fc-followup-submit="81"]').click()
        expect(host.locator('[data-cy-fc-record="81"]')).to_be_visible()
        page.wait_for_timeout(100)
        assert len(writes) == 1
        assert writes[0][1] == {'message': '隔离环境追加内容'}
    assert not errors


@pytest.mark.parametrize('question,visual', [
    ('如何理解 2/3？', '.cy-pa-fraction-grid'),
    ('共有 8 个，用去 3 个', '.cy-pa-bar-track'),
    ('长方形的边有什么关系', '.cy-pa-shape.rectangle'),
    ('正方形的边有什么关系', '.cy-pa-shape.square'),
    ('三角形的边有什么关系', '.cy-pa-shape.triangle'),
    ('圆形应该怎么观察', '.cy-pa-shape.circle'),
    ('数轴上 2 和 8 的距离', '.cy-pa-numberline'),
])
def test_learning_visuals_and_navigation_cards_use_safe_live_nodes(browser_page, question, visual):
    page, pending, calls, errors = browser_page
    page.evaluate("""question=>{const card=document.createElement('div');card.className='ma-q-card';
      card.appendChild(maBuildStemRow({text:question,options:['测试选项']},{}));
      card.appendChild(el('button',{class:'ma-opt',text:'测试选项'}));
      (document.getElementById('page')||document.body).appendChild(card);
      window.ChangyingAssistant.invalidate()}""", question)
    page.evaluate('window.ChangyingAssistant.open()')
    page.locator('#cy-pa-input').fill('请提示第一步')
    page.locator('#cy-pa-send').click()
    page.wait_for_function("document.getElementById('cy-pa-send').disabled")
    route, payload = pending.pop()
    assert payload['active_assessment'] is True
    assert payload['active_question_text'] == question
    unsafe = '<img src=x onerror="window.guideInjected=true">'
    route.fulfill(json={'ok': True, 'reply': '先观察图示。', 'cards': [
        {'key': 'unsafe', 'title': unsafe, 'description': unsafe, 'path': 'javascript:alert(1)'},
        {'key': 'valid', 'title': '继续学习', 'description': '回到学习页', 'path': '/v1/student'},
    ]})
    host = page.locator('#cy-pa-chat')
    expect(host.locator(visual)).to_be_visible()
    if 'fraction' in visual:
        assert host.locator('.cy-pa-fraction-cell').count() == 3
        assert host.locator('.cy-pa-fraction-cell.is-given').count() == 2
    expect(host.locator('[data-pa-guide="unsafe"]')).to_contain_text(unsafe)
    expect(host.locator('[data-pa-guide="unsafe"]')).to_have_attribute('href', '/v1')
    expect(host.locator('[data-pa-guide="valid"]')).to_have_attribute('href', '/v1/student')
    assert host.locator('img, script').count() == 0
    assert page.evaluate('Boolean(window.guideInjected)') is False
    assert not errors
