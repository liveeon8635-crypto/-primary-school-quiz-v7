"""Student Math Star Map reads questions aloud without changing their displayed text."""
import json
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from app import app
from changying.web.math_arena_pages import STAR_MAP_JS


def test_student_math_star_map_route_includes_read_button_and_speech():
    with TestClient(app) as client:
        response = client.get("/v1/math-star-map", headers={"User-Agent": "Math-reading-test-Chrome"})
    assert response.status_code == 200
    assert "function maSpeakStem(" in response.text
    assert "function maBuildStemRow(" in response.text
    assert "maSpeakStem(readText,ageProf,function(message)" in response.text
    with TestClient(app) as client:
        old_ipad = client.get("/v1/math-star-map", headers={
            "User-Agent": "Mozilla/5.0 (iPad; CPU OS 12_5_8 like Mac OS X) AppleWebKit/605.1.15 Version/12.1.2 Mobile/15E148 Safari/604.1",
        })
    assert old_ipad.status_code == 200
    assert old_ipad.headers.get("x-changying-safari12") == "compiled-v1"
    assert "function maSpeakStem(" in old_ipad.text


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_read_button_speaks_clear_mandarin_while_keeping_the_question():
    # Execute the real button and speech functions from the page; a browser supplies the voice list.
    harness = r"""
const assert = require('assert');
const source = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const start = source.indexOf('function maSpeakStem(');
const end = source.indexOf('function maBuildMathKeypad(');
assert(start >= 0 && end > start);
const speech = {last: null, canceled: 0, speaking: false,
  cancel() { this.canceled++; this.speaking = false; }, speak(u) { this.last = u; this.speaking = true; },
  getVoices() { return this.voices; }};
const voices = [{name: 'Other Chinese', lang: 'zh-TW'},
  {name: 'Mandarin Standard', lang: 'zh-CN'},
  {name: 'Mandarin Natural', lang: 'zh-CN'}];
speech.voices = voices;
const window = {speechSynthesis: speech, setTimeout() { return 1; }, clearTimeout() {},
  SpeechSynthesisUtterance: function(text) { this.text = text; }};
function el(tag, attrs, ...children) { return {tag, attrs: attrs || {}, children}; }
const readRow = new Function('window', 'el', source.slice(start, end) + ';return maBuildStemRow;')(window, el);
const text = '解决问题：一辆货车载重 6 吨，已经装了 5600 千克货物，最多还能装多少千克货物？（只填数字）';
const row = readRow({text}, {tier: 'g3_guided', stemReadAloud: true, speechRate: .88});
assert.equal(row.children[0].children[0].attrs.text, text, 'screen question remains unchanged');
row.children[0].children[1].attrs.onclick();
assert.equal(speech.last.text, '一辆货车载重 6 吨，已经装了 5600 千克货物，最多还能装多少千克货物？ 答案填写数字。');
assert.equal(speech.last.voice, voices[2], 'prefer a natural Mandarin voice when available');
assert.equal(speech.last.lang, 'zh-CN');
assert.equal(speech.last.rate, .88, 'respect the grade speech rate');
const extra = readRow({text: '计算：买 0.6 m² 布需要多少元？（保留一位小数，只填数字）', options: ['1 cm²', '2 cm²']},
  {stemReadAloud: true, optionReadAloud: true, speechRate: .85});
extra.children[0].children[1].attrs.onclick();
assert(speech.last.text.includes('0.6 平方米'));
assert(speech.last.text.includes('保留一位小数，答案填写数字'));
assert(speech.last.text.includes('1 平方厘米'));
assert(speech.last.text.includes('2 平方厘米'));
const algebra = readRow({text: '计算：3m + 5 m =（ ）'}, {stemReadAloud: true});
algebra.children[0].children[1].attrs.onclick();
assert(speech.last.text.includes('3m 加 5 米'), 'keep algebra variables distinct from metric units');
assert(speech.last.text.includes('等于 空白处'), 'a blank asks for an answer, not a bracket');
const fraction = readRow({text: '计算：1/5 + 2/5 =（ ）'}, {stemReadAloud: true});
fraction.children[0].children[1].attrs.onclick();
assert(speech.last.text.includes('5分之1 加 5分之2 等于 空白处'));
const rangeText = '在 0～10 的数字顺序中，排在 7 和 9 中间的数是（ ）。';
const range = readRow({text: rangeText}, {stemReadAloud: true});
assert.equal(range.children[0].children[0].attrs.text, rangeText);
range.children[0].children[1].attrs.onclick();
assert(speech.last.text.includes('0 到 10'));
assert(speech.last.text.includes('数是 空白处'));
assert(!speech.last.text.includes('～'));
const format = readRow({text: '计算（写成 a/b 形式）：2/6 + 2/6 ='}, {stemReadAloud: true});
format.children[0].children[1].attrs.onclick();
assert(speech.last.text.includes('写成 分子写a、分母写b的分数形式'));
assert(speech.last.text.includes('6分之2 加 6分之2'));
const angle = readRow({text: '已知 ∠1 = 40°，∠2 =（ ）°。（只填数字）'}, {stemReadAloud: true});
angle.children[0].children[1].attrs.onclick();
assert(speech.last.text.includes('角1 等于 40 度'));
assert(/角2 等于\s*多少度/.test(speech.last.text));
assert(speech.last.text.includes('答案填写数字'));
const symbols = readRow({text: '□ ÷ 4 = 3 …… △，80% 的 ○ 应填（ ）'}, {stemReadAloud: true});
symbols.children[0].children[1].attrs.onclick();
assert(speech.last.text.includes('方框 除以 4 等于 3 余 三角形'));
assert(speech.last.text.includes('百分之80 的 圆圈'));
assert(!/[□○△∠°%+\/]/.test(speech.last.text));
const metric = readRow({text: '判断：1 升（L）等于 1000 毫升（mL），也等于 1 立方分米（dm³）。'}, {stemReadAloud: true});
metric.children[0].children[1].attrs.onclick();
assert(metric.children[0].children[0].attrs.text.includes('1 升（L）'));
assert(speech.last.text.includes('升'));
assert(speech.last.text.includes('毫升'));
assert(speech.last.text.includes('立方分米'));
const sequence = readRow({text: '填空：洗水壶 1 分钟 -> 接水 1 分钟，24300 ≈（ ）万。'}, {stemReadAloud: true});
sequence.children[0].children[1].attrs.onclick();
assert(speech.last.text.includes('分钟 然后 接水'));
assert(speech.last.text.includes('约等于'));
speech.voices = [];
row.children[0].children[1].attrs.onclick();
assert.equal(speech.last.voice, undefined, 'no available voice falls back to browser Mandarin');
assert.equal(speech.last.lang, 'zh-CN');
assert.equal(speech.canceled, 10, 'cancel only replaces a prior active utterance');
console.log('OK');
"""
    result = subprocess.run(
        ["node", "-e", harness], input=json.dumps(STAR_MAP_JS, ensure_ascii=False),
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    assert "OK" in result.stdout
