"""Full-screen vertical 390×844 3D mythology knowledge battle arena; pure ES5/DOM for Safari 12."""
from __future__ import annotations

import json

from changying.web.arena_tts_client import ARENA_TTS_CLIENT_JS
from changying.web.cube_figures_js import patch_cube_figures
from changying.web.battle_maps import battle_hero_3d_url, battle_map_url
from changying.web.classroom_window_handoff import PAGE_AUTH_JS
from changying.web.mythology_companions import mythology_asset_url


def _hero_assets_json() -> str:
    data = {
        "数学": {
            "name": "哪吒",
            "avatar": mythology_asset_url("nezha_avatar.png"),
            "sprite": battle_hero_3d_url("nezha_3d.png"),
            "fallback": mythology_asset_url("nezha_sprite.png"),
            "skillName": "火尖枪破盾",
            "relicName": "风火轮",
        },
        "语文": {
            "name": "马良",
            "avatar": mythology_asset_url("maliang_avatar.png"),
            "sprite": battle_hero_3d_url("maliang_3d.png"),
            "fallback": mythology_asset_url("maliang_sprite.png"),
            "skillName": "神笔绘城",
            "relicName": "金墨砚",
        },
        "英语": {
            "name": "精卫",
            "avatar": mythology_asset_url("jingwei_avatar.png"),
            "sprite": battle_hero_3d_url("jingwei_3d.png"),
            "fallback": mythology_asset_url("jingwei_sprite.png"),
            "skillName": "填海溅射",
            "relicName": "西山石",
        },
        "悟空": {
            "name": "悟空",
            "avatar": mythology_asset_url("wukong_avatar.png"),
            "sprite": battle_hero_3d_url("wukong_3d.png"),
            "fallback": mythology_asset_url("wukong_avatar.png"),
        },
    }
    return json.dumps(data, ensure_ascii=False)


def _default_map_url() -> str:
    return battle_map_url("map_chentang.png")


