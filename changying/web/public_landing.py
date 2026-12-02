"""Three-role public landing page (/welcome and unauthenticated /) for Changying."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

LANDING_ASSETS_DIR = Path(__file__).resolve().parent / "landing_assets"

LANDING_ASSETS: dict[str, str] = {
    "hero-poster.jpg": "image/jpeg",
    "hero-loop.mp4": "video/mp4",
    "promo-full.mp4": "video/mp4",
    "scene-teacher.jpg": "image/jpeg",
    "scene-battle.jpg": "image/jpeg",
    "scene-family.jpg": "image/jpeg",
}

PUBLIC_LANDING_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>长缨辅学 · AI 教学督学与 3D 知识对战数字工具</title>
<style>
:root{--ink:#111827;--muted:#6b7280;--subtle:#9ca3af;--line:rgba(17,24,39,.08);--bg:#fafafa;--card:#ffffff;--brand:#b91c1c;--brand-hover:#991b1b}
*{box-sizing:border-box}
html{-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 -apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei",sans-serif}
a{color:inherit;text-decoration:none}
button{font:inherit}
a:focus-visible,button:focus-visible{outline:2px solid var(--brand);outline-offset:2px}
.nowrap{display:inline-block;white-space:nowrap}
.nav{position:sticky;top:0;z-index:20;background:rgba(250,250,250,.84);border-bottom:1px solid var(--line);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px)}
.nav-in{max-width:1100px;margin:0 auto;height:60px;padding:0 24px;display:flex;align-items:center;justify-content:space-between;gap:16px}
.brand{font-size:17px;font-weight:800;letter-spacing:.4px;color:var(--ink);display:inline-flex;align-items:center;gap:8px}
.brand-dot{width:8px;height:8px;border-radius:999px;background:var(--brand);display:inline-block}
.nav-actions{display:flex;align-items:center;gap:20px}
.nav-login{font-size:14px;font-weight:600;color:var(--muted);transition:color .16s ease}
.nav-login:hover{color:var(--ink)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;padding:10px 18px;border-radius:999px;font-weight:600;font-size:14px;line-height:1.2;border:1px solid transparent;cursor:pointer;transition:transform .16s ease,box-shadow .16s ease,background-color .16s ease,border-color .16s ease,color .16s ease}
.btn:hover{transform:translateY(-1px)}
.btn-nav{padding:8px 16px;font-size:13px;background:var(--ink);color:#fff}
.btn-nav:hover{background:#1f2937}
.btn-primary{padding:13px 24px;font-size:15px;background:linear-gradient(135deg,#b91c1c,#dc2626);color:#fff;box-shadow:0 10px 26px rgba(185,28,28,.32)}
.btn-primary:hover{box-shadow:0 14px 32px rgba(185,28,28,.40)}
.btn-glass{padding:13px 22px;font-size:15px;background:rgba(255,255,255,.14);color:#fff;border-color:rgba(255,255,255,.28);-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px)}
.btn-glass:hover{background:rgba(255,255,255,.22);border-color:rgba(255,255,255,.42)}
.btn-role{width:100%;padding:10px 16px;border-radius:12px;background:#f3f4f6;color:var(--ink);font-size:14px;font-weight:600}
.btn-role:hover{background:#111827;color:#fff}
.wrap{max-width:1100px;margin:0 auto;padding:28px 24px 20px}
.hero{background:#0f172a url('/public/landing-assets/hero-poster.jpg') center right/cover no-repeat;color:#fff;border-radius:28px;padding:64px 56px;position:relative;overflow:hidden;min-height:500px;display:flex;align-items:center;box-shadow:0 24px 60px rgba(15,23,42,.18);border:1px solid rgba(255,255,255,.10)}
.hero-video{position:absolute;top:0;left:0;width:100%;height:100%;object-fit:cover;object-position:center right;z-index:0;pointer-events:none}
.hero-scrim{position:absolute;top:0;left:0;width:100%;height:100%;z-index:1;pointer-events:none;background:linear-gradient(96deg,rgba(10,15,32,.92) 0%,rgba(16,24,48,.78) 46%,rgba(16,24,48,.28) 76%,rgba(10,15,32,.08) 100%)}
.hero-content{position:relative;z-index:2;max-width:620px}
.hero h1{margin:0 0 16px;font-size:44px;font-weight:800;line-height:1.18;letter-spacing:-.02em;text-shadow:0 2px 16px rgba(0,0,0,.28)}
.hero-sub{margin:0 0 32px;color:rgba(255,255,255,.84);font-size:16px;font-weight:500;letter-spacing:.2px;text-shadow:0 1px 8px rgba(0,0,0,.24)}
.hero-cta{display:flex;gap:12px;flex-wrap:wrap;align-items:center}
.hero-note{margin:26px 0 0;font-size:12px;color:rgba(255,255,255,.60);letter-spacing:.2px}
.hero-corner{position:absolute;right:18px;bottom:16px;z-index:3;display:flex;align-items:center;gap:8px}
.hero-ai-badge{display:inline-flex;align-items:center;padding:4px 10px;border-radius:999px;background:rgba(10,15,32,.52);border:1px solid rgba(255,255,255,.18);color:rgba(255,255,255,.78);font-size:11px;font-weight:500}
.hero-bg-toggle,button.hero-bg-toggle{display:inline-flex;align-items:center;gap:4px;padding:4px 10px;min-height:0;border-radius:999px;background:rgba(10,15,32,.58);border:1px solid rgba(255,255,255,.22);color:rgba(255,255,255,.92);font-size:11px;font-weight:600;cursor:pointer}
.hero-bg-toggle:hover{background:rgba(10,15,32,.82)}
.section{margin-top:64px}
.section-head{margin:0 0 24px;font-size:22px;font-weight:700;letter-spacing:-.01em;color:var(--ink)}
.grid3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));grid-gap:24px;gap:24px}
.role-card{background:var(--card);border:1px solid var(--line);border-radius:20px;overflow:hidden;display:flex;flex-direction:column;transition:transform .2s ease,box-shadow .2s ease}
.role-card:hover{transform:translateY(-3px);box-shadow:0 18px 36px rgba(17,24,39,.07)}
.card-art{position:relative;width:100%;padding-top:56.25%;background:#1e293b;overflow:hidden}
.card-art img{position:absolute;top:0;left:0;width:100%;height:100%;object-fit:cover;display:block}
.card-body{padding:22px 24px 24px;display:flex;flex-direction:column;justify-content:space-between;flex:1}
.card-body h3{margin:0 0 8px;font-size:17px;font-weight:700;color:var(--ink)}
.card-body p{margin:0 0 20px;font-size:14px;color:var(--muted);line-height:1.55}
.pricing-strip{background:var(--card);border:1px solid var(--line);border-radius:20px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}
.pricing-col{padding:28px 30px;display:flex;flex-direction:column;gap:8px}
.pricing-col+.pricing-col{border-left:1px solid var(--line)}
.pricing-name{font-size:13px;font-weight:600;color:var(--muted)}
.pricing-val{font-size:28px;font-weight:800;letter-spacing:-.02em;color:var(--ink);line-height:1.2}
.pricing-val small{font-size:13px;font-weight:500;color:var(--muted);margin-left:4px}
.pricing-desc{margin:4px 0 0;font-size:13px;color:var(--muted)}
.compliance-bar{margin-top:24px;padding:0 4px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;font-size:12px;color:var(--muted)}
.foot-link{color:var(--ink);font-weight:600;white-space:nowrap}
.foot-link:hover{text-decoration:underline}
.cy-modal{display:none;position:fixed;top:0;left:0;width:100%;height:100%;z-index:90;align-items:center;justify-content:center;padding:16px}
.cy-modal.is-open{display:flex}
.cy-modal-backdrop{position:absolute;top:0;left:0;width:100%;height:100%;background:rgba(9,13,26,.84);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px)}
.cy-modal-dialog{position:relative;z-index:1;width:100%;max-width:920px;background:#0f172a;color:#fff;border:1px solid rgba(255,255,255,.14);border-radius:20px;overflow:hidden;box-shadow:0 28px 72px rgba(0,0,0,.55)}
.cy-modal-head{padding:14px 20px;display:flex;align-items:center;justify-content:space-between;gap:12px;border-bottom:1px solid rgba(255,255,255,.08)}
.cy-modal-title-wrap{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.cy-modal-title{font-size:15px;font-weight:700}
.cy-modal-ai-tag{font-size:11px;font-weight:500;padding:2px 8px;border-radius:999px;background:rgba(255,255,255,.10);color:rgba(255,255,255,.78)}
.cy-modal-close,button.cy-modal-close{width:32px;height:32px;min-height:0;border-radius:999px;border:1px solid rgba(255,255,255,.20);background:rgba(255,255,255,.08);color:#fff;font-size:15px;font-weight:600;cursor:pointer;display:inline-flex;align-items:center;justify-content:center}
.cy-modal-close:hover{background:rgba(255,255,255,.18)}
.cy-modal-video-wrap{position:relative;width:100%;padding-top:56.25%;background:#020617}
.cy-modal-video{position:absolute;top:0;left:0;width:100%;height:100%;display:block;background:#020617}
.cy-modal-foot{padding:12px 20px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;font-size:13px;color:rgba(255,255,255,.76);border-top:1px solid rgba(255,255,255,.08)}
.cy-modal-foot .btn-primary{padding:9px 18px;font-size:13px}
html.cy-safari12 .hero-video{display:none}
html.cy-safari12 .brand-dot{margin-right:8px}
html.cy-safari12 .nav-actions>*:not(:last-child){margin-right:20px}
html.cy-safari12 .hero-corner>*:not(:last-child){margin-right:8px}
html.cy-safari12 .hero-cta>*{margin-right:12px;margin-bottom:8px}
html.cy-safari12 .pricing-col>*:not(:last-child){margin-bottom:8px}
html.cy-safari12 .cy-modal-title-wrap>*:not(:last-child){margin-right:10px}
html.cy-safari12 .compliance-bar>*:not(:last-child){margin-right:12px}
@media (prefers-reduced-motion:reduce){
  .hero-video{display:none}
  .btn,.role-card{transition:none}
}
@media (max-width:860px){
  .grid3{grid-template-columns:1fr}
  .pricing-strip{grid-template-columns:1fr}
  .pricing-col+.pricing-col{border-left:none;border-top:1px solid var(--line)}
}
@media (max-width:720px){
  .nav-in{padding:0 16px}
  .wrap{padding:16px 16px 16px}
  .hero{padding:36px 22px 64px;min-height:420px;border-radius:22px}
  .hero h1{font-size:30px;line-height:1.25}
  .hero-sub{font-size:14px;margin-bottom:24px;line-height:1.7}
  .hero-note{line-height:1.7}
  .hero-scrim{background:linear-gradient(180deg,rgba(10,15,32,.86) 0%,rgba(16,24,48,.74) 58%,rgba(10,15,32,.88) 100%)}
  .hero-corner{right:12px;bottom:12px}
  .section{margin-top:44px}
  .pricing-col{padding:22px 20px}
}
</style>
</head>
<body>
<header class="nav">
  <div class="nav-in">
    <a class="brand" href="/welcome"><span class="brand-dot" aria-hidden="true"></span>长缨辅学</a>
    <div class="nav-actions">
      <a class="nav-login" href="/v1">登录</a>
      <a class="btn btn-nav" href="/signup">免费开始</a>
    </div>
  </div>
</header>

<main class="wrap">
  <section class="hero" aria-label="长缨辅学产品概览">
    <video id="cyHeroVideo" class="hero-video" autoplay muted loop playsinline webkit-playsinline preload="metadata" poster="/public/landing-assets/hero-poster.jpg" aria-hidden="true">
      <source src="/public/landing-assets/hero-loop.mp4" type="video/mp4">
    </video>
    <div class="hero-scrim" aria-hidden="true"></div>
    <div class="hero-content">
      <h1><span class="nowrap">让督学更轻松，</span><span class="nowrap">让复盘更好玩</span></h1>
      <p class="hero-sub"><span class="nowrap">AI 教师工作台</span> · <span class="nowrap">3D 神话知识对战</span> · <span class="nowrap">免费家长成长报告</span></p>
      <div class="hero-cta">
        <a class="btn btn-primary" href="/signup">免费开通工作台</a>
        <a class="btn btn-glass" href="/v1/training-sandbox">3 分钟免注册演示沙箱</a>
        <button type="button" class="btn btn-glass" id="cyPromoOpenBtn" aria-haspopup="dialog" aria-controls="cyPromoModal">▶ 23 秒看懂长缨</button>
      </div>
      <p class="hero-note"><span class="nowrap">个人基础版免费体验（1师/2班/80生）</span> · <span class="nowrap">22:00-08:00 夜间护眼</span> · <span class="nowrap">学生端 0 广告</span></p>
    </div>
    <div class="hero-corner">
      <span class="hero-ai-badge">AI 生成合成画面</span>
      <button type="button" class="hero-bg-toggle" id="cyHeroToggleBtn" aria-pressed="false" title="暂停或播放背景动效">⏸ 暂停背景</button>
    </div>
  </section>

  <section class="section" aria-label="三角色入口">
    <h2 class="section-head">三个角色，协同成长</h2>
    <div class="grid3">
      <article class="role-card">
        <div class="card-art">
          <img src="/public/landing-assets/scene-teacher.jpg" alt="长缨辅学教师工作台与大屏互动课件场景（AI 生成合成画面）" loading="lazy">
          <span class="hero-ai-badge" style="position:absolute;right:8px;bottom:8px;font-size:10px;padding:2px 6px">AI 生成合成</span>
        </div>
        <div class="card-body">
          <div>
            <h3>托管机构 / 个体工作室老师</h3>
            <p>晚托错题、大屏课件与家长周报一站打通。</p>
          </div>
          <a class="btn btn-role" href="/signup">免费开通工作台</a>
        </div>
      </article>

      <article class="role-card">
        <div class="card-art">
          <img src="/public/landing-assets/scene-battle.jpg" alt="长缨辅学 3D 神话知识对战竞技场场景（AI 生成合成画面）" loading="lazy">
          <span class="hero-ai-badge" style="position:absolute;right:8px;bottom:8px;font-size:10px;padding:2px 6px">AI 生成合成</span>
        </div>
        <div class="card-body">
          <div>
            <h3>小学生自主练习端</h3>
            <p>守护三科知识塔，把错题复盘变成神话闯关。</p>
          </div>
          <a class="btn btn-role" href="/v1/knowledge-battle">进入知识竞技场</a>
        </div>
      </article>

      <article class="role-card">
        <div class="card-art">
          <img src="/public/landing-assets/scene-family.jpg" alt="长缨辅学家长透明共育与成长报告场景（AI 生成合成画面）" loading="lazy">
          <span class="hero-ai-badge" style="position:absolute;right:8px;bottom:8px;font-size:10px;padding:2px 6px">AI 生成合成</span>
        </div>
        <div class="card-body">
          <div>
            <h3>家长透明共育端</h3>
            <p>薄弱点与晚托进度透明可见，成长有迹可循。</p>
          </div>
          <a class="btn btn-role" href="/v1">查看成长报告</a>
        </div>
      </article>
    </div>
  </section>

  <section class="section" id="storefront" aria-label="透明方案">
    <div class="pricing-strip" id="storeGrid">
      <div class="pricing-col">
        <span class="pricing-name">个人免费体验版</span>
        <div class="pricing-val">¥0<small>明示边界</small></div>
        <p class="pricing-desc">限 1 师 / 2 班 / 80 生；含基础作业巩固、错题本与家长报告</p>
      </div>
      <div class="pricing-col">
        <span class="pricing-name">校内同步巩固资源包</span>
        <div class="pricing-val">¥299–¥499<small>/学期</small></div>
        <p class="pricing-desc">语数英同步大屏教具与巩固模板；机构年费 ¥1,980 起</p>
      </div>
      <div class="pricing-col">
        <span class="pricing-name">国产合规 AI 算力卡</span>
        <div class="pricing-val">¥39 / ¥99 / ¥299</div>
        <p class="pricing-desc">500 / 1,500 / 5,500 点明码标价（常规1点/报告3点/视觉5点）</p>
      </div>
    </div>
  </section>

  <section class="section card" aria-label="机构试用与上门演示留资" style="margin-top:24px;padding:24px">
    <h2 style="margin:0 0 8px">机构试用与 10 分钟上门演示预约</h2>
    <p style="margin:0 0 14px;color:var(--muted);font-size:14px">填写机构信息后，顾问将按校区规模提供合规部署与试听演示方案。</p>
    <form id="cyLeadForm" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px">
      <input name="orgName" maxlength="80" required placeholder="机构/工作室名称" style="padding:10px 12px;border:1px solid var(--line);border-radius:10px">
      <input name="contact" maxlength="60" required placeholder="联系人及手机/微信" style="padding:10px 12px;border:1px solid var(--line);border-radius:10px">
      <select name="tier" style="padding:10px 12px;border:1px solid var(--line);border-radius:10px">
        <option value="personal">个人老师体验版</option>
        <option value="studio">中小微晚托/素养机构（1-3 师）</option>
        <option value="school">多校区/学校（3 师以上）</option>
      </select>
      <button type="submit" class="btn btn-primary" style="padding:10px 16px">预约演示</button>
    </form>
    <div id="cyLeadMsg" style="margin-top:10px;font-size:13px;color:var(--muted)"></div>
  </section>

  <div class="compliance-bar" role="note">
    <span>22:00-08:00 夜间护眼 · 儿童信息单独授权 · AI 合成显著标识</span>
    <a class="foot-link" href="/legal/children-privacy">儿童隐私保护规则</a>
  </div>
</main>

<div class="cy-modal" id="cyPromoModal" role="dialog" aria-modal="true" aria-labelledby="cyPromoTitle" aria-hidden="true">
  <div class="cy-modal-backdrop" id="cyPromoBackdrop"></div>
  <div class="cy-modal-dialog">
    <div class="cy-modal-head">
      <div class="cy-modal-title-wrap">
        <strong class="cy-modal-title" id="cyPromoTitle">长缨辅学 · 23 秒产品全景介绍</strong>
        <span class="cy-modal-ai-tag">AI 生成合成画面与配音</span>
      </div>
      <button type="button" class="cy-modal-close" id="cyPromoCloseBtn" aria-label="关闭视频弹窗">✕</button>
    </div>
    <div class="cy-modal-video-wrap">
      <video id="cyPromoVideo" class="cy-modal-video" controls playsinline webkit-playsinline preload="none" poster="/public/landing-assets/hero-poster.jpg" data-src="/public/landing-assets/promo-full.mp4?v=2">
        您的浏览器暂不支持内嵌视频播放，请尝试升级浏览器。
      </video>
    </div>
    <div class="cy-modal-foot">
      <span>AI 教师工作台 · 3D 神话知识对战 · 免费家长成长报告</span>
      <a class="btn btn-primary" href="/signup">免费开通工作台</a>
    </div>
  </div>
</div>

<script>
(function(){
  var heroVideo = document.getElementById("cyHeroVideo");
  var heroToggle = document.getElementById("cyHeroToggleBtn");
  var promoOpen = document.getElementById("cyPromoOpenBtn");
  var promoModal = document.getElementById("cyPromoModal");
  var promoBackdrop = document.getElementById("cyPromoBackdrop");
  var promoClose = document.getElementById("cyPromoCloseBtn");
  var promoVideo = document.getElementById("cyPromoVideo");
  var userPausedHero = false;
  var heroWasPlayingBeforeModal = false;
  var reduceMotion = false;
  var ua = (typeof navigator !== "undefined" && navigator && navigator.userAgent) ? navigator.userAgent : "";
  var isSafari12 = !!document.getElementById("cy-safari12-runtime") ||
    /(?:CPU(?: iPhone)? OS 12[_\\d]*|Version\\/12\\.[\\d.]+.*Safari\\/)/.test(ua);

  function hasClass(el, name) {
    if (!el || !el.className) { return false; }
    var parts = el.className.split(" ");
    for (var i = 0; i < parts.length; i++) {
      if (parts[i] === name) { return true; }
    }
    return false;
  }

  function addClass(el, name) {
    if (!el || hasClass(el, name)) { return; }
    el.className = el.className ? (el.className + " " + name) : name;
  }

  function removeClass(el, name) {
    if (!el || !el.className) { return; }
    var parts = el.className.split(" ");
    var kept = [];
    for (var i = 0; i < parts.length; i++) {
      if (parts[i] && parts[i] !== name) {
        kept.push(parts[i]);
      }
    }
    el.className = kept.join(" ");
  }

  if (isSafari12 && document.documentElement) {
    addClass(document.documentElement, "cy-safari12");
  }

  if (window.matchMedia) {
    try {
      reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    } catch (e) {
      reduceMotion = false;
    }
  }

  function safePlay(videoEl, onFail) {
    if (!videoEl || typeof videoEl.play !== "function") {
      if (onFail) { onFail(); }
      return;
    }
    try {
      var p = videoEl.play();
      if (p && typeof p.catch === "function") {
        p.catch(function(){
          if (onFail) { onFail(); }
        });
      }
    } catch (e) {
      if (onFail) { onFail(); }
    }
  }

  function updateHeroToggle(isPaused) {
    if (!heroToggle) { return; }
    heroToggle.textContent = isPaused ? "▶ 播放背景" : "⏸ 暂停背景";
    heroToggle.setAttribute("aria-pressed", isPaused ? "true" : "false");
  }

  function fallbackHeroToPoster() {
    if (heroVideo) {
      try { heroVideo.pause(); } catch (e) {}
      heroVideo.style.display = "none";
    }
    updateHeroToggle(true);
  }

  if (heroVideo) {
    heroVideo.addEventListener("play", function(){
      updateHeroToggle(false);
    });
    heroVideo.addEventListener("pause", function(){
      updateHeroToggle(true);
    });
    heroVideo.addEventListener("error", function(){
      fallbackHeroToPoster();
    });

    if (reduceMotion || isSafari12) {
      fallbackHeroToPoster();
    } else {
      safePlay(heroVideo, function(){
        fallbackHeroToPoster();
      });
    }
  }

  if (heroToggle && heroVideo) {
    heroToggle.addEventListener("click", function(){
      if (heroVideo.paused) {
        userPausedHero = false;
        heroVideo.style.display = "block";
        safePlay(heroVideo, function(){
          fallbackHeroToPoster();
        });
        if (!heroVideo.paused) {
          updateHeroToggle(false);
        }
      } else {
        userPausedHero = true;
        try { heroVideo.pause(); } catch (e) {}
        updateHeroToggle(true);
      }
    });
  }

  function isModalOpen() {
    return hasClass(promoModal, "is-open");
  }

  function openPromoModal() {
    if (!promoModal) { return; }
    addClass(promoModal, "is-open");
    promoModal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    heroWasPlayingBeforeModal = !!(heroVideo && !heroVideo.paused);
    if (heroWasPlayingBeforeModal) {
      try { heroVideo.pause(); } catch (e) {}
      updateHeroToggle(true);
    }
    if (promoVideo) {
      if (!promoVideo.getAttribute("src")) {
        var src = promoVideo.getAttribute("data-src");
        if (src) {
          promoVideo.setAttribute("src", src);
          try { promoVideo.load(); } catch (e) {}
        }
      }
      safePlay(promoVideo);
    }
    if (promoClose && typeof promoClose.focus === "function") {
      try { promoClose.focus(); } catch (e) {}
    }
  }

  function closePromoModal() {
    if (!promoModal || !isModalOpen()) { return; }
    removeClass(promoModal, "is-open");
    promoModal.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
    if (promoVideo) {
      try { promoVideo.pause(); } catch (e) {}
    }
    var shouldResumeHero = heroWasPlayingBeforeModal && !userPausedHero;
    heroWasPlayingBeforeModal = false;
    if (heroVideo && shouldResumeHero) {
      safePlay(heroVideo, function(){
        fallbackHeroToPoster();
      });
      if (!heroVideo.paused) {
        updateHeroToggle(false);
      }
    } else if (heroVideo) {
      updateHeroToggle(!!heroVideo.paused);
    }
    if (promoOpen && typeof promoOpen.focus === "function") {
      try { promoOpen.focus(); } catch (e) {}
    }
  }

  if (promoOpen) {
    promoOpen.addEventListener("click", openPromoModal);
  }
  if (promoClose) {
    promoClose.addEventListener("click", closePromoModal);
  }
  if (promoBackdrop) {
    promoBackdrop.addEventListener("click", closePromoModal);
  }
  document.addEventListener("keydown", function(e){
    if (!isModalOpen()) { return; }
    var key = e.key || "";
    if (key === "Escape" || key === "Esc" || e.keyCode === 27) {
      closePromoModal();
    }
  });
  var leadForm = document.getElementById("cyLeadForm");
  var leadMsg = document.getElementById("cyLeadMsg");
  if (leadForm) {
    leadForm.addEventListener("submit", function(ev){
      if (ev && ev.preventDefault) { ev.preventDefault(); }
      var org = (leadForm.elements["orgName"] && leadForm.elements["orgName"].value || "").trim();
      var contact = (leadForm.elements["contact"] && leadForm.elements["contact"].value || "").trim();
      var tier = (leadForm.elements["tier"] && leadForm.elements["tier"].value) || "studio";
      if (leadMsg) { leadMsg.textContent = "正在提交预约…"; leadMsg.style.color = "#475569"; }
      var xhr = new XMLHttpRequest();
      xhr.open("POST", "/public/leads", true);
      xhr.setRequestHeader("Content-Type", "application/json");
      xhr.onload = function(){
        var d = null;
        try { d = JSON.parse(xhr.responseText); } catch (_e) {}
        if (xhr.status === 200 && d && d.ok) {
          if (leadMsg) { leadMsg.textContent = d.message || "预约成功，顾问将尽快联系您"; leadMsg.style.color = "#0b8f5a"; }
          leadForm.reset();
        } else {
          if (leadMsg) { leadMsg.textContent = (d && d.detail) || "提交失败，请稍后重试"; leadMsg.style.color = "#b91c1c"; }
        }
      };
      xhr.onerror = function(){
        if (leadMsg) { leadMsg.textContent = "网络异常，请稍后重试"; leadMsg.style.color = "#b91c1c"; }
      };
      xhr.send(JSON.stringify({orgName: org, contact: contact, tier: tier}));
    });
  }
})();
</script>
</body>
</html>
"""


