"""Top-level V1 chrome for mature Classic workflows.

Mobile Safari repeatedly proved unreliable when the legacy application was
started inside an iframe because Classic keeps authentication state in the
browsing context's sessionStorage. This module keeps Classic as the top-level
same-origin document, where its existing auth/session lifecycle works normally,
then adds the V1 navigation chrome around it.
"""
from __future__ import annotations

from changying.web.student_sync_dashboard import patch_student_sync_dashboard
from changying.web.v1_ribbon_banner import BRAND_FONT_B64, RIBBON_SVG_JSON

V1_CLASSIC_UNIFIED_MARKER = "changying_v1_classic_unified_top_v1"

V1_CLASSIC_LOGIN_GUARD_MARKER = "changying_v1_classic_login_guard_v1"

# Arriving from V1 the Classic document first renders its own login screen and
# only then hydrates the session handed over by V1, so every "全部功能" switch
# flashed the old login page. Keep it hidden until hydration has settled; the
# timer is a failsafe so a genuinely signed-out visitor still gets the login form.
V1_CLASSIC_LOGIN_GUARD = r'''
<style id="changying_v1_classic_login_guard_v1-style">html.cy-v1-login-pending #loginScreen{visibility:hidden!important}</style>
<script id="changying_v1_classic_login_guard_v1-script">
(function(){var p=new URLSearchParams(location.search);
 if(p.get('unified')!=='1'||p.get('from')!=='v1')return;
 var h=document.documentElement;h.classList.add('cy-v1-login-pending');
 window.__cyV1ReleaseLogin=function(){h.classList.remove('cy-v1-login-pending')};
 setTimeout(window.__cyV1ReleaseLogin,5000);
 // Start the one-time handoff consume while the rest of the document is still downloading.
 try{window.__cyV1HandoffPromise=fetch('/v1/auth-handoff/consume',{method:'POST',cache:'no-store',credentials:'same-origin'}).then(function(r){return r.ok?r.json():null}).catch(function(){return null})}catch(_e){}
})();
</script>
'''

