"""Mythology companions, static PNG cache routes, tactile UI & reveal ceremony.

Provides:
1. Strong-cached same-origin static routes for the 8 Shanghai-Animation-style
   8-bit indexed transparent PNG assets (`Cache-Control: public, max-age=31536000, immutable`).
2. Deterministic companion mapping across all Changying surfaces with zero new DB tables:
   - Nezha (哪吒): global default assistant, header silk ribbon, math star-map, teacher/parent/admin/personal workspaces.
   - Wukong (孙悟空): math/chinese/english exam sprints & Classic student rewards shop / badge reveal.
   - Maliang (神笔马良): chinese star-map & weekend classroom surfaces (excluding projector boards).
   - Jingwei (精卫): english star-map, Classic practice / parent-cheer / wrongbook & after-school homework.
3. Compositor-only tactile buttons, 4-tier Oriental rarity frames, and post-submission
   scroll/chest reveal ceremony, plus Safari 12 WebP->PNG ribbon rewrite and SMIL pause.
"""

from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response

from changying.web.v1_nezha_icons import NEZHA_SPRITE_WEBP_B64
from changying.web.v1_product_assistant import patch_v1_product_assistant

_ASSET_DIR = Path(__file__).with_name("mythology_assets")

_ALLOWED_ASSETS = frozenset(
    {
        "nezha_sprite.png",
        "nezha_avatar.png",
        "wukong_sprite.png",
        "wukong_avatar.png",
        "maliang_sprite.png",
        "maliang_avatar.png",
        "jingwei_sprite.png",
        "jingwei_avatar.png",
    }
)

_IMMUTABLE_CACHE = "public, max-age=31536000, immutable"
_MYTHOLOGY_UI_MARKER = "changying_mythology_companions_v1"


@lru_cache(maxsize=16)
def _asset_payload(filename: str) -> tuple[bytes, str]:
    if filename not in _ALLOWED_ASSETS:
        raise KeyError(filename)
    raw = (_ASSET_DIR / filename).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()[:12]
    return raw, digest


def mythology_asset_url(filename: str) -> str:
    """Return versioned immutable same-origin URL for a mythology PNG."""
    _, digest = _asset_payload(filename)
    return f"/v1/mythology-assets/{filename}?v={digest}"


def _build_asset_map() -> dict[str, dict[str, str]]:
    return {
        "nezha": {
            "key": "nezha",
            "name": "哪吒",
            "title": "三太子哪吒 · 莲火引路",
            "motto": "脚踏风火轮，一步一印点亮真本领！",
            "color": "#a8101c",
            "accent": "#d97706",
            "avatar": mythology_asset_url("nezha_avatar.png"),
            "sprite": mythology_asset_url("nezha_sprite.png"),
        },
        "wukong": {
            "key": "wukong",
            "name": "孙悟空",
            "title": "齐天大圣 · 破障冲霄",
            "motto": "火眼金睛辨题眼，稳扎稳打冲高阶！",
            "color": "#d97706",
            "accent": "#a8101c",
            "avatar": mythology_asset_url("wukong_avatar.png"),
            "sprite": mythology_asset_url("wukong_sprite.png"),
        },
        "maliang": {
            "key": "maliang",
            "name": "神笔马良",
            "title": "神笔马良 · 妙笔点睛",
            "motto": "字句生花落纸稳，笔下乾坤自成章！",
            "color": "#1e4e79",
            "accent": "#0b8f5a",
            "avatar": mythology_asset_url("maliang_avatar.png"),
            "sprite": mythology_asset_url("maliang_sprite.png"),
        },
        "jingwei": {
            "key": "jingwei",
            "name": "精卫",
            "title": "灵鸟精卫 · 衔石攻坚",
            "motto": "日积跬步攻错题，点滴坚持见真章！",
            "color": "#6d3b7d",
            "accent": "#0284c7",
            "avatar": mythology_asset_url("jingwei_avatar.png"),
            "sprite": mythology_asset_url("jingwei_sprite.png"),
        },
    }


