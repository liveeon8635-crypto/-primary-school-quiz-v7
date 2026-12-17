"""Exercise every built-in arena stem through the shipped speech code."""
import json
from collections import Counter
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from app import app
from changying.services import chinese_builtin_map, english_builtin_map, math_builtin_map
from changying.services.arena_grade_profiles import get_age_interaction_profile
from changying.web.chinese_arena_pages import COMMON_CHINESE_JS
from changying.web.english_arena_pages import COMMON_ENGLISH_JS
from changying.web.math_arena_pages import STAR_MAP_JS


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_every_builtin_question_has_readable_speech_without_raw_math_symbols():
    math_questions = []
    for grade in range(1, 7):
        for node in math_builtin_map.get_builtin_math_map(grade)["nodes"]:
            if node.get("kind") != "core":
                continue
            for seed in (0, 17):
                for question in math_builtin_map.generate_node_questions(node["key"], count=20, seed=seed):
                    math_questions.append({"grade": grade, "id": question["id"], "text": question["text"], "options": question.get("options") or []})
    chinese_questions = [
        {"grade": question["grade"], "id": question["id"], "text": question["text"], "options": question.get("options") or []}
        for questions in chinese_builtin_map.QUESTION_BANK.values() for question in questions
    ]
    english_questions = [
        {"grade": question["grade"], "id": question["id"], "text": question["text"]}
        for questions in english_builtin_map.QUESTION_BANK.values() for question in questions
    ]
    assert {q["grade"] for q in math_questions} >= set(range(1, 7))
    # Cover the approved primary expansion and all junior questions, not
    # merely the old primary-only subset.
    assert Counter(q["grade"] for q in chinese_questions) == {
        **{g: 160 for g in range(1, 7)}, **{g: 96 for g in range(7, 10)},
    }
    assert Counter(q["grade"] for q in english_questions) == {
        3: 163, 4: 163, 5: 162, 6: 162, **{g: 96 for g in range(7, 10)},
    }
    for grade in range(1, 7):
        assert get_age_interaction_profile(grade)["stemReadAloud"] is (grade <= 4)
    assert len(math_questions) >= 3500

    harness = r"""
const assert = require('assert');
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const source = input.sources;
const natural = {name:'Mandarin Natural',lang:'zh-CN'};
const synth = {spoken:[],cancel(){},speak(u){this.spoken.push(u)},getVoices(){return this.voices}};
synth.voices=[natural,{name:'English Natural',lang:'en-US'}];
function SpeechSynthesisUtterance(text){this.text=text}
const window = {speechSynthesis:synth,setTimeout(){return 1},clearTimeout(){},SpeechSynthesisUtterance};
const mathCode = source.math.slice(source.math.indexOf('function maSpeakStem('),source.math.indexOf('function maBuildStemRow('));
const readMath = new Function('window',mathCode+';return maSpeakStem;')(window);
const chineseCode = source.chinese.slice(source.chinese.indexOf('var CA_AUDIO_OBJ=null;'),source.chinese.indexOf('function caTopbar('));
const readChinese = new Function('window','SpeechSynthesisUtterance',chineseCode+';return caPlayAudio;')(window,SpeechSynthesisUtterance);
const englishCode = source.english.slice(source.english.indexOf('var EA_AUDIO_OBJ=null;'),source.english.indexOf('function eaTopbar('));
const readEnglish = new Function('window','SpeechSynthesisUtterance',englishCode+';return eaSpeakStem;')(window,SpeechSynthesisUtterance);
let checked = {math:0,chinese:0,english:0};
for(const q of input.math){
  synth.spoken=[];
  let text=q.text;
  if(q.grade<=2 && q.options.length)text+=' 选项： '+q.options.map((opt,index)=>String.fromCharCode(65+index)+'，'+opt).join('； ');
  readMath(text,{speechRate:.88});
  const u = synth.spoken[0];
  assert(u && u.text && u.lang==='zh-CN',`math ${q.grade} ${q.id}: no Mandarin`);
  assert(!(/[□○△∠°%×÷=+≈π℃→]/.test(u.text)||u.text.includes('->')),`math ${q.grade} ${q.id}: ${u.text}`);
  if(/（\s*）|\(\s*\)/.test(text))assert(!u.text.includes(' 括号 '),`math ${q.grade} ${q.id}: blank read as bracket`);
  if(/\d+(?:\.\d+)?\s*[～~]\s*\d/.test(text))assert(!/[～~]/.test(u.text),`math ${q.grade} ${q.id}: raw range`);
  if(/\ba\s*\/\s*b\s*(?:的\s*)?(?:形式|表示)/i.test(text))assert(u.text.includes('分子写a、分母写b的分数'),`math ${q.grade} ${q.id}: unclear fraction format`);
  assert(u.voice===natural,`math ${q.grade} ${q.id}: wrong voice`);
  checked.math++;
}
for(const q of input.chinese){
  synth.spoken=[];
  let text=q.text;
  if(q.grade<=2 && q.options.length)text+='。'+q.options.map((opt,index)=>String.fromCharCode(65+index)+'：'+opt).join('；');
  readChinese(null,text,.88);
  const u = synth.spoken[0];
  assert(u && u.text && u.lang==='zh-CN',`chinese ${q.grade} ${q.id}: no Mandarin`);
  assert(!/_{2,}/.test(u.text),`chinese ${q.grade} ${q.id}: raw blank`);
  assert(u.voice===natural,`chinese ${q.grade} ${q.id}: wrong voice`);
  checked.chinese++;
}
for(const q of input.english){
  synth.spoken=[];
  readEnglish(q.text,.88);
  for(let i=0;i<synth.spoken.length;i++){
    assert(i<40,`english ${q.grade} ${q.id}: too many speech parts`);
    if(synth.spoken[i].onend)synth.spoken[i].onend();
  }
  assert(synth.spoken.length,`english ${q.grade} ${q.id}: no speech`);
  assert(synth.spoken.every(u=>u.text && /^(zh-CN|en-US)$/.test(u.lang)),`english ${q.grade} ${q.id}: bad language`);
  if(/[A-Za-z]/.test(q.text))assert(synth.spoken.some(u=>u.lang==='en-US'),`english ${q.grade} ${q.id}: English voice missing`);
  if(/[㐀-鿿]/.test(q.text))assert(synth.spoken.some(u=>u.lang==='zh-CN'),`english ${q.grade} ${q.id}: Chinese voice missing`);
  assert(!synth.spoken.some(u=>/_{2,}/.test(u.text)),`english ${q.grade} ${q.id}: raw blank`);
  checked.english++;
}
synth.voices=[{name:'Mandarin Enhanced',lang:'zh-CN'},{name:'English Enhanced',lang:'en-US'}];
synth.spoken=[];readMath('计算：2 + 3 =（ ）',{speechRate:.88});
assert.equal(synth.spoken[0].voice.name,'Mandarin Enhanced','math may explicitly select a clearly enhanced voice');
synth.spoken=[];readChinese(null,'请读这句话。',.88);
assert.equal(synth.spoken[0].voice.name,'Mandarin Enhanced','Chinese may explicitly select a clearly enhanced voice');
synth.spoken=[];readEnglish('Read this sentence.',.88);
assert.equal(synth.spoken[0].voice.name,'English Enhanced','English may explicitly select a clearly enhanced voice');
synth.voices=[{name:'Mandarin Standard',lang:'zh-CN'},{name:'English Compact',lang:'en-US'}];
synth.spoken=[];readMath('计算：2 + 3 =（ ）',{speechRate:.88});
assert.equal(synth.spoken[0].voice,undefined,'math leaves ordinary voice choice to the browser');
synth.spoken=[];readChinese(null,'请读这句话。',.88);
assert.equal(synth.spoken[0].voice,undefined,'Chinese leaves ordinary voice choice to the browser');
synth.spoken=[];readEnglish('Read this sentence.',.88);
assert.equal(synth.spoken[0].voice,undefined,'English leaves ordinary voice choice to the browser');
console.log(JSON.stringify(checked));
"""
    payload = {
        "sources": {"math": STAR_MAP_JS, "chinese": COMMON_CHINESE_JS, "english": COMMON_ENGLISH_JS},
        "math": math_questions, "chinese": chinese_questions, "english": english_questions,
    }
    result = subprocess.run(
        ["node", "-e", harness], input=json.dumps(payload, ensure_ascii=False),
        capture_output=True, text=True, encoding="utf-8", timeout=90,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    assert json.loads(result.stdout) == {
        "math": len(math_questions),
        "chinese": len(chinese_questions),
        "english": len(english_questions),
    }



@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_chinese_video_question_speaks_only_question_and_g12_reads_options():
    video_question = next(
        question for question in chinese_builtin_map.QUESTION_BANK["G3-C4-2"]
        if question["text"].startswith("这篇知识童话")
    )
    harness = r"""
const assert = require('assert');
const payload = JSON.parse(require('fs').readFileSync(0,'utf8'));
const natural={name:'Mandarin Natural',lang:'zh-CN'};
const synth={spoken:[],cancel(){},getVoices(){return [{name:'Other',lang:'zh-TW'},natural]},speak(u){this.spoken.push(u)}};
function SpeechSynthesisUtterance(text){this.text=text}
const window={speechSynthesis:synth,setTimeout(){return 1},clearTimeout(){},SpeechSynthesisUtterance};
function el(tag,attrs,...children){
  const node={tag,attrs:attrs||{},children,appendChild(child){this.children.push(child);return child}};
  node.querySelector=function(selector){
    if(selector!=='[data-read-status]')return null;
    const visit=current=>{
      if(current&&current.attrs&&current.attrs['data-read-status'])return current;
      for(const child of (current&&current.children)||[]){const found=visit(child);if(found)return found}
      return null;
    };
    return visit(node);
  };
  return node;
}
const source=payload.source;
const player=source.slice(source.indexOf('var CA_AUDIO_OBJ=null;'),source.indexOf('function caTopbar('));
const renderer=source.slice(source.indexOf('function caRenderQuestionBody('),source.indexOf('function cmHasTask('));
const render=new Function('window','SpeechSynthesisUtterance','el',player+renderer+';return caRenderQuestionBody;')(window,SpeechSynthesisUtterance,el);
function findButton(root){if(root.attrs.text==='🔊 读题')return root;for(const child of root.children||[]){if(child){const found=findButton(child);if(found)return found}}return null}
const video=render(payload.video,{},()=>{},{ageProfile:{tier:'g3_guided',stemReadAloud:true,optionReadAloud:false,speechRate:.88}});
const button=findButton(video);
assert(button,'the shown G3 question needs a real read button');
button.attrs.onclick();
assert.equal(synth.spoken[0].text,payload.video.text);
assert(!synth.spoken[0].text.includes(payload.video.passage));
assert(!synth.spoken[0].text.includes('不同动物的尾巴各有各的独特用处'));
assert.equal(synth.spoken[0].voice,natural);
assert.equal(synth.spoken[0].rate,.88);
const low=render({questionType:'reading_choice',text:'根据短文填空：____',options:['春天','夏天']},{},()=>{},
  {ageProfile:{tier:'g12_playful',stemReadAloud:true,optionReadAloud:true,speechRate:.85}});
findButton(low).attrs.onclick();
assert.equal(synth.spoken[1].text,'根据短文填空：空白处。选项：A：春天；B：夏天');
const question=render({questionType:'basic_choice',text:'下面哪一组全部是「单韵母」？',options:['b p m f','a o e i u ü']},{},()=>{},
  {ageProfile:{tier:'g12_playful',stemReadAloud:true,optionReadAloud:true,speechRate:.85}});
findButton(question).attrs.onclick();
assert.equal(synth.spoken[2].text,'下面哪一组全部是「单韵母」？ 选项：A：b p m f；B：a o e i u ü');
assert(!/[？?]。/.test(synth.spoken[2].text),'do not append a full stop after a question mark');
const colon=render({questionType:'basic_choice',text:'第二个“爸”读得又轻又短，它是：',options:['第一声','轻声']},{},()=>{},
  {ageProfile:{tier:'g12_playful',stemReadAloud:true,optionReadAloud:true,speechRate:.85}});
findButton(colon).attrs.onclick();
assert.equal(synth.spoken[3].text,'第二个“爸”读得又轻又短，它是，选项：A：第一声；B：轻声');
synth.getVoices=()=>{throw Error('not ready')};
findButton(low).attrs.onclick();
assert.equal(synth.spoken[4].voice,undefined,'voice discovery failure keeps browser fallback');
console.log('OK');
"""
    result = subprocess.run(
        ["node", "-e", harness],
        input=json.dumps({"source": COMMON_CHINESE_JS, "video": video_question}, ensure_ascii=False),
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    assert "OK" in result.stdout


@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_student_arena_routes_ship_speech_for_each_supported_grade():
    old_ipad = "Mozilla/5.0 (iPad; CPU OS 12_5_8 like Mac OS X) AppleWebKit/605.1.15 Version/12.1.2 Mobile/15E148 Safari/604.1"
    paths = {
        "math": (range(1, 7), "function maSpeakStem("),
        "chinese": (range(1, 7), "function caPlayAudio("),
        "english": (range(3, 7), "function eaSpeakStem("),
    }
    with TestClient(app) as client:
        for subject, (grades, marker) in paths.items():
            for mode in ("star-map", "sprints"):
                for grade in grades:
                    page = client.get(f"/v1/{subject}-{mode}?grade={grade}")
                    assert page.status_code == 200, (subject, mode, grade)
                    assert marker in page.text, (subject, mode, grade)
                for grade in (2, 3, 4):
                    if subject == "english" and grade < 3:
                        continue
                    page = client.get(f"/v1/{subject}-{mode}?grade={grade}", headers={"User-Agent": old_ipad})
                    assert page.status_code == 200, (subject, mode, grade)
                    assert page.headers.get("x-changying-safari12") == "compiled-v1"
                    assert marker in page.text, (subject, mode, grade)