V1_CLASSIC_UNIFIED_SNIPPET = r'''
<style id="changying_v1_classic_unified_top_v1-style">
@font-face{font-family:CyBrand;src:url(data:font/woff2;base64,__BRAND_FONT_B64__) format('woff2');font-display:swap}
html.cy-v1-unified{--cy-v1-navy:#a8101c;--cy-v1-ink:#172033;--cy-v1-muted:#7a625c;--cy-v1-line:#eadfd8;--cy-v1-soft:#fbf6f2;--cy-v1-shadow:0 8px 30px rgba(168,16,28,.06);--primary:#a8101c;--p:#a8101c;--soft:#fdebe7;--bg:#f8f3ee;--line:#eadfd8;--shadow:0 14px 38px rgba(168,16,28,.10)}
html.cy-v1-unified body{background:#f8f3ee!important;color:var(--cy-v1-ink)!important;padding-top:101px!important;padding-bottom:86px!important;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif!important;-webkit-text-size-adjust:100%}
html.cy-v1-unified .sidebar,html.cy-v1-unified .mobile-header,html.cy-v1-unified .bottom-nav,html.cy-v1-unified #changying_classic_ui_v2-ribbon,html.cy-v1-unified #changying_classic_ui_v2-workflow,html.cy-v1-unified .cy-classic-ribbon,html.cy-v1-unified .cy-workflow-panel{display:none!important}
html.cy-v1-unified .shell:not(.hidden){display:block!important;min-height:calc(100dvh - 152px)!important}
html.cy-v1-unified .main{margin:0 auto!important;max-width:1180px!important;width:100%!important;padding:28px clamp(16px,3.4vw,46px) 52px!important;min-height:calc(100dvh - 152px)!important;background:transparent!important}
html.cy-v1-unified .page-head{margin:0 0 22px!important;display:flex!important;align-items:flex-end!important;justify-content:space-between!important;gap:16px!important}
html.cy-v1-unified .page-head h1,html.cy-v1-unified h1{color:var(--cy-v1-ink)!important;letter-spacing:-.035em!important;font-weight:900!important}
html.cy-v1-unified .page-head p,html.cy-v1-unified .subtitle,html.cy-v1-unified .muted{color:var(--cy-v1-muted)!important}
html.cy-v1-unified .card,html.cy-v1-unified .panel,html.cy-v1-unified .box,html.cy-v1-unified .class-card,html.cy-v1-unified .student-card,html.cy-v1-unified .list-card,html.cy-v1-unified .stat-card{background:#fff!important;border:1px solid var(--cy-v1-line)!important;border-radius:18px!important;box-shadow:var(--cy-v1-shadow)!important}
html.cy-v1-unified .card,html.cy-v1-unified .panel,html.cy-v1-unified .box{padding:18px!important}
html.cy-v1-unified button,html.cy-v1-unified .btn,html.cy-v1-unified [role="button"]{border-radius:12px!important;font-family:inherit!important;font-weight:750!important;box-shadow:none!important}
html.cy-v1-unified button.primary,html.cy-v1-unified .btn.primary,html.cy-v1-unified .btn-primary{background:var(--cy-v1-navy)!important;color:#fff!important;border-color:var(--cy-v1-navy)!important}
html.cy-v1-unified input:not([type="checkbox"]):not([type="radio"]),html.cy-v1-unified select,html.cy-v1-unified textarea{border:1px solid #cfd7e5!important;border-radius:12px!important;background:#fff!important;color:var(--cy-v1-ink)!important;font-family:inherit!important}
#cy-v1-unified-top{position:fixed;left:0;right:0;top:0;height:101px;z-index:2147483600;display:flex;align-items:center;gap:12px;padding:0 clamp(16px,4vw,42px);overflow:hidden;background:radial-gradient(110% 240% at 6% -50%,rgba(255,222,160,.6),transparent 56%),linear-gradient(100deg,#a8101c 0%,#d9352a 36%,#ee7a38 64%,#c92a2c 100%);color:#fff;box-shadow:0 8px 22px rgba(168,16,28,.28);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
#cy-v1-unified-top .cy-ribbon{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:0}#cy-v1-unified-top>:not(.cy-ribbon){position:relative;z-index:1}
#cy-v1-unified-top .cy-v1-brand{display:flex;align-items:center;text-decoration:none;color:#fff;white-space:nowrap}#cy-v1-unified-top .cy-v1-brand-text{font-family:CyBrand,'STXingkai','Xingkai SC','Kaiti SC',KaiTi,serif;font-size:52px;font-weight:400;letter-spacing:.14em;text-shadow:0 2px 8px rgba(100,0,10,.4)}#cy-v1-unified-top .cy-v1-spacer{flex:1}#cy-v1-unified-identity{font-size:12px;color:#fff;background:rgba(255,255,255,.2);border:1px solid rgba(255,255,255,.45);border-radius:999px;padding:7px 10px;max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#cy-v1-unified-picker{min-width:180px;max-width:280px;border:1px solid rgba(255,255,255,.5)!important;border-radius:12px!important;background:rgba(255,255,255,.18)!important;color:#fff!important;padding:9px 34px 9px 11px!important;font:inherit!important}#cy-v1-unified-picker option{color:#172033}#cy-v1-unified-bottom{display:none}
@media(min-width:721px){
html.cy-v1-unified body{padding-left:calc(84px + clamp(8px,1.6vw,20px) + 8px)!important}
#cy-v1-unified-bottom{box-sizing:border-box;position:fixed;display:grid;grid-template-columns:1fr;grid-auto-rows:1fr;left:clamp(8px,1.6vw,20px);top:113px;width:84px;height:calc(100dvh - 125px);min-height:260px;padding:5px;border-radius:26px;background:linear-gradient(180deg,#f6e4dc,#fbefe9);box-shadow:inset 0 1px 3px rgba(168,16,28,.16),0 10px 24px rgba(168,16,28,.08);z-index:2147483600;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
#cy-v1-unified-bottom a{display:flex;align-items:center;justify-content:center;padding:0 calc(50% - .62em);word-break:break-all;line-height:1.7;text-align:center;border-radius:21px;font-size:19px;font-weight:900;color:#a07f78;text-decoration:none}
#cy-v1-unified-bottom a span{display:none}
#cy-v1-unified-bottom a.active{background:linear-gradient(180deg,#fff,#fff4ee);color:#a8101c;box-shadow:0 1px 3px rgba(168,16,28,.22),0 8px 18px rgba(168,16,28,.14),inset 0 1px 0 #fff}
html.cy-v1-login-pending #cy-v1-unified-bottom{visibility:hidden}
}
#cy-v1-switch-account{border:1px solid rgba(255,255,255,.5)!important;background:rgba(255,255,255,.18)!important;color:#fff!important;padding:8px 10px!important;white-space:nowrap}
#cy-v1-tool-hub{position:fixed;inset:0;z-index:2147483640;background:rgba(17,24,39,.38);display:grid;place-items:end center;padding:16px}
#cy-v1-tool-hub[hidden]{display:none!important}#cy-v1-tool-hub-card{width:min(720px,100%);max-height:min(78dvh,760px);overflow:auto;background:#fff;border:1px solid #eadfd8;border-radius:22px;padding:18px;box-shadow:0 24px 80px rgba(168,16,28,.24)}
#cy-v1-tool-hub-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:8px}#cy-v1-tool-hub-help{margin:0 0 14px;color:#65595a;font-size:13px;line-height:1.6}#cy-v1-tool-hub-head button,#cy-v1-tool-switch-account{min-height:44px}#cy-v1-tool-hub-head h2{margin:0;font-size:22px}#cy-v1-tool-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
#cy-v1-tool-grid button{min-height:48px;background:#fbf6f2!important;border:1px solid #eadfd8!important;color:#172033!important;text-align:left;padding:11px 13px!important}
#cy-v1-tool-grid button strong{display:block;font-size:14px}#cy-v1-tool-account{margin-top:14px;padding-top:14px;border-top:1px solid #eadfd8;display:flex;gap:10px;align-items:center;justify-content:space-between}#cy-v1-tool-account small{color:#667085;line-height:1.45}
@media(max-width:720px){html.cy-v1-unified body{padding-top:78px!important;padding-bottom:82px!important}html.cy-v1-unified .main{padding:20px 14px calc(104px + env(safe-area-inset-bottom))!important;min-height:calc(100dvh - 142px)!important}html.cy-v1-unified #page>.page-head:first-child{margin-top:34px!important}html.cy-v1-unified .page-head{align-items:flex-start!important;flex-direction:column!important;margin-bottom:20px!important}html.cy-v1-unified .page-head h1{font-size:25px!important}#cy-v1-unified-top{height:78px;padding:0 12px;gap:8px}#cy-v1-unified-top .cy-v1-brand-text{font-size:34px;letter-spacing:.1em}#cy-v1-unified-identity{display:inline-flex;max-width:118px;padding:6px 8px;font-size:11px}#cy-v1-unified-picker{display:none!important}#cy-v1-switch-account{font-size:11px!important;padding:7px 8px!important}#cy-v1-tool-hub{padding:8px}#cy-v1-tool-hub-card{border-radius:20px;padding:15px;max-height:82dvh}#cy-v1-tool-grid{grid-template-columns:1fr}#cy-v1-unified-bottom{box-sizing:border-box;position:fixed;display:grid;grid-template-columns:repeat(auto-fit,minmax(0,1fr));grid-auto-flow:column;left:8px;right:8px;bottom:max(8px,env(safe-area-inset-bottom));height:58px;z-index:2147483600;padding:5px;border-radius:20px;background:linear-gradient(180deg,#f6e4dc,#fbefe9);box-shadow:inset 0 1px 3px rgba(168,16,28,.16),0 10px 24px rgba(168,16,28,.08);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}#cy-v1-unified-bottom a{display:flex;align-items:center;justify-content:center;text-decoration:none;text-align:center;font-size:15px;line-height:1.2;font-weight:900;color:#a07f78;padding:0 4px;border-radius:16px}#cy-v1-unified-bottom a span{display:none}#cy-v1-unified-bottom a.active{background:linear-gradient(180deg,#fff,#fff4ee);color:#a8101c;box-shadow:0 1px 3px rgba(168,16,28,.22),0 8px 18px rgba(168,16,28,.14),inset 0 1px 0 #fff}}
</style>
<script id="changying_v1_classic_unified_top_v1-script">
(function(){
 var params=new URLSearchParams(location.search);if(params.get('unified')!=='1')return;
 document.documentElement.classList.add('cy-v1-unified');
 var menus={teacher:[['classes','班级学生'],['classPoints','课堂积分'],['ai','AI 助手'],['teaching','定制教学'],['resources','教材教案'],['catalog','教材题库'],['papers','组卷作业'],['analytics','学情分析'],['audit','操作记录'],['leaderboard','排行榜'],['account','我的']],student:[['syncLearning','同步课堂'],['rewards','积分奖励'],['assignments','我的作业'],['wrongbook','我的错题'],['practice','自主练习'],['knowledgeBattle','知识对战'],['progress','我的学情'],['leaderboard','班级排行'],['account','我的']],parent:[['childLearning','孩子课程'],['childRewards','课堂表现'],['childProgress','孩子学情'],['childAssignments','孩子作业'],['account','我的']],admin:[['admin','平台总览'],['subscription','套餐授权'],['users','账号管理'],['pointsAdmin','积分奖励'],['ai','AI 设置'],['teaching','定制教学'],['resources','教材教案'],['imports','批量导入'],['catalog','教材题库'],['adminAudit','全校审计'],['system','系统设置']]};
 var quickMenus={
  teacher:[['workspace','▦','当前教学','/v1/workspace'],['tools','⌘','全部功能','/v1/workspace?view=all']],
  student:[['syncLearning','▦','课堂','syncLearning'],['assignments','✓','作业','assignments'],['practice','✎','练习','practice'],['progress','◉','学情','progress'],['tools','☰','更多','#']],
  parent:[['childLearning','▦','孩子课程','childLearning'],['childAssignments','✓','孩子作业','childAssignments'],['childProgress','◉','孩子学情','childProgress'],['childRewards','★','课堂表现','childRewards'],['account','⌘','我的','account']],
  admin:[['admin','▦','平台总览','admin'],['users','◉','账号管理','users'],['pointsAdmin','★','积分奖励','pointsAdmin'],['adminAudit','◷','全校审计','adminAudit'],['system','⌘','系统设置','system']]
 };
 function stateReady(){try{return typeof state!=='undefined'&&!!state.token&&!!state.user}catch(_e){return false}}
 function currentRole(){try{return String(state.user&&state.user.role||'teacher')}catch(_e){return 'teacher'}}
 function currentName(){try{return String(state.user&&state.user.name||'当前账号')}catch(_e){return '当前账号'}}
 function currentPage(){try{return String(state.page||params.get('page')||'')}catch(_e){return String(params.get('page')||'')}}
 var pageHooks=[];
 function onPageTick(fn){pageHooks.push(fn)}
 function runPageHooks(){if(document.hidden)return;for(var i=0;i<pageHooks.length;i++){try{pageHooks[i]()}catch(_e){}}}
 function v1Token(){try{var remember=localStorage.getItem('v717Remember')==='1';return (remember?localStorage.getItem('v717Token'):sessionStorage.getItem('v717Token'))||sessionStorage.getItem('v717Token')||localStorage.getItem('v717Token')||sessionStorage.getItem('v6Token')||localStorage.getItem('v6Token')||''}catch(_e){return ''}}
 async function consumeV1Handoff(){var early=window.__cyV1HandoffPromise;if(early){window.__cyV1HandoffPromise=null;return await early}try{var r=await fetch('/v1/auth-handoff/consume',{method:'POST',cache:'no-store',credentials:'same-origin'});if(!r.ok)return null;return await r.json()}catch(_e){return null}}
 function isPersonalHome(){try{return /(?:^|; )cy_personal_home=1(?:;|$)/.test(document.cookie||'')}catch(_e){return false}}
 function clearPersonalHomeCookie(){try{document.cookie='cy_personal_home=; Max-Age=0; path=/; SameSite=Lax'}catch(_e){}}
 function switchAccount(){try{if(typeof clearAuth==='function')clearAuth()}catch(_e){}try{localStorage.removeItem('cyV1Identity');sessionStorage.removeItem('cyV1Identity')}catch(_e){}clearPersonalHomeCookie();location.replace('/v1')}
 document.addEventListener('click',function(e){try{var btn=e.target&&e.target.closest?e.target.closest('button,a'):null;if(!btn)return;var txt=(btn.textContent||'').replace(/\s+/g,'').trim();if(txt==='退出登录'||btn.id==='logoutBtn'||btn.getAttribute('data-action')==='logout'){e.preventDefault();e.stopImmediatePropagation();switchAccount()}}catch(_e){}},true);
 function hideToolHub(){var hub=document.getElementById('cy-v1-tool-hub');if(hub)hub.hidden=true}
 function openToolPage(page){if(!page)return;if(page==='knowledgeBattle'&&currentRole()==='student'){if(typeof window!=='undefined'&&window.location)window.location.href='/v1/knowledge-battle';return}try{if(typeof roleAllowsPage==='function'&&!roleAllowsPage(page))return}catch(_e){}hideToolHub();try{if(typeof go==='function'){go(page);var u=new URL(location.href);u.searchParams.delete('from');u.searchParams.set('legacy','1');u.searchParams.set('unified','1');u.searchParams.set('page',page);history.replaceState(null,'',u.pathname+u.search);sync();return}}catch(_e){}location.href='/classic?legacy=1&unified=1&page='+encodeURIComponent(page)}
 function showToolHub(){var hub=document.getElementById('cy-v1-tool-hub');if(!hub){hub=document.createElement('div');hub.id='cy-v1-tool-hub';hub.hidden=true;hub.innerHTML='<section id="cy-v1-tool-hub-card" role="dialog" aria-modal="true" aria-labelledby="cy-v1-tool-hub-title"><div id="cy-v1-tool-hub-head"><h2 id="cy-v1-tool-hub-title">全部功能</h2><button type="button" id="cy-v1-tool-hub-close">关闭</button></div><p id="cy-v1-tool-hub-help">选择功能后，请到功能页面查看待审核、已发布等实际进度；进入功能不代表已完成办理。</p><div id="cy-v1-tool-grid"></div><div id="cy-v1-tool-account"><small>需要更换教师、学生或家长账号时，请使用“切换账号”。</small><button type="button" id="cy-v1-tool-switch-account">切换账号</button></div></section>';document.body.appendChild(hub);hub.onclick=function(e){if(e.target===hub)hideToolHub()};document.getElementById('cy-v1-tool-hub-close').onclick=hideToolHub;document.getElementById('cy-v1-tool-switch-account').onclick=switchAccount}var role=currentRole(),items=menus[role]||menus.teacher,grid=document.getElementById('cy-v1-tool-grid');grid.innerHTML=items.map(function(x){return '<button type="button" data-tool-page="'+x[0]+'"><strong>'+x[1]+'</strong></button>'}).join('');grid.querySelectorAll('[data-tool-page]').forEach(function(b){b.onclick=function(){openToolPage(b.getAttribute('data-tool-page'))}});hub.hidden=false}
 function mount(){if(document.getElementById('cy-v1-unified-top'))return;var top=document.createElement('header');top.id='cy-v1-unified-top';top.innerHTML=__RIBBON_JSON__+'<a class="cy-v1-brand" href="/v1/workspace"><span class="cy-v1-brand-text">长缨辅学</span></a><span class="cy-v1-spacer"></span><span id="cy-v1-unified-identity">正在识别身份</span><select id="cy-v1-unified-picker" aria-label="切换功能"></select><button type="button" id="cy-v1-switch-account">切换账号</button>';document.body.insertBefore(top,document.body.firstChild);var bottom=document.createElement('nav');bottom.id='cy-v1-unified-bottom';document.body.appendChild(bottom);document.getElementById('cy-v1-switch-account').onclick=switchAccount;var picker=document.getElementById('cy-v1-unified-picker');picker.addEventListener('change',function(){openToolPage(picker.value)})}
 function sync(){mount();var role=currentRole(),personal=isPersonalHome(),items=menus[role]||menus.teacher,picker=document.getElementById('cy-v1-unified-picker'),identity=document.getElementById('cy-v1-unified-identity'),bottom=document.getElementById('cy-v1-unified-bottom');if(!picker||!identity||!bottom)return;var brand=document.querySelector('#cy-v1-unified-top .cy-v1-brand');if(brand){brand.setAttribute('href',role==='student'?'/classic?legacy=1&unified=1&page=practice':(role==='parent'?'/classic?legacy=1&unified=1&page=childProgress':(personal?'/start':'/v1/workspace')))}var hubHelp=document.getElementById('cy-v1-tool-hub-help');if(hubHelp&&role==='student'){hubHelp.textContent='选择下方功能即可快速跳转学习、错题复习与查看积分记录。'}var old=picker.value,html=items.map(function(x){return '<option value="'+x[0]+'">'+x[1]+'</option>'}).join('');if(picker.innerHTML!==html)picker.innerHTML=html;var page=currentPage();picker.value=items.some(function(x){return x[0]===page})?page:(old||items[0][0]);identity.textContent=currentName()+' · '+({teacher:'教师',student:'学生',parent:'家长',admin:'管理员'}[role]||role);var quick=(role==='teacher'&&personal)?[['workspace','▦','我的工作室','/start'],['tools','⌘','全部功能','/v1/workspace?view=all']]:(quickMenus[role]||quickMenus.teacher);bottom.innerHTML=quick.map(function(x){var hub=x[0]==='tools'&&x[3]==='#',internal=!hub&&x[3].charAt(0)!=='/',href=hub?'#':(internal?'/classic?legacy=1&unified=1&page='+encodeURIComponent(x[3]):x[3]),active=(x[3]===page)||(hub&&params.get('page')==='__hub__')||(role==='teacher'&&x[0]==='tools'&&!!page&&page!=='__hub__');return '<a '+(active?'class="active" ':'')+(hub?'data-tool-hub="1" ':(internal?'data-classic-page="'+x[3]+'" ':''))+'href="'+href+'"><span>'+x[1]+'</span>'+x[2]+'</a>'}).join('');bottom.querySelectorAll('a[data-tool-hub]').forEach(function(a){a.onclick=function(e){e.preventDefault();showToolHub()}});bottom.querySelectorAll('a[data-classic-page]').forEach(function(a){a.onclick=function(e){e.preventDefault();openToolPage(a.getAttribute('data-classic-page'))}});runPageHooks()}
 function clearV1FromMarker(){try{var u=new URL(location.href);if(u.searchParams.get('from')==='v1'){u.searchParams.delete('from');history.replaceState(null,'',u.pathname+u.search)}}catch(_e){}}
 async function hydrateFromV1(){
  var fromV1=params.get('from')==='v1',bridge=null,t='',s=null;
  if(fromV1)bridge=await consumeV1Handoff();
  if(bridge&&bridge.token){t=String(bridge.token);s=bridge}
  else if(stateReady()){
   try{try{if(typeof markNetwork==='function')markNetwork(true)}catch(_e){}if(typeof validateSavedSession==='function'){var savedOk=await Promise.resolve(validateSavedSession());if(!savedOk)return false}else if(typeof enter==='function'){enter()}clearV1FromMarker();sync();return true}catch(_e){return false}
  }else{t=v1Token()}
  if(!t||t==='demo')return false;
  try{if(!s){var r=await fetch('/session',{headers:{Authorization:'Bearer '+t},cache:'no-store'});if(!r.ok)return false;s=await r.json()}var u={id:s.userID??s.id??null,name:s.name||'',role:s.role||'teacher',grade:s.grade??null,subscription:s.subscription||null};if(typeof state==='undefined')return false;if(bridge&&bridge.token)u.mustChangePassword=!!s.mustChangePassword;state.token=t;state.user=u;state.remember=localStorage.getItem('v717Remember')==='1';try{if(typeof saveAuth==='function')saveAuth()}catch(_e){}try{if(typeof markNetwork==='function')markNetwork(true)}catch(_e){}if(bridge&&bridge.token&&bridge.valid&&typeof enter==='function'){enter()}else if(typeof validateSavedSession==='function'){var ok=await Promise.resolve(validateSavedSession());if(!ok)return false}else if(typeof enter==='function'){enter()}clearV1FromMarker();sync();return true}catch(_e){return false}
 }
 function autoResume(){if(window.__cyV1UnifiedAutoResume)return;try{var btn=document.getElementById('continueSessionBtn');if(!btn||btn.classList.contains('hidden'))return;window.__cyV1UnifiedAutoResume=true;if(typeof markNetwork==='function')markNetwork(true);btn.click()}catch(_e){}}
 function releaseLogin(){if(typeof window.__cyV1ReleaseLogin==='function')window.__cyV1ReleaseLogin()}
 async function start(){mount();sync();var hydrated=await hydrateFromV1();if(!hydrated)autoResume();sync();if(hydrated||!window.__cyV1UnifiedAutoResume)releaseLogin();if(hydrated&&stateReady()&&params.get('page')==='__hub__')showToolHub();var tries=0,t=setInterval(function(){sync();if(!stateReady())autoResume();if(stateReady()){releaseLogin();clearInterval(t)}else if(++tries>80){releaseLogin();clearInterval(t)}},100);setTimeout(function(){if(!stateReady())autoResume()},250)}
 // 晚托作业助手：学生“作业”页顶部显示老师发布的家庭作业清单（只读；功能没打开时什么都不显示）。
 // 勾选完成、拍照问题都在 /v1/homework 里做，这里不发起任何写入请求。
 (function(){
  var BAND='cy-hw-band',busy=false,off=false;
  function hwGet(path){return fetch(path,{headers:{Authorization:'Bearer '+state.token},cache:'no-store'}).then(function(r){if(!r.ok)throw new Error(String(r.status));return r.json()})}
  function node(tag,css,text){var n=document.createElement(tag);if(css)n.style.cssText=css;if(text!=null)n.textContent=text;return n}
  function build(list){
   var band=node('section','margin:0 0 14px;padding:14px;border:1px solid #eadfd8;border-radius:16px;background:#fff;box-shadow:0 8px 30px rgba(168,16,28,.05)');band.id=BAND;
   var head=node('div','display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px');
   head.appendChild(node('b','font-size:17px','家庭作业'));
   var go=node('a','padding:8px 12px;border-radius:999px;background:#a8101c;color:#fff;font-weight:700;font-size:13px;text-decoration:none;white-space:nowrap','勾选完成 · 问不会的题 ›');go.href='/v1/homework';head.appendChild(go);
   band.appendChild(head);
   if(!list.length){band.appendChild(node('div','color:#7a625c;font-size:13px','老师还没有发布家庭作业。'));return band}
   list.forEach(function(n){
    if(list.length>1||n.groupLabel)band.appendChild(node('div','margin:8px 0 4px;color:#7a625c;font-size:12px;font-weight:700',n.groupLabel||'家庭作业'));
    (n.items||[]).forEach(function(it){
     var line=[it.subject,it.content,it.page,it.requirement].filter(Boolean).join(' · ');
     var row=node('div','display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-top:1px solid #f2e9e3;font-size:14px;line-height:1.5');
     row.appendChild(node('span','flex:none;width:20px;font-size:18px;line-height:1.3;color:'+(it.done?'#067647':'#98a2b3'),it.done?'☑':'☐'));
     row.appendChild(node('span',it.done?'color:#98a2b3;text-decoration:line-through':'',line||'（空）'));
     band.appendChild(row);
    });
   });
   return band;
  }
  function ensure(){
   var onPage=false;try{onPage=stateReady()&&currentRole()==='student'&&currentPage()==='assignments'}catch(_e){}
   var old=document.getElementById(BAND);
   if(!onPage){if(old)old.remove();return}
   if(old||busy||off)return;
   var page=document.getElementById('page');if(!page)return;
   busy=true;
   fetch('/homework/config',{cache:'no-store'}).then(function(r){if(!r.ok){off=true;throw new Error('off')}}).then(function(){return hwGet('/student/homework/today')}).then(function(list){
    if(document.getElementById(BAND)||!document.getElementById('page'))return;
    var pg=document.getElementById('page'),head=pg.querySelector('.page-head'),band=build(Array.isArray(list)?list:[]);
    if(head&&head.parentNode===pg)pg.insertBefore(band,head.nextSibling);else pg.insertBefore(band,pg.firstChild);
   }).catch(function(){}).then(function(){busy=false});
  }
  function refreshBand(){var old=document.getElementById(BAND);if(old)old.remove();ensure()}
  window.addEventListener('focus',refreshBand);
  document.addEventListener('visibilitychange',function(){if(!document.hidden)refreshBand()});
  onPageTick(ensure);
 })();
 // 晚托作业助手的 AI 辅助记录：学生“我的学情”、家长“孩子学情”顶部显示被 AI 辅助过的知识点（只读，没打开功能时不显示）。
 (function(){
  var ID='cy-hw-know',busy=false,off=false,lastKey='';
  function get(path){return fetch(path,{headers:{Authorization:'Bearer '+state.token},cache:'no-store'}).then(function(r){if(!r.ok)throw new Error(String(r.status));return r.json()})}
  function node(tag,css,text){var n=document.createElement(tag);if(css)n.style.cssText=css;if(text!=null)n.textContent=text;return n}
  function build(data,mine){
   var band=node('section','margin:0 0 14px;padding:14px;border:1px solid #eadfd8;border-radius:16px;background:#fff;box-shadow:0 8px 30px rgba(168,16,28,.05)');band.id=ID;
   band.appendChild(node('b','font-size:17px;display:block;margin-bottom:4px',mine?'我的 AI 辅助记录':(data.childName||'孩子')+' 的 AI 辅助记录'));
   band.appendChild(node('div','color:#7a625c;font-size:12px;margin-bottom:8px','晚托时用 AI 讲解过的知识点会一直标记，直到之后的作业或测试里这个知识点做得好（至少 '+data.rule.minQuestions+' 道题、正确率 '+data.rule.passPercent+'% 以上）。'));
   if(!data.flags.length){band.appendChild(node('div','color:#7a625c;font-size:13px','还没有记录。'));return band}
   data.flags.forEach(function(f){
    var open=f.state==='open',row=node('div','display:flex;gap:8px;align-items:baseline;padding:7px 0;border-top:1px solid #f2e9e3;font-size:14px;line-height:1.5');
    row.appendChild(node('span','flex:none;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:700;background:'+(open?'#fdebe7':'#eaf7ed')+';color:'+(open?'#a8101c':'#245f33'),open?'待巩固':'已巩固'));
    row.appendChild(node('span','',f.knowledge+(f.subject?'（'+f.subject+'）':'')+' · 问过 '+f.count+' 次 · 最近 '+f.lastAt+(open?'':' · 已于 '+f.clearedAt+' 的测试中巩固')));
    band.appendChild(row);
   });
   return band;
  }
  function ensure(){
   var role='',page='',child=null;
   try{if(stateReady()){role=currentRole();page=currentPage();child=state.childID}}catch(_e){}
   var path='',mine=false;
   if(role==='student'&&page==='progress'){path='/student/homework/knowledge';mine=true}
   else if(role==='parent'&&page==='childProgress'&&child){path='/parent/children/'+encodeURIComponent(child)+'/homework-knowledge'}
   var old=document.getElementById(ID);
   if(!path){if(old)old.remove();lastKey='';return}
   if(old&&lastKey===path)return;
   if(old)old.remove();
   if(busy||off)return;
   var holder=document.getElementById('page');if(!holder)return;
   busy=true;
   fetch('/homework/config',{cache:'no-store'}).then(function(r){if(!r.ok){off=true;throw new Error('off')}}).then(function(){return get(path)}).then(function(data){
    var pg=document.getElementById('page');if(!pg||document.getElementById(ID))return;
    var head=pg.querySelector('.page-head'),b=build(data,mine);
    if(head&&head.parentNode===pg)pg.insertBefore(b,head.nextSibling);else pg.insertBefore(b,pg.firstChild);
    lastKey=path;
   }).catch(function(){}).then(function(){busy=false});
  }
  onPageTick(ensure);
 })();
 // 周末课：家长“孩子课程”页顶部放简报入口（只是链接，不发起请求）。
 (function(){
  var ID='cy-wkb-band';
  function ensure(){
   var page='',role='';
   try{if(stateReady()){role=currentRole();page=currentPage()}}catch(_e){}
   var old=document.getElementById(ID);
   if(role!=='parent'||page!=='childLearning'){if(old)old.remove();return}
   if(old)return;
   var pg=document.getElementById('page');if(!pg)return;
   var band=document.createElement('a');band.id=ID;band.href='/v1/weekend-brief';
   band.style.cssText='display:block;margin:0 0 14px;padding:12px 14px;border:1px solid #eadfd8;border-radius:16px;background:#fff;color:#a8101c;font-weight:700;font-size:14px;text-decoration:none';
   band.textContent='周末课：查看老师发布的课堂简报 ›';
   var head=pg.querySelector('.page-head');
   if(head&&head.parentNode===pg)pg.insertBefore(band,head.nextSibling);else pg.insertBefore(band,pg.firstChild);
  }
  onPageTick(ensure);
 })();
 // 周末课：家长“孩子学情”页顶部放学情反馈入口（链接到同一份已发布数据，不发起请求）。
 (function(){
  var ID='cy-wkr-band';
  function ensure(){
   var page='',role='',child=null;
   try{if(stateReady()){role=currentRole();page=currentPage();child=state.childID}}catch(_e){}
   var old=document.getElementById(ID),href='/v1/weekend-brief?child='+encodeURIComponent(child||'');
   if(role!=='parent'||page!=='childProgress'||!child){if(old)old.remove();return}
   if(old){if(old.getAttribute('href')!==href)old.href=href;return}
   var pg=document.getElementById('page');if(!pg)return;
   var band=document.createElement('a');band.id=ID;band.href=href;
   band.style.cssText='display:block;margin:0 0 14px;padding:12px 14px;border:1px solid #eadfd8;border-radius:16px;background:#fff;color:#a8101c;font-weight:700;font-size:14px;text-decoration:none';
   band.textContent='周末课学情反馈：查看老师发布的语文、数学课后反馈 ›';
   var head=pg.querySelector('.page-head');
   if(head&&head.parentNode===pg)pg.insertBefore(band,head.nextSibling);else pg.insertBefore(band,pg.firstChild);
  }
  onPageTick(ensure);
 })();
 // 应试专项：家长“孩子学情”页顶部放提分报告入口（功能开启时才显示；只是链接）。
 (function(){
  var ID='cy-exr-band',on=null;
  fetch('/knowledge-map/config',{cache:'no-store'}).then(function(r){on=r.ok}).catch(function(){on=false});
  function ensure(){
   var page='',role='',child=null;
   try{if(stateReady()){role=currentRole();page=currentPage();child=state.childID}}catch(_e){}
   var old=document.getElementById(ID),href='/v1/exam-report?child='+encodeURIComponent(child||'');
   if(!on||role!=='parent'||page!=='childProgress'||!child){if(old)old.remove();return}
   if(old){if(old.getAttribute('href')!==href)old.href=href;return}
   var pg=document.getElementById('page');if(!pg)return;
   var band=document.createElement('a');band.id=ID;band.href=href;
   band.style.cssText='display:block;margin:0 0 14px;padding:12px 14px;border:1px solid #eadfd8;border-radius:16px;background:#fff;color:#a8101c;font-weight:700;font-size:14px;text-decoration:none';
   band.textContent='考试提分报告：查看老师发布的模拟卷结果和专项练习建议 ›';
   var head=pg.querySelector('.page-head');
   if(head&&head.parentNode===pg)pg.insertBefore(band,head.nextSibling);else pg.insertBefore(band,pg.firstChild);
  }
  onPageTick(ensure);
 })();
 // 数学知识地图与应试专项：家长“孩子学情/首页”顶部放学情同步入口与老师地图/专项待办提示（纯 ES5）。
 (function(){
  var ID='cy-math-arena-band',TASK_ID='cy-parent-arena-tasks-band';
  var SUBJ_URL={'数学':'/v1/math-star-map','英语':'/v1/english-star-map','语文':'/v1/chinese-star-map'};
  var SUBJ_COLOR={'数学':'#a8101c','英语':'#1e4e79','语文':'#0b8f5a'};
  var SUBJ_ORDER=['数学','英语','语文'];
  var cacheToken='',cacheData=null,cacheAt=0,fetching=false,lastRenderKey='';
  function mkEl(tag,css,txt){var n=document.createElement(tag);if(css)n.style.cssText=css;if(txt!=null)n.textContent=txt;return n}
  function collectPending(data,page,childId){
   var kids=(data&&(data.children||data.items))||[];
   if(!kids.length)return {count:0,bySubj:{},samples:[]};
   var scoped=kids;
   if(page==='childProgress'&&childId){
    var matched=[];
    for(var i=0;i<kids.length;i++){if(String(kids[i].studentId)===String(childId))matched.push(kids[i])}
    if(matched.length)scoped=matched;
   }
   var multiKids=scoped.length>1,bySubj={},samples=[],total=0;
   for(var k=0;k<scoped.length;k++){
    var c=scoped[k],tasks=(c&&c.tasks)||[];
    for(var j=0;j<tasks.length;j++){
     var t=tasks[j];
     if(!t||t.status==='done')continue;
     total++;
     var subj=t.subject||'数学';
     bySubj[subj]=(bySubj[subj]||0)+1;
     if(samples.length<3){
      var label=(multiKids&&c.name?(c.name+' · '):'')+subj+' · '+(t.targetTitle||'')+(t.goalLabel?('（'+t.goalLabel+'）'):'');
      samples.push(label);
     }
    }
   }
   return {count:total,bySubj:bySubj,samples:samples};
  }
  function renderTaskBanner(pg,anchor,data,page,childId){
   var info=collectPending(data,page,childId);
   var oldT=document.getElementById(TASK_ID);
   if(!info.count){if(oldT)oldT.remove();lastRenderKey='';return}
   var activeSubjs=[];
   for(var i=0;i<SUBJ_ORDER.length;i++){if(info.bySubj[SUBJ_ORDER[i]])activeSubjs.push(SUBJ_ORDER[i])}
   if(!activeSubjs.length)activeSubjs.push('数学');
   var key=String(page)+'|'+String(childId||'')+'|'+info.count+'|'+activeSubjs.map(function(s){return s+':'+info.bySubj[s]}).join(',')+'|'+info.samples.join(';');
   if(oldT&&lastRenderKey===key)return;
   if(oldT)oldT.remove();
   var firstUrl=SUBJ_URL[activeSubjs[0]]||'/v1/math-star-map';
   var wrapTag=activeSubjs.length===1?'a':'section';
   var box=mkEl(wrapTag,'display:block;margin:0 0 12px;padding:13px 15px;border:1px solid #f0b9b4;border-left:4px solid #a8101c;border-radius:16px;background:linear-gradient(135deg,#fff6f5,#fffaf3);color:#242026;text-decoration:none;box-shadow:0 6px 20px rgba(168,16,28,.08)');
   box.id=TASK_ID;
   if(wrapTag==='a')box.href=firstUrl;
   var topRow=mkEl('div','display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap');
   var title=mkEl('b','font-size:15px;color:#a8101c','老师布置的地图与专项待办（'+info.count+' 项未完成）');
   topRow.appendChild(title);
   if(wrapTag==='a'){
    topRow.appendChild(mkEl('span','padding:4px 10px;border-radius:999px;background:#a8101c;color:#fff;font-size:12px;font-weight:700;white-space:nowrap','去'+activeSubjs[0]+'星图查看并打气 ›'));
   }
   box.appendChild(topRow);
   if(info.samples.length){
    var preview=info.samples.join('；')+(info.count>info.samples.length?(' 等 '+info.count+' 项'):'');
    box.appendChild(mkEl('div','margin-top:6px;font-size:13px;color:#5c4743;line-height:1.55',preview));
   }
   if(wrapTag!=='a'){
    var links=mkEl('div','display:flex;gap:8px;flex-wrap:wrap;margin-top:9px');
    for(var sIdx=0;sIdx<activeSubjs.length;sIdx++){
     var sName=activeSubjs[sIdx];
     var a=mkEl('a','display:inline-flex;align-items:center;padding:5px 11px;border-radius:999px;background:#fff;border:1px solid #eadfd8;color:'+(SUBJ_COLOR[sName]||'#a8101c')+';font-size:12px;font-weight:700;text-decoration:none',sName+' '+info.bySubj[sName]+' 项未完成 · 去星图查看并打气 ›');
     a.href=SUBJ_URL[sName]||'/v1/math-star-map';
     links.appendChild(a);
    }
    box.appendChild(links);
   }
   if(anchor&&anchor.parentNode===pg)pg.insertBefore(box,anchor);
   else pg.insertBefore(box,pg.firstChild);
   lastRenderKey=key;
  }
  function fetchSummaryIfNeeded(pg,anchor,page,childId){
   var tok='';try{tok=String(state.token||'')}catch(_e){}
   if(!tok)return;
   var now=Date.now();
   if(cacheToken===tok&&cacheData&&(now-cacheAt)<60000){
    renderTaskBanner(pg,anchor,cacheData,page,childId);
    return;
   }
   if(fetching||(cacheToken===tok&&!cacheData&&(now-cacheAt)<30000))return;
   fetching=true;
   fetch('/parent/arena/summary',{headers:{Authorization:'Bearer '+tok},cache:'no-store'}).then(function(r){
    if(!r.ok)throw new Error(String(r.status));
    return r.json();
   }).then(function(d){
    cacheToken=tok;cacheData=d;cacheAt=Date.now();fetching=false;
    var curPg=document.getElementById('page'),curAnchor=document.getElementById(ID);
    var curRole='',curPage='',curChild=null;
    try{if(stateReady()){curRole=currentRole();curPage=currentPage();curChild=state.childID}}catch(_e){}
    if(curPg&&curRole==='parent'&&(curPage==='childProgress'||curPage==='parent')){
     renderTaskBanner(curPg,curAnchor,d,curPage,curChild);
    }
   }).catch(function(){
    cacheToken=tok;cacheData=null;cacheAt=Date.now();fetching=false;
   });
  }
  function ensure(){
   var page='',role='',childId=null;
   try{if(stateReady()){role=currentRole();page=currentPage();childId=state.childID}}catch(_e){}
   var old=document.getElementById(ID);
   var oldE=document.getElementById('cy-english-arena-band');
   var oldC=document.getElementById('cy-chinese-arena-band');
   var oldT=document.getElementById(TASK_ID);
   if(role!=='parent'||(page!=='childProgress'&&page!=='parent')){
    if(old)old.remove();if(oldE)oldE.remove();if(oldC)oldC.remove();if(oldT)oldT.remove();lastRenderKey='';return;
   }
   var pg=document.getElementById('page');if(!pg)return;
   var band=old;
   if(!band){
    band=document.createElement('a');band.id=ID;band.href='/v1/math-star-map';
    band.style.cssText='display:block;margin:0 0 10px;padding:12px 14px;border:1px solid #eadfd8;border-radius:16px;background:#fff;color:#a8101c;font-weight:700;font-size:14px;text-decoration:none';
    band.textContent='数学知识地图与应试专项：查看孩子考点点亮进度、待修补薄弱点与学习积分 ›';
    var head=pg.querySelector('.page-head');
    if(head&&head.parentNode===pg)pg.insertBefore(band,head.nextSibling);else pg.insertBefore(band,pg.firstChild);
    var eband=document.getElementById('cy-english-arena-band');
    if(!eband){
     eband=document.createElement('a');eband.id='cy-english-arena-band';eband.href='/v1/english-star-map';
     eband.style.cssText='display:block;margin:0 0 10px;padding:12px 14px;border:1px solid #eadfd8;border-radius:16px;background:#fff;color:#1e4e79;font-weight:700;font-size:14px;text-decoration:none';
     eband.textContent='英语知识地图与听说读写专项：查看孩子英语考点点亮与听说读写分级 ›';
     band.parentNode.insertBefore(eband,band.nextSibling);
    }
    var cband=document.getElementById('cy-chinese-arena-band');
    if(!cband){
     cband=document.createElement('a');cband.id='cy-chinese-arena-band';cband.href='/v1/chinese-star-map';
     cband.style.cssText='display:block;margin:0 0 14px;padding:12px 14px;border:1px solid #eadfd8;border-radius:16px;background:#fff;color:#0b8f5a;font-weight:700;font-size:14px;text-decoration:none';
     cband.textContent='语文知识地图与四大板块专项：查看孩子语文考点点亮与基础/古诗/阅读/写作分级 ›';
     eband.parentNode.insertBefore(cband,eband.nextSibling);
    }
   }
   fetchSummaryIfNeeded(pg,band,page,childId);
  }
  function invalidate(){cacheAt=0;lastRenderKey='';ensure()}
  window.addEventListener('focus',invalidate);
  document.addEventListener('visibilitychange',function(){if(!document.hidden)invalidate()});
  onPageTick(ensure);
 })();
 // 知识点讲解：学生“我的错题”页顶部放一个入口（只是链接，不发起任何请求）；搜索和讲解都在 /v1/knowledge。
 (function(){
  var ID='cy-kp-band';
  function ensure(){
   var page='',role='';
   try{if(stateReady()){role=currentRole();page=currentPage()}}catch(_e){}
   var old=document.getElementById(ID);
   if(role!=='student'||page!=='wrongbook'){if(old)old.remove();return}
   if(old)return;
   var pg=document.getElementById('page');if(!pg)return;
   var band=document.createElement('a');band.id=ID;band.href='/v1/knowledge';
   band.style.cssText='display:block;margin:0 0 14px;padding:12px 14px;border:1px solid #eadfd8;border-radius:16px;background:#fff;color:#a8101c;font-weight:700;font-size:14px;text-decoration:none';
   band.textContent='错题不会？看知识点讲解、搜索知识点 ›';
   var head=pg.querySelector('.page-head');
   if(head&&head.parentNode===pg)pg.insertBefore(band,head.nextSibling);else pg.insertBefore(band,pg.firstChild);
  }
  onPageTick(ensure);
 })();
 // 语数英自主练习错题本闭环 + 积分/学情页直达自主练习入口（纯 ES5，无 innerHTML）
 (function(){
  var WB_ID='cy-arena-wb-card',PR_ID='cy-arena-practice-band',wbBusy=false,wbSubj='';
  function mk(tag,css,txt){var n=document.createElement(tag);if(css)n.style.cssText=css;if(txt!=null)n.textContent=txt;return n}
  function loadArenaWrong(box){
   if(wbBusy)return;wbBusy=true;
   var url='/student/arena-wrongbook?status=active'+(wbSubj?('&subject='+encodeURIComponent(wbSubj)):'');
   fetch(url,{headers:{Authorization:'Bearer '+state.token},cache:'no-store'}).then(function(r){
    if(!r.ok)throw new Error(String(r.status));return r.json();
   }).then(function(d){
    wbBusy=false;box.textContent='';
    var head=mk('div','display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px');
    head.appendChild(mk('b','font-size:16px;color:#242026','自主练习错题本（共 '+d.total+' 题待攻克）'));
    var tabs=mk('div','display:inline-flex;gap:6px;flex-wrap:wrap');
    [['','全部 '+d.total],['数学','数学 '+(d.counts['数学']||0)],['英语','英语 '+(d.counts['英语']||0)],['语文','语文 '+(d.counts['语文']||0)]].forEach(function(t){
     var active=(wbSubj===t[0]);
     var b=mk('button','padding:4px 10px;border-radius:999px;border:1px solid '+(active?'#a8101c':'#e2d5cb')+';background:'+(active?'#a8101c':'#fff')+';color:'+(active?'#fff':'#65595a')+';font-size:12px;font-weight:700;cursor:pointer',t[1]);
     b.type='button';b.onclick=function(){wbSubj=t[0];loadArenaWrong(box)};
     tabs.appendChild(b);
    });
    head.appendChild(tabs);box.appendChild(head);
    if(!d.items||!d.items.length){
     box.appendChild(mk('div','font-size:13px;color:#65595a;line-height:1.6','当前筛选下暂无待攻克的自主练习错题，做错的知识地图或应试专项题会自动收录到这里，重做答对即自动消错！'));
     return;
    }
    d.items.slice(0,20).forEach(function(it){
     var row=mk('div','padding:10px 12px;border:1px solid #efe4dc;border-radius:12px;background:#fcfaf7;margin-top:8px');
     var top=mk('div','display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px');
     top.appendChild(mk('span','font-size:12px;font-weight:700;color:#a8101c',it.subject+' · '+it.nodeKey+' '+it.nodeName+' · '+it.typeLabel+'（错 '+it.wrongCount+' 次）'));
     var ops=mk('div','display:inline-flex;gap:6px;align-items:center');
     var rep=mk('a','padding:4px 10px;border-radius:8px;background:#fdf1f0;border:1px solid #f2c6c2;color:#a8101c;font-size:12px;font-weight:700;text-decoration:none','去地图修补 ›');
     rep.href=it.repairUrl;
     var okBtn=mk('button','padding:4px 10px;border-radius:8px;background:#e8f8f0;border:1px solid #b7e4cf;color:#0b8f5a;font-size:12px;font-weight:700;cursor:pointer','已掌握');
     okBtn.type='button';
     okBtn.onclick=function(){
      okBtn.disabled=true;
      fetch('/student/arena-wrongbook/'+it.id+'/master',{method:'POST',headers:{Authorization:'Bearer '+state.token}}).then(function(){loadArenaWrong(box)}).catch(function(){okBtn.disabled=false});
     };
     ops.appendChild(rep);ops.appendChild(okBtn);top.appendChild(ops);row.appendChild(top);
     row.appendChild(mk('div','font-size:14px;font-weight:700;color:#242026;line-height:1.55',it.text));
     row.appendChild(mk('div','font-size:12.5px;color:#0b8f5a;margin-top:5px;font-weight:600','参考答案：'+it.answer));
     if(it.explanation)row.appendChild(mk('div','font-size:12.5px;color:#65595a;margin-top:3px;line-height:1.5',it.explanation));
     box.appendChild(row);
    });
   }).catch(function(){wbBusy=false});
  }
  function ensureClosedLoop(){
   var role='',page='';
   try{if(stateReady()){role=currentRole();page=currentPage()}}catch(_e){}
   var pg=document.getElementById('page');
   var oldWb=document.getElementById(WB_ID);
   if(role==='student'&&page==='wrongbook'&&pg){
    if(!oldWb){
     var card=mk('section','margin:0 0 14px;padding:14px 16px;border:1px solid #eadfd8;border-radius:16px;background:#fff;box-shadow:0 6px 20px rgba(56,28,24,.05)');
     card.id=WB_ID;
     card.appendChild(mk('div','font-size:13px;color:#65595a','正在加载数学/英语/语文自主练习错题…'));
     var h=pg.querySelector('.page-head');
     if(h&&h.parentNode===pg)pg.insertBefore(card,h.nextSibling);else pg.insertBefore(card,pg.firstChild);
     loadArenaWrong(card);
    }
   }else if(oldWb){oldWb.remove()}
   var oldPr=document.getElementById(PR_ID);
   if(role==='student'&&(page==='rewards'||page==='progress')&&pg){
    if(!oldPr){
     var band=mk('a','display:block;margin:0 0 14px;padding:12px 14px;border:1px solid #f2c6c2;border-radius:16px;background:#fdf7f5;color:#a8101c;font-weight:700;font-size:14px;text-decoration:none',
      page==='rewards'?'去自主练习赢全站学习积分：数学 / 英语 / 语文知识地图与应试专项 ›':'去自主练习点亮考点：数学 / 英语 / 语文知识地图与应试专项 ›');
     band.id=PR_ID;band.href='/classic?legacy=1&unified=1&page=practice';
     var h2=pg.querySelector('.page-head');
     if(h2&&h2.parentNode===pg)pg.insertBefore(band,h2.nextSibling);else pg.insertBefore(band,pg.firstChild);
    }
   }else if(oldPr){oldPr.remove()}
  }
  onPageTick(ensureClosedLoop);
 })();
 setInterval(runPageHooks,1500);
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start,{once:true});else start();
})();
</script>
'''




