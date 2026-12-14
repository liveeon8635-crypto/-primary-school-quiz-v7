"""Standalone teacher workbench for weekend lesson rehearsals."""

from __future__ import annotations

from changying.web.classroom_window_handoff import PAGE_AUTH_JS
from changying.web.weekend_courseware_pages import COURSEWARE_JS
from changying.web.weekend_pages import COMMON_JS, PAGE_HTML


_CSS = """
*{box-sizing:border-box}
[hidden]{display:none!important}
html,body{height:100%;overflow:hidden;margin:0}
body{font:15px/1.5 system-ui,"Microsoft YaHei",sans-serif;color:#193345;background:#eef3f6}
#app{height:100vh;height:100dvh;overflow:hidden;display:flex;flex-direction:column}
button,input,select,textarea,a{font:inherit;color:inherit}
button,select,input,textarea,a{background:white;border:1px solid #cfdce4;border-radius:9px;padding:7px 10px;min-width:0}
button,a,select{cursor:pointer;white-space:nowrap}
button:hover,a:hover{border-color:#0c8076}
button:disabled{opacity:.5;cursor:default}
button:focus-visible,a:focus-visible{outline:3px solid #e9a839}
.primary,button[aria-pressed=true]{background:#116c64;color:white;border-color:#116c64}
.row,header,nav,footer,.seats,.chips,.tools{display:flex;align-items:center}
.row{flex-wrap:wrap}
header{min-height:54px;flex:none;background:#142e42;color:white;padding:6px 12px;font-size:14px;line-height:1.25;box-sizing:border-box}
header a,header button{background:transparent;border-color:transparent;text-decoration:none;padding:5px 8px}
header nav{flex:1;min-width:0;justify-content:center}
nav button{border-radius:22px;padding:4px 10px;overflow:hidden;text-overflow:ellipsis}
nav button[aria-pressed=true]{background:#d1f6e9;color:#104c48}
#finish{border-color:#718593}
#welcome,#report{max-width:520px;margin:auto;padding:24px;background:white;border-radius:18px;max-height:100%;overflow:auto}
#workspace,.column{flex:1;min-height:0;display:flex;min-width:0}
.column{flex-direction:column;overflow:hidden}
#podium{flex:0 0 60%;background:#e4ecef;padding:12px}
#classroom{flex:0 0 40%;padding:12px;background:#f9fbfd;border-left:1px solid #cedae1}
.tools,footer,.seats,.chips{flex:none}
.tools{padding-bottom:10px}
.tools strong,.chips button,.truncate{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tools strong{flex:1}
.tools select{max-width:42%}
.tools>*+*,footer>*+*,.chips>*+*,.seats>*+*{margin-left:6px}
.canvas{flex:1;min-height:0;overflow:hidden;position:relative;border-radius:14px;background:white}
#screen{position:absolute;left:0;top:0;width:100%;padding:12px;transform-origin:top left;overflow-wrap:anywhere}
#screen img,#screen svg{max-width:100%}
footer{padding-top:10px;justify-content:center}
footer .primary{flex:1}
.seat{flex:1;min-width:0;white-space:normal;text-align:left;padding:8px 9px;border-top:3px solid #d4a142;display:flex;align-items:center;gap:7px}
.seat-avatar{width:44px;height:48px;border-radius:0;object-fit:contain;flex:none;background:transparent;border:0;filter:drop-shadow(0 3px 5px rgba(20,46,66,.22))}
.seat-meta{min-width:0;flex:1}
.seat:nth-child(2){border-top-color:#33948a}
.seat:nth-child(3){border-top-color:#7e75c4}
.seat span{display:inline-block;font-size:12px;padding:1px 6px;border-radius:12px;background:#fff2ca;color:#774607;margin-left:5px}
.seat small{display:block;margin-top:4px;font-size:12px}
#chat{flex:1;min-height:0;overflow-y:auto;overscroll-behavior:contain;padding:8px 2px;overflow-wrap:anywhere}
.bubble{background:#e9f0fa;margin:8px 10% 8px 0;padding:9px 12px;border-radius:3px 14px 14px;white-space:pre-wrap}
.bubble.teacher{background:#d8f3e9;margin:8px 0 8px 10%;border-radius:14px 3px 14px 14px}
.bubble b,.bubble button{font-size:12px}
.bubble button{padding:1px 6px;margin-left:8px}
.hint{background:white;border:1px solid #dee7ee;padding:7px 10px;border-radius:10px;margin:5px 0;font-size:14px}
.chips button{flex:1;border-radius:20px;background:#edf5ff;color:#225189;font-size:13px}
#answer{flex:1}
#feedback{position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:60;color:#984511;background:#fff5ed;border:1px solid #f0b88a;padding:8px 16px;border-radius:12px;box-shadow:0 6px 20px rgba(0,0,0,.15);font-size:13px;max-width:90vw;text-align:center}
#feedback:empty{display:none}
.dialog{position:fixed;inset:0;top:0;bottom:0;left:0;right:0;z-index:20;background:#10253777;display:flex;align-items:center;justify-content:center;padding:12px}
.sheet{background:white;border-radius:16px;padding:18px;max-width:530px;width:100%;max-height:100%;overflow:auto}
.sheet textarea{width:100%;display:block;resize:vertical}
.sheet button{margin:5px 4px 0 0}
.muted{color:#537082;font-size:13px}
#mobile{display:none}
@media(max-width:900px){
 #mobile{display:flex;flex:none;background:#fff;padding:4px}
 #mobile button{flex:1}
 #podium,#classroom{flex:1;padding:7px}
 #workspace[data-tab=screen] #classroom,#workspace[data-tab=chat] #podium{display:none}
 header{padding:0 3px;font-size:12px}
 header a,header button{padding:4px}
 header nav button{flex:1;padding:4px 0;font-size:11px}
 header .wide{display:none}
 .seat,footer button,footer input,.chips button{padding:7px 5px;font-size:13px}
 .seat span{font-size:11px;padding:1px 3px;margin-left:2px}
 .tools select{max-width:48%}
}
"""

