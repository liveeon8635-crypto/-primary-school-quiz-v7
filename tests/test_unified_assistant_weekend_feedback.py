"""Exercise real classroom controls and feedback DOM with isolated network fixtures."""
import copy
from pathlib import Path

import pytest

pytest.importorskip('playwright.sync_api')
from playwright.sync_api import expect
from tests.test_unified_assistant_browser import browser_page


@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_real_teacher_class_chooser_discards_old_answer(browser_page):
    page, pending, calls, errors = browser_page
    current = {'id': 42, 'title': '隔离课堂', 'status': 'planned',
               'class': {'id': 11, 'name': '班级A', 'studentCount': 1},
               'remainingSeconds': 600, 'currentStage': 1, 'stageCount': 7,
               'stageName': '导入', 'goal': '阅读', 'content': [],
               'stages': [{'no': 1, 'name': '导入', 'minutes': 10, 'extendMin': 0}]}
    writes = []
    page.route('**/session', lambda route: route.fulfill(json={
        'userID': 101, 'role': 'teacher', 'name': '隔离教师'}))

    def classroom(route):
        path = route.request.url.split('http://assistant.test', 1)[-1]
        if path == '/teacher/weekend/classes':
            data = {'items': [current['class'], {'id': 12, 'name': '班级B', 'studentCount': 2}]}
        elif path.endswith('/class'):
            writes.append(route.request.post_data_json)
            current['class'] = {'id': 12, 'name': '班级B', 'studentCount': 2}
            data = current
        elif path == '/teacher/weekend/sessions/42':
            data = current
        elif path.endswith('/written'):
            data = {'status': 'planned', 'questions': [], 'items': [], 'submitted': 0,
                    'total': 0, 'reviewed': 0, 'pending': 0, 'correct': 0, 'partial': 0, 'submissionRate': 0}
        else:
            data = {'items': [], 'questions': [], 'classCompletionRate': 0}
        route.fulfill(json=data)

    page.route('**/teacher/weekend/**', classroom)
    page.add_init_script("localStorage.setItem('v717User',JSON.stringify({id:101,role:'teacher',name:'隔离教师'}))")
    page.goto('http://assistant.test/v1/weekend?s=42')
    expect(page.get_by_text('上课班级：班级A · 1人', exact=True)).to_be_visible()
    page.locator('#cy-product-assistant-fab').click()
    page.locator('#cy-pa-input').fill('如何备课？')
    page.locator('#cy-pa-send').click()
    page.wait_for_function("document.getElementById('cy-pa-send').disabled")
    old, payload = pending.pop()
    assert payload['class_id'] == '11'
    assert payload['course_id'] == '42'
    assert payload['business_stage'] == 'before_class'
    page.locator('#cy-pa-collapse').click()
    page.get_by_role('button', name='更换上课班级', exact=True).click()
    page.get_by_role('button', name='班级B（2人）', exact=True).click()
    expect(page.get_by_role('dialog')).to_have_count(0)
    expect(page.get_by_text('上课班级：班级B · 2人', exact=True)).to_be_visible()
    old.fulfill(json={'ok': True, 'reply': '班级A的迟到回复'})
    page.locator('#cy-product-assistant-fab').click()
    expect(page.locator('#cy-pa-chat')).not_to_contain_text('班级A的迟到回复')
    assert page.evaluate('ChangyingAssistant.context().class_id') == '12'
    page.screenshot(path=str(Path('artifacts/p1a/resume-weekend-class-20261205.png')), full_page=True)
    assert writes == [{'classId': 12}]
    assert not [p for p in calls if 'product-feedback' in p or 'freeman' in p]
    assert not errors


