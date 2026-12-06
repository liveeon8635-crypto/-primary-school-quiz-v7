"""Standalone mobile classroom remote page."""

from __future__ import annotations

import json


def remote_page_html(room_id: str) -> str:
    room = json.dumps(room_id)
    return """<!doctype html><html lang="zh-CN"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<meta charset="utf-8"><title>课堂遥控器</title><style>
*{box-sizing:border-box}body{margin:0;background:#f2f5fa;color:#172238;font:16px Arial,sans-serif}#offline{display:none;background:#bd2525;color:#fff;padding:12px;text-align:center;position:sticky;top:0}
header{padding:16px;background:#243b63;color:white}h1{font-size:20px;margin:0 0 8px}.stage{opacity:.85}main{padding:14px}.cue{background:white;border-radius:16px;padding:16px;margin-bottom:10px;box-shadow:0 2px 10px #17223814}.script{font-size:22px;line-height:1.55}.pit{color:#a94b00;background:#fff1db;padding:12px;border-radius:10px}.question{color:#155ab5;background:#e9f3ff;padding:12px;border-radius:10px;margin-top:10px}
.bar{height:7px;background:#dce4ef;border-radius:8px;margin-top:12px}.bar i{display:block;height:100%;background:#31a779;width:0;border-radius:8px}.nav{display:flex;gap:10px;margin:12px 0}.nav button{flex:1;height:58px;font-size:18px;background:#315ca8;color:white;border:0;border-radius:14px}.tools{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.tools button,.rescue button{border:0;border-radius:12px;padding:12px 5px;background:#fff;box-shadow:0 1px 5px #0002;font-size:14px}.rescue{margin-top:14px}.rescue button{background:#e9edf6}.rescue input{width:100%;padding:12px;border:1px solid #ccd4e0;border-radius:10px;margin:8px 0}.result{white-space:pre-wrap;background:#fff;border-radius:12px;padding:12px;margin-top:8px}
</style><div id="offline">连接中断，正在重连…</div><header><h1 id="title">课堂遥控器</h1><div class="stage" id="stage">正在连接…</div><div class="bar"><i id="progress"></i></div></header><main>
<section class="cue"><div class="script" id="script">等待课堂内容…</div><p class="pit" id="pit"></p><div class="question" id="question"></div></section>
<div class="nav"><button onclick="send('prev_page')">⬅️ 上一页</button><button onclick="send('next_page')">➡️ 下一页</button></div>
<div class="tools"><button onclick="send('random_call')">🎲 随机点名</button><button onclick="send('countdown',{seconds:60})">⏱️ 1分钟倒计时</button><button onclick="send('sound_effect',{effect:'applause'})">👏 掌声</button><button onclick="send('sound_effect',{effect:'correct'})">🔔 叮咚</button><button onclick="send('sound_effect',{effect:'drum'})">🥁 鼓点</button><button onclick="send('clear_overlay')">🧹 清屏</button></div>
<section class="rescue cue"><h3>AI 救场</h3><button onclick="ask('学生没听懂，换个比喻')">学生没听懂，换个比喻</button> <button onclick="ask('这道题为什么这么列式')">这道题为什么这么列式</button> <button onclick="ask('拓展一个生活例子')">拓展一个生活例子</button><input id="askText" placeholder="也可以输入你的问题"><button onclick="ask(document.getElementById('askText').value)">发送</button><div id="answer" class="result"></div></section></main>
<script>
var roomId=ROOM_ID;var pinMatch=location.search.match(/[?&]pin=([^&]*)/);var pin=pinMatch?decodeURIComponent(pinMatch[1].replace(/\\+/g,' ')):'';
function send(type,payload){fetch('/api/weekend/copilot/rooms/'+encodeURIComponent(roomId)+'/command?pin='+encodeURIComponent(pin),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({type:type,payload:payload||{},pin:pin})}).catch(function(){document.getElementById('offline').style.display='block'})}
function poll(){var xhr=new XMLHttpRequest();xhr.open('GET','/api/weekend/copilot/rooms/'+encodeURIComponent(roomId)+'?pin='+encodeURIComponent(pin),true);xhr.timeout=5000;xhr.onreadystatechange=function(){if(xhr.readyState!==4)return;if(xhr.status>=200&&xhr.status<300){document.getElementById('offline').style.display='none';try{var d=JSON.parse(xhr.responseText);var s=d.state||{};var c=s.teacherCue||{};document.getElementById('title').innerHTML=esc(s.lessonTitle||'课堂遥控器');document.getElementById('stage').innerHTML='第 '+esc(s.stage||1)+' 阶段 · 第 '+esc(s.page||1)+'/'+esc(s.totalPages||'?')+' 页 · 建议 '+esc(c.suggestedSeconds||90)+' 秒';document.getElementById('script').innerHTML=esc(c.script||s.pageText||'等待课堂内容…');document.getElementById('pit').innerHTML=esc(c.pitfall||'');document.getElementById('question').innerHTML=esc(c.promptQuestion||'');document.getElementById('progress').style.width=Math.min(100,100/(c.suggestedSeconds||90)*((Date.now()/1000)% (c.suggestedSeconds||90)))+'%'}catch(e){}}else{document.getElementById('offline').style.display='block'}};xhr.onerror=xhr.ontimeout=function(){document.getElementById('offline').style.display='block'};xhr.send()}
function esc(v){return String(v==null?'':v).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function ask(q){if(!q)return;fetch('/api/weekend/copilot/rescue',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({roomId:roomId,pin:pin,question:q})}).then(function(r){return r.json()}).then(function(d){document.getElementById('answer').innerHTML=esc(d.answer)+'<br><b>'+esc(d.blackboardTip)+'</b>'}).catch(function(){document.getElementById('answer').innerHTML='连接失败，请重试'})}
poll();setInterval(poll,1000);
</script></html>""".replace("ROOM_ID", room)


__all__ = ["remote_page_html"]
