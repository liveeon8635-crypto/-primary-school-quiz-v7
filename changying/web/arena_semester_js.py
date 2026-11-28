"""三科闯关页共用的「上册 / 下册」学期切换前端片段（ES5，兼容 Safari 12）.

三个页面模块（math / english / chinese）统一注入本片段，保证学期记忆、URL 参数、
胶囊样式完全一致，避免各页复制粘贴出现行为差异。
"""

CY_SEMESTER_JS = r"""
var CY_SEM_KEY='cy_arena_semester';
function cySemHashHasTarget(){return /[#&](node|sprint)=/.test(location.hash||'')}
function cySemSuggest(){
  var d=new Date(),m=d.getMonth()+1;
  return ((m===2&&d.getDate()>=15)||(m>=3&&m<=8))?'下册':'上册';
}
function cySemGet(){
  if(cySemHashHasTarget())return '';
  var m=/[?&]semester=([^&#]*)/.exec(location.search||''),v='';
  if(m){
    try{v=decodeURIComponent(m[1])}catch(_e){v=''}
    if(v==='上册'||v==='下册'||v==='all'){
      try{localStorage.setItem(CY_SEM_KEY,v==='all'?'':v)}catch(_e2){}
      return v==='all'?'':v;
    }
  }
  try{v=localStorage.getItem(CY_SEM_KEY)}catch(_e3){v=null}
  if(v==='上册'||v==='下册')return v;
  if(v==='')return '';
  return cySemSuggest();
}
function cySemSet(s){
  var v=(s==='上册'||s==='下册')?s:'';
  try{localStorage.setItem(CY_SEM_KEY,v)}catch(_e){}
  if(window.history&&window.history.replaceState){
    var qs=(location.search||'').replace(/([?&])semester=[^&#]*&?/,'$1').replace(/[?&]$/,'');
    qs+=(qs.indexOf('?')>=0?'&':'?')+'semester='+encodeURIComponent(v||'all');
    try{window.history.replaceState(null,'',location.pathname+qs+(location.hash||''))}catch(_e2){}
  }
}
function cySemAmp(){var s=cySemGet();return s?('&semester='+encodeURIComponent(s)):''}
function cySemQuery(hasGrade){var s=cySemGet();if(!s)return '';return (hasGrade?'&':'?')+'semester='+encodeURIComponent(s)}
function cyRenderSemBar(data,onSwitch){
  var list=(data&&data.availableSemesters)||[
    {semester:'',label:'全学年'},{semester:'上册',label:'上册'},{semester:'下册',label:'下册'}];
  var cur=(data&&typeof data.semester==='string')?data.semester:cySemGet();
  var wrap=el('div',{class:'ma-grade-pills ma-sem-pills','data-role':'semester'});
  list.forEach(function(item){
    var on=(item.semester||'')===(cur||'');
    var label=item.label+((typeof item.count==='number')?(' · '+item.count):'');
    wrap.appendChild(el('button',{type:'button',class:'ma-grade-pill'+(on?' on':''),'data-semester':item.semester||'all',onclick:function(){
      if(on)return;
      cySemSet(item.semester||'');
      if(typeof onSwitch==='function')onSwitch(item.semester||'');
    }},el('span',{text:label})));
  });
  return wrap;
}
"""
