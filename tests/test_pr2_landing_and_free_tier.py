"""Tests for PR-2: three-role landing page & free-tier parent report/communication."""

from __future__ import annotations

import os
import re
import subprocess

from fastapi.testclient import TestClient

from changying.domain.commercial import COMMERCIAL_PLANS
from changying.web.public_landing import PUBLIC_LANDING_HTML


def test_free_plan_unlocks_growth_report_and_parent_communication():
    free = COMMERCIAL_PLANS["free"]["features"]
    assert free["growth_profile"] is True
    assert free["growth_report"] is True
    assert free["parent_communication"] is True


def test_unauthenticated_root_redirects_to_welcome_and_renders_three_roles(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'pr2.db'}")
    from app import app

    client = TestClient(app, follow_redirects=False)
    r_root = client.get("/")
    assert r_root.status_code == 307
    assert r_root.headers["location"] == "/welcome"

    r_authed = client.get("/", headers={"Authorization": "Bearer dummy"})
    assert r_authed.status_code == 307
    assert r_authed.headers["location"] == "/v1"

    r_welcome = client.get("/welcome")
    assert r_welcome.status_code == 200
    assert "托管机构 / 个体工作室老师" in r_welcome.text
    assert "小学生自主练习端" in r_welcome.text
    assert "家长透明共育端" in r_welcome.text
    assert "3D 神话知识对战" in r_welcome.text
    assert "/v1/compliance-shell.js" in r_welcome.text

    # Hero splash video/poster, promo cinema modal, role artwork, and AI synthesis notices
    assert "/public/landing-assets/hero-poster.jpg" in r_welcome.text
    assert "/public/landing-assets/hero-loop.mp4" in r_welcome.text
    assert "23 秒看懂长缨" in r_welcome.text
    assert 'id="cyPromoModal"' in r_welcome.text
    assert "/public/landing-assets/promo-full.mp4" in r_welcome.text
    assert 'preload="none"' in r_welcome.text
    for scene in ("scene-teacher.jpg", "scene-battle.jpg", "scene-family.jpg"):
        assert f"/public/landing-assets/{scene}" in r_welcome.text
    assert 'loading="lazy"' in r_welcome.text
    assert "AI 生成合成画面" in r_welcome.text

    # Compliance copy guard: zero forbidden marketing words
    for forbidden in ("应试", "提分", "押题", "保分"):
        assert forbidden not in r_welcome.text, f"Forbidden word leaked into /welcome: {forbidden}"


def test_landing_media_assets_serve_200_range_206_and_reject_invalid(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'pr2_media.db'}")
    from app import app

    client = TestClient(app, follow_redirects=False)

    r_poster = client.get("/public/landing-assets/hero-poster.jpg")
    assert r_poster.status_code == 200
    assert r_poster.headers["content-type"].startswith("image/jpeg")
    assert "max-age=86400" in r_poster.headers.get("cache-control", "")
    assert len(r_poster.content) > 1024

    for scene in ("scene-teacher.jpg", "scene-battle.jpg", "scene-family.jpg"):
        r_scene = client.get(f"/public/landing-assets/{scene}")
        assert r_scene.status_code == 200
        assert r_scene.headers["content-type"].startswith("image/jpeg")

    for video_name in ("hero-loop.mp4", "promo-full.mp4"):
        r_full = client.get(f"/public/landing-assets/{video_name}")
        assert r_full.status_code == 200
        assert r_full.headers["content-type"].startswith("video/mp4")
        assert "max-age=86400" in r_full.headers.get("cache-control", "")

        r_range = client.get(
            f"/public/landing-assets/{video_name}",
            headers={"Range": "bytes=0-1023"},
        )
        assert r_range.status_code == 206
        assert len(r_range.content) == 1024
        assert r_range.headers.get("content-range", "").startswith("bytes 0-1023/")

    for bad in ("does-not-exist.mp4", "public_landing.py", "..%2Fpublic_landing.py", "../public_landing.py"):
        r_bad = client.get(f"/public/landing-assets/{bad}")
        assert r_bad.status_code == 404

    for head_name, expected_type in (("hero-poster.jpg", "image/jpeg"), ("promo-full.mp4", "video/mp4")):
        r_head = client.head(f"/public/landing-assets/{head_name}")
        assert r_head.status_code == 200
        assert r_head.headers["content-type"].startswith(expected_type)
        assert "max-age=86400" in r_head.headers.get("cache-control", "")

    ipad_ua = (
        "Mozilla/5.0 (iPad; CPU OS 12_5_8 like Mac OS X) "
        "AppleWebKit/605.1.15 Version/12.1.2 Mobile/15E148 Safari/604.1"
    )
    r_safari12 = client.get("/welcome", headers={"User-Agent": ipad_ua})
    assert r_safari12.status_code == 200
    assert r_safari12.headers.get("x-changying-safari12") == "compiled-v1"
    assert "cy-safari12-runtime" in r_safari12.text


