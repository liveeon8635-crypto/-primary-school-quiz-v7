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
            response = client.request(request.method, url.path + ('?' + url.query if url.query else ''),
                                      headers={'Authorization':'Bearer ' + token, 'User-Agent':ua},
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
        page.locator('.ma-detail .ma-btn-primary').click()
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
        back = page.locator('.ma-topbar-left .ma-link-btn')
        assert '返回地图' in back.inner_text()
        page.evaluate('window.scrollTo(0, 300)')
        quiz_back = page.locator('.ma-quiz-hud .ma-hud-top>button')
        expect(quiz_back).to_be_visible()
        quiz_back_box = quiz_back.bounding_box()
        assert 44 <= quiz_back_box['y'] < 844
        assert quiz_back_box['y'] + quiz_back_box['height'] <= 844
        quiz_back.click()
        assert page.locator('.ma-node').first.is_visible()
        assert '返回练习' in back.inner_text()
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
                            env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    if 'BROWSER_UNAVAILABLE:' in result.stdout:
        pytest.skip('Playwright Chromium executable is unavailable')
    assert result.returncode == 0, (result.stdout or '') + (result.stderr or '')
    assert 'OK' in result.stdout
