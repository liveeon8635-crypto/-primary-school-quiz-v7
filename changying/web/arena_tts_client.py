"""Shared online arena TTS playback client. Keep syntax compatible with Safari 12."""

ARENA_TTS_CLIENT_JS = r"""
var CY_ARENA_TTS_CONTEXT=null,CY_ARENA_TTS_REQUEST=0,CY_ARENA_TTS_SOURCE=null,CY_ARENA_TTS_ABORT=null,CY_ARENA_TTS_AUDIO=null,CY_ARENA_TTS_AUDIO_URL=null;
function cyStopArenaTTS(){
  CY_ARENA_TTS_REQUEST++;
  if(CY_ARENA_TTS_ABORT){try{CY_ARENA_TTS_ABORT.abort()}catch(_e){}CY_ARENA_TTS_ABORT=null}
  if(CY_ARENA_TTS_SOURCE){try{CY_ARENA_TTS_SOURCE.stop(0)}catch(_e2){}CY_ARENA_TTS_SOURCE=null}
  if(CY_ARENA_TTS_AUDIO){try{CY_ARENA_TTS_AUDIO.onended=null;CY_ARENA_TTS_AUDIO.onerror=null;CY_ARENA_TTS_AUDIO.pause();CY_ARENA_TTS_AUDIO.src=''}catch(_e3){}CY_ARENA_TTS_AUDIO=null}
  if(CY_ARENA_TTS_AUDIO_URL){try{window.URL.revokeObjectURL(CY_ARENA_TTS_AUDIO_URL)}catch(_e4){}CY_ARENA_TTS_AUDIO_URL=null}
}
function cySpeakArenaTTS(text,lang,rate,onStatus,onEnded,onFallback){
  cyStopArenaTTS();
  var requestId=CY_ARENA_TTS_REQUEST,finished=false;
  function releaseAudioUrl(){
    if(CY_ARENA_TTS_AUDIO_URL){try{window.URL.revokeObjectURL(CY_ARENA_TTS_AUDIO_URL)}catch(_e){}CY_ARENA_TTS_AUDIO_URL=null}
  }
  function fallback(){
    if(requestId!==CY_ARENA_TTS_REQUEST||finished)return false;
    finished=true;
    if(CY_ARENA_TTS_SOURCE){try{CY_ARENA_TTS_SOURCE.stop(0)}catch(_e2){}CY_ARENA_TTS_SOURCE=null}
    if(CY_ARENA_TTS_AUDIO){try{CY_ARENA_TTS_AUDIO.onended=null;CY_ARENA_TTS_AUDIO.onerror=null;CY_ARENA_TTS_AUDIO.pause();CY_ARENA_TTS_AUDIO.src=''}catch(_e3){}CY_ARENA_TTS_AUDIO=null}
    releaseAudioUrl();
    if(typeof onFallback==='function'){
      if(!window.speechSynthesis||!window.SpeechSynthesisUtterance){
        if(onStatus)onStatus('在线朗读没有播放成功，请检查网络后重试');
        return false;
      }
      return onFallback();
    }
    if(onStatus)onStatus('在线朗读暂不可用，请检查网络后重试');
    return false;
  }
  function finish(){
    if(requestId!==CY_ARENA_TTS_REQUEST||finished)return;
    finished=true;
    CY_ARENA_TTS_SOURCE=null;
    CY_ARENA_TTS_AUDIO=null;
    releaseAudioUrl();
    if(onStatus)onStatus('');
    if(typeof onEnded==='function')onEnded();
  }
  function playHtmlAudio(blob){
    if(requestId!==CY_ARENA_TTS_REQUEST||finished)return;
    if(!window.Audio||!window.URL||!window.URL.createObjectURL)return fallback();
    try{
      var audio=new Audio();
      CY_ARENA_TTS_AUDIO_URL=window.URL.createObjectURL(blob);
      CY_ARENA_TTS_AUDIO=audio;
      audio.preload='auto';
      audio.src=CY_ARENA_TTS_AUDIO_URL;
      audio.onended=finish;
      audio.onerror=fallback;
      var playResult=audio.play();
      if(playResult&&typeof playResult.then==='function'){
        playResult.then(function(){if(requestId===CY_ARENA_TTS_REQUEST&&!finished&&onStatus)onStatus('正在朗读…')},fallback);
      }else if(onStatus)onStatus('正在朗读…');
    }catch(_e5){fallback()}
  }
  function playWebAudio(context,blob,bytes){
    if(!context||!context.decodeAudioData){playHtmlAudio(blob);return}
    try{
      return new Promise(function(resolve,reject){
        try{context.decodeAudioData(bytes.slice(0),resolve,reject)}catch(decodeError){reject(decodeError)}
      }).then(function(buffer){
        if(requestId!==CY_ARENA_TTS_REQUEST||finished)return;
        if(context.state==='suspended'&&context.resume)context.resume();
        var source=context.createBufferSource();
        source.buffer=buffer;
        source.connect(context.destination);
        CY_ARENA_TTS_SOURCE=source;
        source.onended=finish;
        source.start(0);
        if(onStatus)onStatus('正在朗读…');
      }).catch(function(){playHtmlAudio(blob)});
    }catch(_e6){playHtmlAudio(blob)}
  }
  if(!text||!window.fetch)return fallback();
  var context=null,AudioContextCtor=window.AudioContext||window.webkitAudioContext;
  if(AudioContextCtor){
    try{
      if(!CY_ARENA_TTS_CONTEXT)CY_ARENA_TTS_CONTEXT=new AudioContextCtor();
      context=CY_ARENA_TTS_CONTEXT;
      if(context.state==='suspended'&&context.resume)context.resume();
    }catch(_e7){context=null}
  }
  var controller=null;
  try{if(window.AbortController){controller=new AbortController();CY_ARENA_TTS_ABORT=controller}}catch(_e8){}
  if(onStatus)onStatus('正在连接在线朗读…');
  var requestOptions={method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:String(text),lang:lang})};
  if(controller)requestOptions.signal=controller.signal;
  window.fetch('/student/arena/tts',requestOptions)
    .then(function(response){if(!response.ok)throw new Error('tts');return response.arrayBuffer()})
    .then(function(bytes){
      if(requestId!==CY_ARENA_TTS_REQUEST||finished)return;
      var blob=new Blob([bytes],{type:'audio/mpeg'});
      playWebAudio(context,blob,bytes);
    })
    .catch(function(){if(requestId===CY_ARENA_TTS_REQUEST&&!finished){CY_ARENA_TTS_ABORT=null;fallback()}});
  return true;
}
"""