def test_landing_inline_es5_script_behavior_and_fallbacks():
    match = re.search(r"<script>([\s\S]*?)</script>", PUBLIC_LANDING_HTML)
    assert match, "Expected inline script in PUBLIC_LANDING_HTML"
    js_source = match.group(1)
    assert "innerHTML" not in js_source

    harness = r"""
const assert = require("assert");
const vm = require("vm");
const script = process.env.LANDING_JS;

function runScenario(opts) {
  const els = {};
  function makeEl(id, extra) {
    const handlers = {};
    const el = Object.assign({
      id, className: "", style: {}, attrs: {}, textContent: "",
      addEventListener(k, fn){ (handlers[k] = handlers[k] || []).push(fn); },
      fire(k, ev){ (handlers[k] || []).forEach(fn => fn(ev || {})); },
      getAttribute(k){ return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
      setAttribute(k, v){ this.attrs[k] = String(v); },
      focus(){ this.focused = true; }
    }, extra);
    els[id] = el;
    return el;
  }
  const heroVideo = makeEl("cyHeroVideo", {
    paused: true,
    playCalls: 0,
    play() {
      this.playCalls++;
      if (opts.rejectPlay) return Promise.reject(new Error("blocked"));
      this.paused = false;
      this.fire("play");
      return Promise.resolve();
    },
    pause() {
      this.paused = true;
      this.fire("pause");
    }
  });
  makeEl("cyHeroToggleBtn", { textContent: "⏸ 暂停背景", attrs: {"aria-pressed": "false"} });
  makeEl("cyPromoOpenBtn", {});
  makeEl("cyPromoModal", { className: "cy-modal", attrs: {"aria-hidden": "true"} });
  makeEl("cyPromoBackdrop", {});
  makeEl("cyPromoCloseBtn", {});
  makeEl("cyPromoVideo", {
    paused: true,
    attrs: {"data-src": "/public/landing-assets/promo-full.mp4"},
    load(){ this.loaded = true; },
    play(){ this.paused = false; return Promise.resolve(); },
    pause(){ this.paused = true; }
  });
  if (opts.safari12Runtime) {
    makeEl("cy-safari12-runtime", {});
  }
  const docHandlers = {};
  const docEl = { className: "" };
  const body = { style: {} };
  const ctx = vm.createContext({
    navigator: { userAgent: opts.ua || "Mozilla/5.0 Chrome/120.0" },
    window: {
      matchMedia: () => ({ matches: !!opts.reduceMotion })
    },
    document: {
      documentElement: docEl,
      body,
      getElementById: (id) => els[id] || null,
      addEventListener: (k, fn) => { (docHandlers[k] = docHandlers[k] || []).push(fn); }
    }
  });
  vm.runInContext(script, ctx);
  return { els, docHandlers, docEl, body };
}

(async () => {
  // 1. Modern browser: autoplays hero, lazy-loads promo on open, pauses/resumes hero, ESC closes
  const s1 = runScenario({});
  assert.strictEqual(s1.els.cyHeroVideo.paused, false);
  assert.strictEqual(s1.els.cyPromoVideo.getAttribute("src"), null);
  s1.els.cyPromoOpenBtn.fire("click");
  assert(s1.els.cyPromoModal.className.includes("is-open"));
  assert.strictEqual(s1.els.cyPromoVideo.getAttribute("src"), "/public/landing-assets/promo-full.mp4");
  assert.strictEqual(s1.els.cyPromoVideo.loaded, true);
  assert.strictEqual(s1.els.cyPromoVideo.paused, false);
  assert.strictEqual(s1.els.cyHeroVideo.paused, true);
  s1.docHandlers.keydown.forEach(fn => fn({ key: "Escape", keyCode: 27 }));
  assert(!s1.els.cyPromoModal.className.includes("is-open"));
  assert.strictEqual(s1.els.cyPromoVideo.paused, true);
  assert.strictEqual(s1.els.cyHeroVideo.paused, false);

  // 2. Safari 12 graceful fallback to hero-poster.jpg
  const s2 = runScenario({
    safari12Runtime: true,
    ua: "Mozilla/5.0 (iPad; CPU OS 12_5_8 like Mac OS X) AppleWebKit/605.1.15 Version/12.1.2 Mobile/15E148 Safari/604.1"
  });
  assert(s2.docEl.className.includes("cy-safari12"));
  assert.strictEqual(s2.els.cyHeroVideo.playCalls, 0);
  assert.strictEqual(s2.els.cyHeroVideo.style.display, "none");
  assert.strictEqual(s2.els.cyHeroToggleBtn.attrs["aria-pressed"], "true");

  // 3. prefers-reduced-motion: default paused; manual play + modal open/close stays synchronized
  const s3 = runScenario({ reduceMotion: true });
  assert.strictEqual(s3.els.cyHeroVideo.paused, true);
  assert.strictEqual(s3.els.cyHeroVideo.style.display, "none");
  s3.els.cyHeroToggleBtn.fire("click");
  assert.strictEqual(s3.els.cyHeroVideo.paused, false);
  assert.strictEqual(s3.els.cyHeroToggleBtn.attrs["aria-pressed"], "false");
  s3.els.cyPromoOpenBtn.fire("click");
  assert.strictEqual(s3.els.cyHeroVideo.paused, true);
  assert.strictEqual(s3.els.cyHeroToggleBtn.attrs["aria-pressed"], "true");
  s3.els.cyPromoBackdrop.fire("click");
  assert.strictEqual(s3.els.cyHeroVideo.paused, false);
  assert.strictEqual(s3.els.cyHeroToggleBtn.attrs["aria-pressed"], "false");

  // 4. Autoplay rejection gracefully falls back to hero-poster.jpg
  const s4 = runScenario({ rejectPlay: true });
  await new Promise(r => setTimeout(r, 10));
  assert.strictEqual(s4.els.cyHeroVideo.paused, true);
  assert.strictEqual(s4.els.cyHeroVideo.style.display, "none");
  assert.strictEqual(s4.els.cyHeroToggleBtn.attrs["aria-pressed"], "true");

  console.log("LANDING_JS_OK");
})().catch(err => { console.error(err); process.exit(1); });
"""
    res = subprocess.run(
        ["node", "-e", harness],
        env=dict(os.environ, LANDING_JS=js_source),
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert "LANDING_JS_OK" in res.stdout