@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_real_weekend_question_buttons_select_context_and_discard_old_answer(browser_page):
    page, pending, calls, errors = browser_page
    current = {'active': True, 'practice': True, 'sessionId': 42, 'stage': 4,
               'title': '课堂题目隔离', 'questions': [
                   {'id': 81, 'stem': '每盒彩笔12支，3盒一共多少支？', 'options': ['24支', '36支'],
                    'hintUsed': 0, 'attempts': 0, 'answered': False, 'canSubmit': True},
                   {'id': 82, 'stem': '每盒彩笔8支，4盒一共多少支？', 'options': ['24支', '32支'],
                    'hintUsed': 0, 'attempts': 0, 'answered': False, 'canSubmit': True}]}
    page.route('**/student/**', lambda route: route.fulfill(json=(
        current if route.request.url.endswith('/student/weekend/current')
        else {'items': [], 'active': False})))
    page.goto('http://assistant.test/v1/weekend-practice')
    question_a = page.locator('[data-assistant-question="81"]')
    question_b = page.locator('[data-assistant-question="82"]')
    question_a.get_by_role('button', name='B. 36支', exact=True).click()
    question_a.locator('[data-cy-assistant-open]').click()
    expect(page.locator('#cy-pa-input')).to_have_value('请给当前题第一步提示')
    page.locator('#cy-pa-send').click()
    page.wait_for_function("document.getElementById('cy-pa-send').disabled")
    old, payload = pending.pop()
    assert payload['active_question_text'] == '1. 每盒彩笔12支，3盒一共多少支？'
    assert payload['active_question_options'] == ['A. 24支', 'B. 36支']
    assert payload['active_question_response'] == 'B. 36支'
    assert payload['course_id'] == '42'
    page.locator('#cy-pa-collapse').click()
    question_b.get_by_role('button', name='B. 32支', exact=True).click()
    old.fulfill(json={'ok': True, 'reply': '第一题的迟到答案'})
    question_b.locator('[data-cy-assistant-open]').click()
    expect(page.locator('#cy-pa-chat')).not_to_contain_text('第一题的迟到答案')
    page.locator('#cy-pa-send').click()
    page.wait_for_function("document.getElementById('cy-pa-send').disabled")
    latest, payload = pending.pop()
    assert payload['active_question_text'] == '2. 每盒彩笔8支，4盒一共多少支？'
    assert payload['active_question_response'] == 'B. 32支'
    latest.fulfill(json={'ok': True, 'reply': '先想一想有几份，每份是多少。'})
    expect(page.locator('#cy-pa-chat')).to_contain_text('先想一想有几份')
    for control in ('#cy-pa-hide', '#cy-pa-collapse'):
        bounds = page.locator(control).bounding_box()
        assert bounds and bounds['x'] >= 0 and bounds['x'] + bounds['width'] <= 391
        assert bounds['height'] >= 44 and bounds['width'] >= 44
    page.screenshot(path=str(Path('artifacts/p1a/resume-weekend-question-20261205.png')), full_page=True)
    assert not [p for p in calls if 'product-feedback' in p or 'freeman' in p]
    assert not errors


