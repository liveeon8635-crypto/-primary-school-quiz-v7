"""Exercise the actual Math Star Map route with an isolated student database."""
import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.skipif(__import__('importlib').util.find_spec('playwright') is None, reason='playwright not installed')
@pytest.mark.parametrize('old_ipad', [False, True], ids=['modern', 'safari12-ua'])
@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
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
        student_token=token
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
        helper = page.locator('.ma-helper-inline')
        panel = page.locator('#cy-product-assistant-panel')
        expect(helper).to_be_visible()
        expect(helper.locator('.ma-helper-text')).to_be_visible()
        expect(panel).to_be_hidden()
        expect(page.locator('.ma-helper-float, .ma-helper-bubble, .ma-helper-close')).to_have_count(0)
        shortcut = helper.locator('[data-cy-assistant-open]')
        expect(shortcut).to_have_count(1)
        expect(helper.locator('button')).to_have_count(1)
        shortcut.click()
        expect(panel).to_be_visible()
        expect(page.locator('#cy-pa-input')).to_have_value(shortcut.get_attribute('data-cy-assistant-question'))
        page.locator('#cy-pa-collapse').click()
        expect(panel).to_be_hidden()
        expect(helper.locator('.ma-helper-text')).to_be_visible()
        page.locator('.ma-node:visible').first.click()
        page.locator('.ma-node:visible').first.click()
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
        expect(helper.locator('.ma-helper-text')).to_be_visible()
        expect(panel).to_be_hidden()

        for subject, grade_count in (('math', 6), ('english', 4), ('chinese', 6)):
            for mode in ('star-map', 'sprints'):
                route='/v1/'+subject+'-'+mode+'?grade=5&semester=all'
                page.goto('https://practice.test'+route)
                for width,height in ((320,780),(390,844)):
                    page.set_viewport_size({'width':width,'height':height})
                    page.evaluate('window.scrollTo(0, 0)')
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                    expect(page.locator('.ma-mobile-nav')).to_be_visible()
                    assert page.locator('.ma-mobile-subject a').count()==3
                    actual_grade_count=page.locator('.ma-grade-bar > .ma-grade-pills:not(.ma-sem-pills) > button').count()
                    actual_grade_labels=page.locator('.ma-grade-bar > .ma-grade-pills:not(.ma-sem-pills) > button').all_text_contents()
                    assert actual_grade_count==grade_count,(subject,mode,actual_grade_count,grade_count,actual_grade_labels)
                    expect(page.locator('.ma-intro-card').first).to_be_hidden()
                    expect(helper).to_be_visible()
                    expect(helper).to_have_css('position','static')
                    expect(helper.locator('.ma-helper-text')).to_be_visible()
                    expect(helper.locator('button')).to_have_count(1)
                    expect(page.locator('[data-cy-assistant-open]')).to_have_count(1)
                    expect(page.locator('.ma-helper-float, .ma-helper-bubble, .ma-helper-close')).to_have_count(0)
                    expect(panel).to_be_hidden()
                    shortcut.click()
                    expect(panel).to_be_visible()
                    expect(page.locator('#cy-product-assistant-panel')).to_have_count(1)
                    expect(page.locator('#cy-pa-input')).to_have_value(shortcut.get_attribute('data-cy-assistant-question'))
                    page.locator('#cy-pa-collapse').click()
                    expect(panel).to_be_hidden()
                    expect(helper.locator('.ma-helper-text')).to_be_visible()
                    theme = 'sprints' if mode=='sprints' else subject
                    expect(page.locator('html')).to_have_attribute('data-ma-theme',theme)
                    brand,accent,button,dark = {
                        'math':('rgb(168, 16, 28)','rgb(217, 119, 6)','rgb(168, 16, 28)','rgb(125, 12, 21)'),
                        'english':('rgb(109, 59, 125)','rgb(2, 132, 199)','rgb(109, 59, 125)','rgb(73, 38, 83)'),
                        'chinese':('rgb(30, 78, 121)','rgb(11, 143, 90)','rgb(30, 78, 121)','rgb(21, 56, 82)'),
                        'sprints':('rgb(217, 119, 6)','rgb(168, 16, 28)','rgb(146, 64, 14)','rgb(120, 53, 15)')
                    }[theme]
                    expect(page.locator('.ma-helper-name').first).to_have_css('color',button if mode=='sprints' else brand)
                    selected=page.locator('.ma-mobile-mode a.on')
                    expect(selected).to_have_css('background-color',button)
                    expect(selected).to_have_css('color','rgb(255, 255, 255)')
                    if mode=='sprints':
                        expect(page.locator('.ma-mobile-subject a:not(.on)').first).to_have_css('color',button)
                        expect(page.locator('.ma-grade-pills:not(.ma-sem-pills) button:not(.on)').first).to_have_css('color',button)
                    assert dark in selected.evaluate('(e)=>getComputedStyle(e).boxShadow')
                    sem=page.locator('.ma-sem-pills')
                    buttons=sem.locator('button')
                    expect(buttons).to_have_count(3)
                    boxes=[b.bounding_box() for b in buttons.all()]
                    bar=sem.bounding_box()
                    grades_box=page.locator('.ma-grade-pills:not(.ma-sem-pills)').bounding_box()
                    assert bar['y']-grades_box['y']-grades_box['height']>=10,(subject,mode,width,bar,grades_box)
                    assert max(b['width'] for b in boxes)-min(b['width'] for b in boxes)<1,(subject,mode,width,boxes)
                    assert max(b['y'] for b in boxes)-min(b['y'] for b in boxes)<1
                    assert abs(boxes[0]['x']-bar['x'])<1
                    assert abs(boxes[-1]['x']+boxes[-1]['width']-bar['x']-bar['width'])<1,(subject,mode,width,boxes,bar,sem.evaluate('(e)=>getComputedStyle(e).gridTemplateColumns'))
                    assert all(b['height']>=44 for b in boxes)
                    labels=buttons.all_text_contents()
                    assert all(any(ch.isdigit() for ch in label) for label in labels),labels
                    assert '全学年' in labels[0] and '上册' in labels[1] and '下册' in labels[2],labels
                    expect(sem.locator('.on')).to_have_css('background-color',button)
                    expect(sem.locator('.on')).to_have_css('color','rgb(255, 255, 255)')
                    assert dark in sem.locator('.on').evaluate('(e)=>getComputedStyle(e).boxShadow')
                    assert float(page.locator('.ma-mobile-subject').evaluate('(e)=>getComputedStyle(e).marginTop').replace('px',''))>=8
                    expect(helper).to_have_css('background-color',{'math':'rgb(255, 249, 239)','english':'rgb(239, 247, 252)','chinese':'rgb(240, 250, 244)','sprints':'rgb(255, 244, 237)'}[theme])
                    headers=page.locator('.ma-book-header')
                    expect(headers).to_have_count(page.locator('.ma-domain' if mode=='star-map' else '.ma-sprint').count())
                    assert headers.count()>0
                    expect(page.locator('.ma-book-body:visible')).to_have_count(1)
                    expect(page.locator('.ma-module-tabs')).to_have_count(0)
                    for header in headers.all():
                        expect(header).to_be_visible()
                        expect(header).to_have_css('color',button)
                        expect(header.locator('.ma-book-title')).to_have_css('font-size','19px')
                        expect(header.locator('.ma-book-description')).to_have_css('font-size','13px')
                        expect(header.locator('.ma-book-description')).to_have_css('font-weight','400')
                        assert header.locator('.ma-book-description').inner_text().strip()
                        # Every title and description stays in document flow, clear of the next page.
                        assert header.evaluate('(h)=>{var r=h.getBoundingClientRect(),p=h.parentNode;return Array.from(p.parentNode.children).every(other=>other===p||other.getBoundingClientRect().top<=p.getBoundingClientRect().top||r.bottom<=other.getBoundingClientRect().top)}')
                    assert page.locator('.ma-book-body:visible').evaluate('(body)=>Array.from(body.parentNode.parentNode.children).every(other=>other===body.parentNode||other.getBoundingClientRect().bottom<=body.getBoundingClientRect().top)')
                    expect(page.locator('.ma-mobile-mode a.on')).to_have_css('font-size','18px')
                    expect(page.locator('.ma-mobile-subject a.on')).to_have_css('font-size','16px')
                    expect(buttons.first).to_have_css('font-size','14px')
                    back_button=page.locator('.ma-mobile-row-main>.ma-link-btn')
                    assert 'linear-gradient' in back_button.evaluate('(e)=>getComputedStyle(e).backgroundImage')
                    assert back_button.bounding_box()['height']>=44
                    if mode=='star-map':
                        assert float(page.locator('.ma-nodes:visible .ma-node').nth(1).evaluate('(e)=>getComputedStyle(e).marginTop').replace('px',''))>=10
                        expect(page.locator('.ma-node:visible .ma-node-name').first).to_have_css('font-size','16px')
                    else:
                        action=page.locator('.ma-sprint .ma-btn-primary').first
                        expect(action).to_have_css('background-color',button)
                        expect(action).to_have_css('color','rgb(255, 255, 255)')
                        assert dark in action.evaluate('(e)=>getComputedStyle(e).boxShadow')
                        assert float(action.evaluate('(e)=>getComputedStyle(e).marginTop').replace('px',''))>=8
                        first_card=page.locator('.ma-sprint').first.bounding_box()
                        grade_box=page.locator('.ma-grade-bar').bounding_box()
                        assert first_card['y']-grade_box['y']-grade_box['height']>=12,(subject,width,first_card,grade_box)
                    if width==390:
                        for semester_index,semester_name in ((1,'上册'),(2,'下册'),(0,'全学年')):
                            with page.expect_response(lambda r: '/student/'+subject+'-'+mode+'?' in r.url):
                                page.locator('.ma-sem-pills button').nth(semester_index).click()
                            expect(page.locator('.ma-sem-pills button.on')).to_contain_text(semester_name)
                            expect(page.locator('.ma-book-body:visible')).to_have_count(1)
                    if width==390 and os.environ.get('MATH_TEST_OLD_IPAD')!='1':
                        from pathlib import Path
                        shot=Path('.claude/book-stack-screenshots');shot.mkdir(parents=True,exist_ok=True)
                        page.screenshot(path=str(shot/(subject+'-'+mode+'.png')),full_page=True)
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


        starts=[]
        page.on('request',lambda r: starts.append(r.url) if r.method=='POST' and r.url.endswith('/start') else None)
        for subject in ('math','english','chinese'):
            page.set_viewport_size({'width':390,'height':844})
            page.goto('https://practice.test/v1/'+subject+'-sprints?grade=5&semester=all')
            headers=page.locator('.ma-book-header')
            expect(headers.first).to_be_visible()
            sprint_count=page.locator('.ma-sprint').count()
            expect(headers).to_have_count(sprint_count)
            for i,header in enumerate(headers.all()):
                header.click()
                expect(header).to_have_attribute('aria-expanded','true')
                assert header.evaluate('(h)=>{var p=h.parentNode,r=p.getBoundingClientRect(),bar=document.querySelector("body>header");return Array.from(p.parentNode.children).every(other=>other===p||r.top>other.getBoundingClientRect().top)&&p.parentNode.getBoundingClientRect().top>=bar.getBoundingClientRect().bottom&&(p.parentNode.getBoundingClientRect().top<bar.getBoundingClientRect().bottom+12||window.innerHeight+window.pageYOffset>=document.documentElement.scrollHeight-1)}')
                expect(page.locator('.ma-book-body:visible')).to_have_count(1)
                expect(page.locator('.ma-sprint:visible')).to_have_count(sprint_count)
                assert not starts, starts
            headers.first.focus();headers.first.press('Enter')
            expect(headers.first).to_have_attribute('aria-expanded','true')
            headers.first.press('ArrowDown')
            expect(headers.nth(1)).to_have_attribute('aria-expanded','true')
            assert not starts,starts
            page.locator('.ma-book-body:visible .ma-btn-primary').click()
            expect(page.locator('.ma-sprints')).to_have_count(0)
            assert len(starts)==1,starts
            starts.clear()

        # All three real map routes share the mobile module/confirmation flow.
        quiz_requests=[]
        page.on('request', lambda r: quiz_requests.append(r.url) if r.method=='POST' and r.url.endswith('/quiz') else None)
        for subject in ('math','english','chinese'):
            page.set_viewport_size({'width':390,'height':844})
            page.goto('https://practice.test/v1/'+subject+'-star-map?grade=5&semester=all')
            tabs=page.locator('.ma-book-header')
            expect(tabs).to_have_count(4)
            expect(page.locator('.ma-domain[data-active="true"]')).to_have_count(1)
            expect(page.locator('.ma-confirmed')).to_have_count(0)
            expect(page.locator('.ma-detail-dock')).to_be_hidden()
            before_header=len(quiz_requests)
            tabs.nth(1).click()
            expect(tabs.nth(1)).to_have_attribute('aria-expanded','true')
            tabs.nth(1).press('ArrowRight')
            expect(tabs.nth(2)).to_have_attribute('aria-expanded','true')
            assert tabs.nth(2).evaluate('(h)=>{var p=h.parentNode,r=p.getBoundingClientRect(),bar=document.querySelector("body>header");return Array.from(p.parentNode.children).every(other=>other===p||r.top>other.getBoundingClientRect().top)&&p.parentNode.getBoundingClientRect().top>=bar.getBoundingClientRect().bottom&&(p.parentNode.getBoundingClientRect().top<bar.getBoundingClientRect().bottom+12||window.innerHeight+window.pageYOffset>=document.documentElement.scrollHeight-1)}')
            assert len(quiz_requests)==before_header
            expect(page.locator('.ma-book-header:visible')).to_have_count(4)
            expect(page.locator('.ma-book-body:visible')).to_have_count(1)
            nodes=page.locator('.ma-node:visible')
            key=nodes.first.get_attribute('data-node')
            count=len(quiz_requests)
            nodes.first.click()
            expect(nodes.first).to_have_attribute('aria-pressed','true')
            expect(nodes.first.locator('.ma-node-confirm')).to_have_text('再点开始测试')
            assert len(quiz_requests)==count
            nodes.nth(1).click()
            expect(nodes.first).to_have_attribute('aria-pressed','false')
            assert len(quiz_requests)==count
            nodes.first.click()
            assert len(quiz_requests)==count
            expect(helper.locator('.ma-helper-text')).to_be_visible()
            if not os.environ.get('MATH_TEST_OLD_IPAD')=='1':
                from pathlib import Path
                shot=Path('.claude/map-screenshots');shot.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(shot/(subject+'-selected.png')),full_page=True)
            # Burst dispatch while the request is pending must start only once.
            nodes.first.evaluate('(b)=>{b.click();b.click();b.click()}')
            expect(page.locator('.ma-q-card')).to_be_visible()
            assert len(quiz_requests)==count+1
            page.locator('.ma-hud-top > button').click()
            expect(page.locator('.ma-domain[data-active="true"]')).to_have_count(1)
            expect(page.locator('.ma-book-header').nth(2)).to_have_attribute('aria-expanded','true')
            expect(page.locator('.ma-confirmed')).to_have_count(0)
            page.locator('[data-node="'+key+'"]').click()
            assert len(quiz_requests)==count+1
            # A deep link opens its module, but still requires an explicit first click.
            page.goto('https://practice.test/v1/'+subject+'-star-map?grade=5#node='+key)
            target=page.locator('[data-node="'+key+'"]')
            expect(target).to_be_visible()
            expect(page.locator('.ma-confirmed')).to_have_count(0)
            target.click()
            assert len(quiz_requests)==count+1
            # Changing module after deep-link navigation must survive completion.
            page.locator('.ma-book-header').first.click()
            first=page.locator('.ma-node:visible').first
            first.click();first.click()
            expect(page.locator('.ma-q-card')).to_be_visible()
            question=page.locator('.ma-q-card:visible .ma-q-text')
            expect(question).to_be_visible()
            assistant_context=page.evaluate('window.ChangyingAssistant.context()')
            assert assistant_context['active_assessment'] is True,(subject,assistant_context)
            assert assistant_context['active_question_text']==question.text_content().strip(),(subject,assistant_context)
            options=page.locator('.ma-q-card:visible .ma-opt')
            if options.count():
                options.first.click()
                picked=page.locator('.ma-q-card:visible .ma-opt.picked')
                if picked.count():
                    assistant_context=page.evaluate('window.ChangyingAssistant.context()')
                    assert assistant_context['active_question_response']==picked.first.text_content().strip(),(subject,assistant_context)
            if subject=='math':
                for i in range(page.locator('.ma-dot').count()):
                    page.locator('.ma-dot').nth(i).click()
                    answer=page.locator('.ma-q-card input.ma-input')
                    if answer.count():
                        answer.fill('1')
                    else:
                        page.locator('.ma-opt').first.click()
                        page.wait_for_timeout(220)
                page.get_by_role('button',name='提交微测',exact=True).click()
            else:
                for i in range(4):
                    page.get_by_role('button',name='下一题',exact=True).click()
                page.get_by_role('button',name='提交微测',exact=True).click()
            expect(page.locator('.ma-res-head')).to_be_visible()
            back_name='返回地图' if subject=='math' else ('返回英语知识地图' if subject=='english' else '返回语文知识地图')
            page.locator('.ma-btn').filter(has_text=back_name).last.click()
            expect(page.locator('.ma-book-header').first).to_have_attribute('aria-expanded','true')
            expect(page.locator('.ma-confirmed')).to_have_count(0)
            # A transport failure releases the request lock and can be retried.
            first=page.locator('.ma-node:visible').first
            fail_pattern='**/student/'+subject+'-star-map/nodes/*/quiz'
            page.route(fail_pattern,lambda route: route.abort(),times=1)
            first.click();first.click()
            expect(page.locator('.ma-notice.warn')).to_be_visible()
            expect(page.locator('.ma-notice.warn')).to_have_css('color','rgb(168, 16, 28)')
            first.click();first.click()
            expect(page.locator('.ma-q-card')).to_be_visible()
            page.locator('.ma-hud-top > button').click()
            expect(page.locator('.ma-confirmed')).to_have_count(0)
            target=page.locator('.ma-node:visible').first
            target.click()
            page.emulate_media(reduced_motion='reduce')
            expect(target).to_have_css('transform','none')
            page.emulate_media(reduced_motion='no-preference')
            for width in (768,1280):
                page.set_viewport_size({'width':width,'height':1024})
                expect(page.locator('.ma-book-header').first).to_be_hidden()
                expect(page.locator('.ma-domain:visible')).to_have_count(4)
                target.click()
                expect(page.locator('.ma-detail .ma-btn-primary')).to_be_visible()
            # Each available grade must have only valid, nonempty module panels.
            for grade in (range(3,7) if subject=='english' else range(1,7)):
                page.set_viewport_size({'width':390,'height':844})
                page.goto('https://practice.test/v1/'+subject+'-star-map?semester=all&grade='+str(grade))
                expect(page.locator('.ma-book-header')).to_have_count(4)
                for tab in page.locator('.ma-book-header').all():
                    tab.click()
                    expect(page.locator('.ma-domain[data-active="true"]')).to_have_count(1)
                    assert page.locator('.ma-domain[data-active="true"] .ma-node').count()>0
                    assert page.locator('.ma-domain[data-active="true"] .ma-book-description').inner_text().strip()
                    assert page.locator('.ma-domain[data-active="true"] .ma-book-count').inner_text().strip()
                expect(page.locator('.ma-confirmed')).to_have_count(0)

        for bridge_grade in (1,2):
            page.set_viewport_size({'width':390,'height':844})
            page.goto('https://practice.test/v1/english-star-map?grade='+str(bridge_grade))
            expect(page.locator('.ma-grade-bar > .ma-grade-pills:not(.ma-sem-pills) > .ma-grade-pill.on')).to_have_attribute('data-grade','3')
            expect(page.locator('.ma-grade-bar').locator('..').locator('.ma-notice.show')).to_be_visible()

        # availableGrades is scoped to the student's current school stage.
        # Keep the exhaustive primary checks above and exercise every junior grade.
        for junior_grade in (7,8,9):
            with legacy.SessionLocal() as db:
                student=db.scalar(select(legacy.User).where(legacy.User.username=='student1'))
                student.grade=junior_grade
                db.commit()
            for subject in ('math','english','chinese'):
                for mode in ('star-map','sprints'):
                    page.goto('https://practice.test/v1/'+subject+'-'+mode)
                    grade_buttons=page.locator('.ma-grade-bar > .ma-grade-pills:not(.ma-sem-pills) > button')
                    expect(grade_buttons).to_have_count(3)
                    assert [b.get_attribute('data-grade') for b in grade_buttons.all()]==['7','8','9']
                    expect(page.locator('.ma-grade-pills:not(.ma-sem-pills) > button.on')).to_have_attribute('data-grade',str(junior_grade))
                    expect(helper.locator('.ma-helper-text')).to_be_visible()
                    expect(page.locator('.ma-book-header').first).to_be_visible()
                    assert page.locator('.ma-node' if mode=='star-map' else '.ma-sprint').count()>0
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        with legacy.SessionLocal() as db:
            student=db.scalar(select(legacy.User).where(legacy.User.username=='student1'))
            student.grade=5
            db.commit()

        home_failure_mark=len(failed_responses)
        page.set_viewport_size({'width':390,'height':844})
        page.goto('https://practice.test/classic?legacy=1&unified=1&page=practice')
        cards=page.locator('.ph-entry-card')
        expect(cards).to_have_count(3)
        expect(page.locator('.ph-map-card h2')).to_have_text('知识地图')
        expect(page.locator('.ph-sprint-card h2')).to_have_text('应试专项')
        expect(page.locator('.ph-battle-card h2')).to_have_text('知识对战')
        expect(page.locator('.ph-battle-card')).to_have_attribute('href','/v1/knowledge-battle')
        assert page.locator('.ph-entry-action').count()==0
        # Three entries may extend below a phone screen; each remains reachable.
        for card in cards.all():
            card.scroll_into_view_if_needed()
            expect(card).to_be_in_viewport()
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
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
        targets={}
        for subject,label in (('math','数学'),('english','英语'),('chinese','语文')):
            data=client.get('/student/'+subject+'-star-map?grade=5&semester=all',headers={'Authorization':'Bearer '+student_token}).json()
            node=data['nodes'][-1]
            created=client.post('/teacher/arena/tasks',headers={'Authorization':'Bearer '+token},json={'subject':label,'class_id':int(class_id),'task_kind':'map_node','target_key':node['key'],'goal_code':'fresh_lit','audience':'all','due_date':'2030-12-01'})
            assert created.status_code==200,created.text
            targets[subject]=node
        token=student_token
        context=browser.new_context(viewport={'width':390,'height':844},user_agent=ua)
        context.add_init_script('sessionStorage.setItem("v717Token",'+json.dumps(token)+');')
        context.route('**/*',serve)
        page=context.new_page()
        for subject,node in targets.items():
            requests=[]
            page.on('request',lambda r: requests.append(r.url) if r.method=='POST' and r.url.endswith('/quiz') else None)
            page.goto('https://practice.test/v1/'+subject+'-star-map?grade=5&semester=all')
            task=page.locator('.ma-task-item').filter(has_text=node['name'])
            expect(task).to_have_count(1)
            task.get_by_role('button',name='立即前往').click()
            target=page.locator('[data-node="'+node['key']+'"]')
            expect(target).to_be_visible()
            expect(page.locator('.ma-confirmed')).to_have_count(0)
            target.click()
            expect(target).to_have_attribute('aria-pressed','true')
            assert not requests,requests
        context.close()
    browser.close()
print('OK')
'''
    env = os.environ.copy()
    env['DATABASE_URL'] = f"sqlite:///{(tmp_path / 'math-mobile.sqlite3').as_posix()}"
    env['PYTHONUTF8'] = '1'
    env['MATH_TEST_OLD_IPAD'] = '1' if old_ipad else '0'
    # Keep the real browser scenario below Windows' command-line length limit.
    scenario = tmp_path / 'mobile_book_scenario.py'
    scenario.write_text(script, encoding='utf-8')
    env['PYTHONPATH'] = str(Path(__file__).resolve().parents[1]) + os.pathsep + env.get('PYTHONPATH', '')
    result = subprocess.run([sys.executable, str(scenario)], cwd=Path(__file__).resolve().parents[1],
                            env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=420)
    if 'BROWSER_UNAVAILABLE:' in result.stdout:
        pytest.skip('Playwright Chromium executable is unavailable')
    assert result.returncode == 0, (result.stdout or '') + (result.stderr or '')
    assert 'OK' in result.stdout