_MYTHOLOGY_CSS = r"""<style id="cy-mythology-ui-css">
/* 1. 皇室战争灵感：微立体厚底高光触感按钮（纯合成层 transform/opacity 动画） */
:root{
  --cy-spring:cubic-bezier(0.34,1.56,0.64,1);
  --cy-tactile-hi:inset 0 1px 0 rgba(255,255,255,.42);
}
.btn.primary,button.primary,.ma-btn-primary,.ma-btn-ok,.hero-cta a.primary,a.go:not(.plain),form.build button:not(.alt){
  position:relative;
  background-image:linear-gradient(180deg,rgba(255,255,255,.14) 0%,rgba(0,0,0,.06) 100%);
  box-shadow:var(--cy-tactile-hi),0 4px 0 #7a0b14,0 6px 14px rgba(168,16,28,.20);
  transform:translate3d(0,0,0);
  transition:transform .22s var(--cy-spring),opacity .15s ease;
  will-change:transform;
}
.ma-btn-ok,.btn.green{
  box-shadow:var(--cy-tactile-hi),0 4px 0 #065f3c,0 6px 14px rgba(11,143,90,.20);
}
.hero-cta a.primary{
  box-shadow:inset 0 1px 0 #ffffff,0 4px 0 #d9b8b4,0 8px 18px rgba(70,6,12,.22);
}
/* 教师/家长/个人工作室及小尺寸主按钮采用克制微立体底边，不撑破表单内联排版 */
.btn.primary.small,button.primary.small,.ma-btn-primary.ma-btn-sm,.ma-btn-ok.ma-btn-sm,a.go:not(.plain),form.build button:not(.alt),[data-cy-ui="personal"] button.primary,[data-cy-ui="operator"] button.primary{
  box-shadow:var(--cy-tactile-hi),0 2px 0 #7a0b14,0 4px 10px rgba(168,16,28,.16);
}
/* 精准放行 Classic Unified 主按钮的立体阴影，保留普通小按钮无阴影排版 */
html.cy-v1-unified button.primary:not(.small),html.cy-v1-unified .btn.primary:not(.small),html.cy-v1-unified .btn-primary:not(.small){
  background:linear-gradient(180deg,#be1624 0%,#a8101c 100%)!important;
  border-color:#8a0c16!important;
  box-shadow:var(--cy-tactile-hi),0 4px 0 #750a12,0 6px 15px rgba(168,16,28,.22)!important;
  transform:translate3d(0,0,0);
  transition:transform .22s var(--cy-spring),opacity .15s ease!important;
}
html.cy-v1-unified button.primary.small,html.cy-v1-unified .btn.primary.small{
  background:linear-gradient(180deg,#be1624 0%,#a8101c 100%)!important;
  box-shadow:var(--cy-tactile-hi),0 2px 0 #750a12!important;
  transform:translate3d(0,0,0);
  transition:transform .2s var(--cy-spring),opacity .15s ease!important;
}
@media(hover:hover){
  .btn.primary:hover:not(:disabled),button.primary:hover:not(:disabled),.ma-btn-primary:hover:not(:disabled),.ma-btn-ok:hover:not(:disabled),html.cy-v1-unified button.primary:hover:not(:disabled),html.cy-v1-unified .btn.primary:hover:not(:disabled){
    transform:translate3d(0,-1px,0);
  }
}
.btn.primary:active:not(:disabled),button.primary:active:not(:disabled),.ma-btn-primary:active:not(:disabled),.ma-btn-ok:active:not(:disabled),.hero-cta a.primary:active,a.go:not(.plain):active,form.build button:not(.alt):active,html.cy-v1-unified button.primary:active:not(:disabled),html.cy-v1-unified .btn.primary:active:not(:disabled){
  transition-duration:.05s!important;
  transform:translate3d(0,3px,0)!important;
}
.btn.primary.small:active:not(:disabled),button.primary.small:active:not(:disabled),.ma-btn-primary.ma-btn-sm:active:not(:disabled),html.cy-v1-unified button.primary.small:active:not(:disabled),html.cy-v1-unified .btn.primary.small:active:not(:disabled){
  transition-duration:.05s!important;
  transform:translate3d(0,2px,0)!important;
}

/* 2. 四阶东方稀有度卡框（素卷 / 秘银 / 鎏金 / 虹彩钻阶纯合成层斜向流光） */
.cy-rarity-plain,html.cy-v1-unified .card.cy-rarity-plain{border-color:#e6d8ce!important}
.cy-rarity-silver,html.cy-v1-unified .card.cy-rarity-silver{
  border-color:#94a3b8!important;
  background:linear-gradient(180deg,#ffffff 0%,#f3f7fb 100%)!important;
  box-shadow:inset 0 1px 0 #ffffff,0 3px 0 #cbd5e1,0 6px 16px rgba(51,65,85,.08)!important;
}
.cy-rarity-gold,html.cy-v1-unified .card.cy-rarity-gold{
  border-color:#e5a93c!important;
  background:linear-gradient(180deg,#fffef9 0%,#fef5de 100%)!important;
  box-shadow:inset 0 1px 0 #ffffff,0 3px 0 #d99b26,0 8px 20px rgba(180,83,9,.12)!important;
}
.cy-rarity-diamond,html.cy-v1-unified .card.cy-rarity-diamond{
  position:relative;
  overflow:hidden;
  border-color:#b779f6!important;
  background:linear-gradient(135deg,#fffaff 0%,#f5f2ff 50%,#ecfeff 100%)!important;
  box-shadow:inset 0 1px 0 #ffffff,0 3px 0 #9333ea,0 8px 22px rgba(109,40,217,.14)!important;
}
.cy-rarity-diamond::after{
  content:"";
  position:absolute;
  top:-25%;
  bottom:-25%;
  left:0;
  width:44%;
  pointer-events:none;
  background:linear-gradient(90deg,rgba(255,255,255,0) 0%,rgba(255,255,255,.72) 50%,rgba(255,255,255,0) 100%);
  transform:translate3d(-160%,0,0) skewX(-20deg);
  opacity:0;
  will-change:transform,opacity;
  animation:cyDiamondSheen 4.8s ease-in-out infinite;
}
@keyframes cyDiamondSheen{
  0%,16%{transform:translate3d(-160%,0,0) skewX(-20deg);opacity:0}
  24%{opacity:.85}
  50%{transform:translate3d(280%,0,0) skewX(-20deg);opacity:0}
  100%{transform:translate3d(280%,0,0) skewX(-20deg);opacity:0}
}
.cy-rarity-badge{
  display:inline-flex;
  align-items:center;
  padding:2px 8px;
  border-radius:999px;
  font-size:11px;
  font-weight:800;
  letter-spacing:.03em;
  white-space:nowrap;
}
.cy-rarity-badge.silver{background:#e2e8f0;color:#334155}
.cy-rarity-badge.gold{background:#fef3c7;color:#92400e;border:1px solid #f5cb75}
.cy-rarity-badge.diamond{background:linear-gradient(90deg,#f3e8ff,#e0f2fe);color:#6b21a8;border:1px solid #d8b4fe}

/* 3. 学生端交卷“卷轴/宝箱揭晓”仪式（合成层星章蓄力砸落 + <=10枚星芒微粒播完移除） */
.cy-reveal-stage{
  position:relative;
  display:flex;
  flex-direction:column;
  align-items:center;
  margin:0 auto 10px;
  padding:10px 12px 6px;
  max-width:480px;
}
.cy-reveal-hero-wrap{
  position:relative;
  width:92px;
  height:92px;
  display:flex;
  align-items:center;
  justify-content:center;
}
.cy-reveal-halo{
  position:absolute;
  top:6px;right:6px;bottom:6px;left:6px;
  border-radius:50%;
  background:radial-gradient(circle,rgba(250,204,21,.34) 0%,rgba(250,204,21,0) 72%);
  transform:scale3d(.85,.85,1);
  animation:cyHaloPulse 1.8s ease-out 1;
  pointer-events:none;
}
.cy-reveal-sprite{
  position:relative;
  z-index:2;
  width:84px;
  height:84px;
  object-fit:contain;
  transform:translate3d(0,0,0);
  animation:cyHeroPop .52s var(--cy-spring) both;
}
.cy-reveal-caption{
  margin-top:4px;
  font-size:12.5px;
  font-weight:800;
  color:#8f1d1d;
  background:#fff8eb;
  border:1px solid #f3d299;
  border-radius:999px;
  padding:3px 12px;
}
.cy-reveal-stars{
  display:inline-flex;
  align-items:center;
  justify-content:center;
  margin-top:8px;
}
.cy-reveal-star{
  display:inline-block;
  margin:0 4px;
  font-size:28px;
  line-height:1;
  color:#e2d6c8;
  transform:scale3d(1,1,1);
}
.cy-reveal-star.lit{
  color:#f59e0b;
  text-shadow:0 2px 0 #b45309;
  animation:cyStarSlam .44s var(--cy-spring) both;
}
.cy-reveal-star.s2{animation-delay:.14s}
.cy-reveal-star.s3{animation-delay:.28s}
.cy-stamp-pop{
  animation:cyStampSlam .36s var(--cy-spring) both;
}
.cy-reveal-spark{
  position:absolute;
  left:50%;
  top:46px;
  width:8px;
  height:8px;
  margin:-4px 0 0 -4px;
  border-radius:2px;
  background:#fbbf24;
  pointer-events:none;
  z-index:3;
  will-change:transform,opacity;
}
.cy-reveal-spark.alt{background:#f97316;border-radius:50%}
.cy-reveal-spark.p0{animation:cySpark0 .78s cubic-bezier(.16,1,.3,1) forwards}
.cy-reveal-spark.p1{animation:cySpark1 .78s cubic-bezier(.16,1,.3,1) forwards}
.cy-reveal-spark.p2{animation:cySpark2 .78s cubic-bezier(.16,1,.3,1) forwards}
.cy-reveal-spark.p3{animation:cySpark3 .78s cubic-bezier(.16,1,.3,1) forwards}
.cy-reveal-spark.p4{animation:cySpark4 .78s cubic-bezier(.16,1,.3,1) forwards}
.cy-reveal-spark.p5{animation:cySpark5 .78s cubic-bezier(.16,1,.3,1) forwards}
.cy-reveal-spark.p6{animation:cySpark6 .78s cubic-bezier(.16,1,.3,1) forwards}
.cy-reveal-spark.p7{animation:cySpark7 .78s cubic-bezier(.16,1,.3,1) forwards}
@keyframes cyHeroPop{
  0%{opacity:0;transform:translate3d(0,14px,0) scale3d(.72,.72,1)}
  100%{opacity:1;transform:translate3d(0,0,0) scale3d(1,1,1)}
}
@keyframes cyHaloPulse{
  0%{opacity:0;transform:scale3d(.5,.5,1)}
  45%{opacity:1;transform:scale3d(1.18,1.18,1)}
  100%{opacity:.6;transform:scale3d(1,1,1)}
}
@keyframes cyStarSlam{
  0%{opacity:0;transform:translate3d(0,-16px,0) scale3d(2.15,2.15,1) rotate(-12deg)}
  70%{opacity:1;transform:translate3d(0,2px,0) scale3d(.92,.92,1) rotate(3deg)}
  100%{opacity:1;transform:translate3d(0,0,0) scale3d(1,1,1) rotate(0deg)}
}
@keyframes cyStampSlam{
  0%{opacity:0;transform:scale3d(1.55,1.55,1) rotate(-4deg)}
  68%{opacity:1;transform:scale3d(.95,.95,1) rotate(1deg)}
  100%{opacity:1;transform:scale3d(1,1,1) rotate(0deg)}
}
@keyframes cySpark0{0%{opacity:1;transform:translate3d(0,0,0) scale3d(1,1,1) rotate(45deg)}100%{opacity:0;transform:translate3d(-66px,-42px,0) scale3d(.25,.25,1) rotate(135deg)}}
@keyframes cySpark1{0%{opacity:1;transform:translate3d(0,0,0) scale3d(1,1,1) rotate(0deg)}100%{opacity:0;transform:translate3d(68px,-40px,0) scale3d(.25,.25,1) rotate(90deg)}}
@keyframes cySpark2{0%{opacity:1;transform:translate3d(0,0,0) scale3d(1,1,1) rotate(20deg)}100%{opacity:0;transform:translate3d(-44px,-68px,0) scale3d(.25,.25,1) rotate(110deg)}}
@keyframes cySpark3{0%{opacity:1;transform:translate3d(0,0,0) scale3d(1,1,1) rotate(20deg)}100%{opacity:0;transform:translate3d(46px,-66px,0) scale3d(.25,.25,1) rotate(110deg)}}
@keyframes cySpark4{0%{opacity:1;transform:translate3d(0,0,0) scale3d(1,1,1) rotate(45deg)}100%{opacity:0;transform:translate3d(-74px,8px,0) scale3d(.25,.25,1) rotate(140deg)}}
@keyframes cySpark5{0%{opacity:1;transform:translate3d(0,0,0) scale3d(1,1,1) rotate(45deg)}100%{opacity:0;transform:translate3d(76px,10px,0) scale3d(.25,.25,1) rotate(140deg)}}
@keyframes cySpark6{0%{opacity:1;transform:translate3d(0,0,0) scale3d(1,1,1) rotate(15deg)}100%{opacity:0;transform:translate3d(-34px,38px,0) scale3d(.25,.25,1) rotate(95deg)}}
@keyframes cySpark7{0%{opacity:1;transform:translate3d(0,0,0) scale3d(1,1,1) rotate(15deg)}100%{opacity:0;transform:translate3d(36px,36px,0) scale3d(.25,.25,1) rotate(95deg)}}

/* 4. 神话伙伴配色环框、跨表面统一身份胶囊与作答/键盘自动收起避让 */
html[data-cy-companion="wukong"] #cy-product-assistant-fab{
  background:radial-gradient(circle at 30% 25%,#fbbf24,#b45309)!important;
  border-color:#fde68a!important;
  box-shadow:0 10px 26px rgba(180,83,9,.36)!important;
}
html[data-cy-companion="maliang"] #cy-product-assistant-fab{
  background:radial-gradient(circle at 30% 25%,#2dd4bf,#1e4e79)!important;
  border-color:#a7f3d0!important;
  box-shadow:0 10px 26px rgba(30,78,121,.34)!important;
}
html[data-cy-companion="jingwei"] #cy-product-assistant-fab{
  background:radial-gradient(circle at 30% 25%,#38bdf8,#6d3b7d)!important;
  border-color:#bae6fd!important;
  box-shadow:0 10px 26px rgba(109,59,125,.34)!important;
}
.cy-identity-pill{
  display:inline-flex;
  align-items:center;
  padding:5px 12px;
  border-radius:999px;
  background:#fdf3ef;
  border:1px solid #ebd2ca;
  color:#8f101a;
  font-size:12.5px;
  font-weight:750;
  max-width:200px;
  overflow:hidden;
  text-overflow:ellipsis;
  white-space:nowrap;
}
.cy-companion-strip{
  display:flex;
  align-items:center;
  padding:10px 14px;
  margin:0 0 14px;
  border-radius:14px;
  border:1px solid #ead8cb;
  background:linear-gradient(135deg,#fffcf8 0%,#fdf4ec 100%);
  box-shadow:0 4px 14px rgba(56,28,24,.05);
}
.cy-companion-strip img{
  width:44px;
  height:44px;
  border-radius:50%;
  object-fit:cover;
  border:2px solid #d97706;
  background:#fff;
  margin-right:12px;
  flex-shrink:0;
}
.cy-companion-strip b{display:block;font-size:13px;color:#a8101c;margin-bottom:2px}
.cy-companion-strip span{display:block;font-size:13px;color:#3f3536;line-height:1.45}
html.cy-pa-dock-open #cy-product-assistant-fab{
  bottom:146px!important;
  bottom:calc(146px + env(safe-area-inset-bottom))!important;
  bottom:max(calc(146px + env(safe-area-inset-bottom)),calc(var(--cy-feedback-review-lift,0px) + 64px))!important;
}
html.cy-pa-quiz-busy #cy-product-assistant-fab{
  display:none!important;
}
html.cy-pa-quiz-busy .cy-standalone-pa-restore{
  bottom:8px;
  bottom:calc(8px + env(safe-area-inset-bottom));
  bottom:max(calc(8px + env(safe-area-inset-bottom)),var(--cy-feedback-review-lift,0px));
  right:10px;
  min-height:26px;
  padding:2px 9px;
  font-size:11.5px;
  opacity:.82;
}
html.cy-pa-keyboard #cy-product-assistant-fab{
  transform:scale3d(.76,.76,1);
  opacity:.58;
  right:8px!important;
}
html.cy-pa-keyboard #cy-product-assistant-panel{
  max-height:48vh!important;
}

/* 4b. 轻量独立神话长缨助手（Arena / 周末课 / 晚托共用，纯外链 ES5 驱动） */
.cy-standalone-pa-fab{
  position:fixed;
  right:18px;
  bottom:18px;
  bottom:calc(18px + env(safe-area-inset-bottom));
  bottom:max(calc(18px + env(safe-area-inset-bottom)),var(--cy-feedback-review-lift,0px));
  z-index:2050;
  width:54px;
  height:54px;
  min-height:0;
  padding:3px;
  border-radius:999px;
  border:2px solid #f7d999;
  background:radial-gradient(circle at 30% 25%,#d9322c,#9f0f19);
  box-shadow:0 10px 26px rgba(139,13,22,.34);
  cursor:pointer;
  transform:translate3d(0,0,0);
  transition:transform .2s var(--cy-spring),opacity .15s ease;
}
.cy-standalone-pa-fab:active{transform:translate3d(0,2px,0) scale3d(.96,.96,1)}
.cy-standalone-pa-fab img.cy-pa-fab-img{
  width:100%;
  height:100%;
  border-radius:999px;
  object-fit:cover;
  display:block;
  background:#fffaf2;
}
.cy-standalone-pa-restore{
  position:fixed;
  right:12px;
  bottom:14px;
  bottom:calc(14px + env(safe-area-inset-bottom));
  bottom:max(calc(14px + env(safe-area-inset-bottom)),var(--cy-feedback-review-lift,0px));
  z-index:2050;
  min-height:30px;
  padding:4px 11px;
  border-radius:999px;
  border:1px solid #e6d4c6;
  background:#fffaf4;
  color:#8f101a;
  font-size:12px;
  font-weight:750;
  cursor:pointer;
  box-shadow:0 4px 12px rgba(45,18,16,.12);
}
.cy-standalone-pa-panel{
  position:fixed;
  right:18px;
  bottom:20px;
  bottom:calc(20px + env(safe-area-inset-bottom));
  bottom:max(calc(20px + env(safe-area-inset-bottom)),calc(var(--cy-feedback-review-lift,0px) + 56px));
  z-index:2055;
  width:356px;
  max-width:calc(100vw - 24px);
  max-height:74vh;
  display:flex;
  flex-direction:column;
  background:#fffdf9;
  border:1px solid #e5d2c4;
  border-radius:18px;
  box-shadow:0 18px 44px rgba(42,16,16,.22);
  overflow:hidden;
  color:#231b1c;
  font-size:14px;
}
.cy-standalone-pa-fab[hidden],.cy-standalone-pa-restore[hidden],.cy-standalone-pa-panel[hidden]{
  display:none!important;
}
.cy-standalone-pa-panel .cy-pa-head{
  display:flex;
  align-items:center;
  justify-content:space-between;
  padding:10px 12px;
  background:linear-gradient(135deg,#fff6ee 0%,#fbead8 100%);
  border-bottom:1px solid #ecd9c9;
}
.cy-standalone-pa-panel .cy-pa-head b{font-size:14px;color:#8f101a}
.cy-standalone-pa-panel .cy-pa-head-actions{display:inline-flex;align-items:center}
.cy-standalone-pa-panel .cy-pa-head-actions button{
  min-height:28px;
  padding:3px 8px;
  margin-left:5px;
  border-radius:8px;
  border:1px solid #dfc8b8;
  background:#fff;
  color:#4b3b3d;
  font-size:12px;
  font-weight:650;
  cursor:pointer;
}
.cy-spa-tabs{
  display:flex;
  padding:6px 10px 0;
  background:#fffaf4;
  border-bottom:1px solid #efe1d5;
}
.cy-spa-tabs button{
  min-height:32px;
  padding:4px 12px;
  margin-right:6px;
  border:1px solid transparent;
  border-bottom:0;
  border-radius:10px 10px 0 0;
  background:transparent;
  color:#6c5c5e;
  font-size:13px;
  font-weight:700;
  cursor:pointer;
}
.cy-spa-tabs button.active{
  background:#fffdf9;
  border-color:#efe1d5;
  color:#a8101c;
}
.cy-spa-body{
  padding:10px 12px 12px;
  overflow-y:auto;
  display:flex;
  flex-direction:column;
}
.cy-spa-body[hidden]{display:none!important}
.cy-spa-quick{display:flex;flex-wrap:wrap;margin:0 -3px 8px}
.cy-spa-quick button{
  min-height:28px;
  padding:3px 9px;
  margin:3px;
  border-radius:999px;
  border:1px solid #e7d4c6;
  background:#fff8f0;
  color:#7c1d1d;
  font-size:12px;
  cursor:pointer;
}
.cy-spa-chat{
  max-height:220px;
  overflow-y:auto;
  padding:4px 0;
  margin-bottom:8px;
}
.cy-spa-msg{
  padding:8px 11px;
  margin:0 0 7px;
  border-radius:12px;
  line-height:1.5;
  font-size:13.5px;
  white-space:pre-wrap;
  word-break:break-word;
}
.cy-spa-msg.assistant{background:#f9f1e8;color:#2b2122;border:1px solid #ede0d3}
.cy-spa-msg.user{background:#a8101c;color:#fff;margin-left:28px}
.cy-spa-guides{margin:2px 0 8px}
.cy-spa-guide-link{
  display:block;
  padding:7px 10px;
  margin:0 0 5px;
  border-radius:10px;
  border:1px solid #e7d4c6;
  background:#fffaf4;
  color:#8f101a;
  text-decoration:none;
  font-size:12.5px;
  font-weight:700;
}
.cy-spa-guide-link small{display:block;color:#6c5c5e;font-weight:400;margin-top:2px}
.cy-spa-compose{display:flex;align-items:flex-end}
.cy-spa-compose textarea{
  flex:1 1 auto;
  min-height:54px;
  max-height:110px;
  padding:8px 10px;
  border-radius:10px;
  border:1px solid #dfd2c8;
  font-size:13.5px;
  resize:vertical;
}
.cy-spa-compose button{
  min-height:40px;
  margin-left:8px;
  padding:6px 14px;
  flex-shrink:0;
}

/* 5. 大屏纯净豁免 + 低硬件/减少动态效果降级 */
html[data-cy-board="1"] #cy-product-assistant-fab,
html[data-cy-board="1"] #cy-product-assistant-panel,
html[data-cy-board="1"] #cy-pa-restore,
html[data-cy-board="1"] #cy-pa-processed-notice{
  display:none!important;
}
html.cy-motion-lite .cy-rarity-diamond::after,
html[data-cy-board="1"] .cy-rarity-diamond::after{
  animation:none!important;
  display:none!important;
}
@media(prefers-reduced-motion:reduce){
  .btn.primary,button.primary,.ma-btn-primary,.ma-btn-ok,html.cy-v1-unified button.primary,html.cy-v1-unified .btn.primary{
    transition:none!important;
    transform:none!important;
  }
  .cy-rarity-diamond::after,.cy-reveal-spark,.cy-reveal-halo{
    animation:none!important;
    display:none!important;
  }
  .cy-reveal-sprite,.cy-reveal-star.lit,.cy-stamp-pop{
    animation:none!important;
  }
}
</style>"""


