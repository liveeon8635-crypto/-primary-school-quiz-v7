"""Actual routes and browser state for the six knowledge-battle music loops."""
from hashlib import sha256
import re

from fastapi.testclient import TestClient
import pytest


SCENES = ("kunlun", "donghai", "penglai", "bronze", "observatory", "zhongkao")


def test_battle_music_routes_serve_distinct_versioned_mp3s_and_credits():
    from app import app

    with TestClient(app) as client:
        page = client.get("/v1/knowledge-battle")
        assert page.status_code == 200
        assert re.search(r'<button[^>]*id="bgmBtn"[^>]*aria-pressed="true"', page.text)
        urls = re.findall(r'"/v1/battle-bgm/([a-z]+)\.mp3\?v=([0-9a-f]{12})"', page.text)
        assert tuple(scene for scene, _ in urls) == SCENES
        assert len({version for _, version in urls}) == 6
        for scene, version in urls:
            url = f"/v1/battle-bgm/{scene}.mp3?v={version}"
            clip = client.get(url)
            assert clip.status_code == 200
            assert clip.headers["content-type"] == "audio/mpeg"
            assert 200_000 < len(clip.content) < 400_000
            assert sha256(clip.content).hexdigest().startswith(version)
            partial = client.get(url, headers={"Range": "bytes=0-31"})
            assert partial.status_code == 206 and partial.content == clip.content[:32]
        assert client.get("/v1/battle-bgm/not-allowed.mp3").status_code == 404
        assert 'id="bgmCredits"' in page.text and "Graciano Choc" in page.text
        for title in ("Concentration", "GameOver or Underwater", "Guzheng City",
                      "Asian Drums", "Odyssey", "Clash Defiant"):
            assert title in page.text
        assert page.text.count('https://creativecommons.org/licenses/by/4.0/') >= 5
        assert 'https://creativecommons.org/publicdomain/zero/1.0/' in page.text


@pytest.mark.parametrize('web_audio', [False, True])
def test_ghost_battle_scene_music_changes_pauses_and_ducks_for_reading(web_audio):
    playwright = pytest.importorskip("playwright.sync_api")
    from changying.web.battle_pages import battle_page_html

    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page.add_init_script("""localStorage.setItem('v717Token','synthetic-test-token');
            localStorage.setItem('cy_battle_scene','kunlun');
            window.AudioContext=undefined;window.webkitAudioContext=undefined;
            window.bgmPlays=[];window.bgmInstances=[];window.reads=[];
            Object.defineProperty(window,'speechSynthesis',{configurable:true,value:{
              cancel:function(){},speak:function(u){reads.push(u)}
            }});
            window.SpeechSynthesisUtterance=function(text){this.text=text};
            window.Audio=function(){this.paused=true;this.volume=1;bgmInstances.push(this)};
            Audio.prototype.play=function(){this.paused=false;bgmPlays.push(this.src);return Promise.resolve()};
            Audio.prototype.pause=function(){this.paused=true};
            """)
        if web_audio:
            page.add_init_script("""
                window.MockAudioContext=function(){this.state='running';this.currentTime=1};
                MockAudioContext.prototype.createMediaElementSource=function(){
                  window.bgmSourceNodes=(window.bgmSourceNodes||0)+1;
                  return {connect:function(){}};
                };
                MockAudioContext.prototype.createGain=function(){
                  return {gain:{setTargetAtTime:function(level){window.bgmGainValue=level}},connect:function(){}};
                };
                """)
            # The two init scripts may run in either order; install the stub after them,
            # on the first trusted gesture, before any AudioContext can be constructed.
            page.add_init_script("""
                document.addEventListener('click',function(){
                  window.AudioContext=window.MockAudioContext;
                },true);
                """)
        current_volume = "window.bgmGainValue" if web_audio else "bgmInstances[0].volume"
        active = {"matchID": 42, "roundCount": 12, "roundIndex": 0, "matchSeconds": 100,
                  "questionSeconds": 20, "secondsRemaining": 20,
                  "question": {"subject": "数学", "text": "两加二等于几", "options": ["二", "四"]}}

        maps = [{"id": key, "name": key, "unlocked": True, "imageUrl": "/map.png"}
                for key in ("chentang", "maliang", "jingwei", "wukong")]

        def route(r):
            url = r.request.url
            if url.endswith("/v1/knowledge-battle"):
                r.fulfill(content_type="text/html; charset=utf-8", body=battle_page_html())
            elif url.endswith("/student/battle/status"):
                r.fulfill(json={"grade": 5, "usedToday": 0, "remainingToday": 5,
                                "dailyLimit": 5, "supported": True, "maps": maps})
            elif url.endswith("/student/arena/tts"):
                r.fulfill(status=503, json={"detail": "simulated TTS unavailable"})
            elif url.endswith("/student/battle/start"):
                r.fulfill(json=active)
            else:
                r.fulfill(status=404, body="")

        page.route("**/*", route)
        page.goto("http://battle.test/v1/knowledge-battle")
        expect = playwright.expect
        music = page.locator("#bgmBtn")
        scene = page.locator("#sceneBtn")
        expect(page.locator("#start")).to_be_enabled()
        assert page.evaluate("bgmInstances.length") == 0
        expect(music).to_have_attribute("aria-pressed", "true")
        for _ in SCENES:
            scene.click()
        assert page.evaluate("bgmPlays.map(x=>x.split('/').pop().split('.')[0])") == list(SCENES[1:] + SCENES[:1])
        assert page.evaluate("bgmInstances.length === 1 && bgmInstances[0].loop")
        if web_audio:
            assert page.evaluate("bgmSourceNodes") == 1
        music.click()
        expect(music).to_have_attribute("aria-pressed", "false")
        assert page.evaluate("bgmInstances[0].paused")
        scene.click()
        assert page.evaluate("bgmPlays.length") == 6
        assert page.evaluate("bgmInstances[0].paused && bgmInstances[0].src.includes('kunlun.mp3')")
        music.click()
        expect(music).to_have_attribute("aria-pressed", "true")
        assert page.evaluate("bgmPlays.at(-1)").startswith("/v1/battle-bgm/donghai.mp3")
        assert page.evaluate("bgmInstances.length === 1 && !bgmInstances[0].paused")
        page.locator(".map-card").filter(has_text="maliang").click()
        assert page.evaluate("bgmPlays.at(-1)").startswith("/v1/battle-bgm/penglai.mp3")

        page.locator("#start").click()
        expect(page.locator("#gamebox")).to_be_visible()
        tts = page.locator("#ttsBtn")
        tts.click()
        page.wait_for_function("reads.length === 1")
        assert page.evaluate(current_volume) == pytest.approx(.10)
        tts.click()
        page.wait_for_function("reads.length === 2")
        page.evaluate("reads[0].onend()")
        assert page.evaluate(current_volume) == pytest.approx(.10)
        page.evaluate("reads[1].onend()")
        assert page.evaluate(current_volume) == pytest.approx(.36)

        music.click()
        tts.click()
        page.wait_for_function("reads.length === 3")
        assert page.evaluate("bgmInstances[0].paused")
        page.evaluate("reads[2].onend()")
        page.evaluate("Object.defineProperty(window,'speechSynthesis',{configurable:true,value:null})")
        with page.expect_response("**/student/arena/tts"):
            tts.click()
        page.wait_for_function(f"{current_volume} === 0.36")
        browser.close()
