"""Comprehensive tests for mythology companions, tactile/rarity UI, Safari 12 ribbon & auth consistency."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from app import app
from changying.web.mythology_companions import mythology_asset_url
from tests.test_safari12_compat import IPAD

ROOT = Path(__file__).resolve().parents[1]


def test_mythology_assets_strong_cache_and_security():
    assets = (
        "nezha_sprite.png",
        "nezha_avatar.png",
        "wukong_sprite.png",
        "wukong_avatar.png",
        "maliang_sprite.png",
        "maliang_avatar.png",
        "jingwei_sprite.png",
        "jingwei_avatar.png",
    )
    with TestClient(app) as client:
        for name in assets:
            url = mythology_asset_url(name)
            assert url.startswith(f"/v1/mythology-assets/{name}?v=")
            res = client.get(url)
            assert res.status_code == 200, name
            assert res.headers["content-type"] == "image/png"
            assert res.headers["cache-control"] == "public, max-age=31536000, immutable"
            assert res.headers.get("etag")
            assert res.content[:8] == b"\x89PNG\r\n\x1a\n"

            cached = client.get(url, headers={"If-None-Match": res.headers["etag"]})
            assert cached.status_code == 304

        for bad in ("unknown.png", "nezha_sprite.webp", "../safari12.py"):
            assert client.get(f"/v1/mythology-assets/{bad}").status_code == 404

        js_res = client.get("/v1/mythology-companions.js")
        assert js_res.status_code == 200
        assert "application/javascript" in js_res.headers["content-type"]
        assert js_res.headers["cache-control"] == "public, max-age=31536000, immutable"
        js_304 = client.get("/v1/mythology-companions.js", headers={"If-None-Match": js_res.headers["etag"]})
        assert js_304.status_code == 304


def test_companion_mapping_identity_chip_and_board_purity(tmp_path):
    from changying.web.homework_assistant_pages import homework_page_html

    expected_companions = {
        "/v1/math-star-map": "nezha",
        "/v1/math-sprints": "wukong",
        "/v1/chinese-star-map": "maliang",
        "/v1/chinese-sprints": "wukong",
        "/v1/english-star-map": "jingwei",
        "/v1/english-sprints": "wukong",
        "/start": "nezha",
        "/new": "nezha",
        "/workbench": "nezha",
        "/v1/weekend": "maliang",
        "/v1/weekend-plan": "maliang",
        "/v1/weekend-practice": "maliang",
        "/v1/weekend-brief": "maliang",
    }
    with TestClient(app) as client:
        for path, comp in expected_companions.items():
            res = client.get(path)
            assert res.status_code == 200, path
            html = res.text
            assert f'data-cy-companion="{comp}"' in html, f"{path} missing companion {comp}"
            assert not re.search(r'<html[^>]*\bdata-cy-board="1"', html), f"{path} wrongly marked as board"
            assert 'id="cy-mythology-ui-css"' in html
            assert "/v1/mythology-companions.js?v=" in html
            # Ensure no cine overlay keyword leaks into any HTML response
            assert 'id="cy-cine"' not in html and "cinematic" not in html.lower()
            # Ensure trap 2 is respected: never block assistant/effects via html[data-cy-ui="board"]
            assert 'data-cy-ui="board"] #cy-product-assistant' not in html

            if path not in ("/new", "/workbench"):
                assert 'id="cy-product-assistant-fab"' in html, f"{path} missing assistant FAB"
                assert "identityChip" in html, f"{path} missing unified identityChip"
                # Must not duplicate static HTML id="identityChip"
                assert len(re.findall(r'id="identityChip"', html)) <= 1, f"{path} has duplicate identityChip"

        # Verify knowledge-map pages default to Nezha, not Maliang
        from changying.web.knowledge_map_pages import knowledge_map_page_html, student_map_page_html

        assert 'data-cy-companion="nezha"' in knowledge_map_page_html()
        assert 'data-cy-companion="nezha"' in student_map_page_html()

        # Verify homework page HTML (feature-flagged route /v1/homework)
        hw_html = homework_page_html()
        assert 'data-cy-companion="jingwei"' in hw_html
        assert 'id="cy-product-assistant-fab"' in hw_html
        assert len(re.findall(r'id="identityChip"', hw_html)) == 1
        assert "/v1/mythology-companions.js?v=" in hw_html

        # Arena HTML must load companion avatars via versioned URLs, not duplicate inline base64
        for arena_path, avatar_name in (
            ("/v1/math-star-map", "nezha_avatar.png"),
            ("/v1/math-sprints", "wukong_avatar.png"),
            ("/v1/chinese-star-map", "maliang_avatar.png"),
            ("/v1/english-star-map", "jingwei_avatar.png"),
        ):
            arena_html = client.get(arena_path).text
            assert f"/v1/mythology-assets/{avatar_name}?v=" in arena_html
            assert 'window.__CY_HELPER_AVATAR__="data:image/png;base64,' not in arena_html

        # Projector boards must remain strictly clean
        for board_path in ("/v1/weekend-board", "/v1/classroom-board/1"):
            board_html = client.get(board_path).text
            assert re.search(r'<html[^>]*\bdata-cy-board="1"', board_html)
            assert 'id="cy-product-assistant-fab"' not in board_html
            assert 'id="cy-product-assistant-panel"' not in board_html
            assert "/v1/mythology-companions.js" not in board_html


def test_safari12_ribbon_webp_rewrite_and_route_compatibility():
    from changying.web.homework_assistant_pages import homework_page_html
    from changying.web.safari12 import compatible_html

    with TestClient(app) as client:
        modern = client.get("/v1/workspace", headers={"User-Agent": "Mozilla/5.0 Chrome/125.0"})
        assert modern.status_code == 200
        assert '<animateMotion dur="18s"' in modern.text
        assert '<image href="data:image/webp;base64,' in modern.text

        safari_ws = client.get("/v1/workspace", headers={"User-Agent": IPAD})
        assert safari_ws.status_code == 200
        assert safari_ws.headers.get("x-changying-safari12") == "compiled-v1"
        assert "data:image/webp;base64," not in safari_ws.text
        assert "/v1/mythology-assets/nezha_sprite.png?v=" in safari_ws.text
        assert 'xlink:href="/v1/mythology-assets/nezha_sprite.png?v=' in safari_ws.text

        safari_classic = client.get(
            "/classic?legacy=1&unified=1&page=rewards",
            headers={"User-Agent": IPAD},
        )
        assert safari_classic.status_code == 200
        assert "data:image/webp;base64," not in safari_classic.text
        assert "/v1/mythology-assets/nezha_sprite.png?v=" in safari_classic.text

        for extra_route in (
            "/start",
            "/new",
            "/workbench",
            "/parent-accounts",
            "/teacher/ai-settings",
            "/parent/ai-consent-confirm",
            "/v1/math-star-map",
            "/v1/chinese-sprints",
            "/v1/english-star-map",
            "/v1/weekend",
        ):
            r = client.get(extra_route, headers={"User-Agent": IPAD})
            assert r.status_code == 200, f"Safari 12 failed on {extra_route}"
            assert r.headers.get("x-changying-safari12") == "compiled-v1"

        safari_hw = compatible_html(homework_page_html())
        assert "cy-safari12-runtime" in safari_hw


def test_compositor_only_css_rules():
    html = TestClient(app).get("/v1/workspace").text
    css_match = re.search(r'<style id="cy-mythology-ui-css">([\s\S]*?)</style>', html)
    assert css_match, "Mythology CSS block missing"
    css = css_match.group(1)

    assert "cubic-bezier(0.34,1.56,0.64,1)" in css
    assert "skewX(-20deg)" in css
    assert "translate3d(" in css
    assert "html.cy-v1-unified .card.cy-rarity-diamond" in css
    assert "html.cy-v1-unified .card.cy-rarity-gold" in css
    assert "html.cy-v1-unified .card.cy-rarity-silver" in css
    assert ".cy-standalone-pa-fab{" in css and "--cy-feedback-review-lift" in css
    assert "@media(prefers-reduced-motion:reduce)" in css
    assert "box-shadow" not in "\n".join(re.findall(r"transition:[^;}\n]+", css))
    assert "backdrop-filter" not in css
    assert "inset:" not in css
    assert "dvh" not in css


def test_cross_surface_auth_storage_contract():
    # 1. Quick login clears stale localStorage v717Token & v717User
    ql_source = (ROOT / "changying" / "web" / "classroom_quick_login.py").read_text(encoding="utf-8")
    assert "localStorage.removeItem('v717Token');localStorage.removeItem('v717User');" in ql_source

    # 2. Product shell upgraded from old #1e2fbf blue and supports sessionStorage + v717Remember
    ps_html = TestClient(app).get("/new").text
    assert "#1e2fbf" not in ps_html
    assert "#a8101c" in ps_html
    assert "sessionStorage" in ps_html and "v717Remember" in ps_html

    # 3. All targeted surfaces respect v717Remember priority
    for path in ("/start", "/parent-accounts", "/teacher/ai-settings", "/parent/ai-consent-confirm"):
        text = TestClient(app).get(path).text
        assert "localStorage.getItem('v717Remember')==='1'" in text, f"{path} missing v717Remember check"

    for rel_file in (
        "changying/web/weekend_plan_views.py",
        "changying/web/v1_workspace_tabs.py",
        "changying/web/v1_guardian_visibility.py",
        "changying/web/v1_operational.py",
    ):
        src = (ROOT / rel_file).read_text(encoding="utf-8")
        assert "localStorage.getItem('v717Remember')==='1'" in src, f"{rel_file} missing v717Remember priority"


def test_reveal_ceremony_smil_pause_and_keyboard_yield_in_node():
    companion_js = TestClient(app).get("/v1/mythology-companions.js").text
    harness = r"""
