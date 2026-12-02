"""Shared online arena TTS playback client. Keep syntax compatible with Safari 12."""

ARENA_TTS_CLIENT_JS = r"""
var CY_ARENA_TTS_CONTEXT=null,CY_ARENA_TTS_REQUEST=0,CY_ARENA_TTS_SOURCE=null,CY_ARENA_TTS_ABORT=null,CY_ARENA_TTS_AUDIO=null,CY_ARENA_TTS_AUDIO_URL=null,CY_ARENA_TTS_RETRY=null,CY_ARENA_TTS_UNAVAILABLE=false;
function cyStopArenaTTS(){
  CY_ARENA_TTS_REQUEST++;
  if(CY_ARENA_TTS_ABORT){try{CY_ARENA_TTS_ABORT.abort()}catch(_e){}CY_ARENA_TTS_ABORT=null}
  if(CY_ARENA_TTS_SOURCE){try{CY_ARENA_TTS_SOURCE.stop(0)}catch(_e2){}CY_ARENA_TTS_SOURCE=null}
  if(CY_ARENA_TTS_AUDIO){try{CY_ARENA_TTS_AUDIO.onended=null;CY_ARENA_TTS_AUDIO.onerror=null;CY_ARENA_TTS_AUDIO.pause();CY_ARENA_TTS_AUDIO.src=''}catch(_e3){}CY_ARENA_TTS_AUDIO=null}
  if(CY_ARENA_TTS_AUDIO_URL){try{window.URL.revokeObjectURL(CY_ARENA_TTS_AUDIO_URL)}catch(_e4){}CY_ARENA_TTS_AUDIO_URL=null}
  try{if(window.speechSynthesis)window.speechSynthesis.cancel()}catch(_e5){}
}
function cySpeakArenaTTS(text,lang,rate,onStatus,onEnded,onFallback){
  cyStopArenaTTS();
  var speechText=String(text||''),speechLang=String(lang||''),requestId=CY_ARENA_TTS_REQUEST,finished=false;
  if(CY_ARENA_TTS_RETRY&&CY_ARENA_TTS_RETRY.expires<=Date.now())CY_ARENA_TTS_RETRY=null;
  function speakBrowserTTS(){
    try{
      if(window.speechSynthesis&&window.SpeechSynthesisUtterance&&speechText){
        window.speechSynthesis.cancel();
        var u=new window.SpeechSynthesisUtterance(speechText);
        u.lang=speechLang==='en'?'en-US':'zh-CN';
        u.rate=Number(rate)||1;
        u.onend=function(){if(requestId===CY_ARENA_TTS_REQUEST&&!finished){finished=true;if(onEnded)onEnded()}};
        u.onerror=function(){if(requestId===CY_ARENA_TTS_REQUEST&&!finished)fallback()};
        if(onStatus)onStatus('正在使用系统语音朗读…');
        window.speechSynthesis.speak(u);
        return true;
      }
    }catch(_e9){}
    return false;
  }
  if(CY_ARENA_TTS_UNAVAILABLE&&speechText){
    if(speakBrowserTTS())return true;
  }
  function releaseAudioUrl(){
    if(CY_ARENA_TTS_AUDIO_URL){try{window.URL.revokeObjectURL(CY_ARENA_TTS_AUDIO_URL)}catch(_e){}CY_ARENA_TTS_AUDIO_URL=null}
  }
  var lastErr='';
  function fallback(){
    if(requestId!==CY_ARENA_TTS_REQUEST||finished)return false;
    finished=true;
    if(CY_ARENA_TTS_SOURCE){try{CY_ARENA_TTS_SOURCE.stop(0)}catch(_e2){}CY_ARENA_TTS_SOURCE=null}
    if(CY_ARENA_TTS_AUDIO){try{CY_ARENA_TTS_AUDIO.onended=null;CY_ARENA_TTS_AUDIO.onerror=null;CY_ARENA_TTS_AUDIO.pause();CY_ARENA_TTS_AUDIO.src=''}catch(_e3){}CY_ARENA_TTS_AUDIO=null}
    releaseAudioUrl();
    if(lastErr&&onStatus){onStatus(lastErr);return false}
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
  function deniedByGesture(error){return !!(error&&(error.name==='NotAllowedError'||/user gesture|user interaction|not allowed/i.test(String(error.message||''))))}
  function retryAfterGesture(error,blob){
    if(requestId!==CY_ARENA_TTS_REQUEST||finished)return;
    if(!deniedByGesture(error)){fallback();return}
    finished=true;
    if(CY_ARENA_TTS_AUDIO){try{CY_ARENA_TTS_AUDIO.onended=null;CY_ARENA_TTS_AUDIO.onerror=null;CY_ARENA_TTS_AUDIO.pause();CY_ARENA_TTS_AUDIO.src=''}catch(_e2){}CY_ARENA_TTS_AUDIO=null}
    releaseAudioUrl();
    CY_ARENA_TTS_RETRY={text:speechText,lang:speechLang,blob:blob,expires:Date.now()+120000};
    if(onStatus)onStatus('声音已准备好，请再点“读题”播放');
  }
  function playHtmlAudio(blob){
    if(requestId!==CY_ARENA_TTS_REQUEST||finished)return;
    if(!window.Audio||!window.URL||!window.URL.createObjectURL)return fallback();
    try{
      var audio=warmedAudio||new Audio();
      CY_ARENA_TTS_AUDIO_URL=window.URL.createObjectURL(blob);
      CY_ARENA_TTS_AUDIO=audio;
      audio.preload='auto';
      audio.src=CY_ARENA_TTS_AUDIO_URL;
      audio.onended=finish;
      audio.onerror=fallback;
      var playResult=audio.play();
      if(playResult&&typeof playResult.then==='function'){
        playResult.then(function(){if(requestId===CY_ARENA_TTS_REQUEST&&!finished&&onStatus)onStatus('正在朗读…')},function(playError){retryAfterGesture(playError,blob)});
      }else if(onStatus)onStatus('正在朗读…');
    }catch(playError){retryAfterGesture(playError,blob)}
  }
  var warmedAudio=null;
  if(window.Audio){try{warmedAudio=new Audio();warmedAudio.preload='auto';warmedAudio.load()}catch(_e0){warmedAudio=null}}
  var retry=CY_ARENA_TTS_RETRY;
  if(retry&&retry.text===speechText&&retry.lang===speechLang){
    CY_ARENA_TTS_RETRY=null;
    if(onStatus)onStatus('声音已准备好，正在播放…');
    playHtmlAudio(retry.blob);
    return true;
  }
  if(retry)CY_ARENA_TTS_RETRY=null;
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
  var headers={'Content-Type':'application/json'};
  try{var tok=(window.sessionStorage&&window.sessionStorage.getItem('v717Token'))||(window.localStorage&&window.localStorage.getItem('v717Token'));if(tok)headers['Authorization']='Bearer '+tok}catch(_e8b){}
  var requestOptions={method:'POST',credentials:'same-origin',headers:headers,body:JSON.stringify({text:String(text),lang:lang})};
  if(controller)requestOptions.signal=controller.signal;
  window.fetch('/student/arena/tts',requestOptions)
    .then(function(response){
      if(!response.ok){
        return response.text().then(function(t){
          lastErr='朗读失败(HTTP '+response.status+'): '+String(t||'').slice(0,120);
          throw new Error(lastErr);
        });
      }
      return response.arrayBuffer();
    })
    .then(function(bytes){
      if(requestId!==CY_ARENA_TTS_REQUEST||finished)return;
      var blob=new Blob([bytes],{type:'audio/mpeg'});
      playWebAudio(context,blob,bytes);
    })
    .catch(function(){
      if(requestId!==CY_ARENA_TTS_REQUEST||finished)return;
      CY_ARENA_TTS_ABORT=null;
      if(speakBrowserTTS())return;
      fallback();
    });
  return true;
}
"""
