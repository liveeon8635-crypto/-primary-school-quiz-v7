"""语文知识地图（4 知识点域）与强应试专项（基础/古诗文/阅读/微写作）前端页面（宣纸暖白 + 长缨绛红，纯 ES5，无 innerHTML）."""
from __future__ import annotations

from changying.web.arena_role_hub import ARENA_ROLE_HUB_JS
from changying.web.arena_self_study_js import ARENA_SELF_STUDY_JS
from changying.web.arena_semester_js import CY_SEMESTER_JS
from changying.web.arena_tts_client import ARENA_TTS_CLIENT_JS
from changying.web.english_arena_pages import ENGLISH_EXTRA_CSS
from changying.web.math_arena_pages import ARENA_CSS, MAP_MODULES_JS, BOOK_PAGES_JS
from changying.web.mythology_companions import mythology_asset_url
from changying.web.weekend_pages import _page

CHINESE_EXTRA_CSS = """<style>
.ma-domain.dom-words{border-top-color:var(--ma-brand)}
.ma-domain.dom-sentence{border-top-color:var(--ma-ok)}
.ma-domain.dom-poetry{border-top-color:var(--ma-gold)}
.ma-domain.dom-reading{border-top-color:var(--ma-blue)}
.ma-domain.dom-words .ma-domain-cnt{background:var(--ma-brand-soft);color:var(--ma-brand)}
.ma-domain.dom-sentence .ma-domain-cnt{background:var(--ma-ok-soft);color:var(--ma-ok)}
.ma-domain.dom-poetry .ma-domain-cnt{background:var(--ma-gold-soft);color:var(--ma-gold)}
.ma-domain.dom-reading .ma-domain-cnt{background:var(--ma-blue-soft);color:var(--ma-blue)}

.ca-sec{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:9px;font-size:14px;font-weight:900;color:#fff;flex-shrink:0;box-shadow:0 2px 0 rgba(0,0,0,.14)}
.ca-sec-foundation{background:#a8101c}
.ca-sec-poetry{background:#b45309}
.ca-sec-reading{background:#1e4e79}
.ca-sec-writing{background:#0b8f5a}

.ca-textarea{width:100%;min-height:112px;padding:12px 14px;border-radius:12px;border:1.5px solid var(--ma-line);background:#fff;font-size:15px;line-height:1.7;color:var(--ma-ink);font-family:inherit;box-sizing:border-box;resize:vertical}
.ca-textarea:focus{outline:none;border-color:var(--ma-brand)}
.ca-wc{margin-top:6px;font-size:12.5px;color:var(--ma-muted);display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap}
.ca-ai-box{margin-top:6px;padding:8px 10px;border-radius:9px;background:#fffaf3;border:1px solid #eed9bc;color:#6c4212;font-size:13px;line-height:1.6}
.ca-scaffolds{margin-bottom:10px;padding:10px 12px;border-radius:12px;background:#fffaf3;border:1px solid #eed9bc}
.ca-scaffolds-title{font-size:12.5px;font-weight:800;color:#92400e;margin-bottom:7px}
.ca-scaffold-list{display:flex;gap:7px;flex-wrap:wrap}
.ca-scaffold-chip{padding:5px 11px;border-radius:999px;border:1px solid #e6c699;background:#fff;color:#6c4212;font-size:13px;font-weight:700;cursor:pointer;font-family:inherit;transition:all .12s ease}
.ca-scaffold-chip:hover{border-color:var(--ma-brand);background:var(--ma-brand-soft);color:var(--ma-brand)}

/* G1/G2 低段零打字点选与积木拼句写话工作台 */
.ma-age-g12 .ma-q-text{font-size:18.5px;line-height:1.78}
.ma-age-g12 .ma-opt{padding:15px 18px;font-size:16.5px;border-radius:14px}
.ma-age-g12 .ma-tts-btn{padding:8px 15px;font-size:14px}
.ma-age-g12 .ea-tile,.ea-tile-g12{min-width:48px;min-height:46px;padding:10px 16px;font-size:18px;border-radius:12px}
.ca-block-workbench{margin-bottom:12px;padding:12px 14px;border-radius:14px;background:linear-gradient(180deg,#fffaf2 0%,#fff3e0 100%);border:2px solid #f0c38e;box-shadow:0 3px 0 #ebd0ad}
.ca-block-head{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:10px}
.ca-block-title{font-size:13.5px;font-weight:900;color:#92400e;line-height:1.45}
.ca-block-tools{display:inline-flex;align-items:center;gap:6px;flex-wrap:wrap}
.ca-block-list{display:flex;gap:8px;flex-wrap:wrap}
.ca-block-chip{padding:9px 15px;border-radius:12px;border:1.5px solid #e2b578;background:#fff;color:#5c3409;font-size:15px;font-weight:800;cursor:pointer;font-family:inherit;box-shadow:0 2px 0 #e6c699;transition:all .12s ease}
.ca-block-chip:hover{border-color:var(--ma-brand);background:var(--ma-brand-soft);color:var(--ma-brand);transform:translateY(-1px)}
.ca-block-chip:active{transform:translateY(1px);box-shadow:0 1px 0 #e6c699}
</style>"""