const assert = require('assert');
const vm = require('vm');
const fs = require('fs');
const companionCode = fs.readFileSync(0, 'utf8');

function makeNode(tag) {
  const classes = new Set();
  const attrs = {};
  const listeners = {};
  const node = {
    tagName: String(tag || 'DIV').toUpperCase(),
    id: '',
    type: '',
    hidden: false,
    textContent: '',
    style: { cssText: '' },
    children: [],
    parentNode: null,
    offsetParent: {},
    get className() { return Array.from(classes).join(' '); },
    set className(v) {
      classes.clear();
      String(v || '').split(/\s+/).forEach(n => n && classes.add(n));
    },
    get firstChild() { return this.children[0] || null; },
    get nextSibling() {
      if (!this.parentNode) return null;
      const i = this.parentNode.children.indexOf(this);
      return i >= 0 ? (this.parentNode.children[i + 1] || null) : null;
    },
    classList: {
      add(...names) { names.forEach(n => n && classes.add(n)); },
      remove(...names) { names.forEach(n => classes.delete(n)); },
      toggle(n, force) {
        const on = force === undefined ? !classes.has(n) : !!force;
        if (on) classes.add(n); else classes.delete(n);
        return on;
      },
      contains(n) { return classes.has(n); }
    },
    setAttribute(k, v) { attrs[k] = String(v); if (k === 'id') this.id = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; },
    appendChild(child) {
      if (child.parentNode) child.parentNode.removeChild(child);
      child.parentNode = this;
      this.children.push(child);
      return child;
    },
    insertBefore(child, ref) {
      if (child.parentNode) child.parentNode.removeChild(child);
      child.parentNode = this;
      const idx = ref ? this.children.indexOf(ref) : -1;
      if (idx >= 0) this.children.splice(idx, 0, child);
      else this.children.push(child);
      return child;
    },
    removeChild(child) {
      const idx = this.children.indexOf(child);
      if (idx >= 0) { this.children.splice(idx, 1); child.parentNode = null; }
      return child;
    },
    getClientRects() { return this.hidden ? [] : [{ width: 20, height: 20 }]; },
    addEventListener(ev, fn) { (listeners[ev] = listeners[ev] || []).push(fn); },
    fire(ev, payload) { (listeners[ev] || []).slice().forEach(fn => fn(payload || {})); },
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; },
    querySelectorAll(sel) {
      const out = [];
      function walk(el) {
        for (const c of el.children) {
          if (sel === '.ma-res-tier' && c.classList.contains('ma-res-tier')) out.push(c);
          else if (sel === '.ma-pts-gain' && c.classList.contains('ma-pts-gain')) out.push(c);
          else if (sel === '.cy-reveal-spark' && c.classList.contains('cy-reveal-spark')) out.push(c);
          else if (sel === '.cy-reveal-star.lit' && c.classList.contains('cy-reveal-star') && c.classList.contains('lit')) out.push(c);
          else if (sel === 'img.cy-pa-fab-img' && c.tagName === 'IMG' && c.classList.contains('cy-pa-fab-img')) out.push(c);
          walk(c);
        }
      }
      walk(this);
      return out;
    }
  };
  return node;
}

