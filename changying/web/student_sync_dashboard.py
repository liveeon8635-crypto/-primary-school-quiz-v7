"""Make the existing student classroom entry reflect available live activities."""
from __future__ import annotations

STUDENT_SYNC_JS = r'''
async function syncLearning(){
 const [d,quickChecks,invitations,current]=await Promise.all([
  api('/student/teaching/overview').catch(()=>null),
  api('/student/classroom-quick-checks').catch(()=>[]),
  api('/student/classroom-invitations').catch(()=>[]),
  api('/student/weekend/current').catch(()=>({loadError:true}))
 ]);
 const lessons=d&&d.gradeMatch?(d.lessons||[]).filter(l=>l.published):[];
 const tests=d&&d.gradeMatch?(d.tests||[]).filter(t=>t.available&&t.status==='not_started'):[];
 const checks=(quickChecks||[]).filter(x=>x.status==='open');
 const invites=(invitations||[]).filter(x=>['invited','accepted','presenting'].includes(x.status));
 $('#page').innerHTML=head('同步课堂','查看本班当前课堂和老师已发布的学习内容')+
  '<div id="student-current-class" class="section card" style="color:#1f2738;background:#fff"></div>'+
  '<div id="student-knowledge-map" class="section card hidden"></div>'+
  '<div id="student-exam-papers" class="section card hidden"></div>'+
  (invites.length?'<div class="section card"><h2>课堂讲解邀请</h2><p>'+invites.map(x=>esc(x.knowledgeKey)).join('、')+'</p><button class="btn primary full openClassroomInvitation">查看课堂讲解邀请</button></div>':'')+
  (checks.length?'<div class="section card"><h2>正在进行的课堂互动</h2>'+checks.map(q=>'<button class="btn primary full openClassroomQuickCheck" data-id="'+Number(q.id)+'">进入随堂检测 · '+esc(q.knowledgeKey)+'</button>').join('')+'</div>':'')+
  (lessons.length?'<div class="section"><h2>老师已发布的课时</h2><div class="list">'+lessons.map(l=>'<div class="item"><div class="item-main"><b>'+esc(l.subject)+' · '+esc(l.title)+'</b><small>'+esc(l.coreTarget||'')+'</small></div><button class="btn primary small enterSyncLesson" data-id="'+Number(l.id)+'">进入学习</button></div>').join('')+'</div></div>':'')+
  (tests.length?'<div class="section"><h2>可参加的测评</h2><div class="grid2">'+tests.map(t=>'<div class="card"><b>'+esc(t.subject)+' · '+esc(t.stageName)+'</b><button class="btn primary full startStageTest" data-stage="'+esc(t.stage)+'" data-subject="'+esc(t.subject)+'">开始测评</button></div>').join('')+'</div></div>':'');
 const panel=document.getElementById('student-current-class');
 function paintCurrent(c){
  if(document.getElementById('student-current-class')!==panel)return;
  panel.innerHTML=c.loadError?'<h2>当前课堂</h2><p>课堂状态暂时读取失败，请刷新重试。</p>':c.active?
   '<h2>'+esc(c.title)+'</h2><p>'+esc(c.className||'本班课堂')+' · '+esc(c.stageName||'正在上课')+'</p><p>'+esc(c.message||(c.practice?'老师已开放随堂练习，请按本节题目要求作答。':'老师正在讲解，请先听讲。'))+'</p><a class="btn primary" href="/v1/weekend-practice?s='+Number(c.sessionId)+'">'+(c.practice?'进入本节课堂练习':'查看本节课堂')+'</a>':
   '<h2>当前没有正在上的周末课</h2><p>老师开始本班课堂后，这里会自动显示入口。其他班级的课堂不会加入。</p>';
  const refresh=document.createElement('button');refresh.className='btn secondary';refresh.textContent='刷新课堂状态';refresh.onclick=refreshCurrent;panel.appendChild(refresh);
 }
 function refreshCurrent(){return Promise.all([api('/student/weekend/current').then(paintCurrent).catch(()=>paintCurrent({loadError:true})),api('/student/classroom-quick-checks').catch(()=>null),api('/student/classroom-invitations').catch(()=>null)]).then(function(res){var qcs=res[1],invs=res[2];if(Array.isArray(qcs)||Array.isArray(invs)){var oc=(qcs||[]).filter(function(x){return x.status==='open'}),oi=(invs||[]).filter(function(x){return ['invited','accepted','presenting'].includes(x.status)});if(oc.length!==checks.length||oi.length!==invites.length){syncLearning()}}})}
 paintCurrent(current);
 // 知识地图：功能开启且老师发布了本年级的地图时才显示入口。
 api('/student/knowledge-map').then(m=>{const box=document.getElementById('student-knowledge-map');if(!box||!m||!m.title||!Array.isArray(m.nodes))return;const d=m.diagnosis||{};
  box.innerHTML='<h2>我的知识地图</h2><p>'+esc(m.title)+(d.status==='submitted'?' · 入门诊断已完成':' · 先做 12 道题的入门诊断')+'</p><a class="btn primary" href="/v1/my-knowledge-map">打开知识地图</a>';
  box.classList.remove('hidden')}).catch(()=>{});
 // 应试专项：有没交的限时模拟卷或再测卷时才显示入口。
 api('/student/exam-papers').then(d=>{const box=document.getElementById('student-exam-papers');if(!box||!d||!Array.isArray(d.items))return;const open=d.items.filter(x=>!x.handedIn);if(!open.length)return;
  box.innerHTML='<h2>限时模拟卷</h2><p>'+open.map(x=>esc(x.title)+'（'+Number(x.questionCount)+' 题，限时 '+Number(x.timeLimit)+' 分钟）').join('；')+'</p><a class="btn primary" href="/v1/exam-paper">开始限时作答</a>';
  box.classList.remove('hidden')}).catch(()=>{});
 if(window.__cyStudentClassTimer)clearInterval(window.__cyStudentClassTimer);
 window.__cyStudentClassTimer=setInterval(()=>{if(document.getElementById('student-current-class')!==panel){clearInterval(window.__cyStudentClassTimer);return}if(!document.hidden)refreshCurrent()},5000);
 document.querySelectorAll(".openClassroomInvitation").forEach(b=>b.onclick=()=>classroomInvitationsClassic());
 document.querySelectorAll(".openClassroomQuickCheck").forEach(b=>b.onclick=()=>classroomQuickChecksClassic(+b.dataset.id));
 document.querySelectorAll(".enterSyncLesson").forEach(b=>b.onclick=()=>{state.teachingLessonID=+b.dataset.id;go('syncLesson')});
 document.querySelectorAll(".startStageTest").forEach(b=>b.onclick=()=>startTeachingAdaptive({stage:b.dataset.stage,subject:b.dataset.subject}));
}
'''


