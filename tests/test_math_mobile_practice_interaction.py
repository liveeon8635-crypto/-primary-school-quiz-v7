"""Exercise the actual Math Star Map route with an isolated student database."""
import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.skipif(__import__('importlib').util.find_spec('playwright') is None, reason='playwright not installed')
@pytest.mark.parametrize('old_ipad', [False, True], ids=['modern', 'safari12-ua'])
def test_mobile_hint_and_back_follow_viewport(tmp_path, old_ipad):
    script = r'''
import json, os, secrets
from urllib.parse import urlsplit
from fastapi.testclient import TestClient
from sqlalchemy import select
from playwright.sync_api import sync_playwright, Error, expect
import app_v924 as legacy
from app import app

with sync_playwright() as pw:
    try:
        browser = pw.chromium.launch()
    except Error as exc:
        print('BROWSER_UNAVAILABLE:' + str(exc).splitlines()[0])
        raise SystemExit(0)
    with TestClient(app) as client:
        with legacy.SessionLocal() as db:
            user = db.scalar(select(legacy.User).where(legacy.User.username == 'student1'))
            password = secrets.token_urlsafe(18) + 'A1'
            user.password_hash = legacy.hash_password(password)
            user.grade = 5
            security = db.scalar(select(legacy.UserSecurity).where(legacy.UserSecurity.user_id == user.id))
            security.must_change_password = False
            db.commit()
        login = client.post('/login', json={'username':'student1','password':password,'remember':False})
        assert login.status_code == 200, login.status_code
        token = login.json()['token']
        ua = ('Mozilla/5.0 (iPad; CPU OS 12_5_8 like Mac OS X) AppleWebKit/605.1.15 '
              'Version/12.1.2 Mobile/15E148 Safari/604.1') if os.environ.get('MATH_TEST_OLD_IPAD') == '1' else 'mobile-test'
        context = browser.new_context(viewport={'width':390,'height':844}, user_agent=ua)
        context.add_init_script('sessionStorage.setItem("v717Token",' + json.dumps(token) + ');')
        def serve(route):
            request = route.request
            url = urlsplit(request.url)
            if url.hostname != 'practice.test':
                return route.abort()
            headers = {'Authorization':'Bearer ' + token, 'User-Agent':ua}
            if request.headers.get('content-type'):
                headers['Content-Type'] = request.headers['content-type']
            response = client.request(request.method, url.path + ('?' + url.query if url.query else ''),
                                      headers=headers,
                                      content=request.post_data_buffer)
            if url.path == '/v1/math-star-map' and os.environ.get('MATH_TEST_OLD_IPAD') == '1':
                assert response.headers.get('x-changying-safari12') == 'compiled-v1'
            route.fulfill(status=response.status_code, body=response.content,
                          content_type=response.headers.get('content-type','application/octet-stream'))
        context.route('**/*', serve)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        failed_responses = []
        page.on('response', lambda response: failed_responses.append((urlsplit(response.url).path, response.status)) if response.status >= 400 else None)
        page.goto('https://practice.test/v1/math-star-map?grade=5')
        helper = page.locator('.ma-helper-float')
        expect(helper).to_have_attribute('data-open', 'true')
        helper.locator('.ma-helper-close').click()
        expect(helper).to_have_attribute('data-open', 'false')
        helper.locator('.ma-helper-fab').click()
        expect(helper).to_have_attribute('data-open', 'true')
        helper.locator('.ma-helper-fab').click()
        expect(helper).to_have_attribute('data-open', 'false')
        page.locator('.ma-detail .ma-btn-primary').click()
        expect(helper).to_be_hidden()
        page.evaluate('window.scrollTo(0, 300)')
        progress = page.locator('.ma-quiz-progress')
        expect(progress).to_have_css('position', 'sticky')
        assert abs(progress.bounding_box()['y'] - 44) <= 1
        hud_box = progress.locator('.ma-hud').bounding_box()
        assert hud_box['y'] + hud_box['height'] <= progress.locator('.ma-sheet').bounding_box()['y'] + 1
        page.evaluate('window.scrollTo(0, 0)')
        toggle = page.locator('.ma-helper-toggle')
        assert toggle.get_attribute('aria-expanded') == 'false'
        assert toggle.locator('..').locator('.ma-helper-text').is_hidden()
        toggle.click()
        assert toggle.get_attribute('aria-expanded') == 'true'
        assert toggle.locator('..').locator('.ma-helper-text').is_visible()
        toggle.click()
        assert toggle.get_attribute('aria-expanded') == 'false'
        page.set_viewport_size({'width':768,'height':1024})
        expect(toggle).to_be_hidden()
        expect(toggle.locator('..').locator('.ma-helper-text')).to_be_visible()
        expect(page.locator('.ma-quiz-hud button')).to_be_visible()
        page.set_viewport_size({'width':390,'height':844})
        expect(toggle).to_be_visible()
        back = page.locator('.ma-mobile-row-main > .ma-link-btn')
        expect(back).to_be_visible()
        assert '返回地图' in back.inner_text()
        page.evaluate('window.scrollTo(0, 300)')
        quiz_back = page.locator('.ma-quiz-hud .ma-hud-top>button')
        expect(quiz_back).to_be_visible()
        quiz_back_box = quiz_back.bounding_box()
        assert 44 <= quiz_back_box['y'] < 844
        assert quiz_back_box['y'] + quiz_back_box['height'] <= 844
        back.click()
        assert '/v1/math-star-map' in page.url
        assert page.locator('.ma-node').first.is_visible()
        assert '返回练习' in back.inner_text()
        expect(helper).to_be_visible()
        expect(helper).to_have_attribute('data-open', 'false')

        for subject, grade_count in (('math', 6), ('english', 4), ('chinese', 6)):
            for mode in ('star-map', 'sprints'):
                route='/v1/'+subject+'-'+mode+'?grade=5'
                page.goto('https://practice.test'+route)
                for width,height in ((360,780),(390,844)):
                    page.set_viewport_size({'width':width,'height':height})
                    page.evaluate('window.scrollTo(0, 0)')
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                    expect(page.locator('.ma-mobile-nav')).to_be_visible()
                    assert page.locator('.ma-mobile-subject a').count()==3
                    actual_grade_count=page.locator('.ma-grade-bar > .ma-grade-pills:not(.ma-sem-pills) > button').count()
                    actual_grade_labels=page.locator('.ma-grade-bar > .ma-grade-pills:not(.ma-sem-pills) > button').all_text_contents()
                    assert actual_grade_count==grade_count,(subject,mode,actual_grade_count,grade_count,actual_grade_labels)
                    expect(page.locator('.ma-intro-card').first).to_be_hidden()
                    expect(page.locator('.ma-helper-float')).to_be_visible()
                    assert page.locator('.ma-helper-fab').get_attribute('aria-expanded') in ('true','false')
                for width,height in ((768,1024),(1280,800)):
                    page.set_viewport_size({'width':width,'height':height})
                    expect(page.locator('.ma-mobile-nav')).to_be_hidden()
                    expect(page.locator('body>header .ma-mobile-account')).to_be_hidden()
                    expect(page.locator('.ma-intro-card').first).to_be_visible()
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                page.set_viewport_size({'width':390,'height':844})
                mode_routes=[a.get_attribute('href') for a in page.locator('.ma-mobile-subject a').all()]
                expected_suffix='sprints' if mode=='sprints' else 'star-map'
                assert all(href.split('?')[0].endswith('-'+expected_suffix) for href in mode_routes),mode_routes

        for bridge_grade in (1,2):
            page.set_viewport_size({'width':390,'height':844})
            page.goto('https://practice.test/v1/english-star-map?grade='+str(bridge_grade))
            expect(page.locator('.ma-grade-bar > .ma-grade-pills:not(.ma-sem-pills) > .ma-grade-pill.on')).to_have_attribute('data-grade','3')
            expect(page.locator('.ma-grade-bar').locator('..').locator('.ma-notice.show')).to_be_visible()

        home_failure_mark=len(failed_responses)
        page.set_viewport_size({'width':390,'height':844})
        page.goto('https://practice.test/classic?legacy=1&unified=1&page=practice')
        cards=page.locator('.ph-entry-card')
        expect(cards).to_have_count(2)
        expect(page.locator('.ph-map-card h2')).to_have_text('知识地图')
        expect(page.locator('.ph-sprint-card h2')).to_have_text('应试专项')
        assert page.locator('.ph-entry-action').count()==0
        layout=page.evaluate('({scrollHeight:document.documentElement.scrollHeight,innerHeight:window.innerHeight})')
        assert layout['scrollHeight']<=layout['innerHeight'], layout
        home_failures=failed_responses[home_failure_mark:]
        assert all(item==('/knowledge-map/config',404) for item in home_failures), home_failures
        del failed_responses[home_failure_mark:]
        assert not errors, errors
        assert not failed_responses, failed_responses
        context.close()

        # The six teacher routes must exercise the shared hub through the app,
        # including real diagnostics, preview, dispatch and tracking requests.
        with legacy.SessionLocal() as db:
            teacher = db.scalar(select(legacy.User).where(legacy.User.username == 'teacher1'))
            teacher.password_hash = legacy.hash_password(password)
            security = db.scalar(select(legacy.UserSecurity).where(legacy.UserSecurity.user_id == teacher.id))
            security.must_change_password = False
            db.commit()
        login = client.post('/login', json={'username':'teacher1','password':password,'remember':False})
        assert login.status_code == 200
        token = login.json()['token']
        context = browser.new_context(viewport={'width':390,'height':844}, user_agent=ua)
        context.add_init_script('sessionStorage.setItem("v717Token",' + json.dumps(token) + ');')
        context.route('**/*', serve)
        page = context.new_page()
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.on('response', lambda response: failed_responses.append((urlsplit(response.url).path, response.status)) if response.status >= 400 else None)
        for subject, grade_count in (('math',6),('english',4),('chinese',6)):
            for mode in ('star-map','sprints'):
                page.goto('https://practice.test/v1/'+subject+'-'+mode)
                hub = page.locator('.ma-teacher-hub')
                grades = hub.locator('.ma-teacher-grades a')
                expect(grades).to_have_count(grade_count)
                for width in (320,360,390):
                    page.set_viewport_size({'width':width,'height':844})
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), (subject,mode,width)
                    expect(hub.locator('.ma-topbar-left')).to_be_visible()
                    expect(hub.locator('.ma-teacher-grade-label')).to_be_hidden()
                    expect(hub.locator('.ma-teacher-intro').first).to_be_hidden()
                    expect(hub.locator('.ma-teacher-count')).to_contain_text('名学生')
                    boxes = [g.bounding_box() for g in grades.all()]
                    assert max(b['y'] for b in boxes)-min(b['y'] for b in boxes)<1
                    grade_bar = hub.locator('.ma-teacher-grades').bounding_box()
                    right_padding = hub.locator('.ma-teacher-grades').evaluate('(el)=>parseFloat(getComputedStyle(el).paddingRight)')
                    assert abs(grade_bar['x']+grade_bar['width']-boxes[-1]['x']-boxes[-1]['width']-right_padding)<0.5, (subject,mode,width,boxes,grade_bar)
                    for tab in hub.locator('.ma-teacher-tabs a').all():
                        box = tab.bounding_box()
                        assert box['height']>=44 and box['x']+box['width']<=width
                toggle = hub.locator('.ma-teacher-help-toggle')
                expect(toggle).to_have_attribute('aria-expanded','false')
                expect(hub.locator('.ma-teacher-advice .ma-helper-text')).to_be_hidden()
                toggle.click()
                expect(hub.locator('.ma-teacher-advice .ma-helper-text')).to_be_visible()
                toggle.click()
                for width in (768,1280):
                    page.set_viewport_size({'width':width,'height':1024})
                    expect(toggle).to_be_hidden()
                    expect(hub.locator('.ma-teacher-advice .ma-helper-text')).to_be_visible()
                    expect(hub.locator('.ma-teacher-grade-label')).to_be_visible()
                    expect(hub.locator('.ma-teacher-desktop-title')).to_be_visible()
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                page.set_viewport_size({'width':390,'height':844})
                class_select=hub.locator('.ma-teacher-class')
                class_id=class_select.locator('option').nth(1).get_attribute('value')
                class_select.select_option(class_id)
                expect(class_select).to_have_value(class_id)
                with page.expect_response(lambda r: '/teacher/arena/diagnostics?' in r.url and 'grade=5' in r.url):
                    grades.get_by_text('五年级',exact=True).click()
                with page.expect_response(lambda r: '/teacher/arena/diagnostics?' in r.url and 'semester=' in r.url):
                    hub.locator('.ma-teacher-semesters a').get_by_text('上册',exact=True).click()
                expect(hub.locator('.ma-teacher-semesters a.on')).to_have_text('上册')
                due=hub.locator('.ma-teacher-due input')
                due.fill('2030-12-01')
                due.dispatch_event('change')
                preview=hub.get_by_role('button',name='预览题目',exact=True).first
                preview.click()
                expect(hub.get_by_text('标准答案：',exact=False).first).to_be_visible()
                hub.get_by_role('button',name='收起预览',exact=True).click()
                with page.expect_response(lambda r: '/teacher/arena/tasks' in r.url and r.request.method=='POST') as sent:
                    hub.get_by_role('button',name='派全班',exact=True).first.click()
                assert sent.value.status==200, (subject,mode,sent.value.status,sent.value.text())
                payload=sent.value.request.post_data_json
                assert payload['due_date']=='2030-12-01' and payload['class_id']==int(class_id)
                tabs=hub.locator('.ma-teacher-tabs a')
                tabs.get_by_text('任务追踪',exact=True).click()
                expect(hub.get_by_text('达标进度',exact=False).first).to_be_visible()
                tabs.get_by_text('学生明细',exact=True).click()
                search=hub.get_by_placeholder('输入学生姓名搜索…')
                search.fill('不存在的学生')
                expect(hub.get_by_text('未找到姓名包含',exact=False)).to_be_visible()
                tabs.get_by_text('考点私房题',exact=True).click()
                expect(hub.get_by_role('button',name='保存私房题')).to_be_visible()
                tabs.get_by_text('薄弱热力与派发',exact=True).click()
                expect(hub.locator('.ma-teacher-help-toggle')).to_be_visible()
        assert not errors, errors
        assert not failed_responses, failed_responses
        context.close()
    browser.close()
print('OK')
'''
    env = os.environ.copy()
    env['DATABASE_URL'] = f"sqlite:///{(tmp_path / 'math-mobile.sqlite3').as_posix()}"
    env['MATH_TEST_OLD_IPAD'] = '1' if old_ipad else '0'
    result = subprocess.run([sys.executable, '-c', script], cwd=Path(__file__).resolve().parents[1],
                            env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=240)
    if 'BROWSER_UNAVAILABLE:' in result.stdout:
        pytest.skip('Playwright Chromium executable is unavailable')
    assert result.returncode == 0, (result.stdout or '') + (result.stderr or '')
    assert 'OK' in result.stdout
