"""Opt-in tactile feedback for the student weekend choice-practice surface."""

PRACTICE_FEEDBACK_JS = r"""
function practiceFeedback(host){
  function label(button,text){
    var front=button.querySelector('[data-practice-front]');
    (front||button).textContent=text;
  }
  if(!document.documentElement.hasAttribute('data-cy-ui')){
    return {button:function(attrs){return el('button',attrs)},label:label,reset:function(){}};
  }
  if(host._practiceFeedback){host.appendChild(host._practiceFeedback.toolbar);return host._practiceFeedback}
  host.setAttribute('data-practice-feedback','');
  var enabled=false,context=null,voice=null,pressed=null,cancelled=null,lastTouch=0;
  var key='cy-weekend-button-sound',toolbar=el('div',{'data-practice-sound-controls':''});
  try{enabled=localStorage.getItem(key)==='on'}catch(_storage){}
  var toggle=el('button',{type:'button','data-practice-sound-toggle':'','aria-pressed':String(enabled)});
  function updateToggle(){toggle.textContent='按钮音效：'+(enabled?'开':'关');toggle.setAttribute('aria-pressed',String(enabled))}
  function stopSound(){if(voice){try{voice.stop()}catch(_stop){}voice=null}}
  function unlock(){
    try{
      var Audio=window.AudioContext||window.webkitAudioContext;
      if(!context&&Audio)context=new Audio();
      if(context&&context.state==='suspended'){
        var pending=context.resume();if(pending&&pending.catch)pending.catch(function(){});
      }
    }catch(_audio){}
  }
  function teachingAudio(){
    var media=document.querySelectorAll('audio,video');
    for(var i=0;i<media.length;i++){if(!media[i].paused&&!media[i].ended)return true}
    return !!(window.speechSynthesis&&window.speechSynthesis.speaking);
  }
  function sound(){
    if(!enabled||document.hidden||teachingAudio())return;
    unlock();
    // Never queue a delayed click while the browser is unlocking audio.
    if(!context||context.state!=='running')return;
    try{
      stopSound();
      var tone=context.createOscillator(),gain=context.createGain(),now=context.currentTime;
      tone.type='sine';tone.frequency.setValueAtTime(520,now);tone.frequency.exponentialRampToValueAtTime(180,now+.045);
      gain.gain.setValueAtTime(.0001,now);gain.gain.exponentialRampToValueAtTime(.045,now+.004);
      gain.gain.exponentialRampToValueAtTime(.0001,now+.05);
      tone.connect(gain);gain.connect(context.destination);voice=tone;
      tone.onended=function(){tone.disconnect();gain.disconnect();if(voice===tone)voice=null};
      tone.start(now);tone.stop(now+.055);
    }catch(_sound){stopSound()}
  }
  toggle.addEventListener('click',function(){
    enabled=!enabled;updateToggle();
    try{localStorage.setItem(key,enabled?'on':'off')}catch(_storage){}
    if(enabled)unlock();else stopSound();
  });
  updateToggle();toolbar.appendChild(toggle);
  toolbar.appendChild(el('span',{class:'muted',text:'仅记住本设备，不影响读题和课件声音。'}));host.appendChild(toolbar);
  function target(node){
    while(node&&node!==host){
      if(node.nodeType===1&&node.hasAttribute('data-practice-button'))return node;
      node=node.parentNode;
    }
    return null;
  }
  function reset(cancel){
    if(pressed){
      if(cancel)cancelled=pressed.button;
      pressed.button.removeAttribute('data-practice-pressed');pressed=null;
    }
  }
  function down(event){
    if(event.type==='touchstart')lastTouch=Date.now();
    if(event.type==='mousedown'&&Date.now()-lastTouch<800)return;
    if(event.button!=null&&event.button!==0)return;
    reset(false);cancelled=null;
    var button=target(event.target),point=event.touches?event.touches[0]:event;
    if(!button||button.disabled||!point)return;
    pressed={button:button,x:point.clientX,y:point.clientY};button.setAttribute('data-practice-pressed','');
  }
  function move(event){
    if(!pressed)return;
    var point=event.touches?event.touches[0]:event,box=pressed.button.getBoundingClientRect();
    if(!point||!host.contains(pressed.button)||Math.abs(point.clientX-pressed.x)>8||Math.abs(point.clientY-pressed.y)>8||
       point.clientX<box.left||point.clientX>box.right||point.clientY<box.top||point.clientY>box.bottom)reset(true);
  }
  function up(){reset(false)}
  function cancel(){reset(true)}
  if(window.PointerEvent){
    host.addEventListener('pointerdown',down);document.addEventListener('pointermove',move,{passive:true});
    document.addEventListener('pointerup',up);document.addEventListener('pointercancel',cancel);
  }else{
    host.addEventListener('touchstart',down,{passive:true});document.addEventListener('touchmove',move,{passive:true});
    document.addEventListener('touchend',up);document.addEventListener('touchcancel',cancel);
    host.addEventListener('mousedown',down);document.addEventListener('mousemove',move);document.addEventListener('mouseup',up);
  }
  host.addEventListener('keydown',function(event){
    if(event.key!==' '&&event.key!=='Enter')return;
    var button=target(event.target);if(!button||button.disabled)return;
    cancelled=null;reset(false);pressed={button:button};button.setAttribute('data-practice-pressed','');
  });
  host.addEventListener('keyup',up);
  host.addEventListener('focusout',function(event){if(pressed&&event.target===pressed.button)cancel()});
  window.addEventListener('blur',cancel);window.addEventListener('scroll',cancel,true);
  document.addEventListener('visibilitychange',function(){if(document.hidden){cancel();stopSound()}});
  document.addEventListener('play',function(event){if(event.target.tagName==='AUDIO'||event.target.tagName==='VIDEO')stopSound()},true);
  // Capture eligibility before a business click handler disables its button.
  host.addEventListener('click',function(event){
    var button=target(event.target);if(!button)return;
    if(button===cancelled&&event.detail!==0){event.preventDefault();event.stopImmediatePropagation();cancelled=null;return}
    reset(false);
    if(!button.disabled&&event.isTrusted)sound();
  },true);
  var feedback={toolbar:toolbar,label:label,reset:cancel,button:function(attrs){
    var button=el('button',attrs),text=button.textContent;
    button.type='button';button.setAttribute('data-practice-button',attrs.class==='primary'?'primary':'secondary');
    button.textContent='';button.appendChild(el('span',{'data-practice-front':'',text:text}));return button;
  }};
  host._practiceFeedback=feedback;return feedback;
}
"""
