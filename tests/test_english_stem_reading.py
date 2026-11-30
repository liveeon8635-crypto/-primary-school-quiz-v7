"""English Star Map reads Chinese prompts and English sentences in the right language."""
import json
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from app import app
from changying.web.english_arena_pages import COMMON_ENGLISH_JS


def test_english_star_map_renders_speech_button_on_modern_and_safari12():
    with TestClient(app) as client:
        for agent, old in [
            ("English-reading-test-Chrome", False),
            ("Mozilla/5.0 (iPad; CPU OS 12_5_8 like Mac OS X) AppleWebKit/605.1.15 Version/12.1.2 Mobile/15E148 Safari/604.1", True),
        ]:
            page = client.get("/v1/english-star-map", headers={"User-Agent": agent})
            assert page.status_code == 200
            assert "function eaSpeakStem(" in page.text
            assert "eaSpeakStem(q.text,ageProf.speechRate||0.9,function(message)" in page.text
            if old:
                assert page.headers.get("x-changying-safari12") == "compiled-v1"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_speaking_question_switches_language_and_preserves_mp3_player():
    harness = r"""
const assert = require('assert');
const source = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const start = source.indexOf('var EA_AUDIO_OBJ=null;');
const end = source.indexOf('function eaTopbar(');
const renderStart = source.indexOf('function eaRenderQuestionBody(');
const renderEnd = source.indexOf('function eaAnswer', renderStart);
assert(start >= 0 && end > start && renderStart > 0);
const synth = {spoken: [], cancel() { this.canceled = (this.canceled || 0) + 1; },
  speak(u) { this.spoken.push(u); }, getVoices() { return this.voices; }};
synth.voices = [
  {name: 'Mandarin', lang: 'zh-CN'},
  {name: 'English Natural', lang: 'en-US'},
];
const window = {speechSynthesis: synth, SpeechSynthesisUtterance, setTimeout() { return 1; }, clearTimeout() {}};
function SpeechSynthesisUtterance(text) { this.text = text; }
function el(tag, attrs, ...children) {
  return {tag, attrs: attrs || {}, children, appendChild(child) { this.children.push(child); return child; }};
}
const api = new Function('window', 'SpeechSynthesisUtterance', 'el',
  source.slice(start,end) + ';return {read:eaSpeakStem,stop:eaStopAudio};')(window, SpeechSynthesisUtterance, el);
api.read('选词填空：Look at the giraffe! It is so ____.', .88);
assert.deepEqual(synth.spoken.map(u=>u.lang), ['zh-CN']);
assert.equal(synth.spoken[0].text, '选词填空：');
synth.spoken[0].onend();
assert.equal(synth.spoken[1].lang, 'en-US');
assert.equal(synth.spoken[1].text, 'Look at the giraffe! It is so');
synth.spoken[1].onend();
assert.equal(synth.spoken[2].lang, 'zh-CN');
assert.equal(synth.spoken[2].text, '空白处。');
assert.equal(synth.spoken[1].voice, synth.voices[1]);
assert.equal(synth.spoken[1].rate, .88);
api.read('— How many kites do you see? — ____', .88);
assert.equal(synth.spoken[3].lang, 'en-US');
assert(synth.spoken[3].text.includes('How many kites do you see?'));
synth.spoken[3].onend();
assert.equal(synth.spoken[4].text, '空白处');
const stale = synth.spoken[4];
api.read('根据反义词提示填空：The father is tall, and the baby is ____ (矮的).', .88);
stale.onend();
assert.equal(synth.spoken.length, 6, 'old callbacks cannot continue a new question');
assert.equal(synth.spoken[5].lang, 'zh-CN');
assert.equal(synth.spoken[5].text, '根据反义词提示填空：');
synth.spoken[5].onend();
assert.equal(synth.spoken[6].lang, 'en-US');
assert(synth.spoken[6].text.includes('The father is tall, and the baby is'));
synth.spoken[6].onend();
assert.equal(synth.spoken[7].lang, 'zh-CN');
assert(synth.spoken[7].text.includes('空白处'));
assert(synth.spoken[7].text.includes('矮的'));
api.stop();synth.spoken[7].onend();
assert.equal(synth.spoken.length, 8, 'stopping speech must cancel remaining parts');
assert.equal(synth.spoken.filter(u=>u.lang==='en-US').length, 3);
// The video shows G3-E4-2 question 1: the blank must be spoken without revealing the answer.
const beforeVideoQuestion = synth.spoken.length;
api.read('— Here you are.  — ____', .88);
assert.equal(synth.spoken[beforeVideoQuestion].lang, 'en-US');
assert.equal(synth.spoken[beforeVideoQuestion].text, '— Here you are. —');
synth.spoken[beforeVideoQuestion].onend();
assert.equal(synth.spoken[beforeVideoQuestion+1].lang, 'zh-CN');
assert.equal(synth.spoken[beforeVideoQuestion+1].text, '空白处');
assert(!synth.spoken.slice(beforeVideoQuestion).some(u=>u.text.includes('Thank you!')));
console.log('OK');
"""
    result = subprocess.run(
        ["node", "-e", harness], input=json.dumps(COMMON_ENGLISH_JS, ensure_ascii=False),
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    assert "OK" in result.stdout