_MYTHOLOGY_JS_TEMPLATE = r"""/* Pure ES5 shared mythology companion, rarity, reveal ceremony & auth/motion controller. */
(function(){
  if(window.__cyMythologyInstalled)return;
  if(typeof document==='undefined'||!document||!document.documentElement)return;
  window.__cyMythologyInstalled=true;

  var COMPANIONS=__COMPANIONS_JSON__;
  var ROLE_LABELS={teacher:'教师',student:'学生',parent:'家长',admin:'管理员'};
  var defaultNezhaFabSrc='';

  function isBoardRoute(){
    var p=String(location.pathname||'');
    if(p==='/v1/weekend-board'||p.indexOf('/v1/classroom-board/')===0)return true;
    return document.documentElement.getAttribute('data-cy-board')==='1';
  }
  if(isBoardRoute()){
    document.documentElement.setAttribute('data-cy-board','1');
    return;
  }

  function prefersReducedMotion(){
    try{return !!(window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches)}catch(_e){return false}
  }
  function isLowEndHardware(){
    try{
      if(document.getElementById('cy-safari12-runtime'))return true;
      var mem=Number(navigator.deviceMemory||0);
      var cores=Number(navigator.hardwareConcurrency||0);
      if((mem>0&&mem<=2)||(cores>0&&cores<=2))return true;
    }catch(_e){}
    return false;
  }

  function getLS(){try{return typeof localStorage!=='undefined'?localStorage:null}catch(_e){return null}}
  function getSS(){try{return typeof sessionStorage!=='undefined'?sessionStorage:null}catch(_e){return null}}
  function authRemembered(){
    var ls=getLS();
    try{return !!(ls&&ls.getItem('v717Remember')==='1')}catch(_e){return false}
  }
  function readStoredToken(){
    try{
      var ls=getLS(),ss=getSS();
      var rem=authRemembered();
      var first=rem?ls:ss,second=rem?ss:ls;
      var t=(first&&first.getItem('v717Token'))||(second&&second.getItem('v717Token'))||(ss&&ss.getItem('v6Token'))||(ls&&ls.getItem('v6Token'))||'';
      if(!t){
        try{if(typeof state!=='undefined'&&state&&state.token)t=String(state.token)}catch(_e2){}
      }
      return (t&&t!=='demo')?String(t):'';
    }catch(_e){return ''}
  }
  function readStoredUser(){
    try{
      if(typeof state!=='undefined'&&state&&state.user&&state.user.id)return state.user;
    }catch(_e){}
    try{
      if(window.__CY_ARENA_USER__&&(window.__CY_ARENA_USER__.userID||window.__CY_ARENA_USER__.id)){
        var au=window.__CY_ARENA_USER__;
        return {id:au.userID||au.id,name:au.name||'',role:au.role||'student',grade:au.grade||null};
      }
    }catch(_e2){}
    try{
      var ls=getLS(),ss=getSS();
      var rem=authRemembered();
      var first=rem?ls:ss,second=rem?ss:ls;
      var raw=(first&&first.getItem('v717User'))||(second&&second.getItem('v717User'))||(ss&&ss.getItem('v6User'))||(ls&&ls.getItem('v6User'))||'';
      return raw?JSON.parse(raw):null;
    }catch(_e3){return null}
  }
  function currentUserId(){
    var u=readStoredUser();
    var id=u&&(u.id||u.userID);
    return id?String(id):'';
  }
  function motionPrefKey(){
    var uid=currentUserId();
    return uid?('cyMotionLite:'+uid):'cyMotionLite';
  }
  function isMotionLite(){
    if(prefersReducedMotion()||isLowEndHardware())return true;
    var ls=getLS();
    try{return !!(ls&&ls.getItem(motionPrefKey())==='1')}catch(_e){return false}
  }
  function syncMotionClass(){
    var lite=isMotionLite();
    document.documentElement.classList.toggle('cy-motion-lite',lite);
    var btn=document.getElementById('cy-pa-motion-toggle');
    if(btn){
      btn.textContent=lite?'动效:简':'动效:全';
      btn.title=lite?'当前为精简动效模式；点击开启完整流光动效':'当前为完整动效模式；点击切换精简动效';
    }
  }

  /* 顶栏混天绫 SMIL 动画后台暂停与恢复（后台打开切回前台时补执行 tickAll） */
  function syncRibbonSmil(){
    var pause=document.hidden||prefersReducedMotion()||isMotionLite();
    var svgs=document.querySelectorAll('svg.cy-ribbon');
    for(var i=0;i<svgs.length;i++){
      var s=svgs[i];
      try{
        if(pause&&typeof s.pauseAnimations==='function')s.pauseAnimations();
        else if(!pause&&typeof s.unpauseAnimations==='function')s.unpauseAnimations();
      }catch(_e){}
    }
  }
  document.addEventListener('visibilitychange',function(){
    if(document.hidden){syncRibbonSmil()}else{tickAll()}
  });

  /* 确定性神话伙伴路由映射 */
  function classicActivePage(){
    try{if(typeof state!=='undefined'&&state&&state.page)return String(state.page)}catch(_e){}
    try{return String(new URLSearchParams(location.search).get('page')||'')}catch(_e2){return ''}
  }
  function resolveCompanionKey(){
    var p=String(location.pathname||'');
    var cp=classicActivePage();
    if(p==='/v1/math-sprints'||p==='/v1/chinese-sprints'||p==='/v1/english-sprints'||p==='/v1/exam-prep'||p==='/v1/exam-paper')return 'wukong';
    if(p==='/classic'&&cp==='rewards')return 'wukong';
    if(p==='/v1/chinese-star-map')return 'maliang';
    if(p.indexOf('/v1/weekend')===0&&p!=='/v1/weekend-board')return 'maliang';
    if(p==='/v1/english-star-map'||p==='/v1/homework')return 'jingwei';
    if(p==='/classic'&&(cp==='practice'||cp==='wrongbook'))return 'jingwei';
    var preset=document.documentElement.getAttribute('data-cy-companion-default')||'';
    if(preset&&COMPANIONS[preset])return preset;
    return 'nezha';
  }
  function getCompanion(key){
    var k=key||resolveCompanionKey();
    return COMPANIONS[k]||COMPANIONS.nezha;
  }
  window.cyGetCompanion=getCompanion;

  /* 同步悬浮助手形象、守护头衔与精简动效开关 */
  function syncAssistantCompanion(){
    var c=getCompanion();
    document.documentElement.setAttribute('data-cy-companion',c.key);
    var fab=document.getElementById('cy-product-assistant-fab');
    if(fab){
      var img=fab.querySelector('img.cy-pa-fab-img');
      if(img){
        if(!defaultNezhaFabSrc)defaultNezhaFabSrc=img.getAttribute('src')||'';
        var want=(c.key==='nezha'&&defaultNezhaFabSrc)?defaultNezhaFabSrc:c.avatar;
        if(want&&img.getAttribute('src')!==want)img.setAttribute('src',want);
      }
      fab.setAttribute('title','长缨助手 · '+c.name+'伴学');
    }
    var panel=document.getElementById('cy-product-assistant-panel');
    if(panel){
      var titleEl=panel.querySelector('.cy-pa-head b');
      if(titleEl){
        titleEl.textContent=c.key==='nezha'?'长缨产品助手':('长缨助手 · '+c.name+'守护');
      }
      var actions=panel.querySelector('.cy-pa-head-actions');
      if(actions&&!document.getElementById('cy-pa-motion-toggle')){
        var mBtn=document.createElement('button');
        mBtn.type='button';
        mBtn.className='btn';
        mBtn.id='cy-pa-motion-toggle';
        mBtn.onclick=function(){
          var ls=getLS();
          var next=!(ls&&ls.getItem(motionPrefKey())==='1');
          try{
            if(ls){
              if(next)ls.setItem(motionPrefKey(),'1');
              else ls.removeItem(motionPrefKey());
            }
          }catch(_e){}
          syncMotionClass();
          syncRibbonSmil();
        };
        actions.insertBefore(mBtn,actions.firstChild);
      }
    }
    /* 更新页面内提示条头像为当前守护伙伴 */
    window.__CY_HELPER_AVATAR__=c.avatar;
    var avas=document.querySelectorAll('img.ma-helper-ava');
    for(var i=0;i<avas.length;i++){
      if(avas[i].getAttribute('src')!==c.avatar)avas[i].setAttribute('src',c.avatar);
    }
    syncMotionClass();
    syncRibbonSmil();
  }

  /* 补齐跨表面统一身份胶囊（Arena / 个人工作室 / 周末课 / 晚托） */
  var sessionHydrating=false,hydratedToken='';
  function ensureIdentityChip(){
    var p=String(location.pathname||'');
    var chip=document.getElementById('cy-v1-unified-identity')||document.getElementById('identityChip')||document.getElementById('identity');
    if(!chip){
      /* 周末课与晚托 header 补齐胶囊 */
      var hdr=document.querySelector('body > header');
      if(hdr&&(p.indexOf('/v1/weekend')===0||p==='/v1/homework'||p.indexOf('/v1/exam-')===0||p.indexOf('/v1/knowledge')===0||p==='/v1/my-knowledge-map')){
        chip=document.createElement('span');
        chip.id='identityChip';
        chip.className='cy-identity-pill';
        chip.hidden=true;
        var rightWrap=document.createElement('span');
        rightWrap.style.cssText='display:inline-flex;align-items:center';
        var backLink=hdr.querySelector('a');
        chip.style.marginRight='10px';
        if(backLink&&backLink.parentNode===hdr){
          hdr.insertBefore(rightWrap,backLink);
          rightWrap.appendChild(chip);
          rightWrap.appendChild(backLink);
        }else{
          hdr.appendChild(chip);
        }
      }
    }
    if(!chip)return;
    var tok=readStoredToken();
    if(!tok)return;
    var u=readStoredUser();
    function applyChipUser(usr){
      if(!usr||!chip)return;
      var rLabel=ROLE_LABELS[usr.role]||usr.role||'已登录';
      var txt=(usr.name?String(usr.name)+' · ':'')+rLabel;
      if(chip.id==='identityChip'&&(p==='/v1'||p==='/v1/workspace'||p==='/v1/student'||p==='/v1/history'||p==='/v1/transition'))return;
      if(chip.textContent!==txt)chip.textContent=txt;
      chip.hidden=false;
    }
    if(u&&(u.name||u.role)){
      applyChipUser(u);
    }else if(!sessionHydrating&&hydratedToken!==tok){
      sessionHydrating=true;
      hydratedToken=tok;
      fetch('/session',{headers:{Authorization:'Bearer '+tok},cache:'no-store'}).then(function(r){
        return r.ok?r.json():null;
      }).then(function(s){
        sessionHydrating=false;
        if(!s)return;
        var norm={id:s.userID||s.id||null,name:s.name||'',role:s.role||'teacher',grade:s.grade==null?null:s.grade,mustChangePassword:!!s.mustChangePassword,subscription:s.subscription||null};
        try{
          var store=(authRemembered()?getLS():getSS())||getSS()||getLS();
          if(store)store.setItem('v717User',JSON.stringify(norm));
        }catch(_e){}
        applyChipUser(norm);
      }).catch(function(){sessionHydrating=false});
    }
  }

  /* 周末课与晚托伙伴引路横条（大屏除外） */
  function ensureSurfaceCompanionBanner(){
    var p=String(location.pathname||'');
    if(p!=='/v1/homework'&&(p.indexOf('/v1/weekend')!==0||p==='/v1/weekend-board'))return;
    if(document.getElementById('cy-surface-companion-strip'))return;
    var mainEl=document.querySelector('main');
    if(!mainEl||!mainEl.firstChild)return;
    if(!readStoredToken())return;
    var c=getCompanion();
    var strip=document.createElement('div');
    strip.id='cy-surface-companion-strip';
    strip.className='cy-companion-strip';
    var img=document.createElement('img');
    img.src=c.avatar;
    img.alt=c.name;
    img.style.borderColor=c.color;
    var body=document.createElement('div');
    var b=document.createElement('b');
    b.style.color=c.color;
    b.textContent=c.title;
    var sp=document.createElement('span');
    sp.textContent=p==='/v1/homework'
      ?'精卫陪你逐项勾完今日作业，遇到不会的题可拍照或一步步拆解思路。'
      :'神笔马良伴你推进本节周末课堂，讲练结合、稳步积累。';
    body.appendChild(b);
    body.appendChild(sp);
    strip.appendChild(img);
    strip.appendChild(body);
    mainEl.insertBefore(strip,mainEl.firstChild);
  }

  /* 作答抽屉 / 限时考场 / 软键盘自动收起与位置避让 */
  var wasInActiveQuiz=false;
  function isVisible(el){
    return !!(el&&(el.offsetParent!==null||el.getClientRects().length>0));
  }
  function syncAssistantYield(){
    var dockOpen=false,inQuiz=false;
    var det=document.querySelector('.ma-detail');
    if(det&&isVisible(det))dockOpen=true;
    var qCard=document.querySelector('.ma-q-card');
    var hud=document.querySelector('.ma-hud');
    var classicQ=document.querySelector('#page .question');
    if((qCard&&isVisible(qCard))||(hud&&isVisible(hud))||(classicQ&&isVisible(classicQ))){
      inQuiz=true;
      dockOpen=false;
    }
    document.documentElement.classList.toggle('cy-pa-dock-open',dockOpen);
    document.documentElement.classList.toggle('cy-pa-quiz-busy',inQuiz);
    if(inQuiz&&!wasInActiveQuiz){
      var panel=document.getElementById('cy-product-assistant-panel');
      var fab=document.getElementById('cy-product-assistant-fab');
      if(panel&&!panel.hidden){
        panel.hidden=true;
      }
      if(fab)fab.hidden=true;
    }
    wasInActiveQuiz=inQuiz;
  }
  document.addEventListener('focusin',function(e){
    var t=e&&e.target;
    if(!t||!t.tagName)return;
    var tag=t.tagName.toUpperCase();
    var tp=String(t.type||'').toLowerCase();
    if((tag==='INPUT'&&tp!=='checkbox'&&tp!=='radio'&&tp!=='button'&&tp!=='submit')||tag==='TEXTAREA'){
      if(t.id==='cy-pa-input'||t.id==='cy-pa-feedback-text')return;
      document.documentElement.classList.add('cy-pa-keyboard');
      var panel=document.getElementById('cy-product-assistant-panel');
      var fab=document.getElementById('cy-product-assistant-fab');
      if(panel&&!panel.hidden){
        panel.hidden=true;
        if(fab&&readStoredToken())fab.hidden=false;
      }
    }
  });
  document.addEventListener('focusout',function(){
    setTimeout(function(){
      var a=document.activeElement;
      var tag=a&&a.tagName?a.tagName.toUpperCase():'';
      var tp=a&&a.type?String(a.type).toLowerCase():'';
      var still=((tag==='INPUT'&&tp!=='checkbox'&&tp!=='radio'&&tp!=='button'&&tp!=='submit')||tag==='TEXTAREA')&&(a.id!=='cy-pa-input'&&a.id!=='cy-pa-feedback-text');
      document.documentElement.classList.toggle('cy-pa-keyboard',!!still);
    },120);
  });

  /* 数字平滑滚动累加（requestAnimationFrame，静音轻量） */
  function animateNumber(node,fromVal,toVal,prefix,suffix){
    if(!node)return;
    var start=Number(fromVal)||0,end=Number(toVal)||0;
    if(prefersReducedMotion()||isMotionLite()||start===end||!window.requestAnimationFrame){
      node.textContent=(prefix||'')+end+(suffix||'');
      return;
    }
    var dur=560,t0=null;
    function step(ts){
      if(!t0)t0=ts;
      var p=Math.min(1,(ts-t0)/dur);
      var eased=1-Math.pow(1-p,3);
      var cur=Math.round(start+(end-start)*eased);
      node.textContent=(prefix||'')+cur+(suffix||'');
      if(p<1)window.requestAnimationFrame(step);
    }
    window.requestAnimationFrame(step);
  }

  /* 学生端交卷“卷轴/宝箱揭晓”仪式（Arena .ma-res-head 与 Classic rewards 兑换反馈共用） */
  function mountRevealCeremony(container,opts){
    if(!container||container.getAttribute('data-cy-revealed')==='1')return;
    container.setAttribute('data-cy-revealed','1');
    opts=opts||{};
    var comp=getCompanion(opts.companionKey);
    var stars=Math.max(0,Math.min(3,Number(opts.stars||0)));
    var rarity=opts.rarity||(stars>=3?'gold':(stars>=1?'silver':'plain'));
    if(opts.tierCode==='L4')rarity='diamond';
    else if(opts.tierCode==='L3')rarity='gold';
    else if(opts.tierCode==='L2'||opts.tierCode==='L1')rarity='silver';

    container.classList.remove('cy-rarity-plain','cy-rarity-silver','cy-rarity-gold','cy-rarity-diamond');
    container.classList.add('cy-rarity-'+rarity);

    var stage=document.createElement('div');
    stage.className='cy-reveal-stage';
    var heroWrap=document.createElement('div');
    heroWrap.className='cy-reveal-hero-wrap';
    var halo=document.createElement('div');
    halo.className='cy-reveal-halo';
    var spImg=document.createElement('img');
    spImg.className='cy-reveal-sprite';
    spImg.src=comp.sprite;
    spImg.alt=comp.name;
    heroWrap.appendChild(halo);
    heroWrap.appendChild(spImg);

    /* <=8 枚合成层星芒微粒，动画结束立即移除 DOM */
    if(stars>0&&!opts.skipSparks&&!prefersReducedMotion()&&!isMotionLite()){
      var sparkCount=stars>=3?8:6;
      for(var idx=0;idx<sparkCount;idx++){
        (function(k){
          var sp=document.createElement('i');
          sp.className='cy-reveal-spark p'+k+(k%2===1?' alt':'');
          var cleaned=false;
          function clean(){if(cleaned)return;cleaned=true;if(sp.parentNode)sp.parentNode.removeChild(sp)}
          sp.addEventListener('animationend',clean);
          setTimeout(clean,900);
          heroWrap.appendChild(sp);
        })(idx);
      }
    }
    stage.appendChild(heroWrap);

    var cap=document.createElement('div');
    cap.className='cy-reveal-caption';
    cap.textContent=opts.caption||(stars>=3?(comp.name+'喝彩 · 满星通关！'):(stars>=1?(comp.name+'助阵 · 闯关告捷！'):(comp.name+'陪练 · 再接再厉！')));
    stage.appendChild(cap);

    if(opts.showStars!==false){
      var starRow=document.createElement('div');
      starRow.className='cy-reveal-stars';
      starRow.setAttribute('aria-label','本次星章 '+stars+' 星');
      for(var s=1;s<=3;s++){
        var st=document.createElement('span');
        st.className='cy-reveal-star'+(s<=stars?(' lit s'+s):'');
        st.textContent='★';
        starRow.appendChild(st);
      }
      stage.appendChild(starRow);
    }

    container.insertBefore(stage,container.firstChild);

    /* 段位/状态印章微震 */
    var tierBadge=container.querySelector('.ma-res-tier');
    if(tierBadge)tierBadge.classList.add('cy-stamp-pop');

    /* 积分平滑滚动累加 */
    var ptsGainEl=container.querySelector('.ma-pts-gain');
    var gained=Number(opts.pointsGained||0);
    var balance=opts.pointsBalance;
    if(ptsGainEl&&gained>0){
      ptsGainEl.textContent='';
      var plusSpan=document.createElement('span');
      ptsGainEl.appendChild(plusSpan);
      animateNumber(plusSpan,0,gained,'全站积分 +',' 分');
      if(balance!==undefined&&balance!==null){
        var balSpan=document.createElement('span');
        ptsGainEl.appendChild(balSpan);
        var prevBal=Math.max(0,Number(balance)-gained);
        animateNumber(balSpan,prevBal,Number(balance),'（当前总积分 ','）');
      }
    }
  }
  window.cyMountRevealCeremony=mountRevealCeremony;

  /* 自动增强 Arena 稀有度卡框与 Classic practice / rewards / wrongbook 表面 */
  function decorateArenaAndClassic(){
    /* 1. Arena 节点与知识域四阶稀有度派生 */
    var nodes=document.querySelectorAll('.ma-node');
    for(var i=0;i<nodes.length;i++){
      var nd=nodes[i];
      if(nd.getAttribute('data-cy-rarity-bound')==='1')continue;
      nd.setAttribute('data-cy-rarity-bound','1');
      if(nd.classList.contains('st-mastered'))nd.classList.add('cy-rarity-gold');
      else if(nd.classList.contains('st-lit')||nd.classList.contains('st-exploring'))nd.classList.add('cy-rarity-silver');
      else nd.classList.add('cy-rarity-plain');
    }
    var domains=document.querySelectorAll('.ma-domain');
    for(var dIdx=0;dIdx<domains.length;dIdx++){
      var dm=domains[dIdx];
      var cntEl=dm.querySelector('.ma-domain-cnt');
      var m=cntEl?(/(\d+)\s*\/\s*(\d+)/.exec(cntEl.textContent||'')):null;
      dm.classList.remove('cy-rarity-diamond','cy-rarity-gold');
      if(m&&Number(m[2])>0&&Number(m[1])>=Number(m[2])){
        var allMastered=dm.querySelectorAll('.ma-node').length>0&&dm.querySelectorAll('.ma-node:not(.st-mastered)').length===0;
        dm.classList.add(allMastered?'cy-rarity-diamond':'cy-rarity-gold');
      }
    }
    var sprints=document.querySelectorAll('.ma-sprint');
    for(var sIdx=0;sIdx<sprints.length;sIdx++){
      var sp=sprints[sIdx];
      if(sp.getAttribute('data-cy-rarity-bound')==='1')continue;
      sp.setAttribute('data-cy-rarity-bound','1');
      var txt=sp.textContent||'';
      if(txt.indexOf('L4')>=0)sp.classList.add('cy-rarity-diamond');
      else if(txt.indexOf('L3')>=0)sp.classList.add('cy-rarity-gold');
      else if(txt.indexOf('L2')>=0||txt.indexOf('L1')>=0)sp.classList.add('cy-rarity-silver');
      else sp.classList.add('cy-rarity-plain');
    }

    /* 2. Classic 学生端 practice / wrongbook / rewards 角色伴随与稀有度 */
    if(String(location.pathname||'')!=='/classic')return;
    var cp=classicActivePage();
    var pg=document.getElementById('page');
    if(!pg)return;

    if(cp==='practice'){
      var cheer=document.getElementById('phCheerCard');
      if(cheer&&!cheer.getAttribute('data-cy-jw')){
        cheer.setAttribute('data-cy-jw','1');
        cheer.classList.add('cy-rarity-gold');
        var jw=getCompanion('jingwei');
        var row=document.createElement('div');
        row.style.cssText='display:flex;align-items:center';
        var av=document.createElement('img');
        av.src=jw.avatar;av.alt=jw.name;
        av.style.cssText='width:42px;height:42px;border-radius:50%;border:2px solid #6d3b7d;margin-right:10px;flex-shrink:0;background:#fff';
        var firstDiv=cheer.querySelector('div');
        if(firstDiv){
          cheer.insertBefore(row,firstDiv);
          row.appendChild(av);
          row.appendChild(firstDiv);
        }
      }
      var hubCards=pg.querySelectorAll('.grid2 > .card');
      for(var hIdx=0;hIdx<hubCards.length;hIdx++){
        var hc=hubCards[hIdx];
        if(hc.getAttribute('data-cy-prac-rarity')==='1')continue;
        hc.setAttribute('data-cy-prac-rarity','1');
        var hText=hc.textContent||'';
        if(hText.indexOf('L4')>=0||hText.indexOf('（100%）')>=0)hc.classList.add('cy-rarity-diamond');
        else if(hText.indexOf('L3')>=0||/[89]\d%/.test(hText))hc.classList.add('cy-rarity-gold');
        else if(hText.indexOf('L2')>=0||hText.indexOf('L1')>=0||/[1-7]\d%|[1-9]%/.test(hText))hc.classList.add('cy-rarity-silver');
        else hc.classList.add('cy-rarity-plain');
      }
    }

    if(cp!=='rewards'&&window.__cyLastRedeemSuccess){
      window.__cyLastRedeemSuccess=null;
    }

    if(cp==='wrongbook'){
      if(!document.getElementById('cy-jingwei-wrongbook-hero')&&(pg.querySelector('.page-head')||document.getElementById('cy-arena-wb-card'))){
        var jw2=getCompanion('jingwei');
        var strip=document.createElement('div');
        strip.id='cy-jingwei-wrongbook-hero';
        strip.className='cy-companion-strip';
        var av2=document.createElement('img');
        av2.src=jw2.avatar;av2.alt=jw2.name;av2.style.borderColor='#6d3b7d';
        var bd2=document.createElement('div');
        var b2=document.createElement('b');b2.style.color='#6d3b7d';b2.textContent=jw2.title;
        var s2=document.createElement('span');s2.textContent='每攻克一道错题就像精卫衔石填海，重做答对即自动消错！';
        bd2.appendChild(b2);bd2.appendChild(s2);
        strip.appendChild(av2);strip.appendChild(bd2);
        var wbHead=pg.querySelector('.page-head');
        if(wbHead&&wbHead.parentNode===pg&&wbHead.nextSibling)pg.insertBefore(strip,wbHead.nextSibling);
        else pg.insertBefore(strip,pg.firstChild);
      }
    }

    if(cp==='rewards'){
      var wk=getCompanion('wukong');
      if(!document.getElementById('cy-wukong-rewards-hero')&&(pg.querySelector('.reward-grid')||pg.querySelector('.page-head'))){
        var banner=document.createElement('div');
        banner.id='cy-wukong-rewards-hero';
        banner.className='cy-companion-strip cy-rarity-gold';
        var wkAv=document.createElement('img');
        wkAv.src=wk.avatar;wkAv.alt=wk.name;
        var wkBody=document.createElement('div');
        var wkB=document.createElement('b');wkB.style.color='#b45309';wkB.textContent=wk.title+' · 成长积分宝库';
        var wkS=document.createElement('span');wkS.textContent='只和昨天的自己比！课堂表现与语数英闯关积分都在这里汇聚成成长徽章与心仪奖励。';
        wkBody.appendChild(wkB);wkBody.appendChild(wkS);
        banner.appendChild(wkAv);banner.appendChild(wkBody);
        var headEl=pg.querySelector('.page-head');
        if(headEl&&headEl.parentNode===pg&&headEl.nextSibling)pg.insertBefore(banner,headEl.nextSibling);
        else pg.insertBefore(banner,pg.firstChild);
      }
      /* 成长徽章卡框稀有度与徽章揭晓盖章微震 */
      var cards=pg.querySelectorAll('.section.card');
      for(var cIdx=0;cIdx<cards.length;cIdx++){
        var h2=cards[cIdx].querySelector('h2');
        if(h2&&h2.textContent==='成长徽章'&&!cards[cIdx].getAttribute('data-cy-badge-box')){
          cards[cIdx].setAttribute('data-cy-badge-box','1');
          var badgeNodes=cards[cIdx].querySelectorAll('.badge.green');
          cards[cIdx].classList.add(badgeNodes.length>0?'cy-rarity-diamond':'cy-rarity-plain');
          for(var bgIdx=0;bgIdx<badgeNodes.length;bgIdx++){
            badgeNodes[bgIdx].classList.add('cy-stamp-pop');
          }
        }
      }
      /* 奖励商城卡片四阶稀有度 + 兑换揭晓钩子 */
      var rCards=pg.querySelectorAll('.reward-card');
      for(var rIdx=0;rIdx<rCards.length;rIdx++){
        var rc=rCards[rIdx];
        if(rc.getAttribute('data-cy-rc-bound')==='1')continue;
        rc.setAttribute('data-cy-rc-bound','1');
        var btn=rc.querySelector('.redeemReward');
        var cost=btn?Number(btn.getAttribute('data-cost')||0):0;
        var rTier=cost>=80?'diamond':(cost>=30?'gold':'silver');
        rc.classList.add('cy-rarity-'+rTier);
        if(btn&&!btn.getAttribute('data-cy-redeem-hook')){
          btn.setAttribute('data-cy-redeem-hook','1');
          btn.addEventListener('click',function(ev){
            var bEl=ev.currentTarget;
            window.__cyPendingRedeemInfo={
              name:bEl.getAttribute('data-name')||'心仪奖励',
              cost:Number(bEl.getAttribute('data-cost')||0)
            };
          },true);
        }
      }
      /* 如果刚刚完成了积分兑换（含异步 rewards() 重绘 #page 后的二次恢复），展示孙悟空宝箱揭晓庆贺卡 */
      var rInfo=window.__cyLastRedeemSuccess;
      if(rInfo&&rInfo.until&&Date.now()>rInfo.until){
        window.__cyLastRedeemSuccess=null;
        rInfo=null;
      }
      if(rInfo&&!document.getElementById('cy-redeem-reveal-card')){
        var alreadyAnimated=!!rInfo.animated;
        rInfo.animated=true;
        var revCard=document.createElement('div');
        revCard.id='cy-redeem-reveal-card';
        revCard.className='card ma-res-head';
        revCard.style.marginBottom='14px';
        var tierPill=document.createElement('div');
        tierPill.className='ma-res-tier';
        tierPill.textContent='如意宝匣开启 · 待老师发放';
        var revTitle=document.createElement('h2');
        revTitle.textContent='成功兑换「'+rInfo.name+'」';
        var revSub=document.createElement('p');
        revSub.className='muted';
        revSub.textContent='消耗 '+rInfo.cost+' 积分 · 继续保持自己的学习节奏！';
        revCard.appendChild(tierPill);
        revCard.appendChild(revTitle);
        revCard.appendChild(revSub);
        var anchor=document.getElementById('cy-wukong-rewards-hero')||pg.querySelector('.page-head');
        if(anchor&&anchor.parentNode===pg&&anchor.nextSibling)pg.insertBefore(revCard,anchor.nextSibling);
        else pg.insertBefore(revCard,pg.firstChild);
        mountRevealCeremony(revCard,{
          companionKey:'wukong',
          stars:3,
          skipSparks:alreadyAnimated,
          rarity:rInfo.cost>=80?'diamond':'gold',
          caption:'孙悟空贺喜 · 奖励兑换成功！'
        });
      }
    }
  }

  /* 监听 Classic 积分兑换 POST 响应以触发揭晓仪式（不改动任何后端协议） */
  if(typeof window.fetch==='function'&&!window.__cyRedeemFetchWrapped){
    window.__cyRedeemFetchWrapped=true;
    var origFetch=window.fetch;
    window.fetch=function(input,init){
      var url=typeof input==='string'?input:(input&&input.url?input.url:'');
      var method=(init&&init.method)?String(init.method).toUpperCase():'GET';
      var p=origFetch.apply(this,arguments);
      if(method==='POST'&&/\/student\/rewards\/\d+\/redeem$/.test(url)){
        p.then(function(res){
          if(res&&res.ok&&window.__cyPendingRedeemInfo){
            var pi=window.__cyPendingRedeemInfo;
            window.__cyPendingRedeemInfo=null;
            window.__cyLastRedeemSuccess={
              name:pi.name||'心仪奖励',
              cost:Number(pi.cost||0),
              until:Date.now()+6000,
              animated:false
            };
            setTimeout(decorateArenaAndClassic,80);
            setTimeout(decorateArenaAndClassic,320);
            setTimeout(decorateArenaAndClassic,900);
          }
        }).catch(function(){});
      }
      return p;
    };
  }

  function tickAll(){
    if(document.hidden){syncRibbonSmil();return}
    ensureIdentityChip();
    syncAssistantYield();
    ensureStandaloneAssistant();
    syncAssistantCompanion();
    ensureSurfaceCompanionBanner();
    decorateArenaAndClassic();
  }

  /* 轻量独立神话长缨助手挂载器（纯 createElement，零内联脚本，供 Arena / 周末课 / 晚托共用） */
  function paHiddenKey(){
    var uid=currentUserId();
    return uid?('cyPaHidden:'+uid):'cyPaHidden';
  }
  function isPaHiddenByUser(){
    var ls=getLS();
    try{return !!(ls&&ls.getItem(paHiddenKey())==='1')}catch(_e){return false}
  }
  function readVisibleArenaQuestion(){
    var qCard=document.querySelector('.ma-q-card');
    if(!qCard||!isVisible(qCard)){
      return {
        active_assessment:false,
        active_question_text:'',
        active_question_options:[],
        active_question_meta:'',
        active_question_figure:'',
        active_question_position:'',
        active_question_response:''
      };
    }
    var stemEl=qCard.querySelector('.ma-q-stem')||qCard;
    var optNodes=qCard.querySelectorAll('.ma-opt');
    var opts=[];
    var selectedTxt='';
    for(var i=0;i<optNodes.length&&opts.length<8;i++){
      var txt=String(optNodes[i].textContent||'').replace(/\s+/g,' ').trim();
      if(txt)opts.push(txt);
      if(optNodes[i].classList.contains('sel')||optNodes[i].getAttribute('aria-pressed')==='true'){
        selectedTxt=txt;
      }
    }
    var inp=qCard.querySelector('input[type="text"],textarea');
    if(!selectedTxt&&inp)selectedTxt=String(inp.value||'').trim();
    var hud=document.querySelector('.ma-hud');
    var posMatch=String((hud&&hud.textContent)||'').match(/第\s*\d+\s*\/\s*\d+\s*题/);
    return {
      active_assessment:true,
      active_question_text:String(stemEl.textContent||'').trim().slice(0,1500),
      active_question_options:opts,
      active_question_meta:'',
      active_question_figure:'',
      active_question_position:posMatch?posMatch[0]:'当前题',
      active_question_response:selectedTxt.slice(0,500)
    };
  }
  function standaloneRole(){
    var u=readStoredUser();
    if(u&&u.role)return String(u.role);
    var chip=document.getElementById('identityChip')||document.getElementById('cy-v1-unified-identity');
    var txt=String((chip&&chip.textContent)||'');
    if(txt.indexOf('学生')>=0)return 'student';
    if(txt.indexOf('家长')>=0)return 'parent';
    if(txt.indexOf('管理员')>=0)return 'admin';
    return 'teacher';
  }
  function ensureStandaloneAssistant(){
    var fab=document.getElementById('cy-product-assistant-fab');
    if(!fab||!fab.classList.contains('cy-standalone-pa-fab'))return;
    var restore=document.getElementById('cy-pa-restore');
    var panel=document.getElementById('cy-product-assistant-panel');

    if(!panel){
      var comp=getCompanion();
      panel=document.createElement('section');
      panel.id='cy-product-assistant-panel';
      panel.className='cy-standalone-pa-panel';
      panel.setAttribute('aria-label','长缨助手');
      panel.hidden=true;

      var head=document.createElement('div');
      head.className='cy-pa-head';
      var titleB=document.createElement('b');
      titleB.textContent='长缨助手 · '+comp.name+'守护';
      var actions=document.createElement('div');
      actions.className='cy-pa-head-actions';
      var hideBtn=document.createElement('button');
      hideBtn.type='button';
      hideBtn.textContent='隐藏';
      hideBtn.title='隐藏悬浮球，右下角保留小入口恢复';
      var closeBtn=document.createElement('button');
      closeBtn.type='button';
      closeBtn.textContent='关闭';
      actions.appendChild(hideBtn);
      actions.appendChild(closeBtn);
      head.appendChild(titleB);
      head.appendChild(actions);
      panel.appendChild(head);

      var tabs=document.createElement('div');
      tabs.className='cy-spa-tabs';
      var tabAsk=document.createElement('button');
      tabAsk.type='button';
      tabAsk.className='active';
      tabAsk.textContent='问长缨';
      var tabFb=document.createElement('button');
      tabFb.type='button';
      tabFb.textContent='提反馈';
      tabs.appendChild(tabAsk);
      tabs.appendChild(tabFb);
      panel.appendChild(tabs);

      var askBody=document.createElement('div');
      askBody.className='cy-spa-body';
      var quickWrap=document.createElement('div');
      quickWrap.className='cy-spa-quick';
      var qBtns=[];
      for(var qi=0;qi<3;qi++){
        var qb=document.createElement('button');
        qb.type='button';
        qBtns.push(qb);
        quickWrap.appendChild(qb);
      }
      var chatBox=document.createElement('div');
      chatBox.id='cy-pa-chat';
      chatBox.className='cy-spa-chat';
      var welcomeMsg=document.createElement('div');
      welcomeMsg.id='cy-pa-welcome';
      welcomeMsg.className='cy-spa-msg assistant';
      chatBox.appendChild(welcomeMsg);
      var guidesBox=document.createElement('div');
      guidesBox.className='cy-spa-guides';
      var compose=document.createElement('div');
      compose.className='cy-spa-compose';
      var ta=document.createElement('textarea');
      ta.id='cy-pa-input';
      ta.placeholder='输入问题（先给思路提示，不直接代做给答案）…';
      var sendBtn=document.createElement('button');
      sendBtn.type='button';
      sendBtn.id='cy-pa-send';
      sendBtn.className='btn primary small';
      sendBtn.textContent='发送';
      compose.appendChild(ta);
      compose.appendChild(sendBtn);
      askBody.appendChild(quickWrap);
      askBody.appendChild(chatBox);
      askBody.appendChild(guidesBox);
      askBody.appendChild(compose);
      panel.appendChild(askBody);

      var fbBody=document.createElement('div');
      fbBody.className='cy-spa-body';
      fbBody.hidden=true;
      var fbTa=document.createElement('textarea');
      fbTa.id='cy-pa-feedback-text';
      fbTa.style.cssText='width:100%;min-height:84px;padding:8px 10px;border-radius:10px;border:1px solid #dfd2c8;margin-bottom:8px;font-size:13.5px';
      fbTa.placeholder='一句话描述当前页面的问题或改进建议…';
      var fbBtn=document.createElement('button');
      fbBtn.type='button';
      fbBtn.className='btn primary small';
      fbBtn.textContent='提交反馈';
      var fbNote=document.createElement('div');
      fbNote.style.cssText='font-size:12px;color:#6c5c5e;margin-top:6px';
      fbNote.textContent='会自动附带当前所在页面与账号角色。';
      fbBody.appendChild(fbTa);
      fbBody.appendChild(fbBtn);
      fbBody.appendChild(fbNote);
      panel.appendChild(fbBody);

      document.body.appendChild(panel);

      function syncQuickRoleCopy(){
        var r=standaloneRole();
        var curComp=getCompanion();
        var qCtx=readVisibleArenaQuestion();
        var presets;
        if(r==='student'&&qCtx.active_assessment){
          welcomeMsg.textContent=curComp.name+'陪你拆解当前题目思路（不直接给标准答案）。点下方按钮或直接提问吧！';
          presets=[
            ['拆解题意','我不会做当前这题，先别告诉我答案，帮我找出已知条件和第一步。'],
            ['给条提示','针对当前这题只给我一条关键提示，不要直接给答案。'],
            ['检查方法','做完这类题应该怎么自己验算检查？']
          ];
        }else if(r==='student'){
          welcomeMsg.textContent=curComp.motto+' 有不懂的知识点、错题思路或下一步怎么练都可以问我。';
          presets=[
            ['下一步怎么练','结合我当前的页面，下一步建议先练什么？'],
            ['拆解知识点','帮我把当前页面的重点知识拆成容易懂的小步骤。'],
            ['错题怎么攻克','遇到反复做错的题，在长缨里怎么巩固最有效？']
          ];
        }else if(r==='parent'){
          welcomeMsg.textContent='我会结合孩子在长缨里的真实学习记录，帮您看清进步点与家庭配合建议（只和孩子自己比）。';
          presets=[
            ['最近怎么样','结合长缨记录，孩子最近学习情况怎么样？'],
            ['在家怎么配合','根据目前情况，我在家怎么温和配合与鼓励？'],
            ['看懂本页数据','帮我解释一下当前页面展示的学情指标含义。']
          ];
        }else{
          welcomeMsg.textContent='我会结合当前页面与教学流程，为您说明功能用法、数据口径与下一步入口。';
          presets=[
            ['本页怎么用','这个页面主要用来做什么，推荐操作顺序是什么？'],
            ['学情怎么看','这里的星级、段位与待巩固状态是怎么计算的？'],
            ['去布置巩固','看完学情后，去哪里一键布置针对性练习或组卷？']
          ];
        }
        for(var idx=0;idx<3;idx++){
          qBtns[idx].textContent=presets[idx][0];
          qBtns[idx].setAttribute('data-q',presets[idx][1]);
        }
      }

      function appendChatMsg(kind,txt){
        var d=document.createElement('div');
        d.className='cy-spa-msg '+kind;
        d.textContent=txt;
        chatBox.appendChild(d);
        chatBox.scrollTop=chatBox.scrollHeight;
      }
      function renderCards(cards){
        guidesBox.textContent='';
        if(!Array.isArray(cards))return;
        for(var ci=0;ci<cards.length&&ci<3;ci++){
          var g=cards[ci];
          if(!g||!g.path)continue;
          var a=document.createElement('a');
          a.className='cy-spa-guide-link';
          a.href=String(g.path);
          a.textContent=String(g.title||'进入对应功能');
          if(g.description){
            var sm=document.createElement('small');
            sm.textContent=String(g.description);
            a.appendChild(sm);
          }
          guidesBox.appendChild(a);
        }
      }
      function sendQuestion(presetText){
        var q=String(presetText!=null?presetText:ta.value||'').trim();
        if(!q||sendBtn.disabled)return;
        var tok=readStoredToken();
        if(!tok){appendChatMsg('assistant','请先登录后再使用长缨助手。');return}
        if(presetText==null)ta.value='';
        appendChatMsg('user',q);
        sendBtn.disabled=true;
        sendBtn.textContent='思考中…';
        var chip=document.getElementById('identityChip')||document.getElementById('cy-v1-unified-identity');
        var qCtx=readVisibleArenaQuestion();
        var payload={
          question:q,
          page:location.pathname+location.search,
          identity:String((chip&&chip.textContent)||'').trim(),
          tutorial_step:'',
          child_id:null,
          active_assessment:qCtx.active_assessment,
          active_question_text:qCtx.active_question_text,
          active_question_options:qCtx.active_question_options,
          active_question_meta:qCtx.active_question_meta,
          active_question_figure:qCtx.active_question_figure,
          active_question_position:qCtx.active_question_position,
          active_question_response:qCtx.active_question_response
        };
        fetch('/v1/product-assistant/query',{
          method:'POST',
          headers:{'Content-Type':'application/json',Authorization:'Bearer '+tok},
          body:JSON.stringify(payload)
        }).then(function(r){
          return r.json().catch(function(){return {}}).then(function(d){
            if(!r.ok||!d.ok)throw new Error((d&&(d.detail||d.reply))||'暂时无法回答');
            return d;
          });
        }).then(function(d){
          appendChatMsg('assistant',String(d.reply||'已为你整理建议。'));
          if(!qCtx.active_assessment)renderCards(d.cards);
        }).catch(function(err){
          appendChatMsg('assistant','助手暂时繁忙：'+String((err&&err.message)||'请稍后重试'));
        }).then(function(){
          sendBtn.disabled=false;
          sendBtn.textContent='发送';
        });
      }

      for(var bi=0;bi<qBtns.length;bi++){
        qBtns[bi].onclick=function(ev){
          var q=ev.currentTarget.getAttribute('data-q')||'';
          if(q)sendQuestion(q);
        };
      }
      sendBtn.onclick=function(){sendQuestion(null)};
      ta.onkeydown=function(ev){
        if(ev&&ev.key==='Enter'&&!ev.shiftKey){
          ev.preventDefault();
          sendQuestion(null);
        }
      };

      tabAsk.onclick=function(){
        tabAsk.className='active';
        tabFb.className='';
        askBody.hidden=false;
        fbBody.hidden=true;
      };
      tabFb.onclick=function(){
        tabFb.className='active';
        tabAsk.className='';
        askBody.hidden=true;
        fbBody.hidden=false;
      };

      fbBtn.onclick=function(){
        var msgTxt=String(fbTa.value||'').trim();
        if(!msgTxt||fbBtn.disabled)return;
        var tok=readStoredToken();
        if(!tok)return;
        var chip=document.getElementById('identityChip')||document.getElementById('cy-v1-unified-identity');
        fbBtn.disabled=true;
        fbBtn.textContent='提交中…';
        fetch('/v1/product-feedback',{
          method:'POST',
          headers:{'Content-Type':'application/json',Authorization:'Bearer '+tok},
          body:JSON.stringify({
            category:'其他反馈',
            message:msgTxt,
            page:location.pathname+location.search,
            identity:String((chip&&chip.textContent)||'').trim(),
            tutorial_step:''
          })
        }).then(function(r){
          return r.json().catch(function(){return {}}).then(function(d){
            if(!r.ok)throw new Error((d&&d.detail)||'提交失败');
            fbTa.value='';
            fbBtn.textContent='已收到反馈 ✓';
            setTimeout(function(){fbBtn.disabled=false;fbBtn.textContent='提交反馈'},1800);
          });
        }).catch(function(err){
          fbNote.textContent=String((err&&err.message)||'提交失败，请稍后重试');
          fbBtn.disabled=false;
          fbBtn.textContent='提交反馈';
        });
      };

      fab.onclick=function(){
        syncQuickRoleCopy();
        panel.hidden=false;
        fab.hidden=true;
      };
      closeBtn.onclick=function(){
        panel.hidden=true;
        var qBusy=document.documentElement.classList.contains('cy-pa-quiz-busy');
        if(readStoredToken()&&!isPaHiddenByUser()){
          fab.hidden=qBusy;
          if(restore)restore.hidden=!qBusy;
        }
      };
      hideBtn.onclick=function(){
        var ls=getLS();
        try{if(ls)ls.setItem(paHiddenKey(),'1')}catch(_e){}
        panel.hidden=true;
        fab.hidden=true;
        if(restore)restore.hidden=false;
      };
      if(restore){
        restore.onclick=function(){
          var ls=getLS();
          try{if(ls)ls.removeItem(paHiddenKey())}catch(_e){}
          restore.hidden=true;
          syncQuickRoleCopy();
          panel.hidden=false;
          fab.hidden=true;
        };
      }
      panel._syncRoleCopy=syncQuickRoleCopy;
    }

    var hasAuth=!!readStoredToken();
    if(!hasAuth){
      fab.hidden=true;
      panel.hidden=true;
      if(restore)restore.hidden=true;
      return;
    }
    var quizBusy=document.documentElement.classList.contains('cy-pa-quiz-busy');
    if(isPaHiddenByUser()){
      fab.hidden=true;
      panel.hidden=true;
      if(restore)restore.hidden=false;
    }else if(quizBusy){
      fab.hidden=true;
      if(restore)restore.hidden=!panel.hidden;
      if(!panel.hidden&&typeof panel._syncRoleCopy==='function')panel._syncRoleCopy();
    }else{
      if(restore)restore.hidden=true;
      fab.hidden=!panel.hidden;
      if(!panel.hidden&&typeof panel._syncRoleCopy==='function')panel._syncRoleCopy();
    }
  }

  var mutTimer=null;
  function scheduleTick(){
    if(mutTimer)return;
    mutTimer=setTimeout(function(){mutTimer=null;tickAll()},90);
  }
  if(window.MutationObserver){
    var target=document.getElementById('app')||document.getElementById('page')||document.body;
    if(target){
      new MutationObserver(scheduleTick).observe(target,{childList:true,subtree:true});
    }
  }
  window.addEventListener('popstate',scheduleTick);
  window.addEventListener('pageshow',scheduleTick);
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',tickAll);
  else tickAll();
})();
"""


