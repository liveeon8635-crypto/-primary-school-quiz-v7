"""Shared online arena TTS playback client. Keep syntax compatible with Safari 12."""

ARENA_TTS_CLIENT_JS = r"""
var CY_ARENA_TTS_CONTEXT=null,CY_ARENA_TTS_REQUEST=0,CY_ARENA_TTS_SOURCE=null,CY_ARENA_TTS_ABORT=null;
function cyStopArenaTTS(){
  CY_ARENA_TTS_REQUEST++;
  if(CY_ARENA_TTS_ABORT){try{CY_ARENA_TTS_ABORT.abort()}catch(_e){}CY_ARENA_TTS_ABORT=null}
  if(CY_ARENA_TTS_SOURCE){try{CY_ARENA_TTS_SOURCE.stop(0)}catch(_e2){}CY_ARENA_TTS_SOURCE=null}
}
function cySpeakArenaTTS(text,lang,rate,onStatus,onEnded,onFallback){
  cyStopArenaTTS();
  function fallback(){
    if(typeof onFallback==='function')return onFallback();
    if(onStatus)onStatus('在线朗读暂不可用，请检查网络后重试');
    return false;
  }
  if(!text||!window.fetch)return fallback();
  var AudioContextCtor=window.AudioContext||window.webkitAudioContext;
  if(!AudioContextCtor)return fallback();
  try{if(!CY_ARENA_TTS_CONTEXT)CY_ARENA_TTS_CONTEXT=new AudioContextCtor()}catch(_e3){return fallback()}
  var context=CY_ARENA_TTS_CONTEXT;
  try{if(context.state==='suspended'&&context.resume)context.resume()}catch(_e4){}
  var requestId=CY_ARENA_TTS_REQUEST,controller=null;
  try{if(window.AbortController){controller=new AbortController();CY_ARENA_TTS_ABORT=controller}}catch(_e5){}
  if(onStatus)onStatus('正在连接在线朗读…');
  var requestOptions={method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:String(text),lang:lang})};
  if(controller)requestOptions.signal=controller.signal;
  window.fetch('/student/arena/tts',requestOptions)
    .then(function(response){if(!response.ok)throw new Error('tts');return response.arrayBuffer()})
    .then(function(bytes){
      return new Promise(function(resolve,reject){
        try{context.decodeAudioData(bytes,resolve,reject)}catch(decodeError){reject(decodeError)}
      });
    })
    .then(function(buffer){
      if(requestId!==CY_ARENA_TTS_REQUEST)return;
      if(context.state==='suspended'&&context.resume)context.resume();
      var source=context.createBufferSource();
      source.buffer=buffer;
      var playbackRate=Number(rate)||0.9;
      source.playbackRate.value=Math.max(0.7,Math.min(1.2,playbackRate));
      source.connect(context.destination);
      CY_ARENA_TTS_SOURCE=source;
      source.onended=function(){
        if(requestId!==CY_ARENA_TTS_REQUEST)return;
        CY_ARENA_TTS_SOURCE=null;
        if(onStatus)onStatus('');
        if(typeof onEnded==='function')onEnded();
      };
      source.start(0);
      if(onStatus)onStatus('正在朗读…');
    })
    .catch(function(){
      if(requestId!==CY_ARENA_TTS_REQUEST)return;
      CY_ARENA_TTS_ABORT=null;
      fallback();
    });
  return true;
}
"""