_BATTLE_HTML = r'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,viewport-fit=cover"><meta name="theme-color" content="#0e1733"><title>长缨辅学 · 知识对战</title>
<style>
*{box-sizing:border-box}
html,body{margin:0;height:100%;font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;color:#f7f8ff;background:#0e1733;overflow:hidden}
button{font:inherit;cursor:pointer}
.app{width:100%;max-width:520px;height:100vh;height:100dvh;margin:0 auto;position:relative;overflow:hidden;background:#101b3c}
.app.double-mode:after{content:"";position:absolute;inset:0;pointer-events:none;z-index:15;box-shadow:inset 0 0 26px rgba(255,165,30,.55);animation:edgePulse 1.4s ease-in-out infinite}
.app.overtime-mode:after{content:"";position:absolute;inset:0;pointer-events:none;z-index:15;box-shadow:inset 0 0 32px rgba(235,55,70,.72);animation:edgePulse 1s ease-in-out infinite}
@keyframes edgePulse{0%,100%{opacity:.55}50%{opacity:1}}
.ground{position:absolute;inset:0;background-color:#192854;background-size:cover;background-position:center;z-index:1;transition:background-image .35s ease}
.ground-scrim{position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,18,44,.52) 0,rgba(10,18,44,.12) 22%,rgba(10,18,44,.16) 76%,rgba(10,18,44,.55) 100%);pointer-events:none;z-index:1}
.ambient-layer{position:absolute;inset:0;pointer-events:none;z-index:2;overflow:hidden}
.ambient-river{position:absolute;left:-40%;right:-40%;top:46%;height:72px;background:linear-gradient(90deg,rgba(255,255,255,0) 0,rgba(180,240,255,.18) 25%,rgba(255,245,190,.16) 50%,rgba(180,240,255,.18) 75%,rgba(255,255,255,0) 100%);animation:riverFlow 9s linear infinite}
@keyframes riverFlow{0%{transform:translateX(-18%)}100%{transform:translateX(18%)}}
.ambient-spark{position:absolute;width:6px;height:6px;border-radius:50%;background:rgba(255,238,168,.75);box-shadow:0 0 8px rgba(255,230,130,.9);animation:sparkFloat 6.5s ease-in-out infinite}
@keyframes sparkFloat{0%,100%{transform:translateY(0) scale(.7);opacity:.18}50%{transform:translateY(-26px) scale(1.2);opacity:.85}}
.bgm-btn{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.35);color:#fff;border-radius:12px;padding:2px 6px;font-size:11px;line-height:1.2;white-space:nowrap;flex-shrink:0}
.rules-overlay{position:absolute;inset:0;z-index:30;background:rgba(8,14,34,.76);display:flex;align-items:center;justify-content:center;padding:14px}
.rules-box{width:100%;max-width:356px;max-height:82vh;overflow-y:auto;background:rgba(250,252,255,.96);color:#17213e;border-radius:18px;padding:14px 15px;box-shadow:0 14px 36px rgba(0,0,0,.55);border:1.5px solid #f4cc6c;text-align:left}
.rules-box h3{margin:0 0 8px;font-size:16px;text-align:center;color:#1d2b57}
.rule-sec{margin:8px 0;padding:8px 10px;border-radius:11px;background:#f0f4fd;border:1px solid #d7e2f8;font-size:11px;line-height:1.55;color:#27365e}
.rule-sec b{display:block;font-size:12px;color:#182b63;margin-bottom:3px}
.top{position:absolute;top:0;left:0;right:0;height:46px;padding:0 10px;display:flex;align-items:center;justify-content:space-between;gap:5px;z-index:12;background:linear-gradient(180deg,rgba(10,16,38,.86),rgba(10,16,38,.35))}
.back{color:#fff;text-decoration:none;font-size:13px;font-weight:800;white-space:nowrap}
.rank-badge{display:inline-flex;align-items:center;padding:2px 7px;border-radius:14px;background:rgba(255,216,110,.22);border:1px solid rgba(255,222,122,.72);color:#ffe9a6;font-size:10px;font-weight:800;white-space:nowrap}
.power-badge{display:inline-flex;align-items:center;padding:2px 7px;border-radius:14px;background:rgba(123,231,255,.18);border:1px solid rgba(123,231,255,.65);color:#bdf4ff;font-size:10px;font-weight:800;white-space:nowrap}
.count{font-size:11px;color:#ffe7a2;font-weight:800;white-space:nowrap}
.tower{position:absolute;width:102px;text-align:center;z-index:4;transition:opacity .3s,filter .3s}
.tower.king{width:118px}
.tower.ruined{opacity:.32;filter:grayscale(.85)}
.tower.enemy{top:52px}
.tower.enemy.king{top:46px}
.tower.friendly{bottom:10px}
.tower.friendly.king{bottom:8px}
.tower.left{left:3%}
.tower.center{left:50%;margin-left:-59px}
.tower.right{right:3%}
.tower-stage{position:relative;margin:0 auto 2px;width:68px;height:68px;display:flex;align-items:flex-end;justify-content:center}
.king .tower-stage{width:82px;height:82px}
.pedestal{position:absolute;bottom:2px;left:50%;transform:translateX(-50%);width:54px;height:16px;border-radius:50%;background:radial-gradient(ellipse at center,rgba(247,199,104,.65),rgba(39,21,58,.75));border:1.5px solid rgba(255,224,115,.8);box-shadow:0 4px 10px rgba(0,0,0,.55)}
.friendly .pedestal{background:radial-gradient(ellipse at center,rgba(123,231,255,.65),rgba(21,53,95,.75));border-color:rgba(127,240,255,.85)}
.king .pedestal{width:68px;height:20px;box-shadow:0 0 14px rgba(255,216,110,.65),0 4px 12px rgba(0,0,0,.55)}
.tower.has-shield .pedestal{box-shadow:0 0 0 4px rgba(255,224,115,.85),0 0 18px rgba(255,215,90,.95)}
.tower-img{position:relative;z-index:2;width:62px;height:62px;object-fit:contain;display:block;filter:drop-shadow(0 5px 7px rgba(0,0,0,.55));animation:heroFloat 2.8s ease-in-out infinite}
.king .tower-img{width:76px;height:76px}
@keyframes heroFloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}
.crown-tag{position:absolute;top:-6px;left:50%;margin-left:-11px;width:22px;height:18px;line-height:18px;text-align:center;font-size:13px;z-index:4;filter:drop-shadow(0 2px 3px rgba(0,0,0,.65))}
.shield-badge{position:absolute;bottom:-4px;left:50%;transform:translateX(-50%);white-space:nowrap;padding:1px 5px;border-radius:8px;font-size:9px;font-weight:800;z-index:4;background:rgba(20,34,82,.92);color:#ffe694;border:1px solid rgba(255,224,115,.72)}
.shield-badge.broken{background:rgba(93,32,48,.92);color:#ffb4b4;border-color:#ff7b7b}
.tower-shield-dot{position:absolute;top:2px;right:2px;width:18px;height:18px;line-height:18px;border-radius:50%;background:rgba(255,216,110,.95);color:#5c3000;font-size:10px;text-align:center;display:none;z-index:4}
.tower.has-shield .tower-shield-dot{display:block}
.tower-label{font-size:10px;color:#fff;font-weight:800;line-height:1.2;text-shadow:0 1px 4px rgba(0,0,0,.95)}
.tower-hp{font-size:9px;color:#e4eeff;line-height:1.15;text-shadow:0 1px 3px rgba(0,0,0,.9)}
.hpbar{height:6px;border-radius:9px;background:rgba(10,14,28,.72);margin-top:2px;overflow:hidden;border:1px solid rgba(255,255,255,.35);box-shadow:0 2px 5px rgba(0,0,0,.45)}
.hpfill{height:100%;background:linear-gradient(90deg,#e83b4a,#ff7a59);transition:width .35s}
.friendly .hpfill{background:linear-gradient(90deg,#1f9bff,#4ce8d8)}
.hit-shake{animation:hitShake .45s ease-in-out}
.hit-shake .tower-img{filter:brightness(1.65) saturate(2.2) drop-shadow(0 0 12px #ff3b3b)}
@keyframes hitShake{0%,100%{transform:translateX(0)}20%{transform:translateX(-7px) scale(1.06)}45%{transform:translateX(7px) scale(1.06)}70%{transform:translateX(-4px)}}
.shield-pulse .pedestal{animation:shieldPulse .65s ease-out}
.shield-pulse .tower-img{animation:shieldLift .55s ease-out;filter:brightness(1.35) drop-shadow(0 0 14px #ffe066)}
@keyframes shieldLift{0%,100%{transform:translateY(0) scale(1)}40%{transform:translateY(-8px) scale(1.1)}}
@keyframes shieldPulse{0%{box-shadow:0 0 0 0 rgba(255,224,115,.95)}100%{box-shadow:0 0 0 20px rgba(255,224,115,0)}}
.float-pop{position:absolute;top:0;left:50%;transform:translateX(-50%);font-size:13px;font-weight:900;color:#6effc8;text-shadow:0 2px 5px rgba(0,0,0,.85);pointer-events:none;z-index:8;opacity:0}
.float-pop.dmg{color:#ffda6b}
.float-pop.crit{color:#ff6b4a;font-size:15px}
.float-pop.go{animation:floatUp .95s ease-out forwards}
@keyframes floatUp{0%{opacity:1;transform:translate(-50%,0)}100%{opacity:0;transform:translate(-50%,-30px)}}
.crown-board{position:absolute;left:8px;top:48px;z-index:11;display:flex;flex-direction:row;gap:5px;pointer-events:none}
.match-clock-hud{position:absolute;right:8px;top:48px;z-index:12;padding:3px 9px;border-radius:12px;font-size:12px;font-weight:900;color:#fff7d6;background:linear-gradient(135deg,rgba(22,36,84,.94),rgba(42,68,140,.94));border:1.5px solid rgba(255,224,115,.85);box-shadow:0 3px 10px rgba(0,0,0,.45);white-space:nowrap;pointer-events:none}
.match-clock-hud.overtime{background:linear-gradient(135deg,#c9374b,#9b152a);border-color:#ffe073;color:#fff}
.crown-pill{display:flex;align-items:center;gap:3px;padding:3px 7px;border-radius:12px;font-size:11px;font-weight:900;color:#fff;box-shadow:0 3px 10px rgba(0,0,0,.45);border:1.5px solid rgba(255,255,255,.55)}
.crown-pill.enemy{background:linear-gradient(135deg,#c9374b,#8a182d)}
.crown-pill.friendly{background:linear-gradient(135deg,#2578cf,#194596)}
.side-guide{position:absolute;right:8px;top:148px;z-index:14;display:flex;flex-direction:row-reverse;align-items:center;gap:6px;pointer-events:none}
.guide-fab{width:42px;height:42px;border-radius:50%;padding:2px;border:2px solid #ffe073;background:radial-gradient(circle,#364d94,#182450);box-shadow:0 4px 14px rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center;flex-shrink:0;pointer-events:auto}
.guide-fab img{width:36px;height:36px;object-fit:contain;border-radius:50%}
.guide-bubble-side{max-width:154px;background:rgba(16,25,60,.94);border:1px solid rgba(255,224,115,.72);border-radius:12px;padding:4px 7px;font-size:10px;line-height:1.35;color:#fff4cc;box-shadow:0 4px 12px rgba(0,0,0,.45);transition:opacity .25s;pointer-events:auto}
.guide-bubble-side.fade{opacity:.3}
.attack-svg{position:absolute;inset:0;width:100%;height:100%;z-index:3;pointer-events:none}
.charge-unit{position:absolute;left:50%;top:50%;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:2px solid #ffe073;background:rgba(20,34,82,.85);z-index:13;display:none;pointer-events:none;box-shadow:0 0 18px rgba(255,220,110,.9);object-fit:contain}
.charge-unit.go{display:block;transition:top .48s cubic-bezier(.25,.8,.25,1),left .48s ease,transform .48s ease}
.skill-banner{position:absolute;left:50%;top:36%;transform:translate(-50%,-50%) scale(.85);z-index:16;padding:8px 18px;border-radius:20px;background:linear-gradient(90deg,#d9361e,#f5a623,#d9361e);color:#fff;font-size:15px;font-weight:900;letter-spacing:1px;border:2px solid #fff3b0;box-shadow:0 6px 24px rgba(245,140,20,.75);opacity:0;pointer-events:none;white-space:nowrap;transition:opacity .25s,transform .25s}
.skill-banner.show{opacity:1;transform:translate(-50%,-50%) scale(1.05)}
.center-modal{position:absolute;left:50%;top:55%;transform:translate(-50%,-50%);width:88%;max-width:356px;max-height:56vh;overflow-y:auto;z-index:10;background:#f8fbff;color:#17213e;border-radius:20px;padding:11px 12px;box-shadow:0 12px 34px rgba(6,12,34,.55),inset 0 1px 0 rgba(255,255,255,.95);border:1.5px solid rgba(255,224,140,.75)}
.center-modal.dim{opacity:0;pointer-events:none}
.combat-line{position:absolute;left:50%;bottom:122px;transform:translateX(-50%);z-index:6;padding:3px 10px;border-radius:12px;background:rgba(14,22,52,.78);color:#e4ecff;font-size:10px;white-space:nowrap;pointer-events:none}
.startbox h2,.resultbox h2{margin:2px 0 4px;font-size:17px;text-align:center}
.startbox p,.resultbox p{font-size:11px;line-height:1.45;color:#5c6882;margin:3px 0;text-align:center}
.map-section{margin:6px 0 8px}
.map-section-title{font-size:11px;font-weight:800;color:#2c3a61;margin-bottom:5px;display:flex;justify-content:space-between}
.map-row{display:flex;gap:7px;overflow-x:auto;padding-bottom:3px;-webkit-overflow-scrolling:touch}
.map-card{flex:0 0 104px;border-radius:11px;border:2px solid #d7dfef;background:#fff;overflow:hidden;cursor:pointer;position:relative;text-align:left}
.map-card.selected{border-color:#446ae0;box-shadow:0 0 0 2px rgba(68,106,224,.22)}
.map-card.locked{opacity:.72;cursor:not-allowed}
.map-thumb{width:100%;height:50px;object-fit:cover;display:block;background:#1d2c5e}
.map-card.locked .map-thumb{filter:grayscale(.75) brightness(.7)}
.map-lock{position:absolute;top:4px;left:4px;right:4px;background:rgba(14,22,52,.82);color:#ffe598;font-size:9px;font-weight:800;padding:2px 4px;border-radius:6px;text-align:center}
.map-info{padding:4px 5px}
.map-name{font-size:10px;font-weight:800;color:#1d284a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.map-story{font-size:9px;color:#687491}
.skill-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:5px;margin:6px 0}
.skill-chip{display:block;text-decoration:none;background:#edf2fd;border:1px solid #d5e0f7;border-radius:9px;padding:4px 5px;font-size:9px;color:#2c3e6b;text-align:center;line-height:1.3}
.skill-chip.ready{background:#fff6dc;border-color:#f3c456;color:#7a4500}
.skill-chip b{display:block;font-size:10px}
.pvp-row{display:grid;grid-template-columns:1fr 1fr 1fr;gap:5px;margin-top:6px}
.pvp-btn{height:32px;border-radius:10px;border:1.5px solid #cbd6f0;background:#fff;color:#243563;font-size:10px;font-weight:800;padding:0 3px}
.pvp-btn.ranked{border-color:#e89b2d;background:#fff8e6;color:#8a4d00}
.pvp-btn.coop{border-color:#38a169;background:#ecfdf5;color:#14532d}
.chest-bar{display:flex;align-items:center;justify-content:space-between;gap:6px;margin-top:6px;padding:5px 8px;border-radius:10px;background:linear-gradient(90deg,#fff6d6,#ffebb0);border:1px solid #f0be4a;font-size:10px;color:#7a4400;font-weight:800}
.chest-btn{padding:3px 9px;border-radius:8px;border:0;background:#e58e09;color:#fff;font-size:10px;font-weight:800}
.chest-btn:disabled{opacity:.45}
.confetti-piece{position:absolute;width:8px;height:8px;border-radius:2px;pointer-events:none;z-index:25;animation:confettiFall 1.3s ease-out forwards}
@keyframes confettiFall{0%{transform:translate(0,0) rotate(0deg);opacity:1}100%{transform:translate(var(--dx),var(--dy)) rotate(540deg);opacity:0}}
.pvp-panel{margin-top:6px;padding:7px 8px;border-radius:10px;background:#eef3ff;border:1px solid #cddaf8;font-size:11px;color:#223463;text-align:center}
.pvp-code-row{display:flex;gap:5px;margin-top:5px}
.pvp-input{flex:1;min-width:0;height:32px;border-radius:8px;border:1px solid #b7c7eb;padding:0 8px;font-size:12px;text-align:center;font-weight:800}
.pvp-code-big{font-size:20px;font-weight:900;letter-spacing:4px;color:#2b4fc4;margin:4px 0}
.king-choice{display:flex;align-items:center;justify-content:center;gap:6px;margin:6px 0;color:#182653;font-size:12px;font-weight:800}
.king-choice select{font:inherit;padding:4px 8px;border-radius:9px;border:1px solid #ccd5ea;background:#fff;color:#182653}
.primary{width:100%;height:40px;border:0;border-radius:12px;background:linear-gradient(90deg,#4168dc,#7658d8);color:#fff;font-weight:900;font-size:13px;margin-top:6px;box-shadow:0 5px 14px rgba(66,83,191,.28)}
.primary:disabled{opacity:.45}
.meter{display:flex;justify-content:space-between;align-items:center;color:#5c6882;font-size:11px;margin-bottom:5px}
.timer{color:#d24d45;font-weight:900}
.q-head{display:flex;align-items:center;flex-wrap:wrap;gap:5px}
.subject{display:inline-block;background:#e4edff;color:#2c4e9b;border-radius:14px;padding:2px 8px;font-size:10px;font-weight:800}
.tts-btn{display:inline-flex;align-items:center;padding:2px 7px;font-size:10px;border-radius:12px;border:1px solid #b3c5ea;background:#edf2fc;color:#2c4e9b}
.tts-btn.muted{background:#f0f2f7;color:#7a859e;border-color:#d4dae8}
.question{font-size:14px;line-height:1.4;font-weight:800;margin:6px 0 8px}
.options{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.option,.target{min-height:40px;border:1px solid #d5dceb;border-radius:11px;background:#fff;color:#24304d;text-align:left;padding:7px 9px;font-size:12px;line-height:1.3}
.option.selected{border-color:#486fe0;background:#e9efff;color:#24459d;box-shadow:0 0 0 2px rgba(72,111,224,.16)}
.target-area{display:none;margin-top:6px}
.target-area.show{display:block}
.mode-tabs{display:grid;grid-template-columns:1fr 1fr 1fr;gap:5px;margin-bottom:6px}
.mode-tab{height:32px;border-radius:10px;border:1.5px solid #d5dceb;background:#fff;color:#3d4c73;font-size:11px;font-weight:800;padding:0 4px}
.mode-tab.active-attack{border-color:#d9534f;background:#fff1f0;color:#b82525}
.mode-tab.active-defend{border-color:#2c9b6b;background:#ecfdf5;color:#146c43}
.mode-tab.active-skill{border-color:#e59b12;background:#fff8dc;color:#995900}
.mode-tab:disabled{opacity:.42;cursor:not-allowed}
.target-title{font-size:11px;color:#9a4a1e;font-weight:800;margin-bottom:5px}
.target-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:5px}
.target{min-height:36px;text-align:center;padding:5px 3px;font-size:10px;font-weight:800;border-color:#f1bd6b;background:#fff8e8}
.target.defend-mode{border-color:#68d391;background:#ecfdf5;color:#14532d}
.target.skill-mode{border-color:#f5a623;background:#fff5d1;color:#8a4500}
.hint{min-height:16px;margin-top:5px;color:#596783;font-size:10px;line-height:1.35}
.result-stats{display:flex;justify-content:center;gap:8px;flex-wrap:wrap;margin:6px 0}
.result-pill{padding:4px 9px;border-radius:14px;font-size:11px;font-weight:800;background:#edf1fb;color:#273866}
.result-pill.up{background:#e7f9ef;color:#137343}
.result-pill.down{background:#fff0f0;color:#b82d2d}
.unlock-banner{margin:6px 0;padding:7px 9px;border-radius:11px;background:linear-gradient(135deg,#fff6d6,#ffe5a3);border:1.5px solid #f0b83a;color:#7a4300;font-size:11px;font-weight:800;text-align:center}
.ph-wrong-card{margin-top:8px;padding:8px 10px;background:#fff5f5;border:1px solid #ffd0d0;border-radius:11px;text-align:left}
.ph-wrong-title{font-size:11px;font-weight:800;color:#b22d2d;margin-bottom:4px}
#wrongList{max-height:132px;overflow-y:auto;padding-right:2px}
.wrong-item{display:flex;align-items:center;justify-content:space-between;gap:6px;padding:4px 0;border-bottom:1px solid #ffe0e0;font-size:10px;color:#3d2525}
.wrong-item:last-child{border-bottom:0}
.wrong-item-btn{flex-shrink:0;padding:3px 7px;background:#e15b5b;color:#fff;border-radius:7px;font-size:10px;font-weight:700;text-decoration:none}
.result-footer{position:sticky;bottom:0;background:#f8fbff;padding-top:8px;margin-top:8px;border-top:1px solid #e2e9f8;z-index:2;display:flex;flex-direction:column;gap:6px}
.wrong-book-btn{display:block;width:100%;text-align:center;padding:6px 9px;background:#fff;color:#b22d2d;border:1px solid #e8a4a4;border-radius:10px;font-size:11px;font-weight:800;text-decoration:none}
.ma-age-g12 .question{font-size:17px;line-height:1.5}
.ma-age-g12 .option{font-size:14px;min-height:48px}
.hidden{display:none!important}
.error{color:#c53030;font-size:10px;min-height:14px;text-align:center;margin-top:4px}
.q-passage{margin:6px 0 8px;padding:8px 10px;border-radius:10px;background:rgba(15,23,42,.55);border:1px solid rgba(148,163,184,.28);color:#e2e8f0;font-size:13px;line-height:1.55;max-height:110px;overflow-y:auto;text-align:left}
.q-audio-bar{display:flex;align-items:center;gap:8px;margin:6px 0}
.q-audio-hint{font-size:12px;color:#cbd5e1}
.q-figure{margin:6px 0 8px;padding:8px;border-radius:10px;background:rgba(255,255,255,.94);color:#0f172a;text-align:center;max-height:150px;overflow:auto}
.q-figure svg{max-width:100%;max-height:126px;height:auto}
.q-figure-cap{font-size:12px;color:#334155;margin-top:4px}
.options.tf-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.options.tf-grid .option{justify-content:center;text-align:center;font-size:17px;font-weight:800;padding:16px 10px}
.fill-box{margin:8px 0 10px}
.fill-input{width:100%;box-sizing:border-box;padding:12px 14px;border-radius:12px;border:2px solid rgba(148,163,184,.45);background:rgba(15,23,42,.72);color:#fff;font-size:16px;outline:none}
.fill-input:focus{border-color:#38bdf8;box-shadow:0 0 0 3px rgba(56,189,248,.22)}
@media (max-width:420px){
 .top{padding:0 6px;gap:3px}
 .back{font-size:12px;flex-shrink:0}
 .rank-badge,.power-badge{display:inline-block;padding:2px 5px;font-size:9px;flex-shrink:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 .bgm-btn{padding:2px 5px;font-size:10px;white-space:nowrap;flex-shrink:0}
 .count{font-size:10px;flex-shrink:0}
 .guide-bubble-side{max-width:132px}
}
</style></head><body><main class="app" id="appRoot">
<div class="ground" id="ground"></div>
<div class="ground-scrim"></div>
<div class="ambient-layer" aria-hidden="true">
  <div class="ambient-river"></div>
  <span class="ambient-spark" style="left:14%;top:32%;animation-delay:0s"></span>
  <span class="ambient-spark" style="left:82%;top:28%;animation-delay:1.4s"></span>
  <span class="ambient-spark" style="left:26%;top:66%;animation-delay:2.8s"></span>
  <span class="ambient-spark" style="left:74%;top:62%;animation-delay:4.1s"></span>
  <span class="ambient-spark" style="left:50%;top:48%;animation-delay:0.8s"></span>
</div>
<header class="top">
  <a class="back" href="/v1/student" onclick="if(window.history&&window.history.length>1){window.history.back();return false;}">‹ 返回</a>
  <span id="rankBadge" class="rank-badge">🏆 0 · 青铜·童生</span>
  <span id="powerBadge" class="power-badge">⚔️ 战力 0</span>
  <button id="rulesBtn" type="button" class="bgm-btn" aria-label="游戏规则">❓规则</button>
  <button id="sceneBtn" type="button" class="bgm-btn" aria-label="切换对战场景">🏞️昆仑云巅</button>
  <button id="bgmBtn" type="button" class="bgm-btn" aria-label="背景音乐开关">🎵</button>
  <span id="daily" class="count">0/5</span>
</header>
<div class="tower enemy left" id="eGuard0"><div class="tower-stage"><div class="pedestal"></div><img class="tower-img" alt="守卫塔" /><span class="tower-shield-dot">🛡️</span><span class="float-pop"></span></div><div class="tower-label">守卫塔</div><div class="tower-hp"></div><div class="hpbar"><div class="hpfill"></div></div></div>
<div class="tower enemy center king" id="eKing"><div class="tower-stage"><div class="pedestal"></div><span class="crown-tag">👑</span><img class="tower-img" alt="王塔" /><span class="tower-shield-dot">🛡️</span><span class="shield-badge">🛡️50%减伤</span><span class="float-pop"></span></div><div class="tower-label">王塔</div><div class="tower-hp"></div><div class="hpbar"><div class="hpfill"></div></div></div>
<div class="tower enemy right" id="eGuard1"><div class="tower-stage"><div class="pedestal"></div><img class="tower-img" alt="守卫塔" /><span class="tower-shield-dot">🛡️</span><span class="float-pop"></span></div><div class="tower-label">守卫塔</div><div class="tower-hp"></div><div class="hpbar"><div class="hpfill"></div></div></div>
<div class="tower friendly left" id="pGuard0"><div class="tower-stage"><div class="pedestal"></div><img class="tower-img" alt="守卫塔" /><span class="tower-shield-dot">🛡️</span><span class="float-pop"></span></div><div class="tower-label">守卫塔</div><div class="tower-hp"></div><div class="hpbar"><div class="hpfill"></div></div></div>
<div class="tower friendly center king" id="pKing"><div class="tower-stage"><div class="pedestal"></div><span class="crown-tag">👑</span><img class="tower-img" alt="王塔" /><span class="tower-shield-dot">🛡️</span><span class="shield-badge">🛡️50%减伤</span><span class="float-pop"></span></div><div class="tower-label">王塔</div><div class="tower-hp"></div><div class="hpbar"><div class="hpfill"></div></div></div>
<div class="tower friendly right" id="pGuard1"><div class="tower-stage"><div class="pedestal"></div><img class="tower-img" alt="守卫塔" /><span class="tower-shield-dot">🛡️</span><span class="float-pop"></span></div><div class="tower-label">守卫塔</div><div class="tower-hp"></div><div class="hpbar"><div class="hpfill"></div></div></div>
<div class="crown-board"><div class="crown-pill enemy">👑 <span id="enemyCrowns">0</span></div><div class="crown-pill friendly">👑 <span id="playerCrowns">0</span></div></div>
<span id="matchClock" class="match-clock-hud hidden"></span>
<aside class="side-guide" id="sideGuide">
  <button id="guideFab" type="button" class="guide-fab" aria-label="悟空向导"><img id="refereeImg" alt="悟空" /></button>
  <div id="refereeBubble" class="guide-bubble-side">地图抬血解锁大招，专项抬攻解锁法宝！点我收起</div>
</aside>
<svg class="attack-svg" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"></svg>
<img id="chargeUnit" class="charge-unit" alt="" />
<div id="skillBanner" class="skill-banner">⚡ 人物大招</div>
<div id="combatLine" class="combat-line">答题过桥攻防，拆王塔夺 3 冠！</div>
<section class="center-modal" id="centerModal">
  <div id="startbox" class="startbox">
    <h2>神话知识竞技场</h2>
    <div id="curfewBanner" style="display:none;margin:8px 0;padding:10px 12px;border-radius:12px;background:linear-gradient(135deg,#1e293b,#312e81);color:#fef3c7;border:1px solid rgba(251,191,36,.45);font-size:13px;line-height:1.5;text-align:left">
      <div id="curfewMsg">🌙 22:00-08:00 未成年人夜间休息保护中，神话英雄已入睡，明早 08:00 再战！</div>
      <a href="/classic?legacy=1&unified=1&page=wrongbook" style="display:inline-block;margin-top:8px;padding:6px 12px;border-radius:8px;background:#10b981;color:#fff;font-weight:700;text-decoration:none;font-size:12px">📖 安静查看我的对战错题本</a>
    </div>
    <p id="startDesc">答对可过桥进攻、筑盾防守或释放地图100%解锁大招！</p>
    <div class="map-section">
      <div class="map-section-title"><span>选择神话战场</span><span id="mapHint">段位越高解锁越多</span></div>
      <div id="mapRow" class="map-row"></div>
    </div>
    <div id="skillGrid" class="skill-grid"></div>
    <label class="king-choice">选择王塔<select id="kingSubject"><option value="数学">数学 · 哪吒</option><option value="语文">语文 · 马良</option><option value="英语">英语 · 精卫</option></select></label>
    <button id="start" class="primary" disabled>⚔️ 开始幽灵对战</button>
    <div class="pvp-row">
      <button id="pvpRankedBtn" type="button" class="pvp-btn ranked">🌐 真人排位</button>
      <button id="pvpFriendBtn" type="button" class="pvp-btn">🤝 好友约战</button>
      <button id="pvp2v2Btn" type="button" class="pvp-btn coop">👥 2v2组队</button>
    </div>
    <div id="chestBar" class="chest-bar">
      <span id="chestText">🎁 每日宝箱：今日 0/3 场解锁 +15 积分</span>
      <button id="chestBtn" type="button" class="chest-btn" disabled>领取</button>
    </div>
    <div id="pvpPanel" class="pvp-panel hidden">
      <div id="pvpStatusText">选择创建 4 位房间码或输入好友房间码加入（友谊切磋不掉杯）</div>
      <div id="pvpCodeShow" class="pvp-code-big hidden"></div>
      <div id="pvpFriendControls" class="pvp-code-row">
        <button id="pvpCreateBtn" type="button" class="pvp-btn" style="flex:1">创建房间</button>
        <input id="pvpCodeInput" class="pvp-input" maxlength="4" placeholder="4位房间码" />
        <button id="pvpJoinBtn" type="button" class="pvp-btn ranked" style="padding:0 10px">加入</button>
      </div>
      <button id="pvpStart2v2Btn" type="button" class="pvp-btn coop hidden" style="margin-top:5px;width:100%">⚡ 立即开战 2v2（对战双幽灵）</button>
      <button id="pvpCancelBtn" type="button" class="tts-btn hidden" style="margin-top:5px">取消等待 / 转幽灵对战</button>
    </div>
    <button id="demoBtn" type="button" class="tts-btn" style="margin-top:6px;width:100%;justify-content:center;padding:6px 0;font-weight:800">🎬 演示对战动效（过桥暴击 / 筑盾 / 觉醒大招）</button>
  </div>
  <div id="gamebox" class="hidden">
    <div class="meter"><span id="round">第 1 题</span><span class="timer">剩余 <b id="timer">20</b> 秒</span></div>
    <div class="q-head">
      <span id="subject" class="subject">题目</span>
      <button id="ttsBtn" type="button" class="tts-btn">🔊 朗读</button>
      <button id="muteBtn" type="button" class="tts-btn">自动读：开</button>
    </div>
    <div id="qPassage" class="q-passage hidden"></div>
    <div id="qAudioBar" class="q-audio-bar hidden"><button id="qAudioBtn" type="button" class="tts-btn">🎧 播放听力</button><span id="qAudioHint" class="q-audio-hint">点击播放语音朗读</span></div>
    <div id="qFigure" class="q-figure hidden"></div>
    <div id="question" class="question"></div>
    <div id="options" class="options"></div>
    <div id="fillBox" class="fill-box hidden"><input id="fillInput" class="fill-input" type="text" autocomplete="off" placeholder="请输入答案（回车直接提交）" /></div>
    <div id="targetArea" class="target-area">
      <div class="mode-tabs">
        <button id="modeAttack" type="button" class="mode-tab active-attack">⚔️ 进攻</button>
        <button id="modeDefend" type="button" class="mode-tab">🛡️ 筑盾</button>
        <button id="modeSkill" type="button" class="mode-tab" disabled>⚡ 大招</button>
      </div>
      <div id="targetTitle" class="target-title">答对了！选择目标 <span id="targetTimer">5</span> 秒</div>
      <div class="target-grid"><button class="target" data-target="guard:0">左守卫</button><button class="target" data-target="king">王塔</button><button class="target" data-target="guard:1">右守卫</button></div>
    </div>
    <button id="submit" class="primary" disabled>提交答案</button>
    <div id="hint" class="hint"></div>
  </div>
  <div id="resultbox" class="resultbox hidden">
    <h2 id="resultTitle">对战结束</h2>
    <div id="resultStats" class="result-stats"></div>
    <div id="unlockBanner" class="unlock-banner hidden"></div>
    <p id="resultText"></p>
    <div id="wrongCard" class="ph-wrong-card hidden">
      <div class="ph-wrong-title">📝 本场错题直达修补</div>
      <div id="wrongList"></div>
    </div>
    <div class="result-footer">
      <a class="wrong-book-btn" href="/classic?legacy=1&unified=1&page=wrongbook">📖 查看我的错题本</a>
      <button id="posterBtn" type="button" class="tts-btn" style="width:100%;justify-content:center;padding:8px 0;font-weight:800">📸 生成专属战报海报（可保存转发）</button>
      <button id="again" class="primary" style="margin-top:0">再来一场</button>
    </div>
  </div>
  <div id="error" class="error"></div>
</section>
<div id="rulesOverlay" class="rules-overlay hidden" role="dialog" aria-label="知识对战规则">
  <div class="rules-box">
    <h3>📜 知识对战完全指南</h3>
    <div class="rule-sec">
      <b>1. 核心攻防与皇冠制</b>
      双方各有 1 座王塔（2000+ HP）和 2 座守卫塔（1000+ HP，1–2年级为语数双塔）。两守卫在时王塔减伤 50%，剩 1 座减伤 25%，全灭破盾。先答对者可在 5 秒内选择：⚔️过桥进攻 / 🛡️筑盾回血（下次受击减伤50%）/ ⚡释放大招。拆 1 座守卫塔得 1 冠，拆王塔直接 3 冠完胜！
    </div>
    <div class="rule-sec">
      <b>2. 3 分钟常规 + 2 分钟突然死亡加时赛</b>
      常规赛 3 分钟，最后 60 秒进入 1.5 倍爆发伤害。常规结束若双方皇冠相同，自动进入 2 分钟加时赛（突然死亡）：谁先再拆掉对方任意一座塔立刻绝杀获胜！加时赛英语/填空题自动给 30 秒宽裕时间。
    </div>
    <div class="rule-sec">
      <b>3. 知识地图 × 应试专项双线变强</b>
      • 知识地图：提升塔血量（最高翻倍）+ 30% 基础攻；本年级单科地图 100% 解锁人物主动大招（哪吒火尖枪破盾 / 马良神笔绘城 / 精卫填海溅射），全年级 100% 满阶觉醒！<br>
      • 应试专项：提升 70% 基础攻 + 0–30% 暴击率；本年级单科专项 100% 解锁常驻法宝（风火轮+15%伤 / 金墨砚防守多回40HP / 西山石破盾+30%）。
    </div>
    <div class="rule-sec">
      <b>4. 段位解锁地图与四种模式</b>
      青铜(0杯·陈塘关) → 白银(100杯·马良山水) → 黄金(260杯·精卫仙山) → 王者(500杯·花果天宫)。胜 +30 杯、平 +5 杯、负 -10 杯且不掉出当前大段。幽灵对战与真人排位计杯；4 位房间码好友约战与 2v2 组队为友谊切磋，不掉杯且照常收录错题本。
    </div>
    <button id="rulesClose" type="button" class="primary">我知道了，开始挑战！</button>
  </div>
</div></main>
<script>
/*__PAGE_AUTH__*/
(function(){
 var HEROES=/*__HERO_ASSETS__*/;
 var DEFAULT_MAP_URL='/*__DEFAULT_MAP_URL__*/';
 var MAP_ROUTES={'数学':'/v1/math-star-map','语文':'/v1/chinese-star-map','英语':'/v1/english-star-map'};
 var API='/student/battle',tokenKey='v717Token',selected=null,current=null,matchId=null,roundIndex=0,answerKey='',remaining=0,targetRemaining=0,timerHandle=null,targetHandle=null,lastBoards=null,lastMaxBoards=null,towerSubjects={},roundCount=0,matchHandle=null,busy=false,userGrade=null,questionSeconds=20,pickSeconds=5,streak=0,warned30=false,refFadeHandle=null,ttsMuted=false,guideOpen=true,currentAction='attack',selectedMapId='chentang',availableMaps=[],heroSkills={},heroRelics={},usedSkills=[],audioCtx=null,matchDeadline=0,matchInOvertime=false,bgmOn=true,bgmTimer=null,bgmStep=0;
 var BATTLE_SCENES=[
  {id:'kunlun',name:'昆仑云巅',stage:'primary',bg:'linear-gradient(180deg,rgba(14,32,68,.52),rgba(18,52,98,.38))',tempoMs:440,wave:'triangle',bassWave:'sine',notes:[523.25,587.33,659.25,783.99,659.25,587.33,523.25,392.0,440.0,523.25,659.25,587.33]},
  {id:'donghai',name:'东海龙宫',stage:'primary',bg:'linear-gradient(180deg,rgba(6,58,84,.58),rgba(12,92,118,.38))',tempoMs:400,wave:'sine',bassWave:'triangle',notes:[587.33,659.25,783.99,880.0,783.99,659.25,587.33,523.25,659.25,783.99,659.25,587.33]},
  {id:'penglai',name:'蓬莱书院',stage:'primary',bg:'linear-gradient(180deg,rgba(24,62,48,.54),rgba(42,88,62,.36))',tempoMs:480,wave:'triangle',bassWave:'sine',notes:[440.0,523.25,587.33,659.25,587.33,523.25,440.0,392.0,440.0,523.25,587.33,440.0]},
  {id:'bronze',name:'墨韵青铜殿',stage:'junior',bg:'linear-gradient(180deg,rgba(28,24,38,.66),rgba(58,42,26,.46))',tempoMs:420,wave:'triangle',bassWave:'triangle',notes:[392.0,440.0,523.25,587.33,523.25,440.0,392.0,329.63,392.0,440.0,523.25,440.0]},
  {id:'observatory',name:'星海天文台',stage:'junior',bg:'linear-gradient(180deg,rgba(12,18,46,.72),rgba(34,24,78,.48))',tempoMs:360,wave:'sine',bassWave:'sawtooth',notes:[440.0,554.37,659.25,880.0,659.25,554.37,493.88,659.25,739.99,659.25,554.37,440.0]},
  {id:'zhongkao',name:'中考决战擂台',stage:'junior',bg:'linear-gradient(180deg,rgba(64,14,22,.68),rgba(28,18,44,.52))',tempoMs:320,wave:'sawtooth',bassWave:'triangle',notes:[523.25,659.25,783.99,1046.5,783.99,659.25,587.33,783.99,880.0,783.99,659.25,523.25]}
 ];
 var currentSceneIdx=0;
 try{var savedSc=localStorage.getItem('cy_battle_scene');if(savedSc){for(var si=0;si<BATTLE_SCENES.length;si++){if(BATTLE_SCENES[si].id===savedSc){currentSceneIdx=si;break}}}}catch(_e){}
 function activeScene(){return BATTLE_SCENES[currentSceneIdx%BATTLE_SCENES.length]}
 function applyBattleScene(idx){
  currentSceneIdx=(idx+BATTLE_SCENES.length)%BATTLE_SCENES.length;
  var sc=activeScene();
  try{localStorage.setItem('cy_battle_scene',sc.id)}catch(_e){}
  var btn=document.getElementById('sceneBtn');if(btn){btn.textContent='🏞️'+sc.name}
  var ar=document.querySelector('.arena');if(ar){ar.style.backgroundImage=sc.bg}
  if(bgmTimer){stopBgm();startBgm()}
 }
 function startBgm(){
  if(!bgmOn||ttsMuted||bgmTimer){return}
  unlockAudio();
  var sc=activeScene();
  bgmTimer=setInterval(function(){
   if(!bgmOn||ttsMuted){return}
   var cur=activeScene();
   var n=cur.notes[bgmStep%cur.notes.length];bgmStep++;
   playTone(n,0.32,cur.wave,0.024,0);
   if(bgmStep%4===0){playTone(n/2,0.44,cur.bassWave,0.018,0)}
  },sc.tempoMs);
 }
 function stopBgm(){if(bgmTimer){clearInterval(bgmTimer);bgmTimer=null}}
 (function(){var sb=document.getElementById('sceneBtn');if(sb){sb.onclick=function(){unlockAudio();applyBattleScene(currentSceneIdx+1);if(typeof sfx==='function'){sfx('tap')}}}applyBattleScene(currentSceneIdx)})();
 function unlockAudio(){try{var AC=window.AudioContext||window.webkitAudioContext;if(!AC){return}if(!audioCtx){audioCtx=new AC()}if(audioCtx.state==='suspended'){audioCtx.resume()}}catch(_e){}}
 function playTone(freq,dur,type,vol,delay){
  if(ttsMuted){return}
  try{
   unlockAudio();if(!audioCtx){return}
   var t0=audioCtx.currentTime+(delay||0);
   var osc=audioCtx.createOscillator(),g=audioCtx.createGain();
   osc.type=type||'sine';osc.frequency.setValueAtTime(freq,t0);
   g.gain.setValueAtTime(vol||0.14,t0);
   g.gain.exponentialRampToValueAtTime(0.001,t0+(dur||0.14));
   osc.connect(g);g.connect(audioCtx.destination);
   osc.start(t0);osc.stop(t0+(dur||0.14)+0.02);
  }catch(_e){}
 }
 function sfx(kind){
  if(kind==='tap'){playTone(520,0.06,'triangle',0.1,0)}
  else if(kind==='correct'){playTone(587,0.1,'sine',0.14,0);playTone(880,0.16,'sine',0.16,0.08)}
  else if(kind==='wrong'){playTone(220,0.14,'sawtooth',0.1,0);playTone(170,0.18,'sawtooth',0.1,0.1)}
  else if(kind==='whoosh'){playTone(280,0.08,'sine',0.09,0);playTone(460,0.1,'triangle',0.08,0.05)}
  else if(kind==='attack'){playTone(240,0.08,'sawtooth',0.14,0);playTone(115,0.18,'square',0.16,0.06)}
  else if(kind==='block'){playTone(720,0.07,'triangle',0.15,0);playTone(540,0.14,'sine',0.14,0.05)}
  else if(kind==='crown'){playTone(587,0.1,'triangle',0.16,0);playTone(880,0.14,'triangle',0.18,0.09);playTone(1174,0.24,'sine',0.18,0.18)}
  else if(kind==='crit'){playTone(660,0.08,'square',0.14,0);playTone(990,0.12,'triangle',0.16,0.06);playTone(180,0.2,'sawtooth',0.16,0.12)}
  else if(kind==='shield'){playTone(440,0.1,'sine',0.12,0);playTone(660,0.12,'sine',0.12,0.07);playTone(880,0.18,'triangle',0.14,0.14)}
  else if(kind==='skill'){playTone(523,0.1,'triangle',0.16,0);playTone(659,0.1,'triangle',0.16,0.08);playTone(784,0.12,'triangle',0.18,0.16);playTone(1046,0.28,'sine',0.2,0.24)}
  else if(kind==='win'){playTone(523,0.12,'sine',0.15,0);playTone(659,0.12,'sine',0.15,0.1);playTone(784,0.14,'sine',0.16,0.2);playTone(1046,0.32,'triangle',0.18,0.32)}
 }
 function heroFor(subj){return HEROES[subj]||HEROES['数学']}
 function token(){try{var k=localStorage.getItem('v717Remember')==='1'?localStorage.getItem(tokenKey):sessionStorage.getItem(tokenKey);return k||sessionStorage.getItem(tokenKey)||localStorage.getItem(tokenKey)||sessionStorage.getItem('v6Token')||localStorage.getItem('v6Token')||''}catch(e){return ''}}
 function request(path,method,data){var headers={'Accept':'application/json'};var t=token();if(t){headers.Authorization='Bearer '+t}if(data){headers['Content-Type']='application/json'}return fetch(path,{method:method||'GET',headers:headers,body:data?JSON.stringify(data):undefined,cache:'no-store'}).then(function(r){return r.text().then(function(raw){var obj={};try{obj=raw?JSON.parse(raw):{}}catch(e){}if(!r.ok){throw new Error(obj.detail||'请求失败（'+r.status+'）')}return obj})})}
 function el(id){return document.getElementById(id)}
 function text(id,value){var n=el(id);if(n){n.textContent=value==null?'':String(value)}}
 function show(id,on){var n=el(id);if(n){n.className=n.className.replace(/\s*hidden/g,'')+(on?'':' hidden')}}
 function setError(message){text('error',message||'')}
 function isLowGrade(){return userGrade!=null&&userGrade<=2}
 function setGroundMap(url){var g=el('ground');if(g){g.style.backgroundImage='url("'+(url||DEFAULT_MAP_URL)+'")'}}
 function setRankBadge(trophies,tier){var lbl=(tier&&tier.tierLabel)||'青铜·童生';text('rankBadge','🏆 '+(trophies||0)+' · '+lbl)}
 function paintCrowns(crowns){if(!crowns){return}text('playerCrowns',crowns.p1==null?0:crowns.p1);text('enemyCrowns',crowns.p2==null?0:crowns.p2)}
 function sayReferee(msg){
  var b=el('refereeBubble');
  text('refereeBubble',msg);
  if(b){b.className='guide-bubble-side';show('refereeBubble',true)}
  if(refFadeHandle){clearTimeout(refFadeHandle)}
  refFadeHandle=setTimeout(function(){if(b&&!guideOpen){b.className='guide-bubble-side fade'}},4500);
 }
 function flashModalDim(ms){
  var m=el('centerModal');if(!m){return}
  m.className='center-modal dim';
  setTimeout(function(){m.className='center-modal'},ms||720);
 }
 function showSkillBanner(txt){
  var b=el('skillBanner');if(!b){return}
  b.textContent=txt;b.className='skill-banner show';
  setTimeout(function(){b.className='skill-banner'},1100);
 }
 function speakQuestion(q){
  if(!q||ttsMuted){return}
  var stem=q.text||'';if(!stem){return}
  var lang=q.subject==='英语'?'en-US':'zh-CN';
  if(typeof cySpeakArenaTTS==='function'){cySpeakArenaTTS(stem,lang,0.9,null,null,null)}
  else if(window.speechSynthesis){try{var u=new SpeechSynthesisUtterance(stem);u.lang=lang;window.speechSynthesis.speak(u)}catch(_e){}}
 }
 function initCompanions(){
  var wk=HEROES['悟空'];
  var ri=el('refereeImg');
  if(ri){ri.src=wk.sprite;ri.onerror=function(){this.onerror=null;this.src=wk.fallback}}
  var fab=el('guideFab');
  if(fab){fab.onclick=function(){guideOpen=!guideOpen;show('refereeBubble',guideOpen)}}
  setGroundMap(DEFAULT_MAP_URL);
 }
 function stopTimers(){
  if(matchHandle){clearInterval(matchHandle);matchHandle=null}
  show('matchClock',false);
  if(timerHandle){clearInterval(timerHandle);timerHandle=null}
  if(targetHandle){clearInterval(targetHandle);targetHandle=null}
  if(typeof cyStopArenaTTS==='function'){try{cyStopArenaTTS()}catch(_e){}}
 }
 function setDaily(used,limit){text('daily',used+'/'+limit+'场')}
 function renderMapCards(maps){
  availableMaps=maps&&maps.length?maps:[{id:'chentang',name:'陈塘关海滨',story:'哪吒闹海',minTrophies:0,unlocked:true,imageUrl:DEFAULT_MAP_URL}];
  var row=el('mapRow');if(!row){return}
  while(row.firstChild){row.removeChild(row.firstChild)}
  var chosen=null;
  availableMaps.forEach(function(m){
   if(m.id===selectedMapId&&m.unlocked){chosen=m}
   var card=document.createElement('div');
   card.className='map-card'+(m.id===selectedMapId?' selected':'')+(m.unlocked?'':' locked');
   var img=document.createElement('img');img.className='map-thumb';img.src=m.imageUrl||DEFAULT_MAP_URL;img.alt=m.name;card.appendChild(img);
   if(!m.unlocked){var lk=document.createElement('div');lk.className='map-lock';lk.textContent='🔒 '+m.minTrophies+'杯';card.appendChild(lk)}
   var info=document.createElement('div');info.className='map-info';
   var nm=document.createElement('div');nm.className='map-name';nm.textContent=m.name;
   var st=document.createElement('div');st.className='map-story';st.textContent=m.story;
   info.appendChild(nm);info.appendChild(st);card.appendChild(info);
   card.onclick=function(){
    if(!m.unlocked){setError('还需达到 '+m.minTrophies+' 杯解锁「'+m.name+'」');return}
    setError('');selectedMapId=m.id;setGroundMap(m.imageUrl);renderMapCards(availableMaps);
   };
   row.appendChild(card);
  });
  if(!chosen){chosen=availableMaps[0];selectedMapId=chosen.id}
  setGroundMap(chosen.imageUrl);
 }
 function renderSkillGrid(){
  var g=el('skillGrid');if(!g){return}
  while(g.firstChild){g.removeChild(g.firstChild)}
  var subjs=isLowGrade()?['数学','语文']:['数学','语文','英语'];
  subjs.forEach(function(s){
   var sk=heroSkills[s]||{gradePct:0,remainingNodes:0,unlocked:false,awakened:false,name:heroFor(s).skillName};
   var rl=heroRelics[s]||{sprintPct:0,unlocked:false,name:heroFor(s).relicName};
   var d=document.createElement('a');
   d.href=MAP_ROUTES[s]||'/v1/math-star-map';
   d.className='skill-chip'+(sk.unlocked||rl.unlocked?' ready':'');
   var b=document.createElement('b');b.textContent=s+'·'+heroFor(s).name;
   var t1=document.createElement('div');t1.textContent='地图'+sk.gradePct+'% '+(sk.awakened?'★觉醒':sk.unlocked?'⚡大招':'差'+sk.remainingNodes+'点');
   var t2=document.createElement('div');t2.textContent='专项'+rl.sprintPct+'% '+(rl.unlocked?'✨'+rl.name:'暴击'+(rl.critRatePct||0)+'%');
   d.appendChild(b);d.appendChild(t1);d.appendChild(t2);g.appendChild(d);
  });
 }
 function applyShield(kingId,guardsHp){
  var node=el(kingId);if(!node){return}
  var badge=node.querySelector('.shield-badge');if(!badge){return}
  var alive=0,total=(guardsHp||[]).length;
  for(var i=0;i<total;i++){if((guardsHp[i]||0)>0){alive++}}
  if(alive<=0){badge.textContent='💥破盾';badge.className='shield-badge broken'}
  else if(total===1||alive>=2){badge.textContent='🛡️50%减伤';badge.className='shield-badge'}
  else{badge.textContent='🛡️25%减伤';badge.className='shield-badge'}
 }
 function paintTower(id,hp,maxHp,hasShield){
  var node=el(id);if(!node){return}
  var fill=node.querySelector('.hpfill'),label=node.querySelector('.tower-label'),hpEl=node.querySelector('.tower-hp'),img=node.querySelector('.tower-img');
  var pct=maxHp>0?Math.max(0,Math.min(100,hp/maxHp*100)):0;
  if(fill){fill.style.width=pct+'%'}
  var side=towerSubjects[id.charAt(0)==='p'?'p1':'p2']||{};
  var king=id.indexOf('King')>=0;
  var subject=king?(side.king||'数学'):((side.guards||[])[Number(id.slice(-1))]||'语文');
  var h=heroFor(subject);
  if(img){
   img.src=h.sprite;img.alt=h.name;
   img.onerror=function(){this.onerror=null;this.src=h.fallback};
  }
  if(label){label.textContent=subject+'·'+h.name+(king?'(王)':'')}
  if(hpEl){hpEl.textContent=hp+'/'+maxHp}
  var cls=node.className.replace(/\s*(ruined|has-shield)/g,'');
  if(hp<=0){cls+=' ruined'}
  if(hasShield&&hp>0){cls+=' has-shield'}
  node.className=cls;
 }
 function paintBoards(boards,maxBoards,crowns){
  if(!boards){return}
  lastBoards=boards;if(maxBoards){lastMaxBoards=maxBoards}
  var a=boards.p1||{},b=boards.p2||{},ma=lastMaxBoards||boards,ma1=ma.p1||a,ma2=ma.p2||b;
  var gs1=a.guards_shield||[],gs2=b.guards_shield||[];
  function hideGuard(prefix,index,visible){
   var node=el(prefix+(index===0?'Guard0':'Guard1'));
   if(node){node.className=node.className.replace(/\s*hidden/g,'')+(visible?'':' hidden')}
  }
  paintTower('pKing',a.king_hp||0,ma1.king_hp||a.king_hp||1,!!a.king_shield);
  paintTower('eKing',b.king_hp||0,ma2.king_hp||b.king_hp||1,!!b.king_shield);
  paintTower('pGuard0',(a.guards_hp||[])[0]||0,(ma1.guards_hp||[])[0]||1,!!gs1[0]);
  paintTower('pGuard1',(a.guards_hp||[])[1]||0,(ma1.guards_hp||[])[1]||1,!!gs1[1]);
  paintTower('eGuard0',(b.guards_hp||[])[0]||0,(ma2.guards_hp||[])[0]||1,!!gs2[0]);
  paintTower('eGuard1',(b.guards_hp||[])[1]||0,(ma2.guards_hp||[])[1]||1,!!gs2[1]);
  applyShield('pKing',a.guards_hp||[]);applyShield('eKing',b.guards_hp||[]);
  hideGuard('p',1,(a.guards_hp||[]).length>1);hideGuard('e',1,(b.guards_hp||[]).length>1);
  if(crowns){paintCrowns(crowns)}
 }
 function showFloatPop(towerId,msg,kind){
  var node=el(towerId);if(!node){return}
  var pop=node.querySelector('.float-pop');if(!pop){return}
  pop.textContent=msg;pop.className='float-pop'+(kind?' '+kind:'');
  setTimeout(function(){pop.className='float-pop'+(kind?' '+kind:'')+' go'},20);
 }
 function animate(event,nextBoards){
  if(!event){return}
  if(event.voided){text('combatLine','双方都未命中，对战继续');sayReferee('下一题抢回先手！');return}
  flashModalDim(750);
  var action=event.action||'attack',target=event.target||'king';
  var isP1Act=event.attacker==='p1';
  var towerKey=target==='king'?'King':target==='guard:0'?'Guard0':'Guard1';
  if(action==='skill'){
   sfx('skill');
   showSkillBanner('⚡ '+(event.skillName||'神话大招')+(event.awakened?' ★觉醒':'')+'！');
   if(event.skillSubject==='语文'){
    var pfx=isP1Act?'p':'e';
    ['King','Guard0','Guard1'].forEach(function(k){showFloatPop(pfx+k,'+'+(event.healed||150)+' 🛡️','')});
    text('combatLine','马良【神笔绘城】全塔回血并刷新护盾！');
    sayReferee('神笔绘城！全队护盾拉满！');
    return;
   }
  }
  if(action==='defend'){
   sfx('shield');
   var dNodeId=(isP1Act?'p':'e')+towerKey,dn=el(dNodeId);
   if(dn){dn.className=dn.className.replace(/\s*shield-pulse/g,'')+' shield-pulse';setTimeout(function(){dn.className=dn.className.replace(/\s*shield-pulse/g,'')},650)}
   showFloatPop(dNodeId,'+'+(event.healed||0)+' HP 🛡️','');
   text('combatLine',(isP1Act?'你':'对手')+'筑盾防守，回复 '+(event.healed||0)+' HP！');
   sayReferee(isP1Act?'金光护盾就位！':'对手筑起了护盾！');
   return;
  }
  sfx('whoosh');
  var isPlayerTarget=event.defender==='p1',targetId=(isPlayerTarget?'p':'e')+towerKey;
  var u=el('chargeUnit'),qSubj=(current&&current.question&&current.question.subject)||'数学';
  var laneX=event.lane==='left'?'20%':event.lane==='right'?'80%':'50%';
  if(u){
   u.src=heroFor(qSubj).sprite;u.className='charge-unit';
   u.style.left=laneX;u.style.top=isPlayerTarget?'18%':'82%';u.style.display='block';
   setTimeout(function(){u.className='charge-unit go';u.style.top=isPlayerTarget?'80%':'20%'},25);
   setTimeout(function(){u.style.display='none';u.className='charge-unit'},520);
  }
  setTimeout(function(){
   sfx(event.blockedByShield?'block':(event.crit?'crit':'attack'));
   var node=el(targetId);
   if(node){
    node.className=node.className.replace(/\s*hit-shake/g,'')+' hit-shake';
    setTimeout(function(){node.className=node.className.replace(/\s*hit-shake/g,'')},480);
   }
   var dmgTxt='-'+(event.damage||0)+(event.crit?' 💥暴击':'')+(event.blockedByShield?' 🛡️格挡':'');
   showFloatPop(targetId,dmgTxt,event.crit?'crit':'dmg');
   if(nextBoards){
    var defB=isPlayerTarget?nextBoards.p1:nextBoards.p2;
    var remHp=defB?(target==='king'?defB.king_hp:(defB.guards_hp||[])[target==='guard:0'?0:1]):1;
    if(remHp<=0){setTimeout(function(){sfx('crown')},160)}
   }
  },400);
  text('combatLine',(isP1Act?'你的攻击造成 ':'对手攻击造成 ')+(event.damage||0)+' 点伤害'+(event.crit?'（专项暴击！）':''));
  sayReferee(isP1Act?(event.crit?'专项暴击太猛啦！':'漂亮！过桥命中！'):'对手冲过来了，下题反击！');
 }
 function refreshTargetButtons(){
  var area=el('targetArea');if(!area){return}
  var buttons=area.querySelectorAll('.target');
  var isDef=currentAction==='defend'||(currentAction==='skill'&&current&&current.question&&current.question.subject==='语文');
  var sideKey=isDef?'p1':'p2',sideObj=towerSubjects[sideKey]||{};
  var gCount=((lastBoards&&lastBoards[sideKey]&&lastBoards[sideKey].guards_hp)||[]).length;
  for(var i=0;i<buttons.length;i++){
   var goal=buttons[i].getAttribute('data-target');
   var subj=goal==='king'?sideObj.king:(sideObj.guards||[])[Number(goal.slice(-1))];
   var h=heroFor(subj||'数学');
   buttons[i].textContent=(subj||'')+'·'+h.name+(goal==='king'?'(王)':'');
   var cls='target'+(currentAction==='defend'?' defend-mode':currentAction==='skill'?' skill-mode':'');
   if(goal==='guard:1'&&gCount<=1){cls+=' hidden'}
   buttons[i].className=cls;
  }
 }
 function setActionMode(mode){
  currentAction=mode;
  el('modeAttack').className='mode-tab'+(mode==='attack'?' active-attack':'');
  el('modeDefend').className='mode-tab'+(mode==='defend'?' active-defend':'');
  el('modeSkill').className='mode-tab'+(mode==='skill'?' active-skill':'');
  refreshTargetButtons();
 }
 function beginMatch(data){
  matchId=data.matchID;roundCount=data.roundCount;towerSubjects=data.towerSubjects||{};usedSkills=[];streak=0;warned30=false;
  if(data.questionSeconds){questionSeconds=data.questionSeconds}
  if(data.pickSeconds){pickSeconds=data.pickSeconds}
  if(data.map&&data.map.imageUrl){setGroundMap(data.map.imageUrl)}
  if(data.crowns){paintCrowns(data.crowns)}
  if(matchHandle){clearInterval(matchHandle)}
  matchDeadline=Date.now()+data.matchSeconds*1000;matchInOvertime=false;
  show('matchClock',true);
  sayReferee('开战！答对可进攻、筑盾或放大招！');
  function enterOvertimeClock(otSec){
   if(matchInOvertime){return}
   matchInOvertime=true;matchDeadline=Date.now()+(otSec||120)*1000;
   var root=el('appRoot');if(root&&root.className.indexOf('overtime-mode')<0){root.className+=' overtime-mode'}
   showSkillBanner('⚡ 加时赛 '+(otSec||120)+' 秒 · 突然死亡！');
   sayReferee('常规时间同冠！进入 2 分钟加时赛，再拆一塔立刻绝杀！');
  }
  function tick(){
   var seconds=Math.max(0,Math.ceil((matchDeadline-Date.now())/1000));
   var clk=el('matchClock');if(clk)clk.classList.toggle('overtime',!!matchInOvertime||seconds<=60);
   text('matchClock',(matchInOvertime?'⚡加时 ':'⏱ ')+seconds+'s');
   if(!matchInOvertime&&seconds<=60&&seconds>0&&!warned30){
    warned30=true;
    var root=el('appRoot');if(root&&root.className.indexOf('double-mode')<0){root.className+=' double-mode'}
    sayReferee('最后60秒双倍爆发！');
   }
   if(seconds===0&&!busy){
    busy=true;
    request(API+'/'+matchId+'/finish','POST',{forfeit:false}).then(function(res){
     if(res&&res.inOvertime&&res.status==='active'){enterOvertimeClock(res.overtimeSeconds||120);return}
     finishScreen(res);
    }).catch(function(err){setError(err.message)}).then(function(){busy=false});
   }
  }
  matchHandle=setInterval(tick,1000);
  renderQuestion(data);tick();
  if(data.needsTarget){targetPhase(data.targetSeconds)}
 }
 function renderQuestion(payload){
  current=payload;
  if(payload.boards){paintBoards(payload.boards,payload.maxBoards,payload.crowns)}
  roundIndex=payload.roundIndex;selected=null;
  answerKey=payload.answerKey||'battle:'+matchId+':'+roundIndex+':'+String(new Date().getTime());
  show('startbox',false);show('resultbox',false);show('gamebox',true);show('sideGuide',false);
  var root=el('appRoot');
  if(root){
   var rCls='app'+(isLowGrade()?' ma-age-g12':'');
   if(payload.inOvertime){
    rCls+=' overtime-mode';
    if(!matchInOvertime){matchInOvertime=true;matchDeadline=Date.now()+(payload.overtimeSeconds||120)*1000;showSkillBanner('⚡ 加时赛 120 秒 · 突然死亡！');sayReferee('加时赛开启！再拆任意一塔立刻绝杀！')}
   }
   root.className=rCls;
  }
  var q=payload.question||{};
  var qType=q.questionType||'single_choice';
  text('round',(payload.inOvertime?'⚡加时 · ':'')+'第 '+(roundIndex+1)+'/'+roundCount+' 题');
  text('subject',q.subject+' · '+(q.knowledge||'综合'));
  text('question',q.text);
  var pEl=el('qPassage');
  if(pEl){if(q.passage){pEl.textContent=q.passage;show('qPassage',true)}else{pEl.textContent='';show('qPassage',false)}}
  var aBar=el('qAudioBar'),aBtn=el('qAudioBtn');
  if(aBar&&aBtn){
   if(q.audioText){
    show('qAudioBar',true);
    aBtn.onclick=function(){
     unlockAudio();
     if(window.speechSynthesis){try{window.speechSynthesis.cancel();var u=new SpeechSynthesisUtterance(String(q.audioText));u.lang=(q.subject==='英语'?'en-US':'zh-CN');window.speechSynthesis.speak(u)}catch(_e){}}
    };
   }else{show('qAudioBar',false);aBtn.onclick=null}
  }
  var fEl=el('qFigure');
  if(fEl){
   while(fEl.firstChild){fEl.removeChild(fEl.firstChild)}
   if(q.figure){
    var rendered=false;
    if(typeof cyIsDrawnFigure==='function'&&typeof cyCubeSvgNode==='function'&&cyIsDrawnFigure(q.figure)){
     try{fEl.appendChild(cyCubeSvgNode(q.figure));rendered=true}catch(_e){}
    }
    if(!rendered){
     var figSvg=typeof q.figure==='string'?q.figure:(q.figure.svg||'');
     if(figSvg){var wrap=document.createElement('div');wrap.innerHTML=figSvg;fEl.appendChild(wrap);rendered=true}
    }
    var figCap=typeof q.figure==='object'?(q.figure.caption||q.figure.title||''):'';
    if(figCap&&!(rendered&&q.figure.title)){var cap=document.createElement('div');cap.className='q-figure-cap';cap.textContent=figCap;fEl.appendChild(cap);rendered=true}
    show('qFigure',rendered);
   }else{show('qFigure',false)}
  }
  if(payload.autoSpeak){speakQuestion(q)}
  var box=el('options');while(box.firstChild){box.removeChild(box.firstChild)}
  var fillBox=el('fillBox'),fillInput=el('fillInput');
  if(qType==='fill_blank'){
   box.className='options hidden';
   if(fillBox){show('fillBox',true)}
   if(fillInput){
    fillInput.value='';
    fillInput.oninput=function(){el('submit').disabled=!fillInput.value.trim()};
    fillInput.onkeydown=function(ev){if(ev.key==='Enter'&&fillInput.value.trim()){ev.preventDefault();submitAnswer(false)}};
    setTimeout(function(){try{fillInput.focus()}catch(_e){}},60);
   }
  }else{
   if(fillBox){show('fillBox',false)}
   box.className=qType==='true_false'?'options tf-grid':'options';
   (q.options||[]).forEach(function(value,index){
    var b=document.createElement('button');b.type='button';b.className='option';
    if(qType==='true_false'){
     b.textContent=(index===0?'✓ ':'✗ ')+value;
    }else{
     b.textContent=String.fromCharCode(65+index)+'  '+value;
    }
    b.onclick=function(){
     unlockAudio();sfx('tap');
     selected=index;
     var all=box.querySelectorAll('.option');
     for(var i=0;i<all.length;i++){all[i].className='option'+(i===index?' selected':'')}
     el('submit').disabled=false;
    };
    box.appendChild(b);
   });
  }
  el('targetArea').className='target-area';
  el('submit').disabled=true;el('submit').textContent='提交答案';
  remaining=Math.max(0,payload.secondsRemaining==null?questionSeconds:payload.secondsRemaining);
  text('timer',remaining);
  if(timerHandle){clearInterval(timerHandle)}
  timerHandle=setInterval(function(){remaining--;text('timer',Math.max(0,remaining));if(remaining<=0){clearInterval(timerHandle);timerHandle=null;submitAnswer(true)}},1000);
  if(isLowGrade()){speakQuestion(payload.question)}
 }
 function targetPhase(seconds){
  if(timerHandle){clearInterval(timerHandle);timerHandle=null}
  el('targetArea').className='target-area show';
  el('submit').disabled=true;el('submit').textContent='选择目标出招';
  var qSubj=(current&&current.question&&current.question.subject)||'数学';
  var sk=heroSkills[qSubj];
  var canSkill=!!(sk&&sk.unlocked&&usedSkills.indexOf(qSubj)<0);
  el('modeSkill').disabled=!canSkill;
  el('modeSkill').textContent=canSkill?('⚡ '+sk.name):(sk&&usedSkills.indexOf(qSubj)>=0?'已释放':'🔒 大招');
  setActionMode('attack');
  targetRemaining=seconds==null?pickSeconds:Math.max(0,Number(seconds));
  text('targetTimer',targetRemaining);
  if(targetRemaining<=0){finishTarget(null);return}
  var buttons=el('targetArea').querySelectorAll('.target');
  for(var i=0;i<buttons.length;i++){
   buttons[i].onclick=function(){
    if(targetHandle){clearInterval(targetHandle);targetHandle=null}
    finishTarget(this.getAttribute('data-target'));
   };
  }
  if(targetHandle){clearInterval(targetHandle)}
  targetHandle=setInterval(function(){targetRemaining--;text('targetTimer',Math.max(0,targetRemaining));if(targetRemaining<=0){clearInterval(targetHandle);targetHandle=null;finishTarget(null)}},1000);
 }
 function submitAnswer(timeout){
  if(!current||(!matchId&&!pvpRoomId)||busy){return}
  if(timerHandle){clearInterval(timerHandle);timerHandle=null}
  var qType=(current.question&&current.question.questionType)||'single_choice';
  var isFill=qType==='fill_blank';
  var fillInput=el('fillInput');
  var ansText=isFill&&fillInput?fillInput.value.trim():null;
  if(!timeout&&(isFill?!ansText:selected===null)){return}
  el('submit').disabled=true;busy=true;
  var reqBody={round_index:roundIndex,selected_index:(timeout||isFill)?null:selected,target:null,action:'attack'};
  if(isFill&&!timeout){reqBody.answer_text=ansText}
  if(pvpRoomId){
   request(API+'/pvp/'+pvpRoomId+'/answer','POST',reqBody).then(function(st){busy=false;applyPvpState(st)}).catch(function(err){busy=false;setError(err.message);el('submit').disabled=isFill?!ansText:selected===null});
   return;
  }
  reqBody.idempotency_key=answerKey;
  request(API+'/'+matchId+'/answer','POST',reqBody).then(function(data){
   busy=false;
   if(data.needsTarget){targetPhase(data.targetSeconds);return}
   handleOutcome(data);
  }).catch(function(err){busy=false;setError(err.message);el('submit').disabled=isFill?!ansText:selected===null});
 }
 function finishTarget(target){
  if(busy){return}
  busy=true;
  var qSubj=(current&&current.question&&current.question.subject)||'数学';
  if(pvpRoomId){
   var pLoad={round_index:roundIndex,selected_index:null,target:target||'king',action:currentAction};
   if(currentAction==='skill'){pLoad.skill_subject=qSubj}
   request(API+'/pvp/'+pvpRoomId+'/answer','POST',pLoad).then(function(st){busy=false;el('targetArea').className='target-area';applyPvpState(st)}).catch(function(err){busy=false;setError(err.message)});
   return;
  }
  var payload={round_index:roundIndex,selected_index:null,target:target,action:currentAction,idempotency_key:answerKey};
  if(currentAction==='skill'){payload.skill_subject=qSubj}
  request(API+'/'+matchId+'/answer','POST',payload).then(function(data){
   busy=false;
   if(data.needsTarget){targetPhase(data.targetSeconds||1);return}
   handleOutcome(data);
  }).catch(function(err){busy=false;setError(err.message);if(targetHandle){clearInterval(targetHandle);targetHandle=null}loadStatus()});
 }
 function handleOutcome(data){
  if(data.usedSkills){usedSkills=data.usedSkills}
  if(data.event){
   animate(data.event,data.boards);
   if(data.boards){paintBoards(data.boards,data.maxBoards||(current&&current.maxBoards)||lastMaxBoards,data.crowns)}
  }
  if(data.match&&data.match.status==='finished'){setTimeout(function(){finishScreen(data.match)},760);return}
  if(data.nextQuestion){matchId=data.match?data.match.matchID:matchId;setTimeout(function(){renderQuestion(data.nextQuestion)},760);return}
  if(data.match){setTimeout(function(){loadStatus()},800)}
 }
 function finishScreen(summary){
  stopTimers();current=null;
  show('startbox',false);show('gamebox',false);show('resultbox',true);show('sideGuide',false);
  var result=summary.result||'draw';
  if(result==='win'){sfx('win');fireConfetti()}
  text('resultTitle',result==='win'?'守护成功！':result==='loss'?'再挑战一次！':'势均力敌！');
  if(summary.newTrophies!=null){setRankBadge(summary.newTrophies,summary.tier)}
  if(summary.crowns){paintCrowns(summary.crowns)}
  var stats=el('resultStats');
  if(stats){
   while(stats.firstChild){stats.removeChild(stats.firstChild)}
   var cr=summary.crowns||{p1:0,p2:0};
   var p1=document.createElement('span');p1.className='result-pill';p1.textContent='我方 '+cr.p1+' 👑 : 敌方 '+cr.p2+' 👑';stats.appendChild(p1);
   var td=summary.trophyDelta==null?0:Number(summary.trophyDelta);
   var p2=document.createElement('span');p2.className='result-pill '+(td>=0?'up':'down');p2.textContent=(td>=0?'+':'')+td+' 🏆';stats.appendChild(p2);
  }
  if(summary.newlyUnlockedMap&&summary.newlyUnlockedMap.name){
   text('unlockBanner','🎉 段位晋升！解锁新战场「'+summary.newlyUnlockedMap.name+'」');show('unlockBanner',true);
  }else{show('unlockBanner',false)}
  text('resultText','获得 '+(summary.pointsAwarded||0)+' 积分 · 对手：'+(summary.opponent?summary.opponent.nickname:'知识幽灵'));
  var items=(summary.repairNodes&&summary.repairNodes.length)?summary.repairNodes:(summary.wrongItems||[]),wCard=el('wrongCard'),wList=el('wrongList');
  if(wCard&&wList){
   while(wList.firstChild){wList.removeChild(wList.firstChild)}
   if(items.length>0){
    items.forEach(function(item){
     var row=document.createElement('div');row.className='wrong-item';row.style.flexWrap='wrap';row.style.gap='6px';
     var txt=document.createElement('div');txt.style.flex='1 1 140px';
     var cnt=item.wrongCount>1?(' ×'+item.wrongCount):'';
     txt.textContent='['+(item.subject||'数学')+'] '+(item.nodeName||'知识点')+cnt;
     var btns=document.createElement('div');btns.style.display='flex';btns.style.gap='6px';btns.style.flexWrap='wrap';
     var link=document.createElement('a');link.className='wrong-item-btn';link.href=item.mapUrl||MAP_ROUTES[item.subject||'数学']||'/v1/math-star-map';link.textContent='去星图修补';
     var wbLink=document.createElement('a');wbLink.className='wrong-item-btn';wbLink.style.background='#0ea5e9';wbLink.href=item.wrongbookUrl||('/classic?legacy=1&unified=1&page=wrongbook&subject='+encodeURIComponent(item.subject||'数学'));wbLink.textContent='去错题本专项练';
     btns.appendChild(link);btns.appendChild(wbLink);
     row.appendChild(txt);row.appendChild(btns);wList.appendChild(row);
    });
    show('wrongCard',true);
   }else{show('wrongCard',false)}
  }
 }
 function previewDefaultBoards(){
  var ks=el('kingSubject')?el('kingSubject').value:'数学';
  var guards=isLowGrade()?(ks==='数学'?['语文']:['数学']):(ks==='数学'?['语文','英语']:ks==='语文'?['数学','英语']:['数学','语文']);
  towerSubjects={p1:{king:ks,guards:guards},p2:{king:ks,guards:guards}};
  paintBoards({p1:{king_hp:2000,guards_hp:guards.map(function(){return 1000}),king_shield:false,guards_shield:guards.map(function(){return false})},p2:{king_hp:2000,guards_hp:guards.map(function(){return 1000}),king_shield:false,guards_shield:guards.map(function(){return false})}},{p1:{king_hp:2000,guards_hp:guards.map(function(){return 1000})},p2:{king_hp:2000,guards_hp:guards.map(function(){return 1000})}},{p1:0,p2:0});
 }
 function loadStatus(){
  setError('');
  request(API+'/status').then(function(data){
   userGrade=data.grade;
   setDaily(data.usedToday,data.dailyLimit);
   var usedCnt=Number(data.usedToday||0);
   text('chestText',usedCnt>=3?'🎁 每日皇冠宝箱已就绪！（+15 积分）':'🎁 每日宝箱：今日 '+usedCnt+'/3 场解锁 +15 积分');
   if(el('chestBtn')){el('chestBtn').disabled=usedCnt<3}
   setRankBadge(data.trophies||0,data.tier);
   text('powerBadge','⚔️ 战力 '+(data.powerScore||0));
   heroSkills=data.heroSkills||{};heroRelics=data.heroRelics||{};
   if(data.selectedMapId){selectedMapId=data.selectedMapId}
   renderMapCards(data.maps);
   renderSkillGrid();
   var curfewActive=!!(data.curfew&&data.curfew.active);
   var cb=el('curfewBanner');
   if(cb){
    cb.style.display=curfewActive?'block':'none';
    if(curfewActive&&data.curfew.message){text('curfewMsg',data.curfew.message)}
   }
   if(el('pvpRankedBtn')){el('pvpRankedBtn').disabled=curfewActive}
   if(el('pvpFriendBtn')){el('pvpFriendBtn').disabled=curfewActive}
   if(el('pvp2v2Btn')){el('pvp2v2Btn').disabled=curfewActive}
   if(curfewActive&&el('chestBtn')){el('chestBtn').disabled=true}
   el('start').disabled=curfewActive||!data.supported||data.remainingToday<=0;
   text('start',curfewActive?'🌙 夜间休息保护中（08:00 开启）':!data.supported?'本年级公共题量不足':data.remainingToday<=0?'今日场次已用完':'开始对战');
   if(data.activeMatch&&data.activeMatch.question){beginMatch(data.activeMatch)}
   else{previewDefaultBoards()}
  }).catch(function(err){setError(err.message+'；请先登录学生账号。');renderMapCards([]);renderSkillGrid()});
 }
 initCompanions();
 previewDefaultBoards();
 renderMapCards([]);
 renderSkillGrid();
 if(el('kingSubject')){el('kingSubject').onchange=function(){if(!current){previewDefaultBoards()}}}
 if(el('modeAttack')){el('modeAttack').onclick=function(){setActionMode('attack')}}
 if(el('modeDefend')){el('modeDefend').onclick=function(){setActionMode('defend')}}
 if(el('modeSkill')){el('modeSkill').onclick=function(){if(!this.disabled){setActionMode('skill')}}}
 function startGhostBattle(){
  unlockAudio();startBgm();sfx('tap');
  setError('');el('start').disabled=true;
  request(API+'/start','POST',{king_subject:el('kingSubject').value,map_id:selectedMapId,idempotency_key:'battle-start-'+String(new Date().getTime())+'-'+String(Math.floor(Math.random()*100000))}).then(function(data){
   if(data.usedToday!=null){setDaily(data.usedToday,data.dailyLimit||5)}
   beginMatch(data);
  }).catch(function(err){setError(err.message);el('start').disabled=false});
 }
 el('start').onclick=startGhostBattle;
 el('submit').onclick=function(){submitAnswer(false)};
 if(el('ttsBtn')){el('ttsBtn').onclick=function(){if(current&&current.question){var old=ttsMuted;ttsMuted=false;speakQuestion(current.question);ttsMuted=old}}}
 if(el('muteBtn')){el('muteBtn').onclick=function(){ttsMuted=!ttsMuted;text('muteBtn',ttsMuted?'自动读：关':'自动读：开');el('muteBtn').className='tts-btn'+(ttsMuted?' muted':'');if(ttsMuted&&typeof cyStopArenaTTS==='function'){try{cyStopArenaTTS()}catch(_e){}}}}
 function runDemo(){
  if(busy){return}
  unlockAudio();startBgm();sfx('tap');
  busy=true;
  var demoBtn=el('demoBtn');if(demoBtn){demoBtn.disabled=true}
  previewDefaultBoards();
  show('startbox',false);show('resultbox',false);show('gamebox',true);show('sideGuide',false);
  text('round','演示回合 · 1/3');text('subject','数学 · 哪吒');
  text('question','如果 3/4 + 1/4 = ?（动效演示中）');
  var box=el('options');while(box.firstChild){box.removeChild(box.firstChild)}
  ['1','1/2','3/8','2'].forEach(function(v,idx){
   var b=document.createElement('button');b.type='button';b.className='option'+(idx===0?' selected':'');b.textContent=String.fromCharCode(65+idx)+'  '+v;box.appendChild(b);
  });
  el('targetArea').className='target-area show';
  el('modeSkill').disabled=false;el('modeSkill').textContent='⚡ 火尖枪破盾';
  setActionMode('attack');
  sayReferee('演示开始：先看哪吒过桥专项暴击！');
  setTimeout(function(){
   animate({action:'attack',attacker:'p1',defender:'p2',target:'guard:0',lane:'left',damage:240,crit:true,blockedByShield:false},lastBoards);
   paintBoards({p1:{king_hp:2000,guards_hp:[1000,1000],king_shield:false,guards_shield:[false,false]},p2:{king_hp:2000,guards_hp:[760,1000],king_shield:false,guards_shield:[false,false]}},lastMaxBoards,{p1:0,p2:0});
  },1100);
  setTimeout(function(){
   setActionMode('defend');
   animate({action:'defend',attacker:'p1',defender:'p2',target:'king',lane:'center',healed:160,damage:0},lastBoards);
   paintBoards({p1:{king_hp:2000,guards_hp:[1000,1000],king_shield:true,guards_shield:[false,false]},p2:{king_hp:2000,guards_hp:[760,1000],king_shield:false,guards_shield:[false,false]}},lastMaxBoards,{p1:0,p2:0});
  },2600);
  setTimeout(function(){
   setActionMode('skill');
   var root=el('appRoot');if(root){root.className='app overtime-mode'}
   showSkillBanner('⚡ 加时赛·突然死亡！火尖枪破盾！');
   animate({action:'skill',skillSubject:'数学',skillName:'火尖枪破盾',awakened:true,attacker:'p1',defender:'p2',target:'king',lane:'center',damage:540,crit:true,blockedByShield:false},lastBoards);
   paintBoards({p1:{king_hp:2000,guards_hp:[1000,1000],king_shield:true,guards_shield:[false,false]},p2:{king_hp:1460,guards_hp:[0,1000],king_shield:false,guards_shield:[false,false]}},lastMaxBoards,{p1:1,p2:0});
  },4100);
  setTimeout(function(){
   var root=el('appRoot');if(root){root.className='app'+(isLowGrade()?' ma-age-g12':'')}
   show('gamebox',false);show('startbox',true);
   sayReferee('加时赛突然死亡绝杀演示完毕！');
   if(demoBtn){demoBtn.disabled=false}
   busy=false;
  },5900);
 }
 if(el('rulesBtn')){el('rulesBtn').onclick=function(){unlockAudio();sfx('tap');show('rulesOverlay',true)}}
 if(el('rulesClose')){el('rulesClose').onclick=function(){sfx('tap');show('rulesOverlay',false)}}
 if(el('rulesOverlay')){el('rulesOverlay').onclick=function(e){if(e&&e.target===el('rulesOverlay')){show('rulesOverlay',false)}}}
 if(el('bgmBtn')){el('bgmBtn').onclick=function(){bgmOn=!bgmOn;text('bgmBtn',bgmOn?'🎵':'🔇');if(bgmOn){startBgm()}else{stopBgm()}}}
 if(el('demoBtn')){el('demoBtn').onclick=runDemo}
 var pvpRoomId=null,pvpPollHandle=null,pvpWaitSec=0,pvpEventSeq=0,pvpClockOffsetMs=0;
 var PVP_ROOM_STORAGE_KEY='changying_pvp_room_id';
 function savePvpRoomId(rid){try{if(rid){sessionStorage.setItem(PVP_ROOM_STORAGE_KEY,String(rid))}else{sessionStorage.removeItem(PVP_ROOM_STORAGE_KEY)}}catch(_){}}
 function loadSavedPvpRoomId(){try{var v=sessionStorage.getItem(PVP_ROOM_STORAGE_KEY);return v?Number(v):null}catch(_){return null}}
 function stopPvp(){
  if(pvpPollHandle){clearInterval(pvpPollHandle);pvpPollHandle=null}
  pvpRoomId=null;pvpWaitSec=0;pvpEventSeq=0;
  savePvpRoomId(null);
 }
 function syncPvpNow(){
  if(!pvpRoomId){return}
  request(API+'/pvp/'+pvpRoomId+'/state').then(applyPvpState).catch(function(){});
 }
 function applyPvpState(st){
  if(!st){return}
  if(typeof st.serverTime==='number'&&isFinite(st.serverTime)){
   pvpClockOffsetMs=st.serverTime-Date.now();
  }
  var syncedNow=Date.now()+pvpClockOffsetMs;
  if(st.fallbackToGhost){
   stopPvp();show('pvpPanel',false);show('pvpCancelBtn',false);
   sayReferee('当前暂无同校在线对手，已自动匹配同级幽灵开战！');
   startGhostBattle();
   return;
  }
  if(st.status==='waiting'){
   show('startbox',true);show('gamebox',false);show('resultbox',false);show('sideGuide',true);
   show('pvpPanel',true);show('pvpFriendControls',false);show('pvpCancelBtn',true);
   if(st.roomType==='ranked'){
    show('pvpCodeShow',false);show('pvpStart2v2Btn',false);
    var waitLimit=Number(st.waitTimeoutSeconds||10);
    pvpWaitSec++;
    text('pvpStatusText','正在匹配同校在线真人...（'+pvpWaitSec+'/'+waitLimit+'秒）');
    if(pvpWaitSec>=waitLimit){
     var rid=pvpRoomId;stopPvp();show('pvpPanel',false);show('pvpCancelBtn',false);
     if(rid){request(API+'/pvp/'+rid+'/cancel','POST',{}).catch(function(){})}
     sayReferee('当前暂无同校在线对手，已自动匹配同级幽灵开战！');
     startGhostBattle();
    }
   }else if(st.roomType==='coop_2v2'){
    text('pvpStatusText','2v2 组队房等待中！队友输码加入蓝队，或直接开打双幽灵：');
    if(st.roomCode){text('pvpCodeShow',st.roomCode);show('pvpCodeShow',true)}
    show('pvpStart2v2Btn',true);
   }else{
    text('pvpStatusText','等待好友输入下方 4 位房间码加入，加入即刻开战！');
    if(st.roomCode){text('pvpCodeShow',st.roomCode);show('pvpCodeShow',true)}
    show('pvpStart2v2Btn',false);
   }
   return;
  }
  if(st.status==='active'){
   show('pvpPanel',false);
   towerSubjects=st.towerSubjects||{};
   roundCount=st.roundCount||24;
   if(st.map&&st.map.imageUrl){setGroundMap(st.map.imageUrl)}
   if(st.eventSeq>pvpEventSeq&&st.lastEvent){
    pvpEventSeq=st.eventSeq;
    animate(st.lastEvent,st.boards);
   }
   paintBoards(st.boards,st.maxBoards,st.crowns);
   show('matchClock',true);
   var calibratedMatchSec=typeof st.matchDeadlineMs==='number'?Math.max(0,Math.ceil((st.matchDeadlineMs-syncedNow)/1000)):(st.matchSecondsRemaining||0);
   var clk=el('matchClock');if(clk)clk.classList.toggle('overtime',!!st.inOvertime||calibratedMatchSec<=60);
   text('matchClock',(st.inOvertime?'⚡加时 ':'⏱ 真人 ')+calibratedMatchSec+'s');
   if(st.needsTarget){
    if(el('targetArea').className.indexOf('show')<0){targetPhase(st.targetSeconds||5)}
   }else if(st.question){
    var calibratedQSec=typeof st.questionDeadlineMs==='number'?Math.max(0,Math.ceil((st.questionDeadlineMs-syncedNow)/1000)):(st.questionSecondsRemaining||20);
    if(!current||current.roundIndex!==st.roundIndex){
     renderQuestion({roundIndex:st.roundIndex,question:st.question,boards:st.boards,maxBoards:st.maxBoards,crowns:st.crowns,secondsRemaining:Math.max(1,calibratedQSec),inOvertime:st.inOvertime});
    }else if(typeof st.questionDeadlineMs==='number'){
     remaining=calibratedQSec;
     text('timer',Math.max(0,remaining));
     if(remaining<=0&&timerHandle){clearInterval(timerHandle);timerHandle=null;submitAnswer(true)}
    }
   }
  }else if(st.status==='finished'){
   stopPvp();
   finishScreen({result:st.result||'draw',crowns:st.crowns,trophyDelta:st.trophyDelta||0,pointsAwarded:0,opponent:st.opponent,wrongItems:[]});
  }
 }
 function startPvpPolling(roomId){
  pvpRoomId=roomId;pvpWaitSec=0;pvpEventSeq=0;
  savePvpRoomId(roomId);
  if(pvpPollHandle){clearInterval(pvpPollHandle)}
  pvpPollHandle=setInterval(syncPvpNow,1000);
 }
 document.addEventListener('visibilitychange',function(){
  if(!document.hidden&&pvpRoomId){syncPvpNow()}
 });
 function fireConfetti(){
  var root=el('appRoot');if(!root){return}
  var cols=['#ffd84d','#ff5c6c','#4cd9ff','#6effa0','#c77dff'];
  for(var i=0;i<22;i++){
   var d=document.createElement('span');d.className='confetti-piece';
   d.style.left=(20+Math.random()*60)+'%';d.style.top='42%';
   d.style.background=cols[i%cols.length];
   d.style.setProperty('--dx',Math.round((Math.random()-0.5)*220)+'px');
   d.style.setProperty('--dy',Math.round(-80+Math.random()*240)+'px');
   root.appendChild(d);
   (function(node){setTimeout(function(){if(node&&node.parentNode){node.parentNode.removeChild(node)}},1350)})(d);
  }
 }
 if(el('pvp2v2Btn')){el('pvp2v2Btn').onclick=function(){
  unlockAudio();startBgm();sfx('tap');setError('');
  show('pvpPanel',true);show('pvpFriendControls',false);show('pvpCancelBtn',true);
  request(API+'/pvp/create','POST',{room_type:'coop_2v2',king_subject:el('kingSubject').value,map_id:selectedMapId}).then(function(st){
   text('pvpStatusText','2v2 组队房已建好！队友输码加入蓝队，或直接开打双幽灵：');
   text('pvpCodeShow',st.roomCode||'----');show('pvpCodeShow',true);show('pvpStart2v2Btn',true);
   startPvpPolling(st.roomId);
  }).catch(function(err){setError(err.message);show('pvpPanel',false)});
 }}
 if(el('pvpStart2v2Btn')){el('pvpStart2v2Btn').onclick=function(){
  if(!pvpRoomId){return}
  unlockAudio();sfx('skill');
  request(API+'/pvp/'+pvpRoomId+'/start-2v2','POST',{}).then(function(st){show('pvpStart2v2Btn',false);applyPvpState(st)}).catch(function(err){setError(err.message)});
 }}
 if(el('chestBtn')){el('chestBtn').onclick=function(){
  unlockAudio();sfx('crown');
  request(API+'/claim-chest','POST',{}).then(function(res){
   fireConfetti();
   el('chestBtn').disabled=true;
   text('chestText',res.alreadyClaimed?'🎁 今日皇冠宝箱已领取！':'🎉 领取成功！获得 +'+(res.pointsAwarded||15)+' 积分！');
  }).catch(function(err){setError(err.message)});
 }}
 if(el('pvpFriendBtn')){el('pvpFriendBtn').onclick=function(){unlockAudio();sfx('tap');show('pvpPanel',true);show('pvpFriendControls',true);show('pvpCodeShow',false);show('pvpCancelBtn',false);text('pvpStatusText','创建 4 位房间码或输入好友房间码加入（友谊切磋不掉杯）')}}
 if(el('pvpRankedBtn')){el('pvpRankedBtn').onclick=function(){
  unlockAudio();sfx('tap');setError('');show('pvpPanel',true);show('pvpFriendControls',false);show('pvpCodeShow',false);show('pvpCancelBtn',true);
  text('pvpStatusText','正在进入真人排位大厅...');
  request(API+'/pvp/create','POST',{room_type:'ranked',king_subject:el('kingSubject').value,map_id:selectedMapId}).then(function(st){
   startPvpPolling(st.roomId);applyPvpState(st);
  }).catch(function(err){setError(err.message);show('pvpPanel',false)});
 }}
 if(el('pvpCreateBtn')){el('pvpCreateBtn').onclick=function(){
  unlockAudio();sfx('tap');setError('');
  request(API+'/pvp/create','POST',{room_type:'friend',king_subject:el('kingSubject').value,map_id:selectedMapId}).then(function(st){
   text('pvpStatusText','把下方 4 位房间码告诉同学，加入即刻开战！');
   text('pvpCodeShow',st.roomCode||'----');show('pvpCodeShow',true);show('pvpFriendControls',false);show('pvpCancelBtn',true);
   startPvpPolling(st.roomId);
  }).catch(function(err){setError(err.message)});
 }}
 if(el('pvpJoinBtn')){el('pvpJoinBtn').onclick=function(){
  unlockAudio();sfx('tap');setError('');
  var code=(el('pvpCodeInput')&&el('pvpCodeInput').value||'').replace(/\s+/g,'');
  if(code.length<4){setError('请输入 4 位数字房间码');return}
  request(API+'/pvp/join','POST',{room_code:code,king_subject:el('kingSubject').value}).then(function(st){
   startPvpPolling(st.roomId);applyPvpState(st);
  }).catch(function(err){setError(err.message)});
 }}
 if(el('pvpCancelBtn')){el('pvpCancelBtn').onclick=function(){
  var rid=pvpRoomId;stopPvp();show('pvpPanel',false);
  if(rid){request(API+'/pvp/'+rid+'/cancel','POST',{}).catch(function(){})}
 }}
 if(el('posterBtn')){el('posterBtn').onclick=function(){if(typeof window.cyGenerateBattlePoster==='function'){window.cyGenerateBattlePoster({title:el('resultTitle')?el('resultTitle').textContent:'知识对战战报',headline:el('resultStats')?el('resultStats').textContent:'本场战绩汇总',scoreLine:el('rankBadge')?el('rankBadge').textContent:'神话知识竞技场',detail:el('resultText')?el('resultText').textContent:'边复盘错题边变强！'})}}}
 el('again').onclick=function(){stopPvp();show('resultbox',false);show('startbox',true);show('sideGuide',true);loadStatus()};
 document.addEventListener('click',function(e){
  var node=e&&e.target?e.target:null;
  while(node&&node!==document){
   if(node.tagName==='A'&&node.getAttribute){
    var href=node.getAttribute('href')||'';
    if(href.indexOf('/classic')===0||href.indexOf('/v1/tool')===0){
     var tk=token();
     if(tk&&tk!=='demo'){
      e.preventDefault();
      fetch('/v1/auth-handoff',{method:'POST',headers:{Authorization:'Bearer '+tk},cache:'no-store',credentials:'same-origin'})
       .then(function(){location.href=href}).catch(function(){location.href=href});
      return;
     }
    }
   }
   node=node.parentNode;
  }
 });
 obtainToken().then(function(){
  loadStatus();
  var savedRoomId=loadSavedPvpRoomId();
  if(savedRoomId){
   request(API+'/pvp/'+savedRoomId+'/state').then(function(st){
    if(st&&(st.status==='waiting'||st.status==='active')){
     startPvpPolling(savedRoomId);applyPvpState(st);
    }else{savePvpRoomId(null)}
   }).catch(function(){savePvpRoomId(null)});
  }
 });
})();
</script><script src="/v1/battle-poster.js" defer></script></body></html>'''


def battle_page_html() -> str:
    """Return the self-contained, token-authenticated full-screen 3D mobile battle experience."""
    html = (
        _BATTLE_HTML.replace("/*__PAGE_AUTH__*/", PAGE_AUTH_JS + "\n" + ARENA_TTS_CLIENT_JS)
        .replace("/*__HERO_ASSETS__*/", _hero_assets_json())
        .replace("/*__DEFAULT_MAP_URL__*/", _default_map_url())
    )
    return patch_cube_figures(html)


__all__ = ["battle_page_html"]