@lru_cache(maxsize=1)
def _compiled_companion_js() -> tuple[bytes, str]:
    companions_json = json.dumps(_build_asset_map(), ensure_ascii=False)
    js_text = _MYTHOLOGY_JS_TEMPLATE.replace("__COMPANIONS_JSON__", companions_json)
    raw = js_text.encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()[:12]
    return raw, digest


def _companion_script_url() -> str:
    _, digest = _compiled_companion_js()
    return f"/v1/mythology-companions.js?v={digest}"


def rewrite_safari12_ribbon_webp(html: str) -> str:
    """Replace header ribbon WebP Data URI with cached PNG URL on Safari 12."""
    webp_uri = f"data:image/webp;base64,{NEZHA_SPRITE_WEBP_B64}"
    if webp_uri not in html:
        return html
    png_url = mythology_asset_url("nezha_sprite.png")
    html = html.replace(
        '<svg class="cy-ribbon" ',
        '<svg class="cy-ribbon" xmlns:xlink="http://www.w3.org/1999/xlink" ',
    )
    html = html.replace(
        '\\"<svg class=\\"cy-ribbon\\" ',
        '\\"<svg class=\\"cy-ribbon\\" xmlns:xlink=\\"http://www.w3.org/1999/xlink\\" ',
    )
    html = html.replace(
        f'<image href="{webp_uri}"',
        f'<image xlink:href="{png_url}" href="{png_url}"',
    )
    return html.replace(webp_uri, png_url)


