"""Optional teacher rehearsal page for weekend lessons."""

from __future__ import annotations

import json

from changying.web.weekend_pages import _page


_CSS = (
    "#rehearsal{max-width:1000px;margin:0 auto}"
    "#rehearsal .top,#rehearsal .stages,#rehearsal .chat,#rehearsal .input,#rehearsal #report{"
    "margin:14px 0;padding:16px;background:#fff;border:1px solid #e3e8f0;border-radius:14px}"
    "#rehearsal .top{display:flex;justify-content:space-between;gap:14px;align-items:center;flex-wrap:wrap}"
    "#rehearsal .notice,#rehearsal .mock{padding:12px;background:#fff3d6;border-radius:10px;color:#815100;font-weight:bold;margin:10px 0}"
    "#rehearsal .stages{display:flex;gap:8px;overflow-x:auto;flex-wrap:wrap}"
    "#rehearsal .stage,#rehearsal button{padding:9px 13px;border:1px solid #ccd5e2;border-radius:9px;background:#fff;cursor:pointer;color:#172033}"
    "#rehearsal .stage.active{background:#2458a6;color:#fff;border-color:#2458a6}"
    "#rehearsal .material{margin:14px 0;padding:16px;background:#f7f9fc;border:1px solid #dce4ef;border-radius:14px}"
    "#rehearsal .material h3{margin:0 0 8px;font-size:16px}"
    "#rehearsal .material ul{margin:8px 0;padding-left:22px}"
    "#rehearsal .material li{margin:5px 0;line-height:1.6}"
    "#rehearsal .material .empty{margin:8px 0;color:#6b7280}"
    "#rehearsal .chat article,#rehearsal .script{margin:10px 0;padding:14px;border-radius:10px;background:#f1f5fa}"
    "#rehearsal .chat .teacher{background:#eaf5ee}"
    "#rehearsal .chat p{white-space:pre-wrap;margin:6px 0}"
    "#rehearsal .chat aside{color:#526b46;margin:6px 0;font-size:13px}"
    "#rehearsal .input{display:flex;gap:10px;align-items:center;flex-wrap:wrap;position:sticky;bottom:10px;box-shadow:0 4px 16px rgba(23,32,51,.08)}"
    "#rehearsal .input input[type=text],#rehearsal .input input:not([type]){flex:1;min-width:180px;padding:11px 12px;border:1px solid #ccd5e2;border-radius:9px}"
    "#rehearsal .script{background:#f5f1ff}"
    "#rehearsal #feedback{color:#815100;margin:8px 4px;min-height:20px;font-size:14px}"
    "@media(max-width:640px){#rehearsal .top{align-items:flex-start;flex-direction:column}}"
)