COMMON_CHINESE_JS = CY_SEMESTER_JS + ARENA_TTS_CLIENT_JS + ARENA_SELF_STUDY_JS + r"""
var CA_AUDIO_OBJ=null;
var MA_ARENA_MOBILE_LAYOUT=/^\/v1\/(math|english|chinese)-(star-map|sprints)$/.test(typeof location!=='undefined'&&location&&location.pathname||'');
if(MA_ARENA_MOBILE_LAYOUT&&document.documentElement.classList)document.documentElement.classList.add('ma-arena-mobile-layout');
function caGetActiveGrade(){
  var m=/[?&]grade=([123456])/.exec(location.search||'')||/[?&]grade=([1-6])/.exec(location.search||'');
  if(m)return Number(m[1]);
  if(window.__CY_ARENA_GRADE__){
    var wg=Number(window.__CY_ARENA_GRADE__);
    if(wg>=1&&wg<=6)return wg;
  }
  var u=window.__CY_ARENA_USER__;
  if(u&&u.grade&&u.grade>=1&&u.grade<=6)return Number(u.grade);
  return 0;
}
function caSetActiveGrade(g){
  var n=Number(g);
  if([1,2,3,4,5,6].indexOf(n)>=0){
    window.__CY_ARENA_GRADE__=n;
  }else{
    window.__CY_ARENA_GRADE__=n;
  }
  if(window.history&&window.history.replaceState){
    var url=location.pathname+'?grade='+encodeURIComponent(g)+cySemAmp()+(location.hash||'');
    try{window.history.replaceState(null,'',url)}catch(_e){}
  }
}
function caGradeQuery(){
  var g=caGetActiveGrade();
  return g?('?grade='+encodeURIComponent(g)+cySemAmp()):cySemQuery(false);
}
function caGradeHref(path){
  var g=caGetActiveGrade();
  return g?(path+'?grade='+encodeURIComponent(g)+cySemAmp()):(path+cySemQuery(false));
}
function caRenderGradeBar(data,onSwitch){
  if(!data)return null;
  if(data.grade)window.__CY_ARENA_GRADE__=Number(data.grade);
  var grades=(data.availableGrades&&data.availableGrades.length)?data.availableGrades:[
    {grade:1,label:'一年级',relation:'review',relationLabel:'查漏补缺'},
    {grade:2,label:'二年级',relation:'review',relationLabel:'查漏补缺'},
    {grade:3,label:'三年级',relation:'review',relationLabel:'查漏补缺'},
    {grade:4,label:'四年级',relation:'review',relationLabel:'查漏补缺'},
    {grade:5,label:'五年级',relation:'current',relationLabel:'本年级'},
    {grade:6,label:'六年级',relation:'advance',relationLabel:'超前探索'}
  ];
  var curG=Number(data.grade||caGetActiveGrade()||5);
  var pills=el('div',{class:'ma-grade-pills count-'+grades.length});
  grades.forEach(function(item){
    var isOn=(Number(item.grade)===curG);
    var relCls='ma-grade-rel '+(item.relation||'');
    var btn=el('button',{type:'button',class:'ma-grade-pill'+(isOn?' on':''),'data-grade':String(item.grade)},
      el('span',{text:item.label}),
      item.relationLabel?el('span',{class:relCls,text:item.relationLabel}):null);
    btn.onclick=function(){
      if(Number(item.grade)===curG)return;
      caSetActiveGrade(item.grade);
      if(onSwitch)onSwitch(item.grade);
    };
    pills.appendChild(btn);
  });
  var prof=data.ageProfile||{};
  var badgeTxt=prof.tierLabel||prof.tierShortLabel||(curG+'年级适配模式');
  var semBar=data.availableSemesters?cyRenderSemBar(data,function(){
    if(onSwitch)onSwitch(curG);
  }):null;
  return el('div',{class:'ma-grade-bar'},
    pills,semBar,
    el('span',{class:'ma-age-badge',text:'🎯 '+badgeTxt}));
}
function cyCheckSelfStudy(opts,onPass){
  var subj=String(opts.subject||'语文');
  var kind=String(opts.targetKind||'map');
  var key=String(opts.targetKey||'');
  var tg=Number(opts.targetGrade||0);
  var sg=Number(opts.studentGrade||0);
  var rel=String(opts.relation||'');
  var isAdvance=(rel==='advance'||(sg>0&&tg>sg));
  if(!isAdvance){
    onPass();
    return;
  }
  fetch('/v1/student/arena/self-study/summary?subject='+encodeURIComponent(subj)).then(function(r){return r.json()}).then(function(d){
    var items=(d&&d.items)||[];
    var done=false;
    for(var i=0;i<items.length;i++){
      if(items[i].target_kind===kind&&items[i].target_key===key&&items[i].status==='completed'){
        done=true;break;
      }
    }
    if(done){
      onPass();
    }else if(typeof window.cyOpenSelfStudy==='function'){
      window.cyOpenSelfStudy(opts,onPass);
    }else{
      onPass();
    }
  }).catch(function(){
    onPass();
  });
}
function caPlayAudio(audioUrl,fallbackText,rate,onStatus,skipOnline){
  caStopAudio();
  if(audioUrl){
    try{
      var au=new Audio(audioUrl);
      CA_AUDIO_OBJ=au;
      if(rate)au.playbackRate=rate;
      var p=au.play();
      if(p&&typeof p.catch==='function'){
        p.catch(function(){caPlayAudio(null,fallbackText,rate,onStatus)});
      }
      return true;
    }catch(_e){}
  }
  var spoken=String(fallbackText||'').replace(/_{2,}|（\s*）|\(\s*\)/g,' 空白处 ').replace(/\s+/g,' ').replace(/\s+([，。！？；：])/g,'$1').replace(/([：])\s+/g,'$1');
  if(fallbackText&&!skipOnline&&typeof window.cySpeakArenaTTS==='function'){
    return window.cySpeakArenaTTS(spoken,'zh-CN',rate||0.9,onStatus,null,function(){
      return caPlayAudio(null,spoken,rate,onStatus,true);
    });
  }
  var synth=window.speechSynthesis,Utterance=window.SpeechSynthesisUtterance;
  if(synth&&Utterance&&fallbackText){
    try{
      var u=new Utterance(spoken);
      u.lang='zh-CN';
      u.rate=rate||0.9;
      u.volume=1;
      try{
        var voices=synth.getVoices?synth.getVoices():[];
        for(var i=0;i<voices.length;i++){
          if(!/^zh[-_]CN/i.test(voices[i].lang||''))continue;
          if(/natural|enhanced|premium|neural|晓晓|xiaoxiao|自然|增强|高品质/i.test(voices[i].name||'')){u.voice=voices[i];break}
        }
      }catch(_e2){}
      var started=false,startTimer=window.setTimeout(function(){
        if(!started&&onStatus)onStatus(synth.speaking||synth.pending?'浏览器仍在准备朗读…':'浏览器没有开始朗读，请检查网页语音支持');
      },2000);
      u.onstart=function(){started=true;window.clearTimeout(startTimer);if(onStatus)onStatus('正在朗读…')};
      u.onend=function(){window.clearTimeout(startTimer);if(onStatus)onStatus('')};
      u.onerror=function(){window.clearTimeout(startTimer);if(onStatus)onStatus('手机浏览器没有启动朗读，请检查网页语音支持')};
      if(synth.paused&&synth.resume)synth.resume();
      synth.speak(u);
      if(synth.paused&&synth.resume)synth.resume();
      return true;
    }catch(_e3){if(onStatus)onStatus('手机浏览器没有启动朗读');return false}
  }
  if(fallbackText&&onStatus)onStatus('当前浏览器不支持网页朗读');
  return false;
}
function caStopAudio(){
  if(CA_AUDIO_OBJ){try{CA_AUDIO_OBJ.pause();CA_AUDIO_OBJ.currentTime=0}catch(_e){}CA_AUDIO_OBJ=null}
  if(window.cyStopArenaTTS)window.cyStopArenaTTS();
  if(window.speechSynthesis){try{if(window.speechSynthesis.speaking||window.speechSynthesis.pending||window.speechSynthesis.paused)window.speechSynthesis.cancel()}catch(_e2){}}
}
function caTopbar(active,pts){
  var bar=el('div',{class:'ma-topbar'});
  var left=el('div',{class:'ma-topbar-left'},
    el('a',{class:'ma-link-btn',href:'/classic?legacy=1&unified=1&page=practice',text:'‹ 返回练习'}),
    el('div',{class:'ea-subj'},
      el('a',{href:caGradeHref(active==='sprints'?'/v1/math-sprints':'/v1/math-star-map'),text:'数学'}),
      el('a',{href:caGradeHref(active==='sprints'?'/v1/english-sprints':'/v1/english-star-map'),text:'英语'}),
      el('a',{href:caGradeHref(active==='sprints'?'/v1/chinese-sprints':'/v1/chinese-star-map'),class:'on',text:'语文'})));
  var seg=el('div',{class:'ma-seg'},
    el('a',{href:caGradeHref('/v1/chinese-star-map'),class:active==='map'?'on':'',text:'知识地图'}),
    el('a',{href:caGradeHref('/v1/chinese-sprints'),class:active==='sprints'?'on':'',text:'应试专项'}));
  var right=el('div',{class:'ma-topbar-right'});
  var u=window.__CY_ARENA_USER__;
  if(u)right.appendChild(el('span',{id:'identityChip',class:'ma-user-pill',text:(u.name?u.name+' · ':'')+'学生'}));
  if(pts)right.appendChild(el('a',{class:'ma-pts',href:'/classic?legacy=1&unified=1&page=rewards',style:'text-decoration:none',title:'查看全站积分奖励 · 语文今日学习积分 '+pts.todayEarned+'/'+pts.dailyCap,text:'积分 '+pts.balance+' ›'}));
  if(!MA_ARENA_MOBILE_LAYOUT){bar.appendChild(left);bar.appendChild(seg);bar.appendChild(right);return bar}
  var mobile=el('div',{class:'ma-mobile-nav'},
    el('div',{class:'ma-mobile-row-main'},
      el('a',{class:'ma-link-btn',href:'/classic?legacy=1&unified=1&page=practice',text:'‹ 返回练习'}),
      el('div',{class:'ma-mobile-mode'},
        el('a',{href:caGradeHref('/v1/chinese-star-map'),class:active==='map'?'on':'',text:'知识地图'}),
        el('a',{href:caGradeHref('/v1/chinese-sprints'),class:active==='sprints'?'on':'',text:'应试专项'}))),
    el('div',{class:'ea-subj ma-mobile-subject'},
      el('a',{href:caGradeHref(active==='sprints'?'/v1/math-sprints':'/v1/math-star-map'),text:'数学'}),
      el('a',{href:caGradeHref(active==='sprints'?'/v1/english-sprints':'/v1/english-star-map'),text:'英语'}),
      el('a',{href:caGradeHref(active==='sprints'?'/v1/chinese-sprints':'/v1/chinese-star-map'),class:'on',text:'语文'})));
  bar.appendChild(left);bar.appendChild(seg);bar.appendChild(right);bar.appendChild(mobile);
  caSyncMobileAccount(pts);
  return bar;
}
function caSyncMobileAccount(pts){
  var header=document.querySelector('body>header');if(!header)return;
  var info=header.querySelector('.ma-mobile-account');
  if(!info){info=el('div',{class:'ma-mobile-account','aria-label':'学生与积分'});header.appendChild(info)}
  info.textContent='';var u=window.__CY_ARENA_USER__;
  if(u)info.appendChild(el('span',{class:'ma-user-pill',title:(u.name?u.name+' · ':'')+'学生',text:(u.name?u.name+' · ':'')+'学生'}));
  if(pts)info.appendChild(el('a',{class:'ma-pts',href:'/classic?legacy=1&unified=1&page=rewards',style:'text-decoration:none',title:'查看全站积分奖励 · 今日学习积分 '+pts.todayEarned+'/'+pts.dailyCap,text:'积分 '+pts.balance+' ›'}));
}
function caFetchTasks(subject){
  return api('/student/arena-tasks').catch(function(){
    return api('/student/arena/tasks?subject='+encodeURIComponent(subject));
  }).then(function(r){
    var arr=(r&&r.items)?r.items:[];
    return arr.filter(function(it){
      return (!it.subject||it.subject===subject)&&it.status!=='done';
    });
  }).catch(function(){return []});
}
function caRenderTaskBanner(tasks,onGo){
  if(!tasks||!tasks.length)return null;
  var list=el('div',{class:'ma-task-list'});
  tasks.forEach(function(t){
    var goalTxt=(t.goalLabel||t.goalCode||'完成练习')+(t.isFresh?'（需重新完成）':'');
    var metaTxt='目标：'+goalTxt+(t.dueDate?(' · 截止 '+t.dueDate):'');
    var btn=el('button',{type:'button',class:'ma-btn ma-btn-primary ma-btn-sm',text:'立即前往'});
    btn.onclick=function(){onGo(t)};
    list.appendChild(el('div',{class:'ma-task-item'},
      el('div',{class:'ma-task-info'},
        el('div',{class:'ma-task-name',text:(t.taskKind==='sprint'?'[专项] ':'[考点] ')+(t.targetTitle||t.targetKey)}),
        el('div',{class:'ma-task-meta',text:metaTxt})),
      btn));
  });
  return el('div',{class:'ma-task-banner'},
    el('div',{class:'ma-task-banner-h'},
      el('div',{class:'ma-task-banner-title',text:'📌 老师布置的今日任务（'+tasks.length+' 项待完成）'})),
    list);
}
function caHelperTip(text,tag){
  var src=window.__CY_HELPER_AVATAR__||'';
  return el('div',{class:'ma-helper'},
    src?el('img',{class:'ma-helper-ava',src:src,alt:'长缨助手'}):null,
    el('div',{class:'ma-helper-body'},
      el('div',{class:'ma-helper-name',text:tag||'长缨助手'}),
      el('p',{class:'ma-helper-text',text:text})));
}
function caSetOverviewHelperOpen(widget,open){
  if(!widget)return;
  widget.setAttribute('data-open',open?'true':'false');
  var toggle=widget.querySelector('.ma-helper-fab');
  if(toggle){toggle.setAttribute('aria-expanded',open?'true':'false');toggle.setAttribute('aria-label',open?'收起长缨助手建议':'展开长缨助手建议')}
}
function caOverviewHelper(text,tag){
  if(!MA_ARENA_MOBILE_LAYOUT)return caHelperTip(text,tag);
  var autoOpen=!window.__CY_ARENA_HELPER_AUTO_OPENED__;
  if(autoOpen)window.__CY_ARENA_HELPER_AUTO_OPENED__=true;
  var wrap=el('div',{class:'ma-helper-float','data-open':autoOpen?'true':'false'});
  var bubble=el('div',{class:'ma-helper-bubble'});
  bubble.appendChild(el('button',{type:'button',class:'ma-helper-close','aria-label':'关闭学习建议',text:'×',onclick:function(){caSetOverviewHelperOpen(wrap,false)}}));
  bubble.appendChild(caHelperTip(text,tag));
  wrap.appendChild(bubble);
  wrap.appendChild(el('button',{type:'button',class:'ma-helper-fab','aria-expanded':autoOpen?'true':'false','aria-label':autoOpen?'收起长缨助手建议':'展开长缨助手建议',text:'建议',onclick:function(){caSetOverviewHelperOpen(wrap,wrap.getAttribute('data-open')!=='true')}}));
  return wrap;
}
function caPointsGain(awarded,pts){
  if(!awarded)return null;
  if(awarded.total>0){
    return el('div',{class:'ma-pts-gain',text:'全站积分 +'+awarded.total+' 分'+(pts?'（当前总积分 '+pts.balance+'）':'')});
  }
  if(awarded.capped){
    return el('div',{class:'ma-pts-gain',text:'今日语文闯关积分已达 30 分上限，本次成绩已正常记录'});
  }
  return null;
}
function caStars(n){var s='',i;for(i=0;i<n;i++)s+='★';return s}
function caClockText(sec){var s=Math.max(0,Math.floor(sec)),m=Math.floor(s/60),r=s%60;return (m<10?'0':'')+m+':'+(r<10?'0':'')+r}
function caQuestionHint(q){
  if(!q)return '认真审题，抓准关键词再落笔！';
  var t=q.questionType;
  if(t==='dictation_spell'||t==='hanzi_tiles')return '先听清普通话读音，再想偏旁部首和词义，谨防同音别字！';
  if(t==='poem_tiles'||t==='poem_fill')return '先听一遍古诗朗诵感受韵律，默写时特别留意通假字与难写字！';
  if(t==='error_spot')return '病句先找主谓宾主干，看是否缺主语、前后矛盾、语义重复或否定不当！';
  if(t==='reading_short')return '阅读简答题记得“结合原文细节 + 提炼人物品质/说明效果”，AI 会按得分点实时批改！';
  if(t==='micro_writing')return '微片段写作尽量调动动作、神态、感官或比喻拟人细节，交卷后 AI 会给出逐条点评！';
  return '联系上下文语境仔细辨析，稳稳拿下每一分！';
}
function caRenderRoleOverview(role){
  root.textContent='';
  var isTeacher=(role==='teacher'||role==='admin');
  var backHref=isTeacher?'/v1':'/classic?legacy=1&unified=1&page=parent';
  var backText=isTeacher?'‹ 返回工作台':'‹ 返回家长端';
  var bar=el('div',{class:'ma-topbar'},
    el('div',{class:'ma-topbar-left'},
      el('a',{class:'ma-link-btn',href:backHref,text:backText}),
      el('div',{class:'ea-subj'},
        el('a',{href:'/v1/math-star-map',text:'数学'}),
        el('a',{href:'/v1/english-star-map',text:'英语'}),
        el('a',{href:'/v1/chinese-star-map',class:'on',text:'语文'}))),
    el('div',{class:'ma-topbar-right'},el('span',{class:'ma-pts',text:isTeacher?'教师语文学情':'家长语文学情'})));
  var box=el('div',{class:'ma-wrap'},bar);
  root.appendChild(box);
  var url=isTeacher?'/teacher/chinese-arena/overview':'/parent/chinese-arena/children';
  api(url).then(function(d){
    box.appendChild(el('div',{class:'ma-card'},
      el('div',{class:'ma-eyebrow',text:'小学语文 · 知识地图与四大板块专项'}),
      el('h2',{class:'ma-h1',text:isTeacher?'全班语文闯关与专项学情':'孩子语文闯关与专项学情'}),
      el('p',{class:'ma-sub',text:'覆盖 '+d.totalNodes+' 个语文核心知识点域节点与 '+d.totalSprints+' 个应试专项，积分独立计入全站账本。'})));
    box.appendChild(caHelperTip(
      isTeacher?'这里汇总了全班学生的语文知识地图点亮进度、待修补考点、四大板块专项最高段位和全站积分。'
               :'这里同步展示孩子的语文知识地图点亮情况与四大板块专项分级结果，重点关注标红待修补考点即可。',
      '长缨助手 · 学情同步'));
    if(!d.items||!d.items.length){
      box.appendChild(el('div',{class:'ma-card'},el('p',{class:'ma-sub',text:isTeacher?'当前学校还没有学生记录。':'暂未关联孩子账号。'})));
      return;
    }
    d.items.forEach(function(it){
      var pct=it.totalNodes?Math.round(it.litNodes/it.totalNodes*100):0;
      var tierTxt=it.bestTier?(it.bestTier.code+' '+it.bestTier.name):'尚未参加专项';
      box.appendChild(el('div',{class:'ma-card'},
        el('div',{class:'ma-sum-top'},
          el('div',{},
            el('h3',{style:'margin:0',text:it.name+(it.grade?'（'+it.grade+'年级）':'')}),
            el('p',{class:'ma-sub',style:'margin-top:3px',text:'已点亮 '+it.litNodes+'/'+it.totalNodes+'（'+pct+'%）· 精通 '+it.masteredNodes+' · 专项最高：'+tierTxt})),
          el('span',{class:'ma-pts',text:'全站积分 '+it.pointsBalance})),
        el('div',{class:'ma-prog-track'},el('div',{class:'ma-prog-fill',style:'width:'+pct+'%'})),
        it.repairNames&&it.repairNames.length
          ?el('p',{class:'ma-sub',style:'margin-top:8px;color:var(--ma-brand)',text:'待修补考点：'+it.repairNames.join('、')})
          :el('p',{class:'ma-sub',style:'margin-top:8px',text:'当前无待修补失分点'})));
    });
  }).catch(function(e){msg(e.message)});
}
function caBoot(run){
  obtainToken().then(function(t){
    TOKEN=t;
    if(!TOKEN){msg('请先登录后再打开');return}
    return api('/session').then(function(s){
      if(s.role==='student'){window.__CY_ARENA_USER__=s;if(MA_ARENA_MOBILE_LAYOUT)document.documentElement.setAttribute('data-ma-theme',/-sprints$/.test(location.pathname)?'sprints':'chinese');run();return}
      if(s.role==='teacher'||s.role==='admin'||s.role==='parent'){arenaRoleHub(s.role,'语文',s);return}
      msg('当前身份无法访问此页面');
    });
  }).catch(function(e){msg(e.message||'打不开')});
}

/* 普通话听写 / 古诗朗诵播放器 */
function caAudioBox(q,opts){
  opts=opts||{};
  var maxPlays=opts.maxPlays||0;
  var allowSlow=(opts.allowSlow!==false);
  var playState=opts.playState||{};
  var played=playState[q.id]||0;
  var rate=1.0;
  var nk=String(q.nodeKey||'');
  var isPoem=(q.questionType==='poem_tiles'||q.questionType==='poem_fill'||nk.indexOf('C3')>=0);
  var playLabel=isPoem?'▶ 听古诗朗诵':'▶ 听写读音';
  var box=el('div',{class:'ea-audio'});
  var btn=el('button',{type:'button',class:'ea-play-btn',text:playLabel});
  var meta=el('span',{class:'ea-audio-meta',text:maxPlays?('已播 '+played+'/'+maxPlays+' 遍'):'标准普通话配音 · 可反复收听'});
  function updateMeta(playing){
    if(playing){btn.textContent='🔊 正在播放…';btn.disabled=true;return}
    var left=maxPlays?(maxPlays-played):99;
    btn.disabled=(maxPlays>0&&left<=0);
    btn.textContent=(maxPlays>0&&left<=0)?'已播完':playLabel;
    meta.textContent=maxPlays?('已播 '+played+'/'+maxPlays+' 遍'+(left<=0?'（已达上限）':'')):(isPoem?'点击重听古诗朗诵':'点击重听词语读音');
  }
  btn.onclick=function(){
    if(maxPlays>0&&played>=maxPlays)return;
    caStopAudio();
    updateMeta(true);
    var au,started=false;
    function markStarted(){
      if(started)return;
      started=true;played+=1;playState[q.id]=played;
      updateMeta(true);
    }
    function failed(text){updateMeta(false);meta.textContent=text}
    try{
      au=new Audio(q.audioUrl);
      CA_AUDIO_OBJ=au;
      try{au.playbackRate=rate}catch(_e){}
      au.onplaying=function(){if(CA_AUDIO_OBJ===au)markStarted()};
      au.onended=function(){CA_AUDIO_OBJ=null;updateMeta(false)};
      au.onerror=function(){
        if(CA_AUDIO_OBJ!==au)return;
        CA_AUDIO_OBJ=null;failed('音频加载失败，请重试');
      };
      var p=au.play();
      if(p&&typeof p.catch==='function'){
        p.catch(function(){
          if(CA_AUDIO_OBJ!==au)return;
          CA_AUDIO_OBJ=null;failed('请再次点击播放');
        });
      }
    }catch(_e2){CA_AUDIO_OBJ=null;failed('音频加载失败，请重试')}
  };
  box.appendChild(btn);
  if(allowSlow){
    var slowBtn=el('button',{type:'button',class:'ea-rate-btn',text:'0.8x 慢速'});
    slowBtn.onclick=function(){
      rate=(rate===1.0?0.8:1.0);
      slowBtn.className='ea-rate-btn'+(rate<1.0?' on':'');
      slowBtn.textContent=(rate<1.0?'0.8x 慢速中':'0.8x 慢速');
    };
    box.appendChild(slowBtn);
  }
  box.appendChild(meta);
  updateMeta(false);
  return box;
}

/* 语文 10 类题型渲染器（含年龄段差异化交互适配） */
function caCleanBlockText(raw){
  var s=String(raw||'');
  var idx=s.indexOf('：');
  if(idx<0)idx=s.indexOf(':');
  if(idx>0&&idx<=8){
    var after=s.slice(idx+1).replace(/^\s+/,'');
    if(after&&after.charAt(0)!=='“'&&after.charAt(0)!=='"'){
      return after;
    }
  }
  return s;
}
function caRenderQuestionBody(q,ansObj,onChange,audioOpts){
  audioOpts=audioOpts||{};
  var ageProf=audioOpts.ageProfile||{};
  var isG12=!!(ageProf&&ageProf.tier==='g12_playful');
  var wrap=el('div',isG12?{class:'ma-age-g12'}:{});
  if(q.passage){
    wrap.appendChild(el('div',{class:'ea-passage',text:q.passage}));
  }
  if(q.audioUrl){
    wrap.appendChild(caAudioBox(q,audioOpts));
  }
  if(q.isCustom){
    wrap.appendChild(el('div',{class:'ma-custom-badge',text:'★ 老师精选'}));
  }
  if(ageProf.stemReadAloud||ageProf.optionReadAloud||isG12){
    var readAttempt=0;
    wrap.appendChild(el('div',{class:'ma-q-stem-row'},
      el('p',{class:'ma-q-text',text:q.text}),
      el('button',{type:'button',class:'ma-tts-btn',text:'🔊 读题',onclick:function(){
        var readTxt=String(q.text||'');
        var readRate=ageProf.speechRate||(isG12?0.85:0.9);
        if(ageProf.optionReadAloud&&q.options&&q.options.length){
          var optKeys=['A','B','C','D','E','F'];
          var optParts=[];
          q.options.forEach(function(opt,idx){
            optParts.push((optKeys[idx]||String(idx+1))+'：'+String(opt));
          });
          readTxt=readTxt.replace(/\s+$/,'');
          var optionLead='。选项：';
          if(/[？?]$/.test(readTxt)){
            optionLead=' 选项：';
          }else if(/[：:]$/.test(readTxt)){
            readTxt=readTxt.slice(0,-1);
            optionLead='，选项：';
          }else if(/[。！!]$/.test(readTxt)){
            optionLead=' 选项：';
          }
          readTxt=readTxt+optionLead+optParts.join('；');
          readRate=0.85;
        }
        var readStatus=wrap.querySelector('[data-read-status]'),attempt=++readAttempt;
        if(readStatus)readStatus.textContent='正在尝试朗读…';
        caPlayAudio(null,readTxt,readRate,function(message){if(readStatus&&attempt===readAttempt)readStatus.textContent=message||''});
      }})));
    var readStatus=el('p',{class:'ma-muted','aria-live':'polite','role':'status','data-read-status':'true'});
    wrap.appendChild(readStatus);
  }else{
    wrap.appendChild(el('p',{class:'ma-q-text',text:q.text}));
  }
  if(q.hint){
    wrap.appendChild(el('p',{class:'ea-hint',text:'提示：'+q.hint}));
  }
  var qt=q.questionType;

  if(qt==='basic_choice'||qt==='error_spot'||qt==='sentence_choice'||qt==='reading_choice'||qt==='single_choice'||qt==='true_false'){
    var optsBox=el('div',{class:'ma-opts'});
    var keys=['A','B','C','D'];
    var qOpts=(q.options&&q.options.length)?q.options:(qt==='true_false'?['正确','错误']:[]);
    qOpts.forEach(function(opt,idx){
      var b=el('button',{type:'button',class:'ma-opt'+(ansObj.selected_index===idx?' picked':'')},
        el('span',{class:'ma-opt-k',text:keys[idx]||String(idx+1)}),
        el('span',{text:opt}));
      b.onclick=function(){ansObj.selected_index=idx;onChange()};
      optsBox.appendChild(b);
    });
    wrap.appendChild(optsBox);
    return wrap;
  }

  if(qt==='hanzi_tiles'||qt==='poem_tiles'){
    var tiles=q.tiles||[];
    var usedIdx=ansObj._tileIndices||[];
    var slots=el('div',{class:'ea-slots'});
    if(!usedIdx.length){
      slots.appendChild(el('span',{class:'ma-muted',text:qt==='poem_tiles'?'依次点击下方字块补全古诗名句…':'依次点击下方字块拼出正确词语…'}));
    }else{
      usedIdx.forEach(function(ti,pos){
        var ch=el('span',{class:'ea-slot-chip',text:tiles[ti]});
        ch.onclick=function(){
          usedIdx.splice(pos,1);
          ansObj._tileIndices=usedIdx;
          ansObj.text_answer=usedIdx.map(function(k){return tiles[k]}).join('');
          onChange();
        };
        slots.appendChild(ch);
      });
    }
    var tileRow=el('div',{class:'ea-tiles'});
    tiles.forEach(function(ch,ti){
      var tb=el('button',{type:'button',class:'ea-tile'+(isG12?' ea-tile-g12':''),text:ch});
      if(usedIdx.indexOf(ti)>=0)tb.disabled=true;
      tb.onclick=function(){
        usedIdx.push(ti);
        ansObj._tileIndices=usedIdx;
        ansObj.text_answer=usedIdx.map(function(k){return tiles[k]}).join('');
        onChange();
      };
      tileRow.appendChild(tb);
    });
    var tools=el('div',{class:'ma-row'});
    var bk=el('button',{type:'button',class:'ma-btn ma-btn-ghost ma-btn-sm',text:'退格'});
    bk.onclick=function(){usedIdx.pop();ansObj._tileIndices=usedIdx;ansObj.text_answer=usedIdx.map(function(k){return tiles[k]}).join('');onChange()};
    var clr=el('button',{type:'button',class:'ma-btn ma-btn-ghost ma-btn-sm',text:'清空'});
    clr.onclick=function(){usedIdx.length=0;ansObj._tileIndices=usedIdx;ansObj.text_answer='';onChange()};
    tools.appendChild(bk);tools.appendChild(clr);
    wrap.appendChild(slots);wrap.appendChild(tileRow);wrap.appendChild(tools);
    return wrap;
  }

  if(qt==='reading_short'||qt==='micro_writing'){
    var minCharsVal=q.minChars||(qt==='micro_writing'?(ageProf.writingMinChars||60):12);
    var targetRange=ageProf.writingTargetChars||('不少于 '+minCharsVal+' 字');
    var ta=el('textarea',{
      class:'ca-textarea',
      placeholder:qt==='micro_writing'
        ?('请在此写出 '+targetRange+' 的微片段描写（建议不少于 '+minCharsVal+' 字，交卷后 AI 老师实时批改点评）…')
        :'请结合原文细节简洁作答（交卷后 AI 老师实时批改点评）…'
    });
    ta.value=ansObj.text_answer||'';
    var wc=el('div',{class:'ca-wc'});
    function updWc(){
      var n=String(ta.value||'').replace(/\s+/g,'').length;
      wc.textContent='';
      wc.appendChild(el('span',{text:'当前已写 '+n+' 字'+(minCharsVal?('（目标要求：不少于 '+minCharsVal+' 字）'):'')}));
      wc.appendChild(el('span',{text:'交卷后由 AI 实时批改并给出修改建议'}));
    }
    ta.oninput=function(){ansObj.text_answer=ta.value;updWc();onChange(true)};
    updWc();

    if(ageProf&&(ageProf.writingBlockBuilder||ageProf.tier==='g12_playful')&&q.scaffolds&&q.scaffolds.length){
      var hist=ansObj._blockHistory||(ansObj._blockHistory=[]);
      var undoBtn=el('button',{type:'button',class:'ma-btn ma-btn-ghost ma-btn-sm',text:'⌫ 退一块'});
      undoBtn.onclick=function(){
        var cur=String(ta.value||'');
        if(!cur)return;
        if(hist.length>0){
          ta.value=hist.pop();
        }else{
          var m=/^(.*[，。！？；、,.!?;])[^，。！？；、,.!?;]+[，。！？；、,.!?;]?$/.exec(cur);
          ta.value=m?m[1]:'';
        }
        ansObj.text_answer=ta.value;
        updWc();
        onChange(true);
      };
      var clrBtn=el('button',{type:'button',class:'ma-btn ma-btn-ghost ma-btn-sm',text:'清空重拼'});
      clrBtn.onclick=function(){
        hist.length=0;
        ta.value='';
        ansObj.text_answer='';
        updWc();
        onChange(true);
      };
      var wbHead=el('div',{class:'ca-block-head'},
        el('div',{class:'ca-block-title',text:'🧩 一/二年级积木拼句写话台（依次点击下方词句积木，就能拼出完整通顺的句子，不用打字！）'}),
        el('div',{class:'ca-block-tools'},undoBtn,clrBtn));
      var wbList=el('div',{class:'ca-block-list'});
      q.scaffolds.forEach(function(sc){
        var bChip=el('button',{type:'button',class:'ca-block-chip',text:String(sc)});
        bChip.onclick=function(){
          var piece=caCleanBlockText(sc);
          var curVal=String(ta.value||'');
          hist.push(curVal);
          ta.value=curVal+piece;
          ansObj.text_answer=ta.value;
          updWc();
          onChange(true);
        };
        wbList.appendChild(bChip);
      });
      var wbBox=el('div',{class:'ca-block-workbench'},wbHead,wbList);
      wrap.appendChild(wbBox);
    }else if(ageProf.writingScaffold&&q.scaffolds&&q.scaffolds.length){
      var scBox=el('div',{class:'ca-scaffolds'},
        el('div',{class:'ca-scaffolds-title',text:'✨ 写作支架与好词锦囊（点击可插入）'}));
      var scList=el('div',{class:'ca-scaffold-list'});
      q.scaffolds.forEach(function(sc){
        var chip=el('button',{type:'button',class:'ca-scaffold-chip',text:'+ '+sc});
        chip.onclick=function(){
          var curVal=String(ta.value||'');
          ta.value=curVal+sc;
          ansObj.text_answer=ta.value;
          updWc();
          onChange(true);
        };
        scList.appendChild(chip);
      });
      scBox.appendChild(scList);
      wrap.appendChild(scBox);
    }

    wrap.appendChild(ta);wrap.appendChild(wc);
    return wrap;
  }

  var inp=el('input',{
    class:'ma-input',
    type:'text',
    placeholder:qt==='poem_fill'?'请输入古诗名句（不加标点也可）…':(qt==='fill_blank'?'请输入答案…':'请输入正确汉字词语…'),
    value:ansObj.text_answer||''
  });
  inp.setAttribute('autocomplete','off');
  inp.oninput=function(){ansObj.text_answer=inp.value;onChange(true)};
  wrap.appendChild(inp);

  var hanziPool=(q.assistTiles&&q.assistTiles.length)?q.assistTiles:((q.tiles&&q.tiles.length)?q.tiles:null);
  if((ageProf.chineseAssistTiles||isG12)&&(qt==='dictation_spell'||qt==='poem_fill')&&hanziPool&&hanziPool.length){
    var trayTitle=isG12
      ?'🎯 一/二年级零打字点选托盘（直接点下面的字块就能填好答案，不用打字！）'
      :'🎯 三年级候选字托盘（点击汉字即可填入，也可直接打字）';
    var hTray=el('div',{class:'ea-assist-tray'},
      el('div',{class:'ea-assist-title',text:trayTitle}));
    var hRow=el('div',{class:'ea-tiles'});
    hanziPool.forEach(function(hz){
      var hb=el('button',{type:'button',class:'ea-tile'+(isG12?' ea-tile-g12':''),text:hz});
      hb.onclick=function(){
        inp.value=String(inp.value||'')+String(hz);
        ansObj.text_answer=inp.value;
        onChange(true);
      };
      hRow.appendChild(hb);
    });
    var hTools=el('div',{class:'ma-row'});
    var hBk=el('button',{type:'button',class:'ma-btn ma-btn-ghost ma-btn-sm',text:'⌫ 退一字'});
    hBk.onclick=function(){
      var s=String(inp.value||'');
      inp.value=s.slice(0,Math.max(0,s.length-1));
      ansObj.text_answer=inp.value;
      onChange(true);
    };
    var hClr=el('button',{type:'button',class:'ma-btn ma-btn-ghost ma-btn-sm',text:'清空'});
    hClr.onclick=function(){
      inp.value='';
      ansObj.text_answer='';
      onChange(true);
    };
    hTools.appendChild(hBk);hTools.appendChild(hClr);
    hTray.appendChild(hRow);hTray.appendChild(hTools);
    wrap.appendChild(hTray);
  }
  return wrap;
}
"""