const localStore = {}, sessionStore = {};
const mkStorage = map => ({
  getItem: k => Object.prototype.hasOwnProperty.call(map, k) ? map[k] : null,
  setItem: (k, v) => { map[k] = String(v); },
  removeItem: k => { delete map[k]; }
});

const docListeners = {}, winListeners = {};
const htmlEl = makeNode('html');
const bodyEl = makeNode('body');
const fab = makeNode('button'); fab.id = 'cy-product-assistant-fab'; fab.hidden = false;
const fabImg = makeNode('img'); fabImg.classList.add('cy-pa-fab-img'); fabImg.setAttribute('src', 'data:image/png;base64,NEZHA');
fab.appendChild(fabImg);
const panel = makeNode('section'); panel.id = 'cy-product-assistant-panel'; panel.hidden = false;
bodyEl.appendChild(fab); bodyEl.appendChild(panel);

let paused = 0, unpaused = 0;
const ribbonSvg = makeNode('svg');
ribbonSvg.pauseAnimations = () => { paused++; };
ribbonSvg.unpauseAnimations = () => { unpaused++; };

let reducedMotion = false;
const locationObj = { pathname: '/v1/math-sprints', search: '' };
const documentObj = {
  hidden: false,
  readyState: 'complete',
  activeElement: null,
  documentElement: htmlEl,
  body: bodyEl,
  createElement: makeNode,
  getElementById(id) {
    if (id === 'cy-product-assistant-fab') return fab;
    if (id === 'cy-product-assistant-panel') return panel;
    return null;
  },
  querySelector() { return null; },
  querySelectorAll(sel) {
    if (sel === 'svg.cy-ribbon') return [ribbonSvg];
    return [];
  },
  addEventListener(ev, fn) { (docListeners[ev] = docListeners[ev] || []).push(fn); }
};