def install_public_landing_views(implementation: Any) -> Any:
    """Register public three-role landing page route /welcome and landing media assets."""
    app = implementation.app
    if getattr(app.state, "public_landing_installed", False):
        return app

    router = APIRouter()

    @router.get("/welcome", response_class=HTMLResponse, include_in_schema=False)
    def public_landing_page():
        return HTMLResponse(
            PUBLIC_LANDING_HTML,
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "X-Changying-Entry": "public-landing",
            },
        )

    @router.get("/login", include_in_schema=False)
    def public_login_redirect():
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/v1", status_code=302)

    @router.post("/public/leads")
    def submit_public_lead(data: dict[str, Any]):
        org_name = str(data.get("orgName") or "").strip()[:80]
        contact = str(data.get("contact") or "").strip()[:60]
        tier = str(data.get("tier") or "studio").strip()[:32]
        if not org_name or not contact:
            raise HTTPException(400, "请填写机构名称和联系方式")
        from changying.services.content_safety import assert_safe_text
        try:
            assert_safe_text(org_name, field_label="机构名称")
        except ValueError as exc:
            raise HTTPException(400, str(exc))
        return {"ok": True, "orgName": org_name, "tier": tier, "message": "已收到预约，顾问将在 1 个工作日内联系您"}

    @router.api_route("/public/landing-assets/{filename}", methods=["GET", "HEAD"], include_in_schema=False)
    def public_landing_asset(filename: str):
        media_type = LANDING_ASSETS.get(filename)
        if not media_type:
            raise HTTPException(status_code=404, detail="Asset not found")
        assets_root = LANDING_ASSETS_DIR.resolve()
        asset_path = (assets_root / filename).resolve()
        if asset_path.parent != assets_root or not asset_path.is_file():
            raise HTTPException(status_code=404, detail="Asset not found")
        return FileResponse(
            path=str(asset_path),
            media_type=media_type,
            headers={
                "Cache-Control": "public, max-age=86400",
                "X-Content-Type-Options": "nosniff",
            },
        )

    app.include_router(router)
    app.state.public_landing_installed = True
    return router


__all__ = [
    "LANDING_ASSETS",
    "LANDING_ASSETS_DIR",
    "PUBLIC_LANDING_HTML",
    "install_public_landing_views",
]