CHINESE_MAP_JS = COMMON_CHINESE_JS + MAP_MODULES_JS + r"""
var CM_DATA=null,CM_SEL=null,CM_TASKS=[],CM_QUIZ=null,CM_ANS={},CM_IDX=0,CM_PLAY={};
var CM_BOX=el('div',{class:'ma-wrap'}),CM_TOP=el('div'),CM_SUM=el('div'),CM_DET=el('div',{class:'ma-detail-dock ma-map-detail'}),CM_DOMS=el('div'),CM_QBOX=el('div'),CM_NOTE=el('div',{class:'ma-notice'});
root.textContent='';
root.appendChild(CM_BOX);
CM_BOX.appendChild(CM_TOP);CM_BOX.appendChild(CM_NOTE);CM_BOX.appendChild(CM_SUM);CM_BOX.appendChild(CM_DOMS);CM_BOX.appendChild(CM_DET);CM_BOX.appendChild(CM_QBOX);

function cmHasTask(nodeKey){
  var i;
  for(i=0;i<CM_TASKS.length;i++){
    if(CM_TASKS[i].taskKind==='map_node'&&CM_TASKS[i].targetKey===nodeKey)return true;
  }
  return false;
}
function cmScrollToNode(key){
  var elBtn=CM_DOMS&&CM_DOMS.querySelector('[data-node="'+key+'"]');
  if(elBtn&&elBtn.scrollIntoView)elBtn.scrollIntoView({behavior:window.matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth',block:'center'});
}
function cmFocusNode(key){
  if(!CM_DATA||!CM_DATA.nodes)return;
  var hit=CM_DATA.nodes.filter(function(x){return x.key===key})[0];
  if(!hit)return;
  CM_SEL=hit;
  cmRenderDetail();
  cmRenderMapNodesSel();
  MAP_UI.focus(hit.key);
  cmScrollToNode(hit.key);
}
function cmNotice(t,warn){
  CM_NOTE.className='ma-notice'+(t?(' show '+(warn?'warn':'info')):'');
  CM_NOTE.textContent=t||'';
}
function cmRenderMap(){
  caStopAudio();
  CM_QBOX.textContent='';
  var d=CM_DATA,s=d.summary;
  if(d.grade)window.__CY_ARENA_GRADE__=Number(d.grade);
  var gLabel=(d.ageProfile&&d.ageProfile.gradeLabel)||(d.grade?d.grade+'年级':'五年级');
  var revCnt=s.reviewDueCount||0;
  CM_TOP.textContent='';CM_TOP.appendChild(caTopbar('map',d.points));
  var pct=s.totalNodes?Math.round(s.litNodes/s.totalNodes*100):0;
  CM_SUM.textContent='';
  var gradeBar=caRenderGradeBar(d,function(){CM_SEL=null;cmLoad()});
  if(gradeBar)CM_SUM.appendChild(gradeBar);
  CM_SUM.appendChild(el('div',{class:'ma-card'+(MA_ARENA_MOBILE_LAYOUT?' ma-intro-card':'')},
    el('div',{class:'ma-sum-top'},
      el('div',{},
        el('div',{class:'ma-eyebrow',text:'小学'+gLabel+' · 通用语文知识地图'}),
        el('h2',{class:'ma-h1',text:d.title||('语文知识地图（'+gLabel+'）')}),
        el('p',{class:'ma-sub',text:'按字词语音、句子修辞、古诗文积累、阅读方法四大知识点域闯关，不限时轻微测，答对 ≥ 80% 即点亮'}))),
    el('div',{class:'ma-sum-meta'},
      el('span',{},'已点亮 ',el('b',{text:s.litNodes+'/'+s.totalNodes}),'（'+pct+'%）'),
      el('span',{},'精通 ',el('b',{text:String(s.masteredNodes)})),
      el('span',{},'总星数 ',el('b',{text:s.totalStars+'/'+s.maxStars})),
      revCnt>0?el('span',{style:'color:#b45309;font-weight:700'},'待温习 ',el('b',{style:'color:#b45309',text:String(revCnt)}),' 个'):null,
      s.repairNodes?el('span',{style:'color:var(--ma-brand);font-weight:700'},'待修补 ',el('b',{text:String(s.repairNodes)})):null),
    el('div',{class:'ma-prog-track'},el('div',{class:'ma-prog-fill',style:'width:'+pct+'%'}))));
  var banner=caRenderTaskBanner(CM_TASKS,function(t){
    if(t.taskKind==='map_node'){cmFocusNode(t.targetKey)}
    else{location.href=caGradeHref('/v1/chinese-sprints')+'#sprint='+encodeURIComponent(t.targetKey)}
  });
  if(banner)CM_SUM.appendChild(banner);
  var tipText=revCnt>0
    ?('你有 '+revCnt+' 个已点亮的语文考点快遗忘了，先点琥珀色「需温习」节点做 5 题保鲜吧！'+(s.repairNodes?' 另外还有 '+s.repairNodes+' 个标红待修补考点也别忘了哦！':''))
    :(s.repairNodes
      ?('你有 '+s.repairNodes+' 个标红的语文薄弱点，点下方红色节点做一次 5 题轻微测就能修补并得 +2 积分！')
      :(s.litNodes===0?'欢迎来到'+gLabel+'语文知识地图！配普通话朗诵与字块默写，挑一个知识点点亮第一颗语文星吧！'
        :'已经点亮 '+s.litNodes+' 个语文节点啦！继续冲刺三星精通，再去四大板块专项实战检验！'));
  CM_SUM.appendChild(caOverviewHelper(tipText,'长缨助手 · 语文闯关建议'));

  CM_DOMS.textContent='';
  var grid=el('div',{class:'ma-domains'});
  var domSub={
    words:'多音字、形近字、高频成语与听写词语',
    sentence:'关联词、病句诊断、句式转换与修辞标点',
    poetry:'必背古诗词、经典小古文与名言格言积累',
    reading:'关键句概括、阅读理解方法与微片段表达'
  };
  d.domains.forEach(function(dom){
    var nodes=d.nodes.filter(function(n){return n.domain===dom.id});
    var litInDom=nodes.filter(function(n){return n.state==='lit'||n.state==='mastered'}).length;
    var card=el('div',{class:'ma-domain dom-'+dom.id,'data-module':dom.id},
      el('div',{class:'ma-domain-h'},
        el('div',{},
          el('h3',{text:dom.icon+' '+dom.name}),
          el('div',{class:'ma-domain-sub',text:domSub[dom.id]||''})),
        el('span',{class:'ma-domain-cnt',text:litInDom+'/'+nodes.length+' 已亮'})));
    var list=el('div',{class:'ma-nodes'});
    nodes.forEach(function(n){
      var isRev=!!n.reviewDue;
      var hasT=cmHasTask(n.key);
      var cls='ma-node st-'+n.state+(n.needsRepair?' repair':'')+(isRev?' review-due':'')+(CM_SEL&&CM_SEL.key===n.key?' sel':'');
      var tagCls=n.needsRepair?'repair':n.state;
      var tagTxt=n.needsRepair?'待修补':(n.stars?caStars(n.stars)+' '+n.stateLabel:n.stateLabel);
      var rightTags=el('span',{class:'ma-node-right'},
        hasT?el('span',{class:'ma-task-badge',text:'老师任务'}):null,
        isRev?el('span',{class:'ma-tag review-due',text:'需温习'}):null,
        el('span',{class:'ma-tag '+tagCls,text:tagTxt}));
      var btn=el('button',{type:'button',class:cls,'data-node':n.key},
        el('span',{class:'ma-node-left'},
          el('span',{class:'ma-node-key',text:n.key}),
          el('span',{class:'ma-node-name',text:n.name})),
        rightTags);
      btn.onclick=function(){CM_SEL=n;cmRenderDetail();cmRenderMapNodesSel()};
      list.appendChild(btn);
    });
    card.appendChild(list);
    grid.appendChild(card);
  });
  CM_DOMS.appendChild(grid);
  MAP_UI.mount(grid,function(key){var n=CM_DATA.nodes.filter(function(x){return x.key===key})[0];if(n)cmStartQuiz(n)});
  cmRenderDetail();
}
function cmRenderMapNodesSel(){
  var all=CM_DOMS.querySelectorAll('.ma-node');
  for(var i=0;i<all.length;i++){
    var k=all[i].querySelector('.ma-node-key');
    if(k&&CM_SEL&&k.textContent===CM_SEL.key)all[i].classList.add('sel');
    else all[i].classList.remove('sel');
  }
}
function cmRenderDetail(){
  CM_DET.textContent='';
  if(!CM_SEL)return;
  var n=CM_SEL;
  var isRev=!!n.reviewDue;
  var closeBtn=el('button',{type:'button',class:'ma-detail-close','aria-label':'收起详情',text:'× 收起',onclick:function(){
    CM_SEL=null;CM_DET.textContent='';cmRenderMapNodesSel();
  }});
  var go=el('button',{type:'button',class:'ma-btn ma-btn-primary',text:n.needsRepair?'开始修补微测（5 题）':(isRev?'温习 5 题保鲜':(n.state==='unexplored'?'开始点亮微测（5 题）':'再练一次冲三星'))});
  go.onclick=function(){cmStartQuiz(n)};
  CM_DET.appendChild(el('div',{class:'ma-card ma-detail'},
    closeBtn,
    el('div',{class:'ma-detail-info'},
      el('div',{class:'ma-row',style:'margin-bottom:4px'},
        el('div',{class:'ma-eyebrow',style:'margin:0',text:'当前选中 · '+n.key}),
        cmHasTask(n.key)?el('span',{class:'ma-task-badge',text:'老师任务'}):null,
        isRev?el('span',{class:'ma-tag review-due',text:'需温习'}):null),
      el('h3',{text:n.icon+' '+n.name}),
      el('p',{class:'ma-muted',text:'状态：'+n.stateLabel+(n.stars?'（'+caStars(n.stars)+'）':'')+' · 最高正确率 '+n.bestQuizRate+'%'+(isRev?(' · 已 '+(n.daysSincePractice||0)+' 天未练习，建议温习保鲜'):' · 含普通话朗诵与字块轻辅助')})),
    go));
}
function cmStartQuiz(n){
  var curG=(CM_DATA&&CM_DATA.grade)||5;
  var stuG=(CM_DATA&&CM_DATA.studentGrade)||0;
  var rel='';
  if(CM_DATA&&CM_DATA.availableGrades){
    for(var gi=0;gi<CM_DATA.availableGrades.length;gi++){
      if(Number(CM_DATA.availableGrades[gi].grade)===Number(curG)){
        rel=CM_DATA.availableGrades[gi].relation||'';break;
      }
    }
  }
  cyCheckSelfStudy({
    subject:'语文',
    targetKind:'map',
    targetKey:n.key,
    targetName:n.name||n.key,
    targetGrade:curG,
    studentGrade:stuG,
    relation:rel,
    hasUnlitPrereq:false,
    failedBefore:n.light&&(n.light.state==='needsRepair'||n.light.needsRepair)
  },function(){
    _cmRealStartQuiz(n);
  });
}
function _cmRealStartQuiz(n){
  if(typeof MAP_UI!=='undefined'&&MAP_UI&&MAP_UI.begin){
    if(!MAP_UI.begin())return;
    MAP_UI.focus(n.key);
  }
  caSetOverviewHelperOpen(CM_SUM&&CM_SUM.querySelector('.ma-helper-float'),false);
  cmNotice('正在准备 '+n.key+' 微测…');
  api('/student/chinese-star-map/nodes/'+encodeURIComponent(n.key)+'/quiz',{method:'POST'}).then(function(q){
    cmNotice('');
    MAP_UI.ready();MAP_UI.reset();CM_QUIZ=q;CM_ANS={};CM_IDX=0;CM_PLAY={};
    CM_SUM.textContent='';CM_DET.textContent='';CM_DOMS.textContent='';
    cmRenderQuiz();
  }).catch(function(e){MAP_UI.ready();cmNotice(e.message,true)});
}
function cmAnswered(a){return a&&((a.selected_index!==undefined&&a.selected_index!==null)||String(a.text_answer||'').trim().length>0)}
function cmRenderQuiz(){
  caStopAudio();
  CM_QBOX.textContent='';
  var qd=CM_QUIZ,qs=qd.questions,q=qs[CM_IDX];
  var ageProf=qd.ageProfile||(CM_DATA&&CM_DATA.ageProfile)||{};
  var ansObj=CM_ANS[q.id]||(CM_ANS[q.id]={});
  var doneCnt=0;
  qs.forEach(function(it){if(cmAnswered(CM_ANS[it.id]))doneCnt++});

  var hud=el('div',{class:'ma-hud'},
    el('div',{class:'ma-hud-top'},
      el('div',{},el('b',{text:qd.node.key+' '+qd.node.name}),el('span',{class:'ma-muted',style:'margin-left:8px',text:'5 题轻微测（不限时 · 80% 即点亮）'})),
      el('button',{type:'button',class:'ma-btn ma-btn-ghost ma-btn-sm',text:'退出返回地图',onclick:function(){CM_QUIZ=null;cmLoad()}})));
  var sheet=el('div',{class:'ma-sheet'});
  qs.forEach(function(it,i){
    var b=el('button',{type:'button',class:'ma-dot'+(i===CM_IDX?' cur':(cmAnswered(CM_ANS[it.id])?' done':'')),text:String(i+1)});
    b.onclick=function(){CM_IDX=i;cmRenderQuiz()};
    sheet.appendChild(b);
  });

  var qCard=el('div',{class:'ma-q-card'+((ageProf&&ageProf.tier==='g12_playful')?' ma-age-g12':'')},
    el('div',{class:'ma-q-meta'},
      el('span',{text:'第 '+(CM_IDX+1)+' / '+qs.length+' 题 · '+q.typeLabel+'（'+q.levelLabel+'）'}),
      el('span',{text:'已完成 '+doneCnt+'/'+qs.length})));
  qCard.appendChild(caRenderQuestionBody(q,ansObj,function(silent){if(!silent)cmRenderQuiz()},{maxPlays:0,allowSlow:true,playState:CM_PLAY,ageProfile:ageProf}));
  qCard.appendChild(caHelperTip(caQuestionHint(q),'长缨助手 · 解题提示'));

  var prevBtn=el('button',{type:'button',class:'ma-btn ma-btn-ghost',text:'上一题'});
  prevBtn.disabled=(CM_IDX===0);
  prevBtn.onclick=function(){CM_IDX--;cmRenderQuiz()};
  var isLast=(CM_IDX===qs.length-1);
  var nextBtn=el('button',{type:'button',class:'ma-btn '+(isLast?'ma-btn-ok':'ma-btn-primary'),text:isLast?'提交微测':'下一题'});
  nextBtn.onclick=function(){
    if(!isLast){CM_IDX++;cmRenderQuiz();return}
    cmSubmitQuiz();
  };
  qCard.appendChild(el('div',{class:'ma-foot'},prevBtn,nextBtn));

  CM_QBOX.appendChild(hud);CM_QBOX.appendChild(sheet);CM_QBOX.appendChild(qCard);
}
function cmSubmitQuiz(){
  caStopAudio();
  var qd=CM_QUIZ,arr=[];
  qd.questions.forEach(function(q){
    var a=CM_ANS[q.id]||{};
    arr.push({question_id:q.id,selected_index:(a.selected_index===undefined?null:a.selected_index),text_answer:String(a.text_answer||'')});
  });
  cmNotice('正在批改…');
  api('/student/chinese-star-map/nodes/'+encodeURIComponent(qd.node.key)+'/quiz/submit',{
    method:'POST',
    json:{quiz_id:qd.quizId,answers:arr}
  }).then(function(res){
    cmNotice('');
    CM_QUIZ=null;
    CM_QBOX.textContent='';
    CM_TOP.textContent='';CM_TOP.appendChild(caTopbar('map',res.points));
    var head=el('div',{class:'ma-card ma-res-head'},
      el('div',{class:'ma-res-tier',text:res.passed?('🎉 点亮成功 · '+res.nodeState.stateLabel+(res.nodeState.stars?' '+caStars(res.nodeState.stars):'')):'继续加油 · 差一点就点亮啦'}),
      el('h2',{class:'ma-h1',text:res.nodeKey+' '+res.nodeName+'：答对 '+res.correct+' / '+res.total+' 题（'+res.ratePct+'%）'}),
      res.repaired?el('p',{class:'ma-sub',style:'color:var(--ma-ok);font-weight:700',text:'已成功消除该节点的「待修补」红标！'}):null,
      caPointsGain(res.pointsAwarded,res.points),
      el('div',{class:'ma-row',style:'justify-content:center;margin-top:14px'},
        el('button',{type:'button',class:'ma-btn ma-btn-primary',text:'返回语文知识地图',onclick:function(){cmLoad()}}),
        el('a',{class:'ma-btn ma-btn-ghost',href:caGradeHref('/v1/chinese-sprints'),text:'去挑战语文应试专项'})));
    CM_QBOX.appendChild(head);
    if(window.cyMountRevealCeremony){
      window.cyMountRevealCeremony(head,{
        companionKey:'maliang',
        stars:Number((res.nodeState&&res.nodeState.stars)||(res.passed?2:0)),
        pointsGained:res.pointsAwarded?res.pointsAwarded.total:0,
        pointsBalance:res.points?res.points.balance:null,
        caption:res.passed?'神笔马良点睛 · 语文考点点亮！':'神笔马良伴读 · 温故知新再试一次！'
      });
    }
    var rev=el('div',{class:'ma-card'},el('h3',{text:'逐题解析'}));
    res.details.forEach(function(d,i){
      var box=el('div',{class:'ma-rev '+(d.correct?'ok':'bad')},
        el('b',{text:(i+1)+'. ['+d.typeLabel+'] '+(d.correct?'✓ 正确':'✗ 错题')+' · 参考答案：'+d.answer}),
        el('div',{text:d.explanation}));
      if(d.aiComment){
        box.appendChild(el('div',{class:'ca-ai-box',text:(d.gradingMode==='ai'?'AI 老师点评：':'智能要点点评：')+d.aiComment}));
      }
      rev.appendChild(box);
    });
    CM_QBOX.appendChild(rev);
  }).catch(function(e){cmNotice(e.message,true)});
}
function cmLoad(){
  MAP_UI.reset();
  Promise.all([api('/student/chinese-star-map'+caGradeQuery()),caFetchTasks('语文')]).then(function(res){
    var d=res[0];
    if(d&&d.grade)window.__CY_ARENA_GRADE__=Number(d.grade);
    CM_DATA=d;CM_TASKS=res[1]||[];
    var hit=null;
    var want=MAP_UI.locationNode();
    if(want){
      var key=decodeURIComponent(want[1]);
      d.nodes.forEach(function(n){if(n.key===key){CM_SEL=n;hit=n}});
    }
    if(CM_SEL){
      var stillIn=d.nodes.filter(function(n){return n.key===CM_SEL.key})[0];
      CM_SEL=stillIn||null;
    }
    if(!CM_SEL&&d.nodes.length)CM_SEL=d.nodes[0];
    cmRenderMap();
    if(hit){MAP_UI.focus(hit.key);cmScrollToNode(hit.key)}
  }).catch(function(e){cmNotice(e.message,true)});
}
caBoot(cmLoad);
"""