const ctx = vm.createContext({
  console,
  setTimeout: fn => setTimeout(fn, 0),
  clearTimeout,
  URLSearchParams,
  location: locationObj,
  navigator: { deviceMemory: 8, hardwareConcurrency: 8 },
  localStorage: mkStorage(localStore),
  sessionStorage: mkStorage(sessionStore),
  document: documentObj,
  state: { page: 'rewards', token: 'tok-1', user: { id: 101, name: '小华', role: 'student' } }
});
let rafClock = 0;
ctx.window = ctx;
ctx.window.addEventListener = (ev, fn) => { (winListeners[ev] = winListeners[ev] || []).push(fn); };
ctx.window.matchMedia = () => ({ matches: reducedMotion });
ctx.window.requestAnimationFrame = cb => { rafClock += 320; cb(rafClock); };

vm.runInContext(companionCode, ctx);

// 1. Companion routing checks
assert.equal(ctx.window.cyGetCompanion().key, 'wukong');
locationObj.pathname = '/v1/chinese-star-map';
assert.equal(ctx.window.cyGetCompanion().key, 'maliang');
locationObj.pathname = '/v1/english-star-map';
assert.equal(ctx.window.cyGetCompanion().key, 'jingwei');
locationObj.pathname = '/v1/math-star-map';
assert.equal(ctx.window.cyGetCompanion().key, 'nezha');
locationObj.pathname = '/classic'; ctx.state.page = 'practice';
assert.equal(ctx.window.cyGetCompanion().key, 'jingwei');
ctx.state.page = 'rewards';
assert.equal(ctx.window.cyGetCompanion().key, 'wukong');

// 2. Reveal ceremony creates <= 8 sparks, stamps tier, rolls points, and removes sparks on animationend
const resHead = makeNode('div');
const tier = makeNode('div'); tier.classList.add('ma-res-tier'); resHead.appendChild(tier);
const pts = makeNode('div'); pts.classList.add('ma-pts-gain'); resHead.appendChild(pts);

ctx.window.cyMountRevealCeremony(resHead, {
  companionKey: 'wukong',
  stars: 3,
  tierCode: 'L4',
  pointsGained: 8,
  pointsBalance: 48
});
assert(resHead.classList.contains('cy-rarity-diamond'));
assert(tier.classList.contains('cy-stamp-pop'));
assert.equal(resHead.querySelectorAll('.cy-reveal-star.lit').length, 3);
const sparks = resHead.querySelectorAll('.cy-reveal-spark');
assert(sparks.length > 0 && sparks.length <= 8);
sparks.forEach(s => s.fire('animationend'));
assert.equal(resHead.querySelectorAll('.cy-reveal-spark').length, 0, 'Sparks must be removed immediately after animationend');

// 3. Reduced motion skips sparks completely
reducedMotion = true;
const resHead2 = makeNode('div');
ctx.window.cyMountRevealCeremony(resHead2, { companionKey: 'nezha', stars: 3 });
assert.equal(resHead2.querySelectorAll('.cy-reveal-spark').length, 0);
reducedMotion = false;

// 4. SMIL pause on document.hidden
documentObj.hidden = true;
docListeners.visibilitychange.forEach(fn => fn());
assert(paused >= 1, 'Ribbon SMIL must pause when hidden');
documentObj.hidden = false;
docListeners.visibilitychange.forEach(fn => fn());
assert(unpaused >= 1, 'Ribbon SMIL must unpause when visible');

// 5. Keyboard focusin yields assistant panel automatically
sessionStore['v717Token'] = 'tok-1';
panel.hidden = false; fab.hidden = true;
const quizInput = makeNode('input'); quizInput.type = 'text';
docListeners.focusin.forEach(fn => fn({ target: quizInput }));
assert(htmlEl.classList.contains('cy-pa-keyboard'));
assert.equal(panel.hidden, true);
assert.equal(fab.hidden, false);

console.log('NODE_CEREMONY_OK');
"""
    res = subprocess.run(
        ["node", "-e", harness],
        input=companion_js,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert "NODE_CEREMONY_OK" in res.stdout


def test_assistant_hidden_state_isolated_by_userid():
    html = TestClient(app).get("/v1/workspace").text
    assert "PA_OFF_KEY=uid?('cyPaHidden:'+uid):'cyPaHidden'" in html
    assert "posKey=()=>{const uid=readUserId();return uid?('cyPaPanelPos:'+uid):'cyPaPanelPos'}" in html

    # Simulate two students on a shared iPad via Node
    harness = r"""