def inject_mythology_ui(
    html: str,
    *,
    companion: str = "",
    include_assistant: bool = False,
    include_standalone_assistant: bool = False,
    is_board: bool = False,
) -> str:
    """Inject tactile/rarity styles, mythology controller, and optional assistant."""
    if is_board:
        if 'data-cy-board="1"' not in html:
            html = re.sub(r"<html\b", '<html data-cy-board="1"', html, count=1)
        return html

    if companion and 'data-cy-companion-default="' not in html:
        html = re.sub(
            r"<html\b",
            f'<html data-cy-companion="{companion}" data-cy-companion-default="{companion}"',
            html,
            count=1,
        )

    if include_assistant and "</body>" in html:
        html = patch_v1_product_assistant(html)
    elif (
        include_standalone_assistant
        and 'id="cy-product-assistant-fab"' not in html
        and "</body>" in html
    ):
        comp_key = companion if f"{companion}_avatar.png" in _ALLOWED_ASSETS else "nezha"
        ava_url = mythology_asset_url(f"{comp_key}_avatar.png")
        fab_html = (
            f'<button id="cy-product-assistant-fab" class="cy-standalone-pa-fab" type="button" '
            f'aria-label="打开长缨产品助手" title="长缨助手" hidden>'
            f'<img class="cy-pa-fab-img" src="{ava_url}" alt="" aria-hidden="true">'
            f"</button>"
            f'<button id="cy-pa-restore" class="cy-standalone-pa-restore" type="button" '
            f'title="显示长缨助手" hidden>助手</button>'
        )
        html = html.replace("</body>", fab_html + "</body>", 1)

    if 'id="cy-mythology-ui-css"' not in html and "</head>" in html:
        html = html.replace("</head>", _MYTHOLOGY_CSS + "\n</head>", 1)

    if _MYTHOLOGY_UI_MARKER not in html and "</body>" in html:
        script_tag = (
            f'<script src="{_companion_script_url()}" defer></script>'
            f"<!-- {_MYTHOLOGY_UI_MARKER} -->"
        )
        html = html.replace("</body>", script_tag + "</body>", 1)

    return html