_HTML = """
<header>
 <a id="back" href="/v1/weekend-plan">← 返回备课</a>
 <nav id="stages" aria-label="教学环节"></nav>
 <button id="settings">⚙ 语音设置</button>
 <button id="finish" title="结束演练并生成报告" disabled>结束演练</button>
</header>
<section id="welcome">
 <h2>开始周末课模拟备课</h2>
 <p>对照课件逐页演练。点名后由 AI 扮演模拟学生，每页完成一轮师生对话后生成报告。</p>
 <p class="muted" id="notice">__NOTICE__</p>
 <label for="studentRole">选择模拟学生角色</label>
 <select id="studentRole">
  <option value="basic">精卫 · 慢想拆步</option><option value="standard" selected>马良 · 举手核对</option>
  <option value="advanced">哪吒 · 变式追问</option>
 </select>
 <button id="start" class="primary" disabled>开始本课演练</button>
</section>
<div id="mobile" hidden><button id="showScreen">讲台控屏</button><button id="showChat">虚拟教室</button></div>
<div id="workspace" data-tab="screen" hidden>
 <section id="podium" class="column">
  <div class="tools"><strong id="lesson"></strong>
   <select id="coursewarePage" aria-label="当前预演课件页" title="切换后只依据该页内容和图片重新回应"></select>
   <button id="prevSlide" aria-label="上一张幻灯片">‹</button><button id="nextSlide" aria-label="下一张幻灯片">›</button>
   <button id="review">审核</button>
  </div>
  <div class="canvas"><div id="screen"></div></div>
  <footer><button id="prev">◀ 上一步</button><button class="primary" id="next">▶ 展开下一步</button><button id="advance">下一环节</button></footer>
 </section>
 <section id="classroom" class="column">
  <div class="seats" id="seats"></div>
  <div id="chat" role="log" aria-live="polite"></div>
  <div class="chips" id="chips"></div>
  <footer><button id="voice" title="说话并自动发送">🎤 说话</button><input id="answer" aria-label="教师发言" placeholder="回应学生…" maxlength="2000">
  <button id="send" class="primary">发送</button><button id="save">⭐ 存锦囊</button></footer>
 </section>
</div>
<section id="report" hidden></section>
<p id="feedback" role="status"></p>
<div id="dialog" class="dialog" hidden><section class="sheet" role="dialog" aria-modal="true" aria-labelledby="dialogTitle">
 <h3 id="dialogTitle"></h3><div id="options"></div><button id="close">关闭</button>
</section></div>
"""