const assert = require('assert');
const store = {};
const localStorage = {
  getItem: k => store[k] || null,
  setItem: (k, v) => { store[k] = String(v); },
  removeItem: k => { delete store[k]; }
};
const sessionStorage = {
  data: {},
  getItem(k) { return this.data[k] || null; },
  setItem(k, v) { this.data[k] = String(v); },
  removeItem(k) { delete this.data[k]; }
};
let paOffClass = false;
const document = {
  documentElement: {
    classList: {
      toggle(cls, on) { if (cls === 'cy-pa-off') paOffClass = !!on; },
      contains(cls) { return cls === 'cy-pa-off' ? paOffClass : false; }
    }
  }
};
const authRemember = () => localStorage.getItem('v717Remember') === '1';
const readUserId = () => {
  const rem = authRemember(), f = rem ? localStorage : sessionStorage, s = rem ? sessionStorage : localStorage;
  const raw = f.getItem('v717User') || s.getItem('v717User');
  if (raw) { const u = JSON.parse(raw); if (u && (u.id || u.userID)) return String(u.id || u.userID); }
  return '';
};
let PA_OFF_KEY = 'cyPaHidden', lastPaKey = '';
const refreshPaKey = () => {
  const uid = readUserId();
  PA_OFF_KEY = uid ? ('cyPaHidden:' + uid) : 'cyPaHidden';
  if (PA_OFF_KEY !== lastPaKey) {
    lastPaKey = PA_OFF_KEY;
    const hidden = localStorage.getItem(PA_OFF_KEY) === '1';
    document.documentElement.classList.toggle('cy-pa-off', hidden);
  }
};
const setPaOff = on => {
  refreshPaKey();
  document.documentElement.classList.toggle('cy-pa-off', on);
  if (on) localStorage.setItem(PA_OFF_KEY, '1');
  else localStorage.removeItem(PA_OFF_KEY);
};

// Student 101 logs in via sessionStorage and hides assistant
localStorage.setItem('v717Remember', '0');
sessionStorage.setItem('v717User', JSON.stringify({ id: 101, name: '甲同学', role: 'student' }));
setPaOff(true);
assert.equal(store['cyPaHidden:101'], '1');
assert.equal(paOffClass, true);

// Student 202 logs in on the same shared tablet -> assistant must NOT be hidden
sessionStorage.setItem('v717User', JSON.stringify({ id: 202, name: '乙同学', role: 'student' }));
refreshPaKey();
assert.equal(PA_OFF_KEY, 'cyPaHidden:202');
assert.equal(paOffClass, false);

// Student 101 logs back in -> hidden preference restored
sessionStorage.setItem('v717User', JSON.stringify({ id: 101, name: '甲同学', role: 'student' }));
refreshPaKey();
assert.equal(paOffClass, true);
console.log('USER_NS_OK');
"""
    res = subprocess.run(["node", "-e", harness], text=True, capture_output=True, timeout=15)
    assert res.returncode == 0, res.stdout + res.stderr
    assert "USER_NS_OK" in res.stdout


def test_standalone_assistant_mount_and_homework_zero_innerhtml():
    from changying.web.homework_assistant_pages import homework_page_html

    hw_html = homework_page_html()
    assert "innerHTML" not in hw_html and "eval(" not in hw_html
    assert "cy-standalone-pa-fab" in hw_html

    with TestClient(app) as client:
        for p in ("/workbench", "/new", "/v1/weekend", "/v1/math-star-map", "/v1/chinese-star-map", "/v1/english-sprints"):
            html = client.get(p).text
            assert "cy-standalone-pa-fab" in html, p
            assert "changying_v1_product_assistant_v1-script" not in html, p
            assert "html.cy-pa-quiz-busy #cy-product-assistant-fab" in html, p
        companion_js = client.get("/v1/mythology-companions.js").text

    assert "innerHTML" not in companion_js and "eval(" not in companion_js

    harness = r"""
const assert = require('assert');
const vm = require('vm');
const fs = require('fs');
const companionCode = fs.readFileSync(0, 'utf8');

const idMap = {};
function makeNode(tag) {
  const classes = new Set();
  const attrs = {};
  const node = {
    tagName: String(tag || 'DIV').toUpperCase(),
    _id: '',
    get id() { return this._id; },
    set id(v) { this._id = String(v); if (v) idMap[String(v)] = this; },
    hidden: false,
    disabled: false,
    value: '',
    textContent: '',
    style: { cssText: '' },
    children: [],
    parentNode: null,
    offsetParent: {},
    onclick: null,
    onkeydown: null,
    get className() { return Array.from(classes).join(' '); },
    set className(v) {
      classes.clear();
      String(v || '').split(/\s+/).forEach(n => n && classes.add(n));
    },
    get firstChild() { return this.children[0] || null; },
    classList: {
      add(...ns) { ns.forEach(n => n && classes.add(n)); },
      remove(...ns) { ns.forEach(n => classes.delete(n)); },
      toggle(n, f) { const on = f === undefined ? !classes.has(n) : !!f; if (on) classes.add(n); else classes.delete(n); return on; },
      contains(n) { return classes.has(n); }
    },
    setAttribute(k, v) { attrs[k] = String(v); if (k === 'id') this.id = v; },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; },
    appendChild(c) { c.parentNode = this; this.children.push(c); return c; },
    insertBefore(c, r) { c.parentNode = this; const i = r ? this.children.indexOf(r) : -1; if (i >= 0) this.children.splice(i, 0, c); else this.children.push(c); return c; },
    getClientRects() { return this.hidden ? [] : [{ width: 10, height: 10 }]; },
    addEventListener() {},
    querySelector(sel) {
      let found = null;
      function walk(el) {
        for (const c of el.children) {
          if (found) return;
          if (sel === 'img.cy-pa-fab-img' && c.tagName === 'IMG' && c.classList.contains('cy-pa-fab-img')) { found = c; return; }
          if (sel === '.cy-pa-head b' && c.tagName === 'B' && c.parentNode && c.parentNode.classList.contains('cy-pa-head')) { found = c; return; }
          if (sel === '.cy-pa-head-actions' && c.classList.contains('cy-pa-head-actions')) { found = c; return; }
          walk(c);
        }
      }
      walk(this);
      return found;
    },
    querySelectorAll() { return []; }
  };
  return node;
}