STUDENT_PRACTICE_TAB_JS = r'''
async function practice(){
 if(state.offline){
  const qs=offlineBank||[];
  $("#page").innerHTML=head("离线练习","当前处于离线状态")+
   '<div class="card"><p class="muted">离线题库共 '+qs.length+' 题。</p><button class="btn primary full" id="startOfflineP">开始离线练习</button></div>';
  $("#startOfflineP").onclick=()=>startQuiz(qs.slice(0,10),"离线练习",null);
  return;
 }
 $("#page").innerHTML='<div class="card" id="practice-hub-loading"><p class="muted">正在加载数学、英语与语文练习进度…</p></div>';
 let curSubj=(window.__CY_PRACTICE_SUBJ__==='english'||window.__CY_PRACTICE_SUBJ__==='chinese')?window.__CY_PRACTICE_SUBJ__:'math';
 let curGrade=[1,2,3,4,5,6].includes(Number(window.__CY_ARENA_GRADE__))?Number(window.__CY_ARENA_GRADE__):0;
 let curSem='';try{const sv=localStorage.getItem('cy_arena_semester');if(sv==='上册'||sv==='下册')curSem=sv}catch(_e){}
 let assignedTasks=[],parentCheers=[],battleStatus=null;

 async function loadGradeData(targetGrade){
  const hasG=[1,2,3,4,5,6].includes(Number(targetGrade));
  const sq=curSem?('&semester='+encodeURIComponent(curSem)):'';
  const gq=hasG?('?grade='+Number(targetGrade)+sq):(curSem?('?semester='+encodeURIComponent(curSem)):'');
  const egq=hasG?('?grade='+(targetGrade&&targetGrade<3?3:Number(targetGrade))+sq):(curSem?('?semester='+encodeURIComponent(curSem)):'');
  const [sm,em,cm,tk,bs]=await Promise.all([
   api("/student/math-star-map"+gq).catch(()=>null),
   api("/student/english-star-map"+egq).catch(()=>null),
   api("/student/chinese-star-map"+gq).catch(()=>null),
   api("/student/arena-tasks").catch(()=>null),
   api("/student/battle/status").catch(()=>null)
  ]);
  if(bs)battleStatus=bs;
  if(tk){
   assignedTasks=tk.items||[];
   parentCheers=tk.cheers||[];
  }
  const respG=(sm&&sm.grade)||(cm&&cm.grade)||(em&&em.grade)||targetGrade||5;
  curGrade=[1,2,3,4,5,6].includes(Number(targetGrade))?Number(targetGrade):([1,2,3,4,5,6].includes(Number(respG))?Number(respG):5);
  window.__CY_ARENA_GRADE__=curGrade;
 }

 function renderPracticeHub(){
  window.__CY_PRACTICE_SUBJ__=curSubj;
  const semAmp=curSem?('&semester='+encodeURIComponent(curSem)):'';
  const gParam='?grade='+(curGrade||5)+semAmp;
  const engParam='?grade='+((curGrade&&curGrade<3)?3:(curGrade||5))+semAmp;
  const baseGradeLabel={1:'一年级',2:'二年级',3:'三年级',4:'四年级',5:'五年级',6:'六年级'}[curGrade]||'五年级';
  const isEngEarly=(curSubj==='english'&&curGrade<3);
  const gradeLabel=isEngEarly?'三年级（超前启蒙）':baseGradeLabel;
  const conf={
   math:{name:'数学',mapHref:'/v1/math-star-map'+gParam,spHref:'/v1/math-sprints'+gParam,
    mapDesc:'按知识点闯关，答对即可点亮。',spDesc:'限时练习，含看图几何题。'},
   english:{name:'英语',mapHref:'/v1/english-star-map'+engParam,spHref:'/v1/english-sprints'+engParam,
    mapDesc:'自然拼读、词汇、语法和阅读。',spDesc:'听、说、读、写分项练习。'},
   chinese:{name:'语文',mapHref:'/v1/chinese-star-map'+gParam,spHref:'/v1/chinese-sprints'+gParam,
    mapDesc:'字词、古诗文、阅读等知识点。',spDesc:'字词、古诗文、阅读与写作。'}
  }[curSubj];
  const cheerHtml=parentCheers.length
   ?'<div class="card" id="phCheerCard" style="margin-bottom:12px;background:#fffaf3;border:1px solid #f0d7b5;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;padding:12px 16px">'+
     '<div><b style="color:#a8101c">👍 长缨助手转达 · '+esc(parentCheers[0].parentName||'家长')+'为你点赞鼓励</b><div class="muted" style="margin-top:4px;color:#242026">'+esc(parentCheers[0].message)+'</div></div>'+
     '<button type="button" id="phCheerAck" class="btn ghost" style="padding:6px 12px;min-height:auto;font-size:13px">收到谢谢</button>'+
    '</div>'
   :'';
  const taskHtml=assignedTasks.length
   ?'<div class="card" style="margin-bottom:12px;padding:14px 16px">'+
     '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px"><b>老师布置的闯关与专项任务</b><span class="badge" style="background:#fdf1f0;color:#a8101c;border:1px solid #f2c6c2">待完成 '+assignedTasks.filter(x=>x.status!=='done').length+' 项</span></div>'+
     assignedTasks.slice(0,5).map(t=>{
      const done=(t.status==='done');
      return '<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;padding:8px 0;border-top:1px solid #f1e8df">'+
       '<div><b style="font-size:14px">'+esc(t.subject)+' · '+esc(t.targetTitle)+'</b><div class="muted" style="font-size:12.5px;margin-top:2px">目标：'+esc(t.goalLabel)+' · 截止 '+esc(t.dueDate)+'</div></div>'+
       (done?'<span class="badge" style="background:#e8f8f0;color:#0b8f5a;font-weight:700">✓ 已自动达标</span>':'<a class="btn primary" href="'+esc(t.actionUrl)+'" style="padding:6px 12px;min-height:auto;font-size:13px;text-decoration:none">立即去完成 ›</a>')+
      '</div>';
     }).join('')+
    '</div>'
   :'';
  const gradeBtns=[[1,'一年级'],[2,'二年级'],[3,'三年级'],[4,'四年级'],[5,'五年级'],[6,'六年级']].map(g=>
   '<button type="button" class="btn '+(curGrade===g[0]?'primary':'ghost')+' phGradeBtn" data-grade="'+g[0]+'" aria-pressed="'+(curGrade===g[0]?'true':'false')+'" style="padding:5px 12px;min-height:auto;font-size:13px">'+g[1]+'</button>'
  ).join('');
  const practiceCss='<style>'+
   '.ph-entry-grid{margin-top:12px;padding-bottom:84px}'+
   '.ph-entry-card{display:flex;align-items:center;gap:12px;min-height:126px;padding:18px 20px;border-radius:20px;text-decoration:none!important;color:inherit!important;cursor:pointer;transition:transform .14s ease,box-shadow .14s ease}'+
   'html.cy-v1-unified .card.ph-map-card{border:1px solid #e8c56d!important;background:linear-gradient(135deg,#fffdf6,#fff5dc)!important;box-shadow:0 7px 0 #c28b19,0 12px 20px rgba(103,74,19,.18)!important}'+
   'html.cy-v1-unified .card.ph-sprint-card{border:1px solid #c6a0e8!important;background:linear-gradient(135deg,#fffaff,#f2eaff)!important;box-shadow:0 7px 0 #853cc7,0 12px 20px rgba(79,43,119,.18)!important}'+
   'html.cy-v1-unified .card.ph-battle-card{border:1px solid #ffb98a!important;background:linear-gradient(135deg,#fffbf5,#fff0e3)!important;box-shadow:0 7px 0 #e65c00,0 12px 20px rgba(184,65,0,.18)!important}'+
   'html.cy-v1-unified .card.ph-entry-card:active{transform:translateY(5px)!important;box-shadow:0 2px 0 rgba(56,28,24,.3),0 4px 8px rgba(56,28,24,.14)!important}'+
   '.ph-entry-card:focus-visible{outline:3px solid #234c9b;outline-offset:3px}'+
   '.ph-entry-copy{min-width:0}.ph-entry-card h2{margin:0 0 3px;font-size:22px;line-height:1.2}.ph-entry-subtitle{margin-bottom:4px;color:#685f5d;font-size:14px;font-weight:700}.ph-entry-card p{margin:0;font-size:13px;line-height:1.4}'+
   '@media(max-width:720px){html.cy-v1-unified body.cy-classic-enhanced{padding-bottom:calc(64px + env(safe-area-inset-bottom))!important}}'+
   '@media(max-width:640px){.ph-controls{position:relative;gap:7px!important;padding:8px 10px!important}.ph-grade-row{flex-direction:row!important;align-items:center!important;gap:7px!important}.ph-grade-selector{display:flex!important;flex:1 1 auto;min-width:0;flex-wrap:nowrap!important;width:100%;gap:3px!important}.ph-grade-selector .phGradeBtn{flex:1 1 0;min-width:0;min-height:44px!important;padding:8px 2px!important;font-size:11px!important;white-space:nowrap}.ph-subject-row{display:flex!important;width:100%;position:sticky;top:0;z-index:15;background:#fff;padding:0}.ph-subject-row>div{display:flex!important;width:100%;gap:4px!important}.ph-subject-row button{flex:1 1 0;min-height:44px!important;padding:8px 2px!important}.ph-entry-grid{display:flex!important;flex-direction:column;gap:9px!important;margin-top:8px!important;padding:0 0 12px!important}.ph-entry-card{min-height:82px;padding:10px 13px;gap:0;border-radius:16px}.ph-entry-card h2{margin-bottom:2px;font-size:19px}.ph-entry-subtitle{margin-bottom:2px;font-size:12px}.ph-entry-card p{font-size:12px;line-height:1.25}html.cy-v1-unified .ph-map-card{box-shadow:0 5px 0 #c28b19,0 8px 13px rgba(103,74,19,.17)!important}html.cy-v1-unified .ph-sprint-card{box-shadow:0 5px 0 #853cc7,0 8px 13px rgba(79,43,119,.17)!important}html.cy-v1-unified .ph-battle-card{box-shadow:0 5px 0 #e65c00,0 8px 13px rgba(184,65,0,.17)!important}html.cy-v1-unified .ph-entry-card:active{transform:translateY(4px)!important;box-shadow:0 1px 0 rgba(56,28,24,.28),0 3px 6px rgba(56,28,24,.13)!important}}'+
   '</style>';
  const battleTierObj=battleStatus&&(battleStatus.tier||(battleStatus.summary&&battleStatus.summary.tier))||null;
  const battleTrophies=battleStatus&&(battleStatus.trophies!=null?battleStatus.trophies:(battleStatus.summary&&battleStatus.summary.trophies!=null?battleStatus.summary.trophies:0));
  const battleTierText=battleTierObj?(typeof battleTierObj==='string'?battleTierObj:(battleTierObj.tierLabel||battleTierObj.label||battleTierObj.name||'')):'';
  const battleRankPill=battleTierText?('<span class="badge" style="background:#fff6dc;color:#8f5600;border:1px solid #f0cf7b;font-size:11px;font-weight:700">🏆 '+esc(String(battleTrophies))+' · '+esc(battleTierText)+'</span>'):'';
  $("#page").innerHTML=practiceCss+cheerHtml+taskHtml+
   '<div class="card ph-controls" style="display:flex;flex-direction:column;gap:12px;padding:14px 18px">'+
    '<div class="ph-subject-row"><div style="display:inline-flex;background:#efe6dc;border-radius:10px;padding:3px;gap:4px">'+
       '<button type="button" id="phSubjMath" class="btn '+(curSubj==='math'?'primary':'ghost')+'" style="padding:6px 14px;min-height:auto;font-size:13.5px">数学</button>'+
       '<button type="button" id="phSubjEng" class="btn '+(curSubj==='english'?'primary':'ghost')+'" style="padding:6px 14px;min-height:auto;font-size:13.5px">英语</button>'+
       '<button type="button" id="phSubjChi" class="btn '+(curSubj==='chinese'?'primary':'ghost')+'" style="padding:6px 14px;min-height:auto;font-size:13.5px">语文</button>'+
      '</div></div>'+
    '<div class="ph-grade-row" style="display:flex;flex-direction:column;align-items:stretch;gap:6px">'+
      '<div class="ph-grade-selector" role="group" aria-label="练习年级" style="display:inline-flex;background:#efe6dc;border-radius:10px;padding:3px;gap:4px;flex-wrap:wrap">'+gradeBtns+'</div>'+
    '</div>'+
   '</div>'+
   '<div class="grid2 ph-entry-grid">'+
    '<a class="card ph-entry-card ph-map-card" href="'+conf.mapHref+'" aria-label="'+esc(conf.name+gradeLabel+'知识地图')+'">'+
     '<div class="ph-entry-copy"><h2>知识地图</h2><div class="ph-entry-subtitle">'+esc(conf.name)+' · '+esc(gradeLabel)+'</div><p class="muted">'+conf.mapDesc+'</p></div>'+
    '</a>'+
    '<a class="card ph-entry-card ph-sprint-card" href="'+conf.spHref+'" aria-label="'+esc(conf.name+gradeLabel+'应试专项')+'">'+
     '<div class="ph-entry-copy"><h2>应试专项</h2><div class="ph-entry-subtitle">'+esc(conf.name)+' · '+esc(gradeLabel)+'</div><p class="muted">'+conf.spDesc+'</p></div>'+
    '</a>'+
    '<a class="card ph-entry-card ph-battle-card" href="/v1/knowledge-battle" aria-label="知识对战">'+
     '<div class="ph-entry-copy" style="width:100%">'+
      '<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap">'+
       '<h2>知识对战</h2>'+
       '<div style="display:inline-flex;align-items:center;gap:5px;flex-wrap:wrap">'+
        battleRankPill+
        '<span class="badge" style="background:#fff1e0;color:#b84100;border:1px solid #f7c499;font-size:11px;font-weight:700">今日剩余 '+esc(String(battleStatus?battleStatus.remainingToday:5))+'/'+esc(String(battleStatus?battleStatus.dailyLimit:5))+' 场</span>'+
       '</div>'+
      '</div>'+
      '<div class="ph-entry-subtitle">'+esc((battleStatus&&battleStatus.summary&&battleStatus.summary.totalMatches>0)?('近30天 '+battleStatus.summary.wins+'胜/'+(battleStatus.summary.totalMatches-battleStatus.summary.wins)+'场 · 胜率 '+battleStatus.summary.winRatePct+'%'):'尚未开战 · 选一科作王塔出战')+'</div>'+
      '<p class="muted">'+((battleStatus&&battleStatus.summary&&battleStatus.summary.powerPreview)?Object.keys(battleStatus.summary.powerPreview).map(s=>{const hero=s==='数学'?'哪吒':s==='语文'?'马良':'精卫';const p=battleStatus.summary.powerPreview[s]||{};return esc(s)+'('+hero+') '+esc(String(p.kingHp||2000))+'HP'}).join(' · '):'数学(哪吒) · 语文(马良) · 英语(精卫) 塔防演练')+'</p>'+
     '</div>'+
    '</a>'+
   '</div>';
  const bm=$("#phSubjMath"),be=$("#phSubjEng"),bc=$("#phSubjChi"),ba=$("#phCheerAck");
  if(bm)bm.onclick=()=>{curSubj='math';renderPracticeHub()};
  if(be)be.onclick=()=>{curSubj='english';renderPracticeHub()};
  if(bc)bc.onclick=()=>{curSubj='chinese';renderPracticeHub()};
  if(ba)ba.onclick=()=>{parentCheers=[];api("/student/arena-cheers/seen",{method:"POST"}).catch(()=>{});renderPracticeHub()};
  document.querySelectorAll(".phGradeBtn").forEach(btn=>{
   btn.onclick=async()=>{
    const g=Number(btn.dataset.grade||0);
    if(!g||g===curGrade)return;
    btn.disabled=true;
    await loadGradeData(g);
    renderPracticeHub();
   };
  });
 }
 await loadGradeData(curGrade);
 renderPracticeHub();
}
'''


def patch_student_sync_dashboard(html: str) -> str:
    start=html.find('async function syncLearning(){')
    if start>=0:
        end=html.find('\n}\n',start)
        if end<0:raise ValueError('Student classroom function boundary missing')
        html=html[:start]+STUDENT_SYNC_JS.strip()+html[end+2:]
    p_start=html.find('async function practice(){')
    if p_start>=0:
        p_end=html.find('\n}\n',p_start)
        if p_end>=0:
            html=html[:p_start]+STUDENT_PRACTICE_TAB_JS.strip()+html[p_end+2:]
    return html
