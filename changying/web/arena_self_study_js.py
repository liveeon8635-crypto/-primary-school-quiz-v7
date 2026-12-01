# -*- coding: utf-8 -*-
"""changying/web/arena_self_study_js.py

超本级自学机制 - 前端组件脚本
纯 ES5、零 innerHTML、零裸 location.，仿 ARENA_TTS_CLIENT_JS / CY_SEMESTER_JS 写法，兼容 Safari 12。
暴露 cyOpenSelfStudy(opts, onStartTest) 底部抽屉 (z-index > 2048、留 env(safe-area-inset-bottom))。
主按钮 "我学会了开始测试" (先 POST complete 再 onStartTest)
次按钮 "我已掌握直接测试" (前置未点亮 / 曾失败则顶部强提示)。
支持 AI 启发式辅导问答。
"""

from __future__ import annotations

ARENA_SELF_STUDY_JS = r"""
var CY_SELF_STUDY_DRAWER=null;
function cyStudyAuthHeader(){
  var tok=(typeof TOKEN!=='undefined'&&TOKEN)?TOKEN:'';
  if(!tok){
    try{
      var rem=localStorage.getItem('v717Remember')==='1';
      var sList=rem?[localStorage,sessionStorage]:[sessionStorage,localStorage];
      for(var i=0;i<sList.length&&!tok;i++){tok=sList[i].getItem('v717Token')||''}
      if(!tok)tok=sessionStorage.getItem('v6Token')||localStorage.getItem('v6Token')||'';
    }catch(_e){}
  }
  return (tok&&tok!=='demo')?('Bearer '+tok):'';
}
function cyStudyApi(path,opts){
  if(typeof TOKEN!=='undefined'&&!TOKEN){
    var h=cyStudyAuthHeader();
    if(h)TOKEN=h.replace(/^Bearer\s+/,'');
  }
  if(typeof api==='function'){
    return api(path,opts);
  }
  opts=opts||{};
  var headers=Object.assign({},opts.headers||{});
  var auth=cyStudyAuthHeader();
  if(auth&&!headers['Authorization']){
    headers['Authorization']=auth;
  }
  if(opts.json!==undefined){
    opts.method=opts.method||'POST';
    headers['Content-Type']='application/json';
    opts.body=JSON.stringify(opts.json);
    delete opts.json;
  }
  opts.headers=headers;
  opts.cache=opts.cache||'no-store';
  return fetch(path,opts).then(function(r){
    return r.json().catch(function(){return {}}).then(function(d){
      if(!r.ok){
        var e=new Error((d&&d.detail)||('请求失败 ('+r.status+')'));
        e.status=r.status;
        e.data=d;
        throw e;
      }
      return d;
    });
  });
}
function cyCloseSelfStudy(){
  if(CY_SELF_STUDY_DRAWER){
    try{document.body.removeChild(CY_SELF_STUDY_DRAWER)}catch(_e){}
    CY_SELF_STUDY_DRAWER=null;
  }
}
function cyOpenSelfStudy(opts,onStartTest){
  cyCloseSelfStudy();
  opts=opts||{};
  var subject=String(opts.subject||'数学');
  var targetKind=String(opts.targetKind||'map');
  var targetKey=String(opts.targetKey||'');
  var targetGrade=Number(opts.targetGrade||opts.grade||0);
  var targetName=String(opts.targetName||targetKey);
  var hasUnlitPrereq=!!opts.hasUnlitPrereq;
  var failedBefore=!!opts.failedBefore;

  var drawer=document.createElement('div');
  drawer.style.position='fixed';
  drawer.style.top='0';
  drawer.style.left='0';
  drawer.style.right='0';
  drawer.style.bottom='0';
  drawer.style.zIndex='2080';
  drawer.style.display='flex';
  drawer.style.flexDirection='column';
  drawer.style.justifyContent='flex-end';
  drawer.style.background='rgba(0,0,0,0.55)';
  drawer.style.webkitOverflowScrolling='touch';

  var mask=document.createElement('div');
  mask.style.position='absolute';
  mask.style.top='0';mask.style.left='0';mask.style.right='0';mask.style.bottom='0';
  mask.onclick=function(){cyCloseSelfStudy()};
  drawer.appendChild(mask);

  var panel=document.createElement('div');
  panel.style.position='relative';
  panel.style.maxHeight='88vh';
  panel.style.overflowY='auto';
  panel.style.background='#ffffff';
  panel.style.borderTopLeftRadius='16px';
  panel.style.borderTopRightRadius='16px';
  panel.style.padding='18px 20px calc(24px + env(safe-area-inset-bottom, 12px))';
  panel.style.boxShadow='0 -8px 24px rgba(0,0,0,0.2)';
  panel.style.fontFamily='-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif';
  panel.style.color='#1c1917';
  drawer.appendChild(panel);

  var topBar=document.createElement('div');
  topBar.style.display='flex';
  topBar.style.justifyContent='space-between';
  topBar.style.alignItems='center';
  topBar.style.marginBottom='12px';
  topBar.style.borderBottom='1px solid #f2ede7';
  topBar.style.paddingBottom='10px';

  var titleEl=document.createElement('div');
  titleEl.style.fontSize='17px';
  titleEl.style.fontWeight='700';
  titleEl.textContent='超本级自学导读 · '+targetName;
  topBar.appendChild(titleEl);

  var closeBtn=document.createElement('button');
  closeBtn.type='button';
  closeBtn.textContent='✕ 关闭';
  closeBtn.style.padding='4px 10px';
  closeBtn.style.border='none';
  closeBtn.style.background='transparent';
  closeBtn.style.fontSize='14px';
  closeBtn.style.color='#78716c';
  closeBtn.style.cursor='pointer';
  closeBtn.onclick=function(){cyCloseSelfStudy()};
  topBar.appendChild(closeBtn);
  panel.appendChild(topBar);

  var warnBox=document.createElement('div');
  warnBox.style.display='none';
  warnBox.style.padding='10px 12px';
  warnBox.style.borderRadius='8px';
  warnBox.style.fontSize='13.5px';
  warnBox.style.lineHeight='1.45';
  warnBox.style.marginBottom='12px';
  panel.appendChild(warnBox);

  function showWarn(text,isRed){
    warnBox.textContent=text;
    warnBox.style.display='block';
    if(isRed){
      warnBox.style.background='#fee2e2';
      warnBox.style.color='#b91c1c';
      warnBox.style.border='1px solid #fca5a5';
    }else{
      warnBox.style.background='#fef3c7';
      warnBox.style.color='#92400e';
      warnBox.style.border='1px solid #fde68a';
    }
  }

  if(hasUnlitPrereq||failedBefore){
    showWarn(hasUnlitPrereq?'⚠️ 该知识点的前置基础尚未完全点亮，建议先认真自学掌握核心概念再挑战！':'⚠️ 之前该项测试尚未达到亮灯标准，先看看右侧导读解析再试一次吧！',false);
  }

  var contentBox=document.createElement('div');
  contentBox.style.fontSize='14px';
  contentBox.style.lineHeight='1.6';
  contentBox.textContent='正在加载自学导读卡片…';
  panel.appendChild(contentBox);

  var aiSection=document.createElement('div');
  aiSection.style.marginTop='16px';
  aiSection.style.padding='12px';
  aiSection.style.borderRadius='10px';
  aiSection.style.background='#f8fafc';
  aiSection.style.border='1px solid #e2e8f0';

  var aiTitle=document.createElement('div');
  aiTitle.style.fontWeight='700';
  aiTitle.style.marginBottom='8px';
  aiTitle.style.color='#0f172a';
  aiTitle.textContent='🤖 AI 启发式自学导师（点击提问）';
  aiSection.appendChild(aiTitle);

  var aiBtns=document.createElement('div');
  aiBtns.style.display='flex';
  aiBtns.style.flexWrap='wrap';
  aiBtns.style.gap='8px';
  aiSection.appendChild(aiBtns);

  var aiResp=document.createElement('div');
  aiResp.style.marginTop='10px';
  aiResp.style.padding='10px';
  aiResp.style.borderRadius='8px';
  aiResp.style.background='#ffffff';
  aiResp.style.border='1px solid #cbd5e1';
  aiResp.style.fontSize='13px';
  aiResp.style.display='none';
  aiResp.style.lineHeight='1.55';
  aiSection.appendChild(aiResp);

  var bottomBar=document.createElement('div');
  bottomBar.style.display='flex';
  bottomBar.style.gap='10px';
  bottomBar.style.marginTop='20px';
  panel.appendChild(bottomBar);

  var learnBtn=document.createElement('button');
  learnBtn.type='button';
  learnBtn.textContent='我学会了，开始测试 (+2分)';
  learnBtn.style.flex='1';
  learnBtn.style.padding='12px 14px';
  learnBtn.style.borderRadius='8px';
  learnBtn.style.border='none';
  learnBtn.style.background='#2563eb';
  learnBtn.style.color='#ffffff';
  learnBtn.style.fontSize='15px';
  learnBtn.style.fontWeight='700';
  learnBtn.style.cursor='pointer';
  bottomBar.appendChild(learnBtn);

  var skipBtn=document.createElement('button');
  skipBtn.type='button';
  skipBtn.textContent='我已掌握，直接测试';
  skipBtn.style.padding='12px 14px';
  skipBtn.style.borderRadius='8px';
  skipBtn.style.border='1px solid #d1d5db';
  skipBtn.style.background='#f9fafb';
  skipBtn.style.color='#374151';
  skipBtn.style.fontSize='14px';
  skipBtn.style.cursor='pointer';
  bottomBar.appendChild(skipBtn);

  function startDirectly(){
    cyCloseSelfStudy();
    if(typeof onStartTest==='function')onStartTest();
  }

  skipBtn.onclick=function(){
    if(hasUnlitPrereq||failedBefore){
      showWarn('确定直接测试吗？当前前置尚未牢固掌握，若测试未通过需要再次复习哦！',true);
      skipBtn.textContent='确认跳过，直接挑战';
      skipBtn.onclick=function(){startDirectly()};
      return;
    }
    startDirectly();
  };

  learnBtn.onclick=function(){
    learnBtn.disabled=true;
    learnBtn.textContent='正在记录自学进度…';
    cyStudyApi('/v1/student/arena/self-study/complete',{
      method:'POST',
      json:{
        subject:subject,
        target_kind:targetKind,
        target_key:targetKey,
        target_grade:targetGrade||null
      }
    }).then(function(_d){
      startDirectly();
    }).catch(function(_e){
      startDirectly();
    });
  };

  function addAiBtn(label,pKind){
    var b=document.createElement('button');
    b.type='button';
    b.textContent=label;
    b.style.padding='6px 10px';
    b.style.fontSize='12.5px';
    b.style.borderRadius='6px';
    b.style.border='1px solid #94a3b8';
    b.style.background='#ffffff';
    b.style.cursor='pointer';
    b.onclick=function(){
      aiResp.style.display='block';
      aiResp.textContent='导师正在思考中，请稍候…';
      cyStudyApi('/v1/student/arena/self-study/ai-ask',{
        method:'POST',
        json:{
          subject:subject,
          target_kind:targetKind,
          target_key:targetKey,
          target_name:targetName,
          target_grade:targetGrade||null,
          prompt_kind:pKind
        }
      }).then(function(res){
        if(res&&res.available&&res.answer){
          aiResp.textContent='💡 '+res.answer;
        }else if(res&&res.fallbackHint){
          aiResp.textContent='💡 '+res.fallbackHint;
        }else{
          aiResp.textContent='💡 [导学提示] 围绕当前考点，先扎实理解例题的每一步推导与避坑提醒，多练习几次试试看！';
        }
      }).catch(function(err){
        aiResp.textContent='💡 [导学提示] 请参考卡片中的概念与易错分析自主学习，扎实掌握解题步骤。';
      });
    };
    aiBtns.appendChild(b);
  }

  addAiBtn('🍎 日常生活生动类比','life_example');
  addAiBtn('❓ 为什么要有这解题步骤？','why_step');
  addAiBtn('⚠️ 最容易踩的坑与避坑法','common_pitfall');

  var cardUrl='/v1/student/arena/self-study/card?subject='+encodeURIComponent(subject)+'&target_kind='+encodeURIComponent(targetKind)+'&target_key='+encodeURIComponent(targetKey);
  if(targetGrade)cardUrl+='&grade='+targetGrade;

  cyStudyApi(cardUrl).then(function(d){
    var card=d.card||{};
    hasUnlitPrereq=!!card.hasUnlitPrereq;
    targetName=card.targetName||targetName;
    titleEl.textContent='超本级自学导读 · '+targetName;
    if(hasUnlitPrereq){
      showWarn('⚠️ 该考点前置基础尚未点亮，建议先扎实学习基础！',false);
    }
    contentBox.textContent='';

    var sec1=document.createElement('div');
    sec1.style.marginBottom='14px';
    var h1=document.createElement('div');
    h1.style.fontWeight='700';h1.style.color='#0369a1';h1.style.marginBottom='4px';
    h1.textContent='① 核心概念与易错分析';
    sec1.appendChild(h1);

    var cp=document.createElement('p');
    cp.style.margin='0 0 6px 0';
    cp.textContent=(card.guide&&card.guide.concept)?card.guide.concept:'扎实掌握基本算理与概念要点。';
    sec1.appendChild(cp);

    if(card.guide&&card.guide.pitfalls&&card.guide.pitfalls.length){
      var pitBox=document.createElement('div');
      pitBox.style.padding='8px 10px';
      pitBox.style.background='#fff7ed';
      pitBox.style.borderRadius='6px';
      pitBox.style.border='1px solid #fed7aa';
      pitBox.style.fontSize='13px';
      pitBox.style.color='#9a3412';
      var pitTitle=document.createElement('b');
      pitTitle.textContent='避坑提醒：';
      pitBox.appendChild(pitTitle);
      for(var i=0;i<card.guide.pitfalls.length;i++){
        var li=document.createElement('div');
        li.textContent='• '+card.guide.pitfalls[i];
        pitBox.appendChild(li);
      }
      sec1.appendChild(pitBox);
    }
    contentBox.appendChild(sec1);

    if(card.examples&&card.examples.length){
      var sec2=document.createElement('div');
      sec2.style.marginBottom='14px';
      var h2=document.createElement('div');
      h2.style.fontWeight='700';h2.style.color='#15803d';h2.style.marginBottom='6px';
      h2.textContent='② 经典示范例题与精析';
      sec2.appendChild(h2);

      for(var j=0;j<card.examples.length;j++){
        var ex=card.examples[j];
        var exCard=document.createElement('div');
        exCard.style.padding='10px';
        exCard.style.marginBottom='8px';
        exCard.style.background='#f0fdf4';
        exCard.style.borderRadius='8px';
        exCard.style.border='1px solid #bbf7d0';
        var exQ=document.createElement('div');
        exQ.style.fontWeight='600';
        exQ.style.marginBottom='4px';
        exQ.textContent='【例题 '+(j+1)+'】'+(ex.text||'');
        exCard.appendChild(exQ);

        if(ex.options&&ex.options.length){
          var optBox=document.createElement('div');
          optBox.style.fontSize='13px';
          optBox.style.color='#374151';
          optBox.style.marginBottom='6px';
          for(var k=0;k<ex.options.length;k++){
            var oDiv=document.createElement('div');
            oDiv.textContent=ex.options[k];
            optBox.appendChild(oDiv);
          }
          exCard.appendChild(optBox);
        }

        var exAns=document.createElement('div');
        exAns.style.fontSize='13px';
        exAns.style.color='#166534';
        exAns.textContent='标准答案：'+(ex.answer||'');
        exCard.appendChild(exAns);

        if(ex.explanation){
          var exExp=document.createElement('div');
          exExp.style.fontSize='12.5px';
          exExp.style.color='#4b5563';
          exExp.style.marginTop='2px';
          exExp.textContent=ex.explanation;
          exCard.appendChild(exExp);
        }
        sec2.appendChild(exCard);
      }
      contentBox.appendChild(sec2);
    }

    if(card.prereqs&&card.prereqs.length){
      var sec3=document.createElement('div');
      var h3=document.createElement('div');
      h3.style.fontWeight='700';h3.style.color='#6b7280';h3.style.marginBottom='4px';
      h3.textContent='③ 前置基础要求';
      sec3.appendChild(h3);

      var pBox=document.createElement('div');
      pBox.style.display='flex';
      pBox.style.flexDirection='column';
      pBox.style.gap='4px';
      for(var m=0;m<card.prereqs.length;m++){
        var pItem=card.prereqs[m];
        var row=document.createElement('div');
        row.style.fontSize='13px';
        row.style.display='flex';
        row.style.justifyContent='space-between';
        row.style.padding='4px 8px';
        row.style.borderRadius='4px';
        row.style.background=pItem.isLit?'#f3f4f6':'#fef2f2';
        var pName=document.createElement('span');
        pName.textContent=pItem.name||pItem.nodeKey;
        var pHint=document.createElement('span');
        pHint.style.color=pItem.isLit?'#15803d':'#dc2626';
        pHint.textContent=pItem.isLit?'✓ 已点亮':pItem.hint;
        row.appendChild(pName);
        row.appendChild(pHint);
        pBox.appendChild(row);
      }
      sec3.appendChild(pBox);
      contentBox.appendChild(sec3);
    }

    contentBox.appendChild(aiSection);
  }).catch(function(e){
    var code=(e&&e.status)?('（错误码 '+e.status+'）'):'';
    contentBox.textContent='自学导读卡片加载失败'+code+'，可直接点击下方按钮参加测试。';
  });

  document.body.appendChild(drawer);
  CY_SELF_STUDY_DRAWER=drawer;
}
"""