const localStore = {}, sessionStore = {
  v717Token: 'tok-stu-88',
  v717User: JSON.stringify({ id: 88, name: '小敏', role: 'student' })
};
const mkStorage = m => ({
  getItem: k => Object.prototype.hasOwnProperty.call(m, k) ? m[k] : null,
  setItem: (k, v) => { m[k] = String(v); },
  removeItem: k => { delete m[k]; }
});

const htmlEl = makeNode('html');
const bodyEl = makeNode('body');
const fab = makeNode('button');
fab.id = 'cy-product-assistant-fab';
fab.className = 'cy-standalone-pa-fab';
fab.hidden = true;
const fabImg = makeNode('img');
fabImg.className = 'cy-pa-fab-img';
fab.appendChild(fabImg);
const restore = makeNode('button');
restore.id = 'cy-pa-restore';
restore.className = 'cy-standalone-pa-restore';
restore.hidden = true;
bodyEl.appendChild(fab);
bodyEl.appendChild(restore);

let askedPayload = null;
const ctx = vm.createContext({
  console,
  setTimeout: fn => setTimeout(fn, 0),
  clearTimeout,
  URLSearchParams,
  location: { pathname: '/v1/homework', search: '' },
  navigator: { deviceMemory: 8, hardwareConcurrency: 8 },
  localStorage: mkStorage(localStore),
  sessionStorage: mkStorage(sessionStore),
  fetch: (url, opts) => {
    if (url === '/v1/product-assistant/query') {
      askedPayload = JSON.parse(opts.body);
      return Promise.resolve({
        ok: true,
        json: () => Promise.resolve({ ok: true, reply: '先看已知条件，分两步思考。', cards: [{ title: '自主练习', path: '/classic?page=practice' }] })
      });
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve({}) });
  },
  document: {
    hidden: false,
    readyState: 'complete',
    documentElement: htmlEl,
    body: bodyEl,
    createElement: makeNode,
    getElementById: id => idMap[id] || null,
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener: () => {}
  }
});
ctx.window = ctx;
ctx.window.addEventListener = () => {};
ctx.window.matchMedia = () => ({ matches: false });

vm.runInContext(companionCode, ctx);

const panel = idMap['cy-product-assistant-panel'];
assert(panel, 'Standalone panel must be created');
assert.equal(fab.hidden, false, 'FAB must unhide when authenticated');
assert(fabImg.getAttribute('src').includes('jingwei_avatar.png'), 'Homework FAB must show Jingwei');

// Click FAB -> opens panel
fab.onclick();
assert.equal(panel.hidden, false);
assert.equal(fab.hidden, true);

// Send question
idMap['cy-pa-input'].value = '这道应用题怎么列式？';
idMap['cy-pa-send'].onclick();
setTimeout(() => {
  assert(askedPayload && askedPayload.question === '这道应用题怎么列式？');
  // Click hide button -> namespaces to cyPaHidden:88
  const actions = panel.querySelector('.cy-pa-head-actions');
  const hideBtn = actions.children.find(b => b.textContent === '隐藏');
  hideBtn.onclick();
  assert.equal(localStore['cyPaHidden:88'], '1');
  assert.equal(fab.hidden, true);
  assert.equal(panel.hidden, true);
  assert.equal(restore.hidden, false);

  // Restore button brings panel back
  restore.onclick();
  assert.equal(localStore['cyPaHidden:88'], undefined);
  assert.equal(panel.hidden, false);
  console.log('STANDALONE_PA_OK');
}, 30);
"""
    res = subprocess.run(
        ["node", "-e", harness],
        input=companion_js,
        text=True,
        capture_output=True,
        timeout=20,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert "STANDALONE_PA_OK" in res.stdout


def test_classic_wrongbook_refresh_and_rewards_redeem_race_resilience():
    companion_js = TestClient(app).get("/v1/mythology-companions.js").text
    harness = r"""
const assert = require('assert');
const vm = require('vm');
const fs = require('fs');
const companionCode = fs.readFileSync(0, 'utf8');

const idMap = {};
let mutCallbacks = [];
function notifyMut() { mutCallbacks.slice().forEach(cb => cb()); }