_ASSIGNMENT_RECORD_OLD = r'''<small>${esc(a.assignedClassName||"")} · ${esc(a.submissionModeName||"在线答题")} · 截止 ${esc(a.dueDate)}${a.score!==null?` · 成绩 ${a.score}分`:""}</small>'''
_ASSIGNMENT_RECORD_NEW = r'''<small>${esc(a.paper?.subject||"未标科目")} · ${esc(a.paper?.textbook||"")} · ${esc(a.assignedClassName||"")} · ${(a.paper?.questionIDs||[]).length}题</small><small style="display:block;margin-top:4px">布置 ${esc(a.assignedAt||"时间未记录")} · 截止 ${esc(a.dueDate||"未设置")}${a.quizSubmittedAt?` · 提交 ${esc(a.quizSubmittedAt)}`:""}${a.score!==null?` · 成绩 ${a.score}分`:""}</small>'''

_PROGRESS_RECORD_OLD = r'''<p>${esc(latest.title||"最近练习")} · ${esc(latest.submittedAt||"")}</p>'''
_PROGRESS_RECORD_NEW = r'''<p>${[latest.subject,latest.textbook,latest.title].filter(Boolean).map(esc).join(" · ")} · 提交 ${esc(latest.submittedAt||"时间未记录")}</p>'''


