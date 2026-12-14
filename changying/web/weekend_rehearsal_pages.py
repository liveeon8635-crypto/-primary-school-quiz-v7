"""Optional teacher rehearsal page for weekend lessons."""

from __future__ import annotations

import json

from changying.web.weekend_pages import _page
from changying.web.weekend_courseware_pages import COURSEWARE_JS


_CSS = (
    "#rehearsal{max-width:1000px;margin:0 auto}"
    "#rehearsal .top,#rehearsal .stages,#rehearsal .chat,#rehearsal .input,#rehearsal #report{"
    "margin:14px 0;padding:16px;background:#fff;border:1px solid #e3e8f0;border-radius:14px}"
    "#rehearsal .top{display:flex;justify-content:space-between;gap:14px;align-items:center;flex-wrap:wrap}"
    "#rehearsal .notice{padding:12px;background:#fff3d6;border-radius:10px;color:#815100;font-weight:bold;margin:10px 0}"
    "#rehearsal .stages{display:flex;gap:8px;overflow-x:auto;flex-wrap:wrap}"
    "#rehearsal .stage,#rehearsal button{padding:9px 13px;border:1px solid #ccd5e2;border-radius:9px;background:#fff;cursor:pointer;color:#172033}"
    "#rehearsal button:disabled{opacity:.55;cursor:not-allowed}"
    "#rehearsal .stage.active{background:#2458a6;color:#fff;border-color:#2458a6}"
    "#rehearsal .material{margin:14px 0;padding:16px;background:#f7f9fc;border:1px solid #dce4ef;border-radius:14px}"
    "#rehearsal .material h3{margin:0 0 8px;font-size:16px}"
    "#rehearsal .material ul{margin:8px 0;padding-left:22px}"
    "#rehearsal .material li{margin:5px 0;line-height:1.6}"
    "#rehearsal .material .empty{margin:8px 0;color:#6b7280}"
    "#rehearsal .image-gallery{display:flex;gap:12px;flex-wrap:wrap;margin-top:12px}"
    "#rehearsal .image-gallery figure{margin:0;max-width:min(100%,420px)}"
    "#rehearsal .image-gallery img{display:block;max-width:100%;max-height:320px;object-fit:contain;border:1px solid #dce4ef;border-radius:10px;background:#fff}"
    "#rehearsal .image-gallery figcaption{margin-top:5px;color:#526b46;font-size:13px}"
    "#rehearsal .audit-item{margin:8px 0;padding:10px 12px;background:#fff;border:1px solid #dce4ef;border-radius:10px;line-height:1.6}"
    "#rehearsal .audit-label{display:inline-block;margin-left:6px;padding:2px 7px;border-radius:999px;background:#fff1cf;color:#805400;font-size:12px}"
    "#rehearsal .courseware-viewer{margin:12px 0;padding:12px;background:#fff;border:1px solid #dce4ef;border-radius:12px}"
    "#rehearsal .courseware-viewer .courseware-meta{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:8px;color:#526b46;font-size:13px}"
    "#rehearsal .courseware-viewer .courseware-nav{display:flex;align-items:center;justify-content:center;gap:10px;margin-top:8px}"
    "#rehearsal .courseware-viewer .courseware-nav button{min-height:42px}"
    "#rehearsal .courseware-progress{margin:10px 0;padding:10px 14px;background:#eef3ff;border:1px solid #cbd8fb;border-radius:10px;color:#263b73}"
    "#rehearsal .courseware-progress.pending{background:#fff7e8;border-color:#f3d49a;color:#805400}"
    "#rehearsal .guidance{margin:14px 0;padding:16px;background:#fff;border:1px solid #dce4ef;border-radius:14px}"
    "#rehearsal .guidance h3{margin:0 0 6px;font-size:16px}"
    "#rehearsal .guidance .tier-cols{display:flex;gap:12px;flex-wrap:wrap;margin-top:10px}"
    "#rehearsal .guidance .tier-col{flex:1;min-width:230px;padding:12px;background:#f7f9fc;border:1px solid #dce4ef;border-radius:12px}"
    "#rehearsal .guidance .tier-col h4{margin:0 0 8px;color:#2458a6}"
    "#rehearsal .guidance textarea{display:block;width:100%;box-sizing:border-box;margin-top:8px;padding:9px 10px;border:1px solid #ccd5e2;border-radius:9px;line-height:1.5;resize:vertical}"
    "#rehearsal .guidance .guidance-actions{margin-top:12px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}"
    "#rehearsal .guidance #guidanceFeedback{color:#2f6b3a;font-size:13px}"
    "#rehearsal .chat article,#rehearsal .script{margin:10px 0;padding:14px;border-radius:10px;background:#f1f5fa}"
    "#rehearsal .chat .student{background:#eef3ff;border-left:4px solid #5874c8}"
    "#rehearsal .chat .teacher{background:#eaf5ee}"
    "#rehearsal .chat p{white-space:pre-wrap;margin:6px 0}"
    "#rehearsal .chat aside{color:#526b46;margin:6px 0;font-size:13px}"
    "#rehearsal .input{display:flex;gap:10px;align-items:center;flex-wrap:wrap;position:sticky;bottom:10px;box-shadow:0 4px 16px rgba(23,32,51,.08)}"
    "#rehearsal .input input[type=text],#rehearsal .input input:not([type]){flex:1;min-width:180px;padding:11px 12px;border:1px solid #ccd5e2;border-radius:9px}"
    "#rehearsal .script{background:#f5f1ff}"
    "#rehearsal #feedback{color:#815100;margin:8px 4px;min-height:20px;font-size:14px}"
    "@media(max-width:640px){#rehearsal .top{align-items:flex-start;flex-direction:column}}"
    "body.cy-rehearsal-embedded>header{display:none!important}"
    "body.cy-rehearsal-embedded #app{padding:8px!important;max-width:none!important}"
    "body.cy-rehearsal-embedded #rehearsal{max-width:none;margin:0}"
)