function makeNode(tag) {
  const classes = new Set();
  const attrs = {};
  const listeners = {};
  const node = {
    tagName: String(tag || 'DIV').toUpperCase(),
    _id: '',
    get id() { return this._id; },
    set id(v) {
      if (this._id && idMap[this._id] === this) delete idMap[this._id];
      this._id = String(v || '');
      if (this._id) idMap[this._id] = this;
    },
    hidden: false,
    _text: '',
    get textContent() {
      if (this.children.length === 0) return this._text;
      return this._text + this.children.map(c => c.textContent).join('');
    },
    set textContent(v) {
      this.children.forEach(c => {
        if (c._id && idMap[c._id] === c) delete idMap[c._id];
        c.parentNode = null;
      });
      this.children = [];
      this._text = String(v == null ? '' : v);
    },
    style: { cssText: '' },
    children: [],
    parentNode: null,
    offsetParent: {},
    get className() { return Array.from(classes).join(' '); },
    set className(v) {
      classes.clear();
      String(v || '').split(/\s+/).forEach(n => n && classes.add(n));
    },
    get firstChild() { return this.children[0] || null; },
    get nextSibling() {
      if (!this.parentNode) return null;
      const i = this.parentNode.children.indexOf(this);
      return i >= 0 ? (this.parentNode.children[i + 1] || null) : null;
    },
    classList: {
      add(...ns) { ns.forEach(n => n && classes.add(n)); },
      remove(...ns) { ns.forEach(n => classes.delete(n)); },
      toggle(n, f) { const on = f === undefined ? !classes.has(n) : !!f; if (on) classes.add(n); else classes.delete(n); return on; },
      contains(n) { return classes.has(n); }
    },
    setAttribute(k, v) { attrs[k] = String(v); if (k === 'id') this.id = v; },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; },
    appendChild(c) {
      if (c.parentNode) c.parentNode.removeChild(c);
      c.parentNode = this;
      this.children.push(c);
      if (c._id) idMap[c._id] = c;
      return c;
    },
    insertBefore(c, r) {
      if (c.parentNode) c.parentNode.removeChild(c);
      c.parentNode = this;
      const i = r ? this.children.indexOf(r) : -1;
      if (i >= 0) this.children.splice(i, 0, c);
      else this.children.push(c);
      if (c._id) idMap[c._id] = c;
      return c;
    },
    removeChild(c) {
      const i = this.children.indexOf(c);
      if (i >= 0) {
        this.children.splice(i, 1);
        c.parentNode = null;
        if (c._id && idMap[c._id] === c) delete idMap[c._id];
      }
      return c;
    },
    getClientRects() { return this.hidden ? [] : [{ width: 20, height: 20 }]; },
    addEventListener(ev, fn) { (listeners[ev] = listeners[ev] || []).push(fn); },
    fireClick() { (listeners['click'] || []).forEach(fn => fn({ currentTarget: this })); },
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; },
    querySelectorAll(sel) {
      const out = [];
      function walk(el) {
        for (const c of el.children) {
          if (sel === '.page-head' && c.classList.contains('page-head')) out.push(c);
          else if (sel === '.reward-grid' && c.classList.contains('reward-grid')) out.push(c);
          else if (sel === '.reward-card' && c.classList.contains('reward-card')) out.push(c);
          else if (sel === '.redeemReward' && c.classList.contains('redeemReward')) out.push(c);
          else if (sel === '.section.card' && c.classList.contains('section') && c.classList.contains('card')) out.push(c);
          else if (sel === 'h2' && c.tagName === 'H2') out.push(c);
          else if (sel === '.badge.green' && c.classList.contains('badge') && c.classList.contains('green')) out.push(c);
          else if (sel === '.ma-res-tier' && c.classList.contains('ma-res-tier')) out.push(c);
          else if (sel === '.cy-reveal-spark' && c.classList.contains('cy-reveal-spark')) out.push(c);
          walk(c);
        }
      }
      walk(this);
      return out;
    }
  };
  return node;
}

const htmlEl = makeNode('html');
const bodyEl = makeNode('body');
const pageEl = makeNode('div'); pageEl.id = 'page';
bodyEl.appendChild(pageEl);

const timers = [];
const docListeners = {};
const locationObj = { pathname: '/classic', search: '?legacy=1&unified=1&page=wrongbook' };
const documentObj = {
  hidden: true,
  readyState: 'complete',
  documentElement: htmlEl,
  body: bodyEl,
  createElement: makeNode,
  getElementById: id => idMap[id] || null,
  querySelector: sel => {
    if (sel === 'body > header') return idMap['__hdr'] || null;
    return pageEl.querySelector(sel);
  },
  querySelectorAll: () => [],
  addEventListener: (ev, fn) => { (docListeners[ev] = docListeners[ev] || []).push(fn); }
};

const hdr = makeNode('header'); hdr.id = '__hdr';
const backA = makeNode('a'); hdr.appendChild(backA);
bodyEl.insertBefore(hdr, pageEl);