def _polish_student_record_detail(html: str) -> str:
    html = html.replace(_ASSIGNMENT_RECORD_OLD, _ASSIGNMENT_RECORD_NEW, 1)
    html = html.replace(_PROGRESS_RECORD_OLD, _PROGRESS_RECORD_NEW, 1)
    return html

def inject_v1_classic_unified(html: str) -> str:
    if V1_CLASSIC_UNIFIED_MARKER in html:
        return html
    html = patch_student_sync_dashboard(_polish_student_record_detail(html))
    if V1_CLASSIC_LOGIN_GUARD_MARKER not in html:
        guard = V1_CLASSIC_LOGIN_GUARD + f"<!-- {V1_CLASSIC_LOGIN_GUARD_MARKER} -->"
        html = html.replace("<head>", "<head>" + guard, 1) if "<head>" in html else guard + html
    snippet = V1_CLASSIC_UNIFIED_SNIPPET.replace("__BRAND_FONT_B64__", BRAND_FONT_B64).replace("__RIBBON_JSON__", RIBBON_SVG_JSON)
    marker = snippet + f"\n<!-- {V1_CLASSIC_UNIFIED_MARKER} -->"
    return html.replace("</body>", marker + "</body>", 1) if "</body>" in html else html + marker


__all__ = ["V1_CLASSIC_LOGIN_GUARD_MARKER", "V1_CLASSIC_UNIFIED_MARKER", "inject_v1_classic_unified"]
