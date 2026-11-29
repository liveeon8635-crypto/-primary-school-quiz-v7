"""Check the rendered arena players count only audio that actually starts."""
import json
import shutil
import subprocess

import pytest

from changying.web.chinese_arena_pages import COMMON_CHINESE_JS, chinese_star_map_page_html
from changying.web.english_arena_pages import COMMON_ENGLISH_JS, english_star_map_page_html


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
@pytest.mark.parametrize(
    ("subject", "source", "page_html", "player"),
    [
        ("语文", COMMON_CHINESE_JS, chinese_star_map_page_html, "caAudioBox"),
        ("英语", COMMON_ENGLISH_JS, english_star_map_page_html, "eaAudioBox"),
    ],
    ids=["chinese", "english"],
)
def test_arena_audio_failure_keeps_last_play_available(subject, source, page_html, player):
    assert f"function {player}" in page_html()
    harness = r"""
const assert = require('assert');
const payload = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const source = payload.source;
const playerName = payload.player;
const audioObjects = [];
let mode = 'reject';
function Audio(url) {
  this.url = url;
  audioObjects.push(this);
  this.play = function() {
    if (mode === 'reject') return Promise.reject(new Error('blocked'));
    return Promise.resolve();
  };
  this.pause = function() {};
}
function el(tag, attrs) {
  return {
    tagName: tag, textContent: attrs && attrs.text || '', disabled: false,
    children: [], appendChild: function(child) { this.children.push(child); return child; }
  };
}
const speech = { cancel: function() {}, speak: function(utterance) { this.last = utterance; } };
const window = { speechSynthesis: speech };
function SpeechSynthesisUtterance(text) { this.text = text; }
const makePlayer = new Function('Audio', 'el', 'window', 'SpeechSynthesisUtterance',
  source + ';return ' + playerName + ';');
const player = makePlayer(Audio, el, window, SpeechSynthesisUtterance);
const counts = {};
const q = { id: 'q1', audioUrl: '/assets/test.mp3', questionType: 'dictation_spell' };
const box = player(q, { maxPlays: 1, playState: counts });
const button = box.children[0];
const message = box.children[box.children.length - 1];
async function check() {
  button.onclick();
  await Promise.resolve();
  assert.equal(counts.q1 || 0, 0, 'rejected play must not use the last chance');
  assert.equal(button.disabled, false, 'retry button must remain enabled');
  assert(message.textContent.includes('点击'), 'show a retry prompt');

  mode = 'resolve';
  button.onclick();
  const playable = audioObjects[audioObjects.length - 1];
  playable.onplaying();
  playable.onplaying();
  assert.equal(counts.q1, 1, 'playing event counts exactly once');
  playable.onended();
  assert.equal(button.disabled, true, 'successful final play reaches the limit');

  const errorCounts = {};
  const errorBox = player(q, { maxPlays: 1, playState: errorCounts });
  errorBox.children[0].onclick();
  const broken = audioObjects[audioObjects.length - 1];
  broken.onerror();
  broken.onplaying();
  assert.equal(errorCounts.q1 || 0, 0, 'media error before playing does not count');
  assert.equal(errorBox.children[0].disabled, false);
  await Promise.resolve();

  if (playerName === 'eaAudioBox') {
    const fallbackCounts = {};
    const fallbackBox = player({ id: 'q2', audioUrl: '/assets/test.mp3', speakTarget: 'Hello' },
      { maxPlays: 1, playState: fallbackCounts });
    fallbackBox.children[0].onclick();
    audioObjects[audioObjects.length - 1].onerror();
    assert.equal(fallbackCounts.q2 || 0, 0, 'speech fallback must start first');
    speech.last.onstart();
    assert.equal(fallbackCounts.q2, 1, 'successful speech fallback counts once');
    speech.last.onend();
    assert.equal(fallbackBox.children[0].disabled, true);
  }
  console.log('OK');
}
check().catch(function(err) { console.error(err); process.exitCode = 1; });
"""
    result = subprocess.run(
        ["node", "-e", harness], input=json.dumps({"source": source, "player": player}, ensure_ascii=False),
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    assert result.returncode == 0, f"{subject}: {result.stdout}\n{result.stderr}"
    assert "OK" in result.stdout