def install_mythology_companions(app: FastAPI) -> None:
    """Install immutable static routes for mythology PNGs and shared ES5 script."""
    if getattr(app.state, "mythology_companions_installed", False):
        return

    router = APIRouter()

    @router.get("/v1/mythology-assets/{filename}", include_in_schema=False)
    def serve_mythology_asset(filename: str, request: Request) -> Response:
        if filename not in _ALLOWED_ASSETS:
            raise HTTPException(status_code=404, detail="Mythology asset not found")
        raw, digest = _asset_payload(filename)
        etag = f'"{digest}"'
        inm = request.headers.get("if-none-match", "")
        headers = {
            "Cache-Control": _IMMUTABLE_CACHE,
            "ETag": etag,
        }
        if etag in inm or f"W/{etag}" in inm:
            return Response(status_code=304, headers=headers)
        return Response(content=raw, media_type="image/png", headers=headers)

    @router.get("/v1/mythology-companions.js", include_in_schema=False)
    def serve_mythology_script(request: Request) -> Response:
        raw, digest = _compiled_companion_js()
        etag = f'"{digest}"'
        inm = request.headers.get("if-none-match", "")
        headers = {
            "Cache-Control": _IMMUTABLE_CACHE,
            "ETag": etag,
        }
        if etag in inm or f"W/{etag}" in inm:
            return Response(status_code=304, headers=headers)
        return Response(
            content=raw,
            media_type="application/javascript; charset=utf-8",
            headers=headers,
        )

    app.include_router(router)
    app.state.mythology_companions_installed = True


__all__ = [
    "inject_mythology_ui",
    "install_mythology_companions",
    "mythology_asset_url",
    "rewrite_safari12_ribbon_webp",
]