_JS = r"""
(function(){
var base='/api/weekend/rehearsal/',lessonId=Number(location.pathname.split('/')[3]);
var session=null,busy=false,autoSpeak=true,micAllowed=false,browserSpeechAllowed=false;
var speechSeq=0,audio=null,recognition=null,spokenId='',tiers=['basic','standard','advanced'];
var labels={basic:'精卫',standard:'马良',advanced:'哪吒',engaged:'马良',misconception:'精卫',hesitant:'哪吒'};
var seatMeta={basic:{sub:'慢想拆步',img:'/v1/battle-heroes-3d/jingwei_3d.png'},standard:{sub:'举手核对',img:'/v1/battle-heroes-3d/maliang_3d.png'},advanced:{sub:'变式追问',img:'/v1/battle-heroes-3d/nezha_3d.png'}};
function byId(id){return document.getElementById(id)}
function setFeedback(text){byId('feedback').textContent=text||'';fit()}
function currentStage(){return session.stages[session.current_stage-1]}
function activeTier(){return tiers.indexOf(session.student_role)>=0?session.student_role:'standard'}
function button(text,action){return el('button',{type:'button',text:text,onclick:action})}
function closeDialog(){byId('dialog').hidden=true;byId('options').textContent=''}
function dialog(title){
  closeDialog();byId('dialogTitle').textContent=title;byId('dialog').hidden=false;byId('close').focus();
  return byId('options')
}
byId('close').onclick=closeDialog;
document.addEventListener('keydown',function(event){if(event.key==='Escape')closeDialog()});
function stopRecognition(){
  var old=recognition;recognition=null;
  if(old){old.onresult=old.onerror=old.onend=null;try{old.abort()}catch(error){old.stop()}}
}
function stopSpeech(){
  speechSeq++;
  if(audio){audio.pause();URL.revokeObjectURL(audio.src);audio=null}
  if(window.speechSynthesis)window.speechSynthesis.cancel()
}
function say(message){
  stopRecognition();stopSpeech();var version=speechSeq,failed=false;
  function fallback(){
    if(version!==speechSeq||failed)return;
    failed=true;
    if(!browserSpeechAllowed||!window.speechSynthesis||!window.SpeechSynthesisUtterance){
      setFeedback('语音播放失败，可在语音设置中授权浏览器朗读。');return
    }
    var speech=new SpeechSynthesisUtterance(message.text);speech.lang='zh-CN';
    var p=message.profile||'standard';
    speech.rate=p==='basic'?0.95:(p==='advanced'?1.08:1.0);
    speech.pitch=p==='basic'?1.15:(p==='advanced'?1.2:1.0);
    window.speechSynthesis.speak(speech)
  }
  fetch(base+'tts',{method:'POST',headers:{Authorization:'Bearer '+TOKEN,'Content-Type':'application/json'},
    body:JSON.stringify({sessionId:session.session_id,messageId:message.id,text:message.text})
  }).then(function(response){
    if(!response.ok||(response.headers.get('content-type')||'').indexOf('audio/')!==0)throw new Error();
    return response.blob()
  }).then(function(blob){
    if(version!==speechSeq)return;
    audio=new Audio(URL.createObjectURL(blob));audio.onerror=fallback;
    return audio.play()
  }).catch(fallback)
}
byId('settings').onclick=function(){
  var box=dialog('语音设置');
  box.appendChild(button('自动播报 · '+(autoSpeak?'开':'关'),function(){
    autoSpeak=!autoSpeak;if(!autoSpeak)stopSpeech();this.textContent='自动播报 · '+(autoSpeak?'开':'关')
  }));
  box.appendChild(button(browserSpeechAllowed?'撤回浏览器朗读授权':'允许浏览器朗读模拟学生回复',function(){
    browserSpeechAllowed=!browserSpeechAllowed;stopSpeech();closeDialog()
  }));
  var revoke=button(micAllowed?'撤回本次演练录音授权':'录音未授权',function(){
    micAllowed=false;stopRecognition();setFeedback('录音授权已撤回');closeDialog()
  });
  revoke.disabled=!micAllowed;box.appendChild(revoke);
  box.appendChild(el('p',{class:'muted',text:'自动播报使用配置的语音服务。仅在另行允许后，播放失败时使用浏览器朗读。'}))
};
byId('voice').onclick=function(){
  if(busy)return;
  if(recognition){setFeedback('正在听，请不要重复点击语音按钮。');return}
  var Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!Speech){setFeedback('此浏览器不支持语音识别，请用文字回答。');return}
  if(!micAllowed){
    micAllowed=window.confirm('本次演练使用浏览器语音服务处理录音，识别文本会发给网站 AI。允许说话并自动发送吗？可随时在语音设置撤回。');
    if(!micAllowed)return
  }
  stopSpeech();
  var rec,text='',failure='';
  try{
    rec=new Speech();recognition=rec;rec.lang='zh-CN';rec.interimResults=false;
    rec.onresult=function(event){
      if(recognition!==rec)return;
      for(var index=event.resultIndex;index<event.results.length;index++){
        if(event.results[index].isFinal)text+=event.results[index][0].transcript
      }
    };
    rec.onerror=function(event){
      if(recognition!==rec)return;
      var reasons={'not-allowed':'请检查麦克风权限','audio-capture':'未获取麦克风声音',network:'语音服务连接失败','no-speech':'没有听到声音'};
      failure=(reasons[event.error]||'语音识别失败')+'（'+event.error+'）';setFeedback(failure)
    };
    rec.onend=function(){
      if(recognition!==rec)return;recognition=null;
      if(text.trim())send(text);else setFeedback(failure||'没有听清，请再说一次。')
    };
    rec.start();setFeedback('正在听…')
  }catch(error){recognition=null;setFeedback('无法开始录音（'+error.name+'）')}
};
function request(action,payload){
  if(busy)return;
  stopRecognition();stopSpeech();busy=true;
  setFeedback(action==='step'?'':'正在准备…');
  var path=action==='start'?base+'start':base+session.session_id+'/'+action;
  api(path,{json:payload}).then(function(data){
    busy=false;setFeedback('');
    if(action==='step'){currentStage().guidance=data;stageMaterial();renderGuidance();return}
    session=action==='reply'?data.session:data;
    if(action==='reply'&&byId('answer').value.trim()===payload.text)byId('answer').value='';
    if(action==='start'){
      showTab('screen');
      if(!session.current_courseware&&session.stages){
        var firstCw=null;
        for(var i=0;i<session.stages.length;i++){var st=session.stages[i];if((st.courseware_review_items&&st.courseware_review_items.length)||(st.courseware_pages&&st.courseware_pages.length)){firstCw=st;break}}
        if(firstCw&&firstCw.no!==session.current_stage){paint();request('stage',{stage:firstCw.no});return}
      }
    }
    paint()
  }).catch(function(error){
    busy=false;setFeedback(error.message);
    if(session)byId('coursewarePage').value=String(currentStage().selected_courseware_page)
  })
}
function send(text){
  text=text.trim();if(!text||busy)return;
  byId('answer').value=text;request('reply',{text:text})
}
byId('send').onclick=function(){send(byId('answer').value)};
byId('answer').onkeydown=function(event){if(event.key==='Enter'&&!event.isComposing)byId('send').click()};
byId('start').onclick=function(){request('start',{lessonId:lessonId,studentRole:byId('studentRole').value})};
byId('back').href='/v1/weekend-plan?lesson='+lessonId;
function fit(){
  var screen=byId('screen'),frame=screen.parentNode;
  if(!frame.clientWidth)return;
  var scale=Math.min(1,frame.clientWidth/Math.max(1,screen.scrollWidth),frame.clientHeight/Math.max(1,screen.scrollHeight));
  screen.style.transform='translateY('+Math.max(0,(frame.clientHeight-screen.scrollHeight*scale)/2)+'px) scale('+scale+')'
}
window.addEventListener('resize',fit);
byId('screen').addEventListener('load',fit,true);
if(window.ResizeObserver)new ResizeObserver(fit).observe(byId('screen'));
function showTab(name){
  byId('workspace').setAttribute('data-tab',name);
  byId('showScreen').setAttribute('aria-pressed',String(name==='screen'));
  byId('showChat').setAttribute('aria-pressed',String(name==='chat'));
  fit();byId('chat').scrollTop=byId('chat').scrollHeight
}
byId('showScreen').onclick=function(){showTab('screen')};
byId('showChat').onclick=function(){showTab('chat')};
function stageMaterial(){
  var stage=currentStage(),guide=stage.guidance,step=guide.step,current=session.current_courseware,screen=byId('screen');
  screen.textContent='';
  if(current){
    var params=Object.assign({},current.params),view=Object.assign({},current.view,{step:step,previewMode:true});
    if(current.kind==='slide'){
      var slide=Object.assign({},params.slides[0]),lines=slide.body||[];
      var shown=step+guide.intro;
      slide.body=lines.slice(0,shown);
      slide.qa=(slide.qa||[]).slice(0,Math.max(0,shown-lines.length));
      params.slides=[slide]
    }else if(current.kind==='reading'){
      view.highlight=step?[step-1]:[];view.showMaterial=view.showPrompt=step===guide.total
    }else if(current.kind==='steps'){
      params.sourceProblem=params.sourceProblem||params.problem
    }else if(guide.total){
      view.angle=Math.round(params.angle*step/guide.total);view.showResult=step===guide.total
    }
    cwRender(screen,{kind:current.kind,params:params,kindLabel:current.kindLabel},view,false,false)
  }else{
    screen.appendChild(el('h2',{text:stage.name}));
    screen.appendChild(el('p',{text:stage.material||'暂无可演练的材料，请切换环节。'}))
  }
  byId('prev').disabled=!step;byId('next').disabled=step>=guide.total;
  byId('next').textContent='▶ 展开下一步 ('+step+'/'+guide.total+')';
  byId('advance').disabled=session.current_stage>=session.stages.length;
  var blocked=!stage.material||!!screen.querySelector('.notice.error');
  ['send','answer','voice','save'].forEach(function(id){byId(id).disabled=blocked});
  fit()
}
function moveStep(delta){
  var stage=currentStage();
  request('step',{stage:stage.no,pageIndex:stage.selected_courseware_page,slideIndex:stage.selected_courseware_slide||0,step:stage.guidance.step+delta})
}
byId('prev').onclick=function(){moveStep(-1)};
byId('next').onclick=function(){moveStep(1)};
byId('advance').onclick=function(){request('stage',{stage:session.current_stage+1})};
byId('coursewarePage').onchange=function(){
  var index=Number(this.value);
  this.value=String(currentStage().selected_courseware_page);
  request('courseware-page',index<0?{questionIndex:-index-1}:{pageIndex:index})
};
function slideBy(delta){
  var current=session.current_courseware;
  request('courseware-page',{pageIndex:current.page_index,slideIndex:current.slide_index+delta})
}
byId('prevSlide').onclick=function(){slideBy(-1)};
byId('nextSlide').onclick=function(){slideBy(1)};
function renderGuidance(){
  var guide=currentStage().guidance,chat=byId('chat'),chips=byId('chips'),seats=byId('seats');
  seats.textContent='';chips.textContent='';chat.textContent='';
  (session.messages||[]).forEach(function(message){
    if(message.stage!==session.current_stage||message.courseware_page!==currentStage().selected_courseware_page&&!(message.courseware_page==null&&currentStage().selected_courseware_page==null))return;
    if(message.courseware_slide!=null&&message.courseware_slide!==currentStage().selected_courseware_slide)return;
    var student=message.role==='student',bubble=el('article',{class:'bubble '+message.role},
      el('b',{text:student?(labels[message.profile]||'模拟学生'):'老师'}));
    if(student)bubble.appendChild(button('朗读',function(){say(message)}));
    bubble.appendChild(el('div',{text:message.text}));chat.appendChild(bubble)
  });
  tiers.forEach(function(tier){
    var item=guide[tier],meta=seatMeta[tier]||{sub:item.label,img:''},seat=button('',function(){request('role',{role:tier})});
    seat.className='seat';seat.disabled=byId('send').disabled;
    seat.setAttribute('aria-pressed',String(tier===activeTier()));
    if(meta.img)seat.appendChild(el('img',{class:'seat-avatar',src:meta.img,alt:labels[tier]}));
    var box=el('div',{class:'seat-meta'});
    box.appendChild(el('b',{text:labels[tier]}));box.appendChild(el('span',{text:item.status}));
    box.appendChild(el('small',{class:'truncate',text:meta.sub}));
    seat.appendChild(box);seats.appendChild(seat);
    if(item.stuck)chat.appendChild(el('div',{class:'hint',text:labels[tier]+' · '+item.stuck}))
  });
  guide[activeTier()].steps.slice(0,3).forEach(function(text){
    var chip=button(text,function(){send(text)});chip.title=text;chip.disabled=byId('send').disabled;chips.appendChild(chip)
  });
  byId('showChat').textContent=guide.focus?'虚拟教室 · 3 人举手':'虚拟教室';
  chat.scrollTop=chat.scrollHeight
}
byId('review').onclick=function(){
  var stage=currentStage(),box=dialog('本环节课件审核'),review=stage.question_review||{};
  box.appendChild(el('p',{text:'随堂题 · 已审核通过 '+(review.approved_count||0)+' 道，待审 '+(review.pending_count||0)+' 道'}));
  (stage.courseware_review_items||[]).concat(stage.lesson_material_review_items||[]).forEach(function(item){
    box.appendChild(el('b',{text:(item.role||'课件 '+(item.page_index+1))+' · '+item.label}));
    ['current_text','approved_text','draft_text','text'].forEach(function(key,index){
      if(item[key])box.appendChild(el('p',{text:['教案来源：','已审核快照：','待审稿：',''][index]+item[key]}))
    })
  })
};
byId('save').onclick=function(){
  if(busy)return;
  stopRecognition();
  var stage=currentStage(),box=dialog('第 '+stage.no+' 环节 · 引导锦囊'),fields={},url=base+'lesson/'+lessonId+'/notes';
  var status=el('p',{class:'muted',text:'正在读取已保存的话术…'});box.appendChild(status);
  api(url+'?stageNo='+stage.no).then(function(saved){
    if(!status.isConnected)return;
    status.textContent=saved.updatedAt?'已载入上次保存的内容，可追加当前步骤。':'已填入当前步骤，确认后仅保存三档文本。';
    tiers.forEach(function(tier){
      var item=stage.guidance[tier],draft=item.stuck+'\n'+item.steps.join('\n');
      var area=el('textarea',{rows:3,maxlength:4000,'aria-label':labels[tier]});
      area.value=saved[tier]||draft;fields[tier]=area;
      box.appendChild(el('b',{text:labels[tier]}));
      if(saved[tier])box.appendChild(button('追加当前步骤',function(){area.value+='\n'+draft;this.disabled=true}));
      box.appendChild(area)
    });
    box.appendChild(button('保存为本环节引导锦囊',function(){
      var submit=this,payload={stageNo:stage.no};
      tiers.forEach(function(tier){payload[tier]=fields[tier].value.trim()});
      if(!tiers.some(function(tier){return payload[tier]})){status.textContent='请填写引导内容。';return}
      submit.disabled=true;
      api(url,{method:'PUT',json:payload}).then(function(){
        if(status.isConnected){closeDialog();setFeedback('已保存，可在正式开课控制台查看。')}
      }).catch(function(error){submit.disabled=false;status.textContent=error.message})
    }))
  }).catch(function(error){status.textContent=error.message})
};
byId('finish').onclick=function(){
  var left=(session.courseware_progress||{}).remaining||[];
  if(left.length){setFeedback('还需完成 '+left.length+' 页互动，下一页为 '+left[0].stage_name+' · '+left[0].page_label);return}
  request('finish',{})
};
function paint(){
  var stage=currentStage(),current=session.current_courseware,report=session.report,menu=byId('coursewarePage');
  byId('welcome').hidden=true;byId('workspace').hidden=byId('mobile').hidden=!!report;
  byId('finish').disabled=!!report;byId('report').hidden=!report;byId('stages').textContent='';
  if(report){
    micAllowed=false;browserSpeechAllowed=false;
    var panel=byId('report');panel.textContent='';
    panel.appendChild(el('h2',{text:'备课演练诊断报告 · '+report.overallScore}));
    panel.appendChild(el('p',{text:'清晰度 '+report.clarityScore+' · 节奏 '+report.pacingScore}));
    report.strengths.concat(report.improvements).forEach(function(text){panel.appendChild(el('p',{text:text}))});
    report.sampleScripts.forEach(function(item){panel.appendChild(el('p',{text:item.situation+' · '+item.script}))});
    panel.appendChild(button('换个角色再练一次',function(){session=null;panel.hidden=true;byId('welcome').hidden=false}));return
  }
  session.stages.forEach(function(item){
    var tab=button(String(item.no),function(){request('stage',{stage:item.no})});
    tab.title=item.name;tab.appendChild(el('span',{class:'wide',text:'. '+item.name}));
    tab.setAttribute('aria-pressed',String(item.no===stage.no));byId('stages').appendChild(tab)
  });
  byId('lesson').textContent=session.lesson_title+' · '+stage.name;
  menu.textContent='';
  (stage.courseware_review_items||[]).forEach(function(item){
    menu.appendChild(el('option',{value:item.page_index,text:'第'+(item.page==null?item.page_index+1:item.page+1)+'页 · '+item.label}))
  });
  if(!menu.options.length)menu.appendChild(el('option',{value:'',disabled:true,text:'本环节教案'}));
  stage.guidance.questions.forEach(function(stem,index){
    menu.appendChild(el('option',{value:-index-1,text:'随堂题 '+(index+1)+' · '+stem.slice(0,36)}))
  });
  menu.value=stage.selected_courseware_page==null?'':String(stage.selected_courseware_page);
  byId('prevSlide').hidden=byId('nextSlide').hidden=!current||current.slide_count<2;
  byId('prevSlide').disabled=!current||!current.slide_index;
  byId('nextSlide').disabled=!current||current.slide_index+1>=current.slide_count;
  stageMaterial();renderGuidance();
  var last=session.messages[session.messages.length-1];
  if(last&&last.role==='student'&&last.id!==spokenId){spokenId=last.id;if(autoSpeak)say(last)}
}
obtainToken().then(function(token){
  TOKEN=token;if(!TOKEN){setFeedback('请先在教师端登录。');return}
  byId('start').disabled=false
});
})();
"""


def rehearsal_page_html(lesson_id: int, ai_egress_approved: bool = False) -> str:
    notice = (
        "已授权将课件、教师输入和对话发给当前配置的 AI。"
        if ai_egress_approved else "尚未授权外发，模拟互动会被拦截。"
    )
    script = COMMON_JS.replace("__PAGE_AUTH__", PAGE_AUTH_JS) + COURSEWARE_JS + _JS
    return (
        PAGE_HTML.replace("__TITLE__", "周末课模拟课堂")
        .replace("__CSS__", _CSS)
        .replace('<div class="card muted">加载中…</div>', _HTML.replace("__NOTICE__", notice))
        .replace("__JS__", script)
    )