CHINESE_SPRINTS_JS = COMMON_CHINESE_JS + BOOK_PAGES_JS + r"""
var CS_DATA=null,CS_TASKS=[],CS_ATT=null,CS_ANS={},CS_IDX=0,CS_PLAY={},CS_TIMER=null,CS_LEFT=0,CS_QLEFT=0,CS_SUBMITTING=false;
var CS_BOX=el('div',{class:'ma-wrap'}),CS_TOP=el('div'),CS_NOTE=el('div',{class:'ma-notice'}),CS_BODY=el('div');
root.textContent='';
root.appendChild(CS_BOX);
CS_BOX.appendChild(CS_TOP);CS_BOX.appendChild(CS_NOTE);CS_BOX.appendChild(CS_BODY);

function csNotice(t,warn){
  CS_NOTE.className='ma-notice'+(t?(' show '+(warn?'warn':'info')):'');
  CS_NOTE.textContent=t||'';
}
function csStopTimer(){if(CS_TIMER){clearInterval(CS_TIMER);CS_TIMER=null}}
function csAnswered(a){return a&&((a.selected_index!==undefined&&a.selected_index!==null)||String(a.text_answer||'').trim().length>0)}

function csRenderLobby(){
  csStopTimer();caStopAudio();
  var d=CS_DATA;
  if(d.grade)window.__CY_ARENA_GRADE__=Number(d.grade);
  var gLabel=(d.ageProfile&&d.ageProfile.gradeLabel)||(d.grade?d.grade+'年级':'五年级');
  CS_TOP.textContent='';CS_TOP.appendChild(caTopbar('sprints',d.points));
  CS_BODY.textContent='';
  var gradeBar=caRenderGradeBar(d,function(){csLoad()});
  if(gradeBar)CS_BODY.appendChild(gradeBar);
  CS_BODY.appendChild(el('div',{class:'ma-card'+(MA_ARENA_MOBILE_LAYOUT?' ma-intro-card':'')},
    el('div',{class:'ma-eyebrow',text:'小学'+gLabel+' · 语文四大试卷板块应试专项'}),
    el('h2',{class:'ma-h1',text:'语文应试专项（'+gLabel+'）'}),
    el('p',{class:'ma-sub',text:'基础字词句采用「单题限时」快节奏听写抢答；古诗文 / 现代文阅读 / 表达与微写作采用「整体倒计时」，阅读简答与微写作支持 AI 实时批改点评！'})));
  var banner=caRenderTaskBanner(CS_TASKS,function(t){
    if(t.taskKind==='sprint'){csStart(t.targetKey)}
    else{location.href=caGradeHref('/v1/chinese-star-map')+'#node='+encodeURIComponent(t.targetKey)}
  });
  if(banner)CS_BODY.appendChild(banner);
  CS_BODY.appendChild(caOverviewHelper('四个板块均可直接开考，无需先刷完地图！达标（L2+）自动反哺点亮语文地图，失分点会自动标红提醒修补。','长缨助手 · 备考提示'));

  var grid=el('div',{class:'ma-sprints'});
  d.sprints.forEach(function(sp){
    var hasSpTask=CS_TASKS.some(function(t){return t.taskKind==='sprint'&&t.targetKey===sp.slug});
    var tierTxt=sp.bestTier?(sp.bestTier.badge+' '+sp.bestTier.code+' '+sp.bestTier.name):'尚未挑战';
    var timeTag=sp.timingMode==='per_question'
      ?('单题限时 '+sp.perQuestionSec+' 秒/题')
      :('整体倒计时 '+Math.round(sp.timeLimitSec/60)+' 分钟');
    var go=el('button',{type:'button',class:'ma-btn ma-btn-primary',text:sp.attempts?'再次冲刺段位':'立即开考'});
    go.onclick=function(){csStart(sp.slug)};
    grid.appendChild(el('div',{class:'ma-sprint'},
      el('div',{},
        el('div',{class:'ma-row',style:'margin-bottom:6px'},
          el('span',{class:'ca-sec ca-sec-'+sp.section,text:sp.sectionLabel}),
          el('h3',{style:'margin:0',text:sp.title})),
        el('p',{class:'ma-sub',text:sp.subtitle}),
        el('div',{class:'ma-sprint-tags'},
          hasSpTask?el('span',{class:'ma-task-badge',text:'老师任务'}):null,
          el('span',{class:'ma-pill',text:timeTag}),
          el('span',{class:'ma-pill',text:sp.questionCount+' 题实战'}),
          (sp.section==='reading'||sp.section==='writing')?el('span',{class:'ma-pill',text:'AI 实时点评'}):null,
          el('span',{class:'ma-pill',text:'最高：'+tierTxt}))),
      go));
  });
  BOOK_PAGES.mount(grid,'.ma-sprint');
  CS_BODY.appendChild(grid);
}

function csPerQuestionSec(att){
  if(att&&att.perQuestionSec)return Number(att.perQuestionSec);
  if(att&&att.ageProfile&&att.ageProfile.perQuestionSec)return Number(att.ageProfile.perQuestionSec);
  return 20;
}

function csStart(slug){
  var curG=(CS_DATA&&CS_DATA.grade)||5;
  var stuG=(CS_DATA&&CS_DATA.studentGrade)||0;
  var spItem=null;
  if(CS_DATA&&CS_DATA.sprints){
    for(var si=0;si<CS_DATA.sprints.length;si++){
      if(CS_DATA.sprints[si].slug===slug){spItem=CS_DATA.sprints[si];break}
    }
  }
  var rel='';
  if(CS_DATA&&CS_DATA.availableGrades){
    for(var gi=0;gi<CS_DATA.availableGrades.length;gi++){
      if(Number(CS_DATA.availableGrades[gi].grade)===Number(curG)){
        rel=CS_DATA.availableGrades[gi].relation||'';break;
      }
    }
  }
  cyCheckSelfStudy({
    subject:'语文',
    targetKind:'sprint',
    targetKey:slug,
    targetName:(spItem&&spItem.title)||slug,
    targetGrade:curG,
    studentGrade:stuG,
    relation:rel,
    hasUnlitPrereq:false,
    failedBefore:false
  },function(){
    _csRealStart(slug);
  });
}
function _csRealStart(slug){
  caSetOverviewHelperOpen(CS_BODY&&CS_BODY.querySelector('.ma-helper-float'),false);
  csNotice('正在组卷开考…');
  api('/student/chinese-sprints/'+encodeURIComponent(slug)+'/start',{method:'POST'}).then(function(att){
    csNotice('');
    CS_ATT=att;CS_ANS={};CS_IDX=0;CS_PLAY={};CS_SUBMITTING=false;
    CS_LEFT=att.timeLimitSec;
    CS_QLEFT=csPerQuestionSec(att);
    csRenderExam();
    csStartClock();
  }).catch(function(e){csNotice(e.message,true)});
}

function csStartClock(){
  csStopTimer();
  var isPerQ=(CS_ATT&&CS_ATT.timingMode==='per_question');
  CS_TIMER=setInterval(function(){
    if(!CS_ATT||CS_SUBMITTING)return;
    CS_LEFT=Math.max(0,CS_LEFT-1);
    if(isPerQ){
      var pqSec=csPerQuestionSec(CS_ATT);
      CS_QLEFT=Math.max(0,CS_QLEFT-1);
      var qClk=document.getElementById('cs-qclock');
      var qBar=document.getElementById('cs-qbar');
      if(qClk)qClk.textContent='本题剩余 '+caClockText(CS_QLEFT);
      if(qBar&&pqSec){
        qBar.style.width=Math.max(0,Math.round(CS_QLEFT/pqSec*100))+'%';
      }
      if(CS_QLEFT<=0){
        if(CS_IDX<CS_ATT.questions.length-1){
          CS_IDX++;
          CS_QLEFT=pqSec;
          csRenderExam();
        }else{
          csSubmit(true);
        }
        return;
      }
    }
    var clk=document.getElementById('cs-clock');
    var hud=document.getElementById('cs-hud');
    if(clk)clk.textContent=(isPerQ?'总剩余 ':'倒计时 ')+caClockText(CS_LEFT);
    if(hud&&(isPerQ?CS_QLEFT<=5:CS_LEFT<=60))hud.classList.add('urgent');
    if(CS_LEFT<=0){csSubmit(true)}
  },1000);
}

function csRenderExam(){
  caStopAudio();
  CS_BODY.textContent='';
  var att=CS_ATT,qs=att.questions,q=qs[CS_IDX];
  var ageProf=att.ageProfile||(CS_DATA&&CS_DATA.ageProfile)||{};
  var isPerQ=(att.timingMode==='per_question');
  var pqSec=csPerQuestionSec(att);
  var maxPlaysVal=att.maxPlays||(isPerQ&&ageProf.maxPlays?ageProf.maxPlays:0);
  var ansObj=CS_ANS[q.id]||(CS_ANS[q.id]={});
  var doneCnt=0;
  qs.forEach(function(it){if(csAnswered(CS_ANS[it.id]))doneCnt++});

  var hud=el('div',{id:'cs-hud',class:'ma-hud'+((isPerQ?CS_QLEFT<=5:CS_LEFT<=60)?' urgent':'')},
    el('div',{class:'ma-hud-top'},
      el('div',{},
        el('b',{text:att.sprint.title}),
        el('span',{class:'ma-muted',style:'margin-left:8px',text:'第 '+(CS_IDX+1)+'/'+qs.length+' 题 · 已答 '+doneCnt+'/'+qs.length})),
      el('div',{class:'ma-row'},
        isPerQ?el('span',{id:'cs-qclock',class:'ma-clock',text:'本题剩余 '+caClockText(CS_QLEFT)}):null,
        el('span',{id:'cs-clock',class:isPerQ?'ma-pill':'ma-clock',text:(isPerQ?'总剩余 ':'倒计时 ')+caClockText(CS_LEFT)}))));
  if(isPerQ&&pqSec){
    var pct=Math.max(0,Math.round(CS_QLEFT/pqSec*100));
    hud.appendChild(el('div',{class:'ea-qbar-track'},el('div',{id:'cs-qbar',class:'ea-qbar-fill',style:'width:'+pct+'%'})));
  }
  CS_BODY.appendChild(hud);

  if(!isPerQ){
    var sheet=el('div',{class:'ma-sheet'});
    qs.forEach(function(it,i){
      var b=el('button',{type:'button',class:'ma-dot'+(i===CS_IDX?' cur':(csAnswered(CS_ANS[it.id])?' done':'')),text:String(i+1)});
      b.onclick=function(){CS_IDX=i;csRenderExam()};
      sheet.appendChild(b);
    });
    CS_BODY.appendChild(sheet);
  }

  var qCard=el('div',{class:'ma-q-card'+((ageProf&&ageProf.tier==='g12_playful')?' ma-age-g12':'')},
    el('div',{class:'ma-q-meta'},
      el('span',{text:'第 '+(CS_IDX+1)+' 题 · '+q.typeLabel+'（'+q.marks+' 分）'}),
      el('span',{text:isPerQ?'单题限时模式（超时自动切题）':'整体限时模式（可自由回看）'})));
  qCard.appendChild(caRenderQuestionBody(q,ansObj,function(silent){if(!silent)csRenderExam()},{
    maxPlays:maxPlaysVal,
    allowSlow:!isPerQ||(ageProf&&ageProf.grade<=3)||(ageProf&&ageProf.tier==='g12_playful'),
    playState:CS_PLAY,
    ageProfile:ageProf
  }));
  qCard.appendChild(caHelperTip(caQuestionHint(q),'长缨助手 · 考场提示'));

  var leftBtn=isPerQ
    ?el('span',{class:'ma-muted',text:'单题限时模式不可回退上一题'})
    :el('button',{type:'button',class:'ma-btn ma-btn-ghost',text:'上一题'});
  if(!isPerQ){
    leftBtn.disabled=(CS_IDX===0);
    leftBtn.onclick=function(){CS_IDX--;csRenderExam()};
  }
  var isLast=(CS_IDX===qs.length-1);
  var nextBtn=el('button',{type:'button',class:'ma-btn '+(isLast?'ma-btn-ok':'ma-btn-primary'),text:isLast?'交卷并实时批改':'下一题'});
  nextBtn.onclick=function(){
    if(!isLast){
      CS_IDX++;
      if(isPerQ)CS_QLEFT=pqSec;
      csRenderExam();
      return;
    }
    csSubmit(false);
  };
  qCard.appendChild(el('div',{class:'ma-foot'},leftBtn,nextBtn));
  CS_BODY.appendChild(qCard);
}

function csSubmit(autoSub){
  if(CS_SUBMITTING||!CS_ATT)return;
  CS_SUBMITTING=true;
  csStopTimer();caStopAudio();
  var att=CS_ATT,arr=[];
  att.questions.forEach(function(q){
    var a=CS_ANS[q.id]||{};
    arr.push({question_id:q.id,selected_index:(a.selected_index===undefined?null:a.selected_index),text_answer:String(a.text_answer||'')});
  });
  var hasSubj=(att.sprint.section==='reading'||att.sprint.section==='writing');
  csNotice(hasSubj?'正在交卷，AI 老师正在实时批改主观题与微写作…':(autoSub?'时间到，正在自动交卷评分…':'正在交卷评分…'));
  api('/student/chinese-sprints/attempts/'+att.attemptId+'/submit',{
    method:'POST',
    json:{answers:arr,auto_submitted:!!autoSub}
  }).then(function(res){
    csNotice('');
    CS_ATT=null;CS_SUBMITTING=false;
    CS_TOP.textContent='';CS_TOP.appendChild(caTopbar('sprints',res.points));
    CS_BODY.textContent='';
    var head=el('div',{class:'ma-card ma-res-head'},
      el('div',{class:'ma-res-tier',text:res.tier.badge+' '+res.tier.code+' '+res.tier.name}),
      el('h2',{class:'ma-h1',text:'得分 '+res.earnedMarks+' / '+res.totalMarks+'（'+res.scoreRate+'%）'}),
      el('p',{class:'ma-sub',text:'达标 '+res.correctCount+'/'+res.questionCount+' 题 · 用时 '+caClockText(res.elapsedSec)+(res.autoSubmitted?'（时间到自动交卷）':'')}),
      caPointsGain(res.pointsAwarded,res.points),
      el('div',{class:'ma-row',style:'justify-content:center;margin-top:14px'},
        el('button',{type:'button',class:'ma-btn ma-btn-primary',text:'返回语文应试专项',onclick:function(){csLoad()}}),
        el('a',{class:'ma-btn ma-btn-ghost',href:caGradeHref('/v1/chinese-star-map'),text:'查看语文知识地图'})));
    CS_BODY.appendChild(head);
    if(window.cyMountRevealCeremony){
      var ctCode=(res.tier&&res.tier.code)||'';
      var ctStars=(ctCode==='L4'||ctCode==='L3')?3:(ctCode==='L2'?2:(ctCode==='L1'?1:0));
      window.cyMountRevealCeremony(head,{
        companionKey:'wukong',
        stars:ctStars,
        tierCode:ctCode,
        pointsGained:res.pointsAwarded?res.pointsAwarded.total:0,
        pointsBalance:res.points?res.points.balance:null,
        caption:ctStars>=2?('孙悟空喝彩 · 斩获 '+ctCode+' '+res.tier.name+'！'):'孙悟空助阵 · 稳扎稳打继续冲刺！'
      });
    }

    var resTip=res.topLosses&&res.topLosses.length
      ?('已自动把本次失分最多的 '+res.topLosses.length+' 个语文考点标红在知识地图中，点击下方「去地图修补」即可 5 题定向消除红标！')
      :'本次表现非常出色！全对的知识点已同步反哺点亮你的语文知识地图！';
    CS_BODY.appendChild(caHelperTip(resTip,'长缨助手 · 考后复盘'));

    if(res.mapChanges&&(res.mapChanges.lit.length||res.mapChanges.flagged.length)){
      var mc=el('div',{class:'ma-card'},el('h3',{text:'知识地图双向联动更新'}));
      if(res.mapChanges.lit.length){
        mc.appendChild(el('p',{class:'ma-sub',style:'color:var(--ma-ok);font-weight:700;margin-bottom:8px',
          text:'本次专项反哺新点亮：'+res.mapChanges.lit.map(function(x){return x.key+' '+x.name}).join('、')}));
      }
      res.mapChanges.flagged.forEach(function(x){
        mc.appendChild(el('div',{class:'ma-loss-row'},
          el('span',{text:'待修补红标：'+x.key+' '+x.name}),
          el('a',{class:'ma-btn ma-btn-primary ma-btn-sm',href:caGradeHref('/v1/chinese-star-map')+'#node='+encodeURIComponent(x.key),text:'去地图修补 ›'})));
      });
      CS_BODY.appendChild(mc);
    }

    var rev=el('div',{class:'ma-card'},el('h3',{text:'逐题解析与点评'}));
    res.details.forEach(function(d,i){
      var scoreTag=(d.earnedMarks!==undefined)?('（得 '+d.earnedMarks+'/'+d.marks+' 分）'):'';
      var box=el('div',{class:'ma-rev '+(d.correct?'ok':'bad')},
        el('b',{text:(i+1)+'. ['+d.typeLabel+'] '+(d.correct?'✓ 达标':'✗ 需加强')+scoreTag+' · 参考答案/范文：'+d.answer}),
        el('div',{text:d.explanation}));
      if(d.aiComment){
        box.appendChild(el('div',{class:'ca-ai-box',text:(d.gradingMode==='ai'?'AI 老师实时点评：':'智能要点点评：')+d.aiComment}));
      }
      rev.appendChild(box);
    });
    CS_BODY.appendChild(rev);
  }).catch(function(e){CS_SUBMITTING=false;csNotice(e.message,true)});
}

function csLoad(){
  Promise.all([api('/student/chinese-sprints'+caGradeQuery()),caFetchTasks('语文')]).then(function(res){
    CS_DATA=res[0];
    if(CS_DATA&&CS_DATA.grade)window.__CY_ARENA_GRADE__=Number(CS_DATA.grade);
    CS_TASKS=res[1]||[];
    csRenderLobby();
  }).catch(function(e){csNotice(e.message,true)});
}
caBoot(csLoad);
"""

def _chinese_helper_avatar_js(filename: str) -> str:
    return 'window.__CY_HELPER_AVATAR__="' + mythology_asset_url(filename) + '";\n'


def chinese_star_map_page_html() -> str:
    return _page("语文知识地图", _chinese_helper_avatar_js("maliang_avatar.png") + ARENA_ROLE_HUB_JS + CHINESE_MAP_JS, True).replace(
        "</head>", ARENA_CSS + ENGLISH_EXTRA_CSS + CHINESE_EXTRA_CSS + "</head>", 1
    )


def chinese_sprints_page_html() -> str:
    return _page("语文应试专项", _chinese_helper_avatar_js("wukong_avatar.png") + ARENA_ROLE_HUB_JS + CHINESE_SPRINTS_JS, True).replace(
        "</head>", ARENA_CSS + ENGLISH_EXTRA_CSS + CHINESE_EXTRA_CSS + "</head>", 1
    )


__all__ = ["chinese_sprints_page_html", "chinese_star_map_page_html"]