const ctx = vm.createContext({
  console,
  Date,
  URLSearchParams,
  MutationObserver: function(cb) { this.observe = () => { mutCallbacks.push(cb); }; },
  setTimeout: (fn) => { timers.push(fn); return timers.length; },
  clearTimeout: () => {},
  location: locationObj,
  navigator: { deviceMemory: 8, hardwareConcurrency: 8 },
  localStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
  sessionStorage: {
    getItem: k => k === 'v717Token' ? 'stu-tok' : (k === 'v717User' ? JSON.stringify({ id: 9, name: '小芸', role: 'student' }) : null),
    setItem: () => {},
    removeItem: () => {}
  },
  fetch: () => Promise.resolve({ ok: true, json: () => Promise.resolve({}) }),
  document: documentObj,
  state: { page: 'wrongbook', token: 'stu-tok', user: { id: 9, name: '小芸', role: 'student' } }
});
ctx.window = ctx;
ctx.window.addEventListener = () => {};
ctx.window.matchMedia = () => ({ matches: false });

function flushTimers() {
  const batch = timers.splice(0, timers.length);
  batch.forEach(fn => fn());
}

// A. Boot while backgrounded (document.hidden = true), then switch to foreground
locationObj.pathname = '/v1/homework';
vm.runInContext(companionCode, ctx);
assert.equal(idMap['identityChip'], undefined, 'While hidden, tickAll defers DOM work');
documentObj.hidden = false;
(docListeners['visibilitychange'] || []).forEach(fn => fn());
assert(idMap['identityChip'] && idMap['identityChip'].textContent === '小芸 · 学生', 'Foreground wakeup must hydrate identityChip');

// B. Classic wrongbook: Jingwei strip survives #cy-arena-wb-card async textContent='' wipe
locationObj.pathname = '/classic';
ctx.state.page = 'wrongbook';
const wbHead = makeNode('div'); wbHead.className = 'page-head'; pageEl.appendChild(wbHead);
const wbCard = makeNode('section'); wbCard.id = 'cy-arena-wb-card'; wbCard.textContent = '正在加载…'; pageEl.appendChild(wbCard);
notifyMut(); flushTimers();
assert(idMap['cy-jingwei-wrongbook-hero'], 'Jingwei hero must mount on wrongbook');
// Simulate loadArenaWrong wiping wbCard.textContent = '' when filtering by subject
wbCard.textContent = '';
notifyMut(); flushTimers();
assert(idMap['cy-jingwei-wrongbook-hero'], 'Jingwei hero must NOT be wiped when wbCard refreshes');

// C. Classic rewards: badge stamp + Wukong redeem reveal survives async #page full re-render
ctx.state.page = 'rewards';
function buildRewardsDom() {
  pageEl.textContent = '';
  const ph = makeNode('div'); ph.className = 'page-head'; pageEl.appendChild(ph);
  const badgeCard = makeNode('div'); badgeCard.className = 'section card';
  const bh2 = makeNode('h2'); bh2.textContent = '成长徽章'; badgeCard.appendChild(bh2);
  const bg = makeNode('span'); bg.className = 'badge green'; bg.textContent = '★ 勤学之星'; badgeCard.appendChild(bg);
  pageEl.appendChild(badgeCard);
  const grid = makeNode('div'); grid.className = 'reward-grid';
  const rc = makeNode('div'); rc.className = 'card reward-card';
  const btn = makeNode('button'); btn.className = 'btn primary redeemReward';
  btn.setAttribute('data-name', '神笔笔记本'); btn.setAttribute('data-cost', '100');
  rc.appendChild(btn); grid.appendChild(rc); pageEl.appendChild(grid);
  return { badge: bg, btn };
}
const r1 = buildRewardsDom();
notifyMut(); flushTimers();
assert(idMap['cy-wukong-rewards-hero'], 'Wukong hero must mount on rewards');
assert(r1.badge.classList.contains('cy-stamp-pop'), 'Unlocked growth badge must receive stamp animation');

// Trigger click + POST /student/rewards/5/redeem -> fires BEFORE rewards() re-renders #page
r1.btn.fireClick();
ctx.window.fetch('/student/rewards/5/redeem', { method: 'POST' });
setImmediate(() => {
  // Early timer runs on OLD #page before GET /student/points finishes
  flushTimers();
  assert(idMap['cy-redeem-reveal-card'], 'Initial reveal card mounted');
  // Now rewards() finishes async GETs and wipes #page completely!
  buildRewardsDom();
  assert.equal(idMap['cy-redeem-reveal-card'], undefined, 'Re-render wiped old DOM');
  notifyMut(); flushTimers();
  const survived = idMap['cy-redeem-reveal-card'];
  assert(survived, 'Reveal card must automatically re-mount onto freshly re-rendered #page');
  assert(survived.classList.contains('cy-rarity-diamond'), '100-cost reward must get diamond rarity');
  assert.equal(survived.querySelectorAll('.cy-reveal-spark').length, 0, 'Re-mounted card must not re-spray duplicate sparks');
  console.log('RACE_AND_WRONGBOOK_OK');
});
"""
    res = subprocess.run(
        ["node", "-e", harness],
        input=companion_js,
        text=True,
        capture_output=True,
        timeout=20,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert "RACE_AND_WRONGBOOK_OK" in res.stdout