_JS = r"""
(function(){
var lessonMatch=String(window.location.pathname||'').match(/\/weekend\/rehearsal\/(\d+)(?:\/|$)/),lessonId=lessonMatch?parseInt(lessonMatch[1],10):0,embedded=/(?:^|[?&])embed=1(?:&|$)/.test(String(window.location.search||'')),token='',session=null,autoSpeak=true,audio=null,speechUtterance=null,browserSpeechAllowed=false,spokenCount=0,busy=false,speechSeq=0,recognition=null,interactionVersion=0,aiEgressApproved=__AI_EGRESS_APPROVED__;
if(embedded&&document.body)document.body.classList.add('cy-rehearsal-embedded');
var styleEl=document.createElement('style');styleEl.textContent=__CSS_JSON__;document.head.appendChild(styleEl);
var root=document.getElementById('app')||document.querySelector('main')||document.body;
root.innerHTML='<div id="rehearsal"><p id="feedback">正在准备模拟课堂…</p></div>';
function esc(v){return String(v==null?'':v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;')}
function getToken(){var keys=['v717Token','v6Token'],stores=[sessionStorage,localStorage],i,j,v='';for(i=0;i<stores.length&&!v;i++){for(j=0;j<keys.length&&!v;j++){try{v=stores[i].getItem(keys[j])||''}catch(e){}}}return v}
function req(path,method,data){var headers={Authorization:'Bearer '+token};if(data!==undefined)headers['Content-Type']='application/json';return fetch(path,{method:method||'GET',headers:headers,body:data===undefined?undefined:JSON.stringify(data),cache:'no-store'}).then(function(r){return r.json().catch(function(){return {}}).then(function(d){if(!r.ok)throw new Error(d.detail||'请求失败（'+r.status+'）');return d})})}
function stopSpeech(){speechSeq++;if(audio){audio.pause();audio=null}if(speechUtterance){var oldUtterance=speechUtterance;speechUtterance=null;oldUtterance.onend=null;oldUtterance.onerror=null;if(window.speechSynthesis&&window.speechSynthesis.cancel){try{window.speechSynthesis.cancel()}catch(e){}}}}
function stopRecognition(){interactionVersion++;if(recognition){var old=recognition;recognition=null;old.onresult=null;old.onerror=null;old.onend=null;try{old.abort()}catch(error){try{old.stop()}catch(stopError){}}}}
function voiceRequestIsCurrent(version,stageNo,studentRole){return version===interactionVersion&&!!session&&session.current_stage===stageNo&&session.student_role===studentRole&&!busy}
function speechRecognitionErrorMessage(code){var key=String(code||'unknown'),messages={aborted:'语音识别已取消，请再试一次。','audio-capture':'浏览器没有拿到麦克风声音；请检查麦克风连接和系统权限。','language-not-supported':'当前浏览器不支持普通话识别。',network:'浏览器联网语音服务连接失败；请检查网络后重新录音。','no-speech':'没有检测到语音；请检查麦克风音量后再试。','not-allowed':'浏览器或系统未允许麦克风/语音输入；请检查此网址的权限。','service-not-allowed':'当前浏览器语音识别服务不可用。','bad-grammar':'浏览器语音识别配置有误。',NotAllowedError:'浏览器或系统未允许麦克风/语音输入；请检查此网址的权限。',InvalidStateError:'浏览器语音识别状态异常；请刷新页面后重试。'};return (messages[key]||'语音识别发生错误；可直接输入文字回答。')+'（'+key+'）'}
function beginSpeechRecognition(SR,version,stageNo,studentRole,submitRecognizedText){if(!voiceRequestIsCurrent(version,stageNo,studentRole))return;var rec,recognized='',recognitionError='';try{rec=new SR()}catch(error){setFeedback(speechRecognitionErrorMessage(error&&error.name||'service-not-allowed'));return}recognition=rec;rec.lang='zh-CN';rec.interimResults=false;function isCurrent(){return recognition===rec&&voiceRequestIsCurrent(version,stageNo,studentRole)}rec.onresult=function(event){if(!isCurrent())return;var resultIndex;for(resultIndex=event.resultIndex;resultIndex<event.results.length;resultIndex++){if(event.results[resultIndex].isFinal)recognized+=event.results[resultIndex][0].transcript}};rec.onerror=function(event){if(!isCurrent())return;recognitionError=String(event&&event.error||'unknown');setFeedback(speechRecognitionErrorMessage(recognitionError))};rec.onend=function(){if(!isCurrent())return;recognition=null;if(recognized.trim()){document.getElementById('answer').value=recognized.trim();submitRecognizedText(recognized.trim())}else if(recognitionError){setFeedback(speechRecognitionErrorMessage(recognitionError))}else{setFeedback('没有识别到语音，请再说一次或直接输入。')}};try{rec.start();setFeedback('正在听，请说话；完成后会自动发送识别文字。')}catch(error){if(recognition===rec)recognition=null;setFeedback(speechRecognitionErrorMessage(error&&error.name||'service-not-allowed'))}}
function browserSpeak(text,requestSeq){if(requestSeq!==speechSeq)return;if(!browserSpeechAllowed){setFeedback('云端语音不可用，回复文字仍可查看；如需浏览器朗读，请先勾选浏览器朗读授权。');return}if(!window.speechSynthesis||!window.SpeechSynthesisUtterance){setFeedback('云端语音不可用，当前浏览器也不支持语音朗读；回复文字仍可查看。');return}try{var utterance=new window.SpeechSynthesisUtterance(text);utterance.lang='zh-CN';utterance.onend=function(){if(requestSeq!==speechSeq)return;speechUtterance=null;setFeedback('浏览器语音朗读完成。')};utterance.onerror=function(){if(requestSeq!==speechSeq)return;speechUtterance=null;setFeedback('浏览器语音朗读失败，回复文字仍可查看。')};speechUtterance=utterance;setFeedback('云端语音不可用，正在使用已授权的浏览器朗读。');window.speechSynthesis.speak(utterance)}catch(e){speechUtterance=null;setFeedback('浏览器语音朗读失败，回复文字仍可查看。')}}
function say(text,messageId){stopSpeech();var requestSeq=speechSeq;if(!aiEgressApproved){browserSpeak(text,requestSeq);return}fetch('/api/weekend/rehearsal/tts',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify({sessionId:session.session_id,messageId:messageId,text:text})}).then(function(r){if(requestSeq!==speechSeq)return;if((r.headers.get('content-type')||'').indexOf('audio/')===0)return r.blob().then(function(b){if(requestSeq!==speechSeq)return;audio=new Audio(URL.createObjectURL(b));var playback=audio.play();if(playback&&playback.catch)playback.catch(function(){browserSpeak(text,requestSeq)})});return r.json().then(function(d){if(requestSeq!==speechSeq)return;if(!r.ok)throw new Error(d.detail||'语音服务请求失败');browserSpeak(text,requestSeq)})}).catch(function(){browserSpeak(text,requestSeq)})}
function readMessage(message){stopSpeech();if(message.role==='student')say(message.text,message.id);else setFeedback('教师发言保留文字显示；只有模拟学生回复会发送给已配置的语音服务。')}
function arr(items){return (items||[]).map(function(x){return '<li>'+esc(x)+'</li>'}).join('')}
function roleOptions(value){var roles=[['basic','基础薄弱','概念卡壳，先暴露不会的第一步'],['standard','中等水平','能上手但易漏看条件'],['advanced','拔高进阶','会做并追问变式'],['engaged','能跟上课程','尝试回答并说明依据'],['misconception','有常见疑问','提出与课件内容相符的疑问'],['hesitant','表达比较犹豫','先说部分理解，等待教师追问']],html='';roles.forEach(function(r){html+='<option value="'+r[0]+'" '+(value===r[0]?'selected':'')+'>'+r[1]+' · '+r[2]+'</option>'});return html}
function roleLabel(value){var roles={basic:'基础薄弱',standard:'中等水平',advanced:'拔高进阶',engaged:'能跟上课程',misconception:'有常见疑问',hesitant:'表达比较犹豫'};return roles[value]||roles.engaged}
function selectedRole(){var el=document.getElementById('studentRole');return el?el.value:'engaged'}
function currentStage(){var stages=session.stages||[],i;for(i=0;i<stages.length;i++){if(+stages[i].no===+session.current_stage)return stages[i]}return {}}
function coursewareStatus(stage){var status=String(stage.courseware_review_status||'未配置课件'),items=stage.courseware_review_items||[],hasOld=false;if(!items.length)return '本环节无独立课件页';items.forEach(function(item){if(String(item.label||'').indexOf('旧审核版')>=0)hasOld=true});if(hasOld)return '已审版使用中 · 新稿待审';if(status==='已审核通过')return '课件已审核';if(status.indexOf('待审核')>=0)return '课件待审核';if(status.indexOf('核对')>=0)return '审核状态待核对';return '暂无课件'}
function stageStatus(stage){var status=String(stage.material_status||''),items=stage.courseware_review_items||[];if(!items.length)return String(stage.material||'').trim()?'按本课教案/练习互动':'缺少本环节材料';if(status.indexOf('待审核课件草稿')>=0)return '待审草稿 · 仅教师预演';return coursewareStatus(stage)}
function coursewarePageLabel(item){var page=Number(item.page);return item.page!=null&&!isNaN(page)?'第'+(page+1)+'页':'未编号课件页 '+(Number(item.page_index||0)+1)}
function reviewItems(stage){var items=stage.courseware_review_items||[];if(!items.length)return '<p class="empty">本环节没有独立课件页；模拟互动依据本环节教案和已审核练习。</p>';var options=items.map(function(item){var hasMaterial=!!(item.current_text||item.approved_text||item.draft_text||item.has_displayable_courseware),selected=Number(stage.selected_courseware_page)===Number(item.page_index);return '<option value="'+esc(item.page_index)+'" '+(selected?'selected ':'')+(!hasMaterial?'disabled':'')+'>'+esc(coursewarePageLabel(item)+' · '+item.label)+'</option>'}).join(''),html='<label for="coursewarePage">当前预演课件页</label><select id="coursewarePage">'+options+'</select><p>切换页后，模拟学生会只依据该页内容和图片重新回应；审核状态与来源分开显示。</p>';return html+items.map(function(item){var page=coursewarePageLabel(item),itemHtml='<div class="audit-item"><b>'+esc(page)+'</b><span class="audit-label">'+esc(item.label)+'</span>';if(item.current_text)itemHtml+='<p><b>当前教案来源：</b>'+esc(item.current_text)+'</p>';if(item.approved_text)itemHtml+='<p><b>已审核快照：</b>'+esc(item.approved_text)+'</p>';if(item.draft_text)itemHtml+='<p><b>待审新稿：</b>'+esc(item.draft_text)+'</p>';if(!item.current_text&&!item.approved_text&&!item.draft_text)itemHtml+='<p class="empty">这页没有可展示的文字内容，请对照完整课件页面核对。</p>';return itemHtml+'</div>'}).join('')}
function lessonMaterialReview(stage){var items=stage.lesson_material_review_items||[];if(!items.length)return '';return '<h4>作文课次素材确认</h4>'+items.map(function(item){var html='<div class="audit-item"><b>'+esc(item.role)+'</b><span class="audit-label">'+esc(item.label)+'</span>';if(item.text)html+='<p>'+esc(item.text)+'</p>';return html+'</div>'}).join('')}
function questionReview(){var q=currentStage().question_review||{},items=q.approved_questions||[],html='<p>本环节习题审核：已审核可用 '+esc(q.approved_count||0)+' 道 · 待审核 '+esc(q.pending_count||0)+' 道</p>';if(items.length)html+='<h4>本环节已审核题目（不给模拟学生展示答案）</h4><ul>'+items.map(function(item){var options=item.options||[],text=esc(item.stem)+(item.knowledge?' <small>· '+esc(item.knowledge)+'</small>':'');if(options.length)text+='<ol>'+options.map(function(option){return '<li>'+esc(option)+'</li>'}).join('')+'</ol>';return '<li>'+text+'</li>'}).join('')+'</ul>';return html}
function stageMaterial(){var stage=currentStage(),lines=String(stage.material||'').split('；').filter(function(x){return x.trim()}),review=stage.question_review||{},images=session.current_stage_images||[],selected=null,items=stage.courseware_review_items||[];items.forEach(function(item){if(Number(item.page_index)===Number(stage.selected_courseware_page))selected=item});var status=selected?coursewarePageLabel(selected)+' · '+selected.label:(stage.material_status||'材料待核对'),reviewStatus=items.length?(stage.courseware_review_status||'审核状态待核对'):'本环节无独立课件页',html='<section class="material"><h3>'+esc(stage.name||'当前环节')+' · '+esc(status)+'</h3>';html+=lines.length?'<ul>'+arr(lines)+'</ul>':'<p class="empty">本环节缺少可供模拟的教案、课件或已审核练习，互动已暂停。</p>';if(images.length){html+='<h4>当前页图片素材（最多展示两张）</h4><div class="image-gallery">'+images.map(function(im){return '<figure><img src="'+esc(im.data_url)+'" alt="'+esc(im.alt||im.label||'本课图片')+'"><figcaption>'+esc(im.label||im.alt||'本课图片')+'</figcaption></figure>'}).join('')+'</div>'}html+='<h4>本环节课件审核</h4><p><b>'+esc(reviewStatus)+'</b></p>'+reviewItems(stage)+lessonMaterialReview(stage);if((review.approved_count||0)||(review.pending_count||0))html+='<h4>本环节习题审核</h4>'+questionReview();return html+'</section>'}
function startScreen(){root.innerHTML='<div id="rehearsal"><section class="material"><h2>开始周末课模拟备课</h2><p>教师扮演教师，网站 AI 扮演模拟学生。课件和练习会标出审核状态；待审材料只供教师预演。</p><p class="empty">模拟按本课现有课件逐页推进；没有独立课件页的环节，按本环节教案和已审核练习互动。每张现有课件页都完成师生对话后，才能生成报告。</p><label for="studentRole">选择模拟学生角色</label><select id="studentRole">'+roleOptions('engaged')+'</select><button id="start">开始本课演练</button></section><p id="feedback" aria-live="polite"></p></div>';document.getElementById('start').onclick=function(){start()}}
function setFeedback(msg){var el=document.getElementById('feedback');if(el)el.textContent=msg||''}
function requestRole(role){if(busy)return;stopRecognition();stopSpeech();busy=true;setFeedback('正在切换模拟学生角色…');req('/api/weekend/rehearsal/'+session.session_id+'/role','POST',{role:role}).then(function(s){busy=false;session=s;paint()}).catch(function(e){busy=false;setFeedback(e.message);paint()})}
function switchRole(role){if(selectedRole()===role){setFeedback('当前已是「'+roleLabel(role)+'」角色。');return}var sel=document.getElementById('studentRole');if(sel)sel.value=role;requestRole(role)}
function guidanceText(tier){var g=(currentStage().guidance||{})[tier]||{},steps=(g.steps||[]).map(function(s,i){return String(i+1)+'. '+s}).join('\n');return '卡点：'+String(g.stuck||'')+'\n分步引导：\n'+(steps||'（暂无，可自行补充）')}
function renderGuidance(){var panel=document.getElementById('guidancePanel');if(!panel)return;var stage=currentStage(),g=stage.guidance||null;if(!g||!g.basic||!g.standard||!g.advanced){panel.innerHTML='<h3>三档分层引导锦囊</h3><p class="empty">本环节暂无可用的分层引导草稿。</p>';return}panel.innerHTML='<h3>三档分层引导锦囊</h3><p class="muted">按基础 / 中等 / 拔高三档同屏对照本环节卡点与分步引导，可直接修改后保存，正式开课时在控制台按环节查看。</p><div class="tier-cols"></div><div class="guidance-actions"><button id="saveGuidance" class="primary">保存为本环节引导锦囊</button><span id="guidanceFeedback"></span></div>';var cols=panel.querySelector('.tier-cols');['basic','standard','advanced'].forEach(function(tier){var t=g[tier]||{};var col=el('div',{class:'tier-col'});col.appendChild(el('h4',{text:tier==='basic'?'基础薄弱':tier==='standard'?'中等水平':'拔高进阶'}));col.appendChild(el('button',{type:'button',class:'tier-rehearse',text:'以此角色演练',onclick:function(){switchRole(tier)}}));col.appendChild(el('textarea',{rows:8,'data-tier':tier,text:guidanceText(tier)}));cols.appendChild(col)});document.getElementById('saveGuidance').onclick=function(){saveGuidance()}}
function saveGuidance(){var areas=document.querySelectorAll('#guidancePanel textarea[data-tier]'),payload={stageNo:Number(currentStage().no)||1};Array.prototype.forEach.call(areas,function(ta){payload[ta.getAttribute('data-tier')]=String(ta.value||'').trim()});if(!payload.basic&&!payload.standard&&!payload.advanced){setFeedback('锦囊内容为空，请先填写或使用自动生成的分步引导。');return}setFeedback('正在保存本环节引导锦囊…');req('/api/weekend/rehearsal/lesson/'+lessonId+'/notes','PUT',payload).then(function(d){var fb=document.getElementById('guidanceFeedback');if(fb)fb.textContent='已保存，可在正式开课控制台查看。';setFeedback('已保存本环节引导锦囊。')}).catch(function(e){setFeedback(e.message)})}
function paint(){var stages=session.stages||[],messages=session.messages||[],notice=aiEgressApproved?'已授权将课件、教师输入和对话发给当前配置的 AI；模拟学生回复优先使用配置语音，失败时按浏览器朗读授权回退。':'尚未授权外发，模拟互动会被拦截。',html='<section class="top"><div><div class="notice">'+esc(notice)+'</div><h2 style="margin:6px 0">'+esc(session.lesson_title)+'</h2><span>'+esc(session.grade)+'年级 · '+esc(session.subject)+' · 教师备课模拟</span></div><div><b>你是教师，AI 是模拟学生</b> <button id="finish">结束演练并生成报告</button></div></section><section class="material"><label for="studentRole">模拟学生角色</label><select id="studentRole">'+roleOptions(session.student_role)+'</select><p>切换角色会让新角色结合当前课次和环节材料重新回应。</p></section><nav class="stages">';
stages.forEach(function(s){html+='<button class="stage '+(session.current_stage===s.no?'active':'')+'" data-stage="'+s.no+'">'+s.no+'. '+esc(s.name)+'<br><small>'+esc(stageStatus(s))+'</small></button>'});
html+='</nav>'+stageMaterial()+'<section class="guidance" id="guidancePanel"></section><section class="chat" id="chat"></section><p id="feedback"></p><section class="input"><label><input type="checkbox" id="auto" checked>自动播报</label><button id="voice">🎙️ 说话并自动发送</button><input id="answer" placeholder="输入你要对模拟学生说的话，回车发送"><button id="send">发送</button></section><section id="report"></section>';
document.getElementById('rehearsal').innerHTML=html;
attachCoursewareRehearsalUi();
renderGuidance();
var voiceNote=document.createElement('small');voiceNote.textContent='语音识别由浏览器语音服务处理；在 Edge 中录音会交给 Azure 语音服务。每段录音前需单独勾选授权，识别文本会发给网站 AI。识别失败会显示浏览器返回的故障类别，也可直接输入文字。云端语音失败时默认保留回复文字；另行授权后才回退到浏览器朗读。';voiceNote.style.flexBasis='100%';document.querySelector('.input').appendChild(voiceNote);var voiceConsent=document.createElement('label');voiceConsent.style.flexBasis='100%';voiceConsent.innerHTML='<input type="checkbox" id="browserVoiceConsent"> 我允许浏览器语音服务处理本次录音';document.querySelector('.input').appendChild(voiceConsent);voiceConsent.querySelector('input').onchange=function(){if(!this.checked){stopRecognition();setFeedback('录音处理授权已取消，语音识别已停止。')}};var browserSpeechConsent=document.createElement('label');browserSpeechConsent.style.flexBasis='100%';browserSpeechConsent.innerHTML='<input type="checkbox" id="browserSpeechConsent"> 我允许浏览器语音服务处理模拟学生回复文字';document.querySelector('.input').appendChild(browserSpeechConsent);browserSpeechConsent.querySelector('input').checked=browserSpeechAllowed;browserSpeechConsent.querySelector('input').onchange=function(){browserSpeechAllowed=this.checked;if(!browserSpeechAllowed&&speechUtterance)stopSpeech()};
var chat=document.getElementById('chat'),last=null;messages.forEach(function(m){var pageSuffix='';if(m.courseware_page!=null){var messageStage=(session.stages||[]).filter(function(item){return Number(item.no)===Number(m.stage)})[0],messagePage=null;(messageStage&&messageStage.courseware_review_items||[]).forEach(function(item){if(Number(item.page_index)===Number(m.courseware_page))messagePage=item});if(messagePage)pageSuffix=' · '+coursewarePageLabel(messagePage)}if(m.courseware_slide!=null)pageSuffix+=' · 幻灯片第'+(Number(m.courseware_slide)+1)+'页';var speaker=m.role==='student'?'模拟学生（'+esc(roleLabel(m.profile||session.student_role))+pageSuffix+'）':'老师'+esc(pageSuffix),read=m.role==='student'?'<button class="read" data-message="'+esc(m.id||'')+'">使用配置语音朗读</button>':'';chat.innerHTML+='<article class="'+esc(m.role)+'"><b>'+speaker+'</b><p>'+esc(m.text)+'</p>'+read+'</article>';if(m.role==='student')last=m});
if(session.report){var r=session.report;document.getElementById('report').innerHTML='<h2>备课演练诊断报告</h2><p>综合 '+esc(r.overallScore)+'　准确度：模拟课堂不作为真实学生准确率　清晰 '+esc(r.clarityScore)+'　节奏 '+esc(r.pacingScore)+'</p><h3>亮点</h3><ul>'+arr(r.strengths)+'</ul><h3>改进点</h3><ul>'+arr(r.improvements)+'</ul><h3>课堂引导示范</h3>'+(r.sampleScripts||[]).map(function(x){return '<article class="script"><b>'+esc(x.situation)+'</b><p>'+esc(x.script)+'</p></article>'}).join('')+'<button id="again">换个角色再练一次</button>'}
var canInteract=!!String(currentStage().material||'').trim()&&!root.querySelector('.courseware-canvas .notice.error');document.getElementById('answer').disabled=!canInteract;document.getElementById('send').disabled=!canInteract;document.getElementById('voice').disabled=!canInteract;if(!canInteract)setFeedback(root.querySelector('.courseware-canvas .notice.error')?'当前课件未能正常显示，模拟互动已暂停。请先修复或重新审核这页课件。':'本环节缺少可供模拟的真实材料，互动已暂停；请核对本课教案或已审核练习。');
document.getElementById('auto').checked=autoSpeak;document.getElementById('auto').onchange=function(){autoSpeak=this.checked};
Array.prototype.forEach.call(document.querySelectorAll('.stage'),function(b){b.onclick=function(){if(busy)return;stopRecognition();stopSpeech();busy=true;setFeedback('正在切换阶段…');req('/api/weekend/rehearsal/'+session.session_id+'/stage','POST',{stage:+b.getAttribute('data-stage')}).then(function(s){busy=false;session=s;paint()}).catch(function(e){busy=false;setFeedback(e.message)})}});
var coursewarePage=document.getElementById('coursewarePage');if(coursewarePage)coursewarePage.onchange=function(){if(busy)return;stopRecognition();stopSpeech();busy=true;setFeedback('正在切换课件页并读取本页内容…');req('/api/weekend/rehearsal/'+session.session_id+'/courseware-page','POST',{pageIndex:+this.value}).then(function(s){busy=false;session=s;paint()}).catch(function(e){busy=false;setFeedback(e.message);paint()})};
Array.prototype.forEach.call(document.querySelectorAll('.read'),function(b){b.onclick=function(){var message=messages.filter(function(item){return item.id===b.getAttribute('data-message')})[0];if(message)readMessage(message)}});
if(last&&autoSpeak&&messages.length>spokenCount){spokenCount=messages.length;say(last.text,last.id)}else{spokenCount=messages.length}
document.getElementById('studentRole').onchange=function(){requestRole(this.value)};
document.getElementById('finish').onclick=function(){if(busy)return;stopRecognition();stopSpeech();busy=true;setFeedback('正在生成备课演练诊断报告…');req('/api/weekend/rehearsal/'+session.session_id+'/finish','POST',{}).then(function(s){busy=false;session=s;paint()}).catch(function(e){busy=false;setFeedback(e.message)})};
function send(text){stopRecognition();stopSpeech();var input=document.getElementById('answer');text=String(text==null?input.value:text).trim();if(!text||busy)return;busy=true;setFeedback('模拟学生正在结合本环节材料回应…');req('/api/weekend/rehearsal/'+session.session_id+'/reply','POST',{text:text}).then(function(d){busy=false;session=d.session;paint()}).catch(function(e){busy=false;setFeedback(e.message)})}
document.getElementById('send').onclick=function(){send()};document.getElementById('answer').onkeydown=function(e){if(e.keyCode===13){e.preventDefault();send()}};
document.getElementById('voice').onclick=function(){if(busy){setFeedback('请等当前操作完成后再开始语音输入。');return}if(recognition){setFeedback('正在聆听，请说完并等待自动发送；不要重复点击语音按钮。');return}var consent=document.getElementById('browserVoiceConsent');if(!consent||!consent.checked){setFeedback('浏览器语音服务可能会处理录音；请先勾选授权，或直接输入文字回答。');return}var SR=window.SpeechRecognition||window.webkitSpeechRecognition;if(!SR){setFeedback('此浏览器暂不支持语音识别，请直接输入文字回答。');document.getElementById('answer').focus();return}stopSpeech();var version=interactionVersion,stageNo=session.current_stage,studentRole=session.student_role;beginSpeechRecognition(SR,version,stageNo,studentRole,send)};
var again=document.getElementById('again');if(again)again.onclick=function(){stopSpeech();start()}
}
function start(){if(busy)return;stopSpeech();busy=true;spokenCount=0;setFeedback('正在读取本课材料并启动模拟学生…');req('/api/weekend/rehearsal/start','POST',{lessonId:lessonId,studentRole:selectedRole()}).then(function(s){busy=false;session=s;paint()}).catch(function(e){busy=false;setFeedback(e.message)})}
function changeCoursewarePage(pageIndex,slideIndex){if(busy)return;stopRecognition();stopSpeech();busy=true;setFeedback('正在同步课件画面并请模拟学生针对这一页提问…');req('/api/weekend/rehearsal/'+session.session_id+'/courseware-page','POST',{pageIndex:pageIndex,slideIndex:slideIndex}).then(function(s){busy=false;session=s;paint()}).catch(function(e){busy=false;setFeedback(e.message);paint()})}
function attachCoursewareRehearsalUi(){
var current=session.current_courseware,panels=root.querySelectorAll('#rehearsal .material'),panel=null,heading=null;
Array.prototype.forEach.call(panels,function(candidate){var h=candidate.querySelector('h3');if(h&&currentStage().name&&h.textContent.indexOf(currentStage().name+' ·')===0){panel=candidate;heading=h}});
if(panel&&heading&&!panel.querySelector('[data-rehearsal-courseware-viewer]')){
var viewer=el('div',{class:'courseware-viewer','data-rehearsal-courseware-viewer':'1'}),meta=el('div',{class:'courseware-meta'}),canvas=el('div',{class:'courseware-canvas'});
meta.appendChild(el('b',{text:current?('正在模拟：'+current.kindLabel+' · '+current.review_label):'当前环节课件'}));
if(current&&current.page!=null)meta.appendChild(el('span',{text:'课件原页 '+(Number(current.page)+1)}));
viewer.appendChild(meta);
if(current){cwRender(canvas,{kind:current.kind,params:current.params,kindLabel:current.kindLabel},current.view||{},false,false)}else canvas.appendChild(el('p',{class:'empty',text:'本环节没有独立课件页，模拟互动依据本环节教案和已审核练习。'}));
viewer.appendChild(canvas);
if(current&&current.kind==='slide'&&Number(current.slide_count)>1){
var nav=el('div',{class:'courseware-nav'}),slideIndex=Number(current.slide_index||0),slideTotal=Number(current.slide_count);
nav.appendChild(el('button',{type:'button',text:'‹ 上一页',disabled:slideIndex<=0,onclick:function(){changeCoursewarePage(Number(current.page_index),slideIndex-1)}}));
nav.appendChild(el('span',{text:'课件第 '+(slideIndex+1)+' / '+slideTotal+' 页'}));
nav.appendChild(el('button',{type:'button',text:'下一页 ›',disabled:slideIndex>=slideTotal-1,onclick:function(){changeCoursewarePage(Number(current.page_index),slideIndex+1)}}));
viewer.appendChild(nav)}
panel.insertBefore(viewer,heading.nextSibling);
var duplicateImages=panel.querySelector('.image-gallery');if(duplicateImages)duplicateImages.parentNode.removeChild(duplicateImages)}
var stageNav=root.querySelector('#rehearsal .stages');
if(stageNav&&!stageNav.parentNode.querySelector('[data-courseware-progress]')){
var progress=session.courseware_progress||{completed:0,total:0,remaining:[]},progressBox=el('div',{class:'courseware-progress','data-courseware-progress':'1'}),complete=Number(progress.total)>0&&Number(progress.completed)>=Number(progress.total);
progressBox.className='courseware-progress'+(complete?'':' pending');
progressBox.textContent='课件互动进度：'+Number(progress.completed||0)+' / '+Number(progress.total||0)+' 页已完成师生对话。';
if(!complete){var remaining=(progress.remaining||[]).slice(0,3).map(function(item){return item.stage_name+' · '+item.page_label});progressBox.textContent+=' 尚未完成：'+remaining.join('；')+(progress.remaining&&progress.remaining.length>3?'等':'')}
stageNav.parentNode.insertBefore(progressBox,stageNav.nextSibling);
var finishButton=root.querySelector('#finish');if(finishButton){finishButton.disabled=!complete;finishButton.title=complete?'所有课件页已完成互动':'逐页查看课件并完成一轮师生对话后才能结束模拟'}}
}
(typeof obtainToken==='function'?obtainToken():Promise.resolve(getToken())).then(function(t){token=t||getToken();if(typeof TOKEN!=='undefined')TOKEN=token;if(token)startScreen();else setFeedback('请先在教师端登录后再打开此页面。')});
})();
"""


def rehearsal_page_html(lesson_id: int, ai_egress_approved: bool = False) -> str:
    js = (
        _JS.replace("__CSS_JSON__", json.dumps(_CSS, ensure_ascii=False))
        .replace("__AI_EGRESS_APPROVED__", json.dumps(ai_egress_approved))
    )
    page = _page("AI 模拟课堂语音演练", js + COURSEWARE_JS, True, ("/v1/weekend-plan", "返回备课"))
    notice = (
        "周末课备课模拟 · 教师练流程和课件内容，网站 AI 扮演模拟学生；课程内容和对话会发送至已配置的 AI 服务，语音由当前浏览器识别"
        if ai_egress_approved
        else "周末课备课模拟 · 教师练流程和课件内容，网站 AI 扮演模拟学生；当前未获外部调用授权，互动会被安全门禁拦截"
    )
    return page.replace("备选辅助演练 · 不影响正式开课", notice)


__all__ = ["rehearsal_page_html"]