@pytest.mark.parametrize('surface', ['records', 'center'])
def test_feedback_photo_history_acknowledge_and_post_confirmation_followup(browser_page, surface):
    page, pending, calls, errors = browser_page
    record = {'id': 91, 'message': '最初反馈', 'canConfirm': True, 'canFollowUp': True,
              'acceptanceUrl': '/v1/math-star-map', 'followUps': [
                  {'message': '此前追加内容独立标识', 'at': '2026-12-05T10:00:00Z'}]}
    writes = []
    page.route('**/v1/product-feedback/mine', lambda route: route.fulfill(json={
        'ok': True, 'records': [copy.deepcopy(record)], 'rewardSummary': {}}))

    def write(route):
        path = route.request.url
        payload = route.request.post_data_json or {}
        writes.append((path.rsplit('/', 1)[-1], payload))
        if path.endswith('/follow-up'):
            entry = {'message': payload['message'], 'at': '2026-12-05T11:00:00Z'}
            if payload.get('attachment_name'):
                entry['attachment'] = {'name': payload['attachment_name'], 'size': payload['attachment_size']}
            record['followUps'].append(entry)
        else:
            record.update(canConfirm=False, acknowledged=True, userDecision={'status': 'confirmed'})
        route.fulfill(json={'ok': True})

    page.route('**/v1/product-feedback/mine/91/*', write)
    if surface == 'center':
        page.evaluate('ChangyingFeedbackCenter.open()')
        host = page.locator('#cy-fc-body')
        toggle, text, photo, submit, ack = (
            '[data-cy-fc-followup-toggle="91"]', '[data-cy-fc-followup-input="91"]',
            '[data-cy-fc-followup-photo="91"]', '[data-cy-fc-followup-submit="91"]', '[data-cy-fc-ack="91"]')
    else:
        page.evaluate('ChangyingAssistant.open()')
        page.locator('#cy-pa-feedback-menu-button').click()
        page.locator('[data-pa-tab="records"]').click()
        host = page.locator('#cy-pa-history')
        toggle, text, photo, submit, ack = (
            '[data-pa-followup-toggle="91"]', '[data-pa-followup-text="91"]',
            '[data-pa-followup-photo="91"]', '[data-pa-followup-submit="91"]', '[data-pa-confirm-feedback="91"]')
    expect(host).to_contain_text('此前追加内容独立标识')
    host.locator(toggle).click()
    host.locator(text).fill('附图追加内容独立标识')
    host.locator(photo).set_input_files({'name': 'isolated.png', 'mimeType': 'image/png', 'buffer': b'isolated-image-fixture'})
    assert host.locator(submit).is_visible(), page.evaluate("({panelHidden:document.getElementById('cy-product-assistant-panel').hidden,recordsHidden:document.getElementById('cy-pa-records').hidden,formHidden:document.querySelector('[data-pa-followup-form]')?.hidden,context:ChangyingAssistant.context()})")
    host.locator(submit).click()
    expect(host).to_contain_text('附图追加内容独立标识')
    expect(host).to_contain_text('附件：isolated.png')
    assert writes[0][0] == 'follow-up'
    assert writes[0][1]['attachment_type'] == 'image/png'
    assert writes[0][1]['attachment_data']
    if surface == 'records':
        host.locator('.cy-pa-review-link').click()
        page.locator('#cy-feedback-review-return').get_by_role('link', name='验收完成 · 返回', exact=True).click()
        expect(page.locator('#cy-product-assistant-panel')).to_be_visible()
        expect(host).to_contain_text('附图追加内容独立标识')
    host.locator(ack).click()
    expect(host.locator(ack)).to_have_count(0)
    host.locator(toggle).click()
    host.locator(text).fill('用户确认后继续追加，尚未最终结单')
    host.locator(submit).click()
    expect(host).to_contain_text('用户确认后继续追加，尚未最终结单')
    assert [w[0] for w in writes] == ['follow-up', 'acknowledge', 'follow-up']
    page.screenshot(path=str(Path('artifacts/p1a/resume-feedback-' + surface + '-20261205.png')), full_page=True)
    # The existing server closes resolved records; preserve that contract.
    record.update(terminalAccepted=True, canFollowUp=False)
    if surface == 'center':
        page.evaluate('ChangyingFeedbackCenter.load()')
    else:
        page.locator('#cy-pa-feedback-menu-button').click()
        page.locator('[data-pa-tab="records"]').click()
    expect(host.locator(toggle)).to_have_count(0)
    assert not errors


def test_feedback_acknowledgement_does_not_refetch_under_switched_account(browser_page):
    page, pending, calls, errors = browser_page
    acknowledgements, reads = [], []

    def read(route):
        reads.append(route.request.url)
        route.fulfill(json={'ok': True, 'records': [
            {'id': 92, 'message': '旧账号反馈', 'canConfirm': True, 'canFollowUp': True}], 'rewardSummary': {}})

    page.route('**/v1/product-feedback/mine', read)
    page.route('**/v1/product-feedback/mine/92/acknowledge', lambda route: acknowledgements.append(route))
    page.evaluate('ChangyingFeedbackCenter.open()')
    page.locator('[data-cy-fc-ack="92"]').click()
    page.wait_for_timeout(100)
    assert len(acknowledgements) == 1
    before = len(reads)
    page.evaluate("localStorage.setItem('v717Token','fixture-B');ChangyingAssistant.invalidate()")
    acknowledgements[0].fulfill(json={'ok': True})
    page.wait_for_timeout(300)
    assert len(reads) == before
    expect(page.locator('#cy-feedback-center-backdrop')).to_be_hidden()
    expect(page.locator('#cy-fc-body')).to_be_empty()
    assert not errors