_JS = r"""
(function(){
var lessonId=__LESSON_ID__,token='',session=null,autoSpeak=true,audio=null,spokenCount=0,busy=false,speechSeq=0,aiEgressApproved=__AI_EGRESS_APPROVED__;
var styleEl=document.createElement('style');styleEl.textContent=__CSS_JSON__;document.head.appendChild(styleEl);
var root=document.getElementById('app')||document.querySelector('main')||document.body;
root.innerHTML='<div id="rehearsal"><p id="feedback">正在准备模拟课堂…</p></div>';
function esc(v){return String(v==null?'':v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;')}
function getToken(){var keys=['v717Token','v6Token'],stores=[sessionStorage,localStorage],i,j,v='';for(i=0;i<stores.length&&!v;i++){for(j=0;j<keys.length&&!v;j++){try{v=stores[i].getItem(keys[j])||''}catch(e){}}}return v}
function req(path,method,data){var headers={Authorization:'Bearer '+token};if(data!==undefined)headers['Content-Type']='application/json';return fetch(path,{method:method||'GET',headers:headers,body:data===undefined?undefined:JSON.stringify(data),cache:'no-store'}).then(function(r){return r.json().catch(function(){return {}}).then(function(d){if(!r.ok)throw new Error(d.detail||'请求失败（'+r.status+'）');return d})})}
function stopSpeech(){if(audio){audio.pause();audio=null}speechSeq++;if(window.speechSynthesis)window.speechSynthesis.cancel()}
function say(text){stopSpeech();var requestSeq=speechSeq;if(!aiEgressApproved){browserSay(text);return}fetch('/api/weekend/rehearsal/tts',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify({text:text})}).then(function(r){if(requestSeq!==speechSeq)return;if((r.headers.get('content-type')||'').indexOf('audio/')===0)return r.blob().then(function(b){if(requestSeq!==speechSeq)return;audio=new Audio(URL.createObjectURL(b));audio.play()});return r.json().then(function(d){if(requestSeq===speechSeq&&d.fallback==='browser_speech')browserSay(text)})}).catch(function(){if(requestSeq===speechSeq)browserSay(text)})}
function browserSay(text){if(window.speechSynthesis&&window.SpeechSynthesisUtterance){var u=new SpeechSynthesisUtterance(text);u.lang='zh-CN';window.speechSynthesis.speak(u)}}
function arr(items){return (items||[]).map(function(x){return '<li>'+esc(x)+'</li>'}).join('')}
function stageMaterial(){var stages=session.stages||[],stage=null,i,lines,label;for(i=0;i<stages.length;i++){if(+stages[i].no===+session.current_stage){stage=stages[i];break}}stage=stage||{};lines=String(stage.material||'').split('；').filter(function(x){return x.trim()});label=stage.has_approved_courseware?'本环节已审核课件':'本环节备课材料';return '<section class="material"><h3>'+esc(stage.name||'当前环节')+' · '+label+'</h3>'+(lines.length?'<ul>'+arr(lines)+'</ul>':'<p class="empty">'+(stage.has_approved_courseware?'已审核课件暂无可展示的文字，请对照课件页面核对。':'本环节暂无可展示的备课材料。')+'</p>')+'</section>'}
function setFeedback(msg){var el=document.getElementById('feedback');if(el)el.textContent=msg||''}
function paint(){var stages=session.stages||[],messages=session.messages||[],notice=aiEgressApproved?'网站课堂 AI 已获外部调用授权；课程材料和对话会发送至已配置的 AI 服务。':'网站课堂 AI 当前未获外部调用授权；开始互动会被安全门禁拦截。',html='<section class="top"><div><div class="notice">'+esc(notice)+'</div><h2 style="margin:6px 0">'+esc(session.lesson_title)+'</h2><span>'+esc(session.grade)+'年级 · '+esc(session.subject)+'</span></div><div><span>网站内置课堂 AI · 语音互动</span> <button id="finish">结束演练并生成报告</button></div></section><nav class="stages">';
stages.forEach(function(s){html+='<button class="stage '+(session.current_stage===s.no?'active':'')+'" data-stage="'+s.no+'">'+s.no+'. '+esc(s.name)+'</button>'});
html+='</nav>'+stageMaterial()+'<section id="mock"></section><section class="chat" id="chat"></section><p id="feedback"></p><section class="input"><label><input type="checkbox" id="auto" checked>自动播报</label><button id="voice">🎙️ 说话并自动发送</button><input id="answer" placeholder="输入课堂回答，回车发送"><button id="send">发送回答</button></section><section id="report"></section>';
document.getElementById('rehearsal').innerHTML=html;
var voiceNote=document.createElement('small');voiceNote.textContent='语音识别由当前浏览器提供；识别文本会发送给网站课堂 AI，录音处理方式取决于浏览器的语音服务。';voiceNote.style.flexBasis='100%';document.querySelector('.input').appendChild(voiceNote);
var chat=document.getElementById('chat'),last=null;messages.forEach(function(m){var speaker=m.role==='student'?'课堂 AI':'老师';chat.innerHTML+='<article class="'+esc(m.role)+'"><b>'+speaker+'</b><p>'+esc(m.text)+'</p>'+(m.coachHint?'<aside>教练微提示：'+esc(m.coachHint)+'</aside>':'')+'<button class="read" data-text="'+esc(m.text)+'">朗读</button></article>';if(m.role==='student')last=m});
var submission=last&&last.mockSubmission; if(!submission){(session.mock_submissions||[]).some(function(item){if(item.stage===session.current_stage){submission=item;return true}return false})}
if(submission){var a=(submission.answers||[])[0]||{};document.getElementById('mock').innerHTML='<article class="mock"><b>课堂 AI 练习作答（未判分）</b><p>'+esc(a.question)+'</p><p>课堂 AI 作答：'+esc(a.answer)+'</p><p>模拟作答反馈（未判分）：'+esc(a.likelyError)+'</p></article>'}
if(session.report){var r=session.report;document.getElementById('report').innerHTML='<h2>备课演练诊断报告</h2><p>综合 '+esc(r.overallScore)+'　准确 '+(r.accuracyScore==null?'未核验':esc(r.accuracyScore))+'　清晰 '+esc(r.clarityScore)+'　节奏 '+esc(r.pacingScore)+'</p><h3>亮点</h3><ul>'+arr(r.strengths)+'</ul><h3>改进点</h3><ul>'+arr(r.improvements)+'</ul><h3>名师示范话术</h3>'+(r.sampleScripts||[]).map(function(x){return '<article class="script"><b>'+esc(x.situation)+'</b><p>'+esc(x.script)+'</p></article>'}).join('')+'<button id="again">再练一次</button>'}
document.getElementById('auto').checked=autoSpeak;document.getElementById('auto').onchange=function(){autoSpeak=this.checked};
Array.prototype.forEach.call(document.querySelectorAll('.stage'),function(b){b.onclick=function(){if(busy)return;stopSpeech();busy=true;setFeedback('正在切换阶段…');req('/api/weekend/rehearsal/'+session.session_id+'/stage','POST',{stage:+b.getAttribute('data-stage')}).then(function(s){busy=false;session=s;paint()}).catch(function(e){busy=false;setFeedback(e.message)})}});
Array.prototype.forEach.call(document.querySelectorAll('.read'),function(b){b.onclick=function(){say(b.getAttribute('data-text'))}});
if(last&&autoSpeak&&messages.length>spokenCount){spokenCount=messages.length;say(last.text)}else{spokenCount=messages.length}
document.getElementById('finish').onclick=function(){if(busy)return;stopSpeech();busy=true;setFeedback('正在生成备课演练诊断报告…');req('/api/weekend/rehearsal/'+session.session_id+'/finish','POST',{}).then(function(s){busy=false;session=s;paint()}).catch(function(e){busy=false;setFeedback(e.message)})};
function send(){stopSpeech();var input=document.getElementById('answer'),text=input.value.trim();if(!text||busy)return;busy=true;setFeedback('网站课堂 AI 正在结合本环节内容回复…');req('/api/weekend/rehearsal/'+session.session_id+'/reply','POST',{text:text}).then(function(d){busy=false;session=d.session;var m=session.messages[session.messages.length-1];m.coachHint=d.coachHint;paint()}).catch(function(e){busy=false;setFeedback(e.message)})}
document.getElementById('send').onclick=send;document.getElementById('answer').onkeydown=function(e){if(e.keyCode===13){e.preventDefault();send()}};
document.getElementById('voice').onclick=function(){var SR=window.SpeechRecognition||window.webkitSpeechRecognition;if(!SR){setFeedback('此浏览器暂不支持语音识别，请直接输入文字回答。');document.getElementById('answer').focus();return}var rec=new SR(),recognized='',recognitionFailed=false;rec.lang='zh-CN';rec.interimResults=false;rec.onresult=function(e){var i;for(i=e.resultIndex;i<e.results.length;i++){if(e.results[i].isFinal)recognized+=e.results[i][0].transcript}};rec.onerror=function(){recognitionFailed=true;setFeedback('语音识别未成功，请直接输入文字回答。')};rec.onend=function(){if(recognitionFailed)return;if(recognized.trim()){document.getElementById('answer').value=recognized.trim();send()}else{setFeedback('没有识别到语音，请再说一次或直接输入。')}};try{rec.start();setFeedback('正在听，请开始说话。')}catch(e){setFeedback('语音输入暂不可用，请直接输入文字回答。')}};
var again=document.getElementById('again');if(again)again.onclick=function(){stopSpeech();start()}
}
function start(){if(busy)return;stopSpeech();busy=true;spokenCount=0;setFeedback('正在连接网站内置课堂 AI…');req('/api/weekend/rehearsal/start','POST',{lessonId:lessonId}).then(function(s){busy=false;session=s;paint()}).catch(function(e){busy=false;setFeedback(e.message)})}
(typeof obtainToken==='function'?obtainToken():Promise.resolve(getToken())).then(function(t){token=t||getToken();if(typeof TOKEN!=='undefined')TOKEN=token;if(token)start();else setFeedback('请先在教师端登录后再打开此页面。')});
})();
"""


def rehearsal_page_html(lesson_id: int, ai_egress_approved: bool = False) -> str:
    js = (
        _JS.replace("__LESSON_ID__", str(int(lesson_id)))
        .replace("__CSS_JSON__", json.dumps(_CSS, ensure_ascii=False))
        .replace("__AI_EGRESS_APPROVED__", json.dumps(ai_egress_approved))
    )
    page = _page("AI 模拟课堂语音演练", js, True, ("/v1/weekend-plan", "返回备课"))
    notice = (
        "网站内置课堂 AI · 按课程材料和教学环节进行语音互动；课程内容和对话会发送至已配置的 AI 服务，语音由当前浏览器识别"
        if ai_egress_approved
        else "网站内置课堂 AI · 当前未获外部调用授权，互动会被安全门禁拦截；语音识别由当前浏览器提供"
    )
    return page.replace("备选辅助演练 · 不影响正式开课", notice)


__all__ = ["rehearsal_page_html"]
