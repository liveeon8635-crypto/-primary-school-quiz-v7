"""商业运营控制台 HTML（重构版：客户与学校 / 授权码与卡密 / 操作留痕 三大 Tab）。"""

OPERATOR_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#5362e8">
<title>长缨辅学｜商业运营控制台</title>
<style>
:root{--p:#5362e8;--bg:#f4f6fb;--card:#fff;--line:#e5e8f0;--text:#1f2738;--muted:#778095;--green:#27835c;--red:#bb3145;--amber:#9a6a17}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;color:var(--text)}
main{max-width:1180px;margin:auto;padding:calc(18px + env(safe-area-inset-top)) 16px calc(70px + env(safe-area-inset-bottom))}
.top{display:flex;gap:12px;justify-content:space-between;align-items:center;flex-wrap:wrap;margin-bottom:14px}
.top h1{font-size:23px;margin:0}
.top p{margin:4px 0 0;color:var(--muted);font-size:13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;box-shadow:0 4px 18px rgba(31,39,56,.04);margin-bottom:12px}
.grid{display:grid;gap:10px}
.kpis{grid-template-columns:repeat(4,minmax(0,1fr));margin-bottom:12px}
.kpi{padding:14px}
.kpi b{font-size:24px;color:var(--p);display:block}
.kpi small{display:block;color:var(--muted);margin-top:4px;font-size:12px}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px;border-bottom:1px solid var(--line);padding-bottom:10px}
.tab{border:1px solid var(--line);background:#fff;color:var(--text);border-radius:10px;padding:9px 14px;font-weight:700;cursor:pointer;font-size:14px}
.tab.active{background:var(--p);color:#fff;border-color:var(--p)}
.panel{display:none}.panel.active{display:block}
.actions{display:flex;gap:8px;flex-wrap:wrap}
.btn{border:0;border-radius:10px;padding:9px 13px;font-weight:700;background:#eef0ff;color:#4350d5;cursor:pointer;font-size:13px}
.btn.primary{background:var(--p);color:#fff}
.btn.danger{background:#ffecef;color:var(--red)}
.btn.green{background:#eaf8f2;color:var(--green)}
input,select,textarea{width:100%;border:1px solid #dfe3ee;border-radius:10px;padding:10px;font:inherit;background:#fff}
textarea{min-height:72px;resize:vertical}
label{display:grid;gap:5px;font-size:13px;color:var(--muted)}
.formgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:11px}
.wide{grid-column:1/-1}
.badge{display:inline-flex;align-items:center;border-radius:999px;padding:4px 9px;font-size:12px;font-weight:800;background:#eef0ff;color:#4350d5}
.badge.green{background:#eaf8f2;color:var(--green)}
.badge.red{background:#ffecef;color:var(--red)}
.badge.amber{background:#fff5df;color:var(--amber)}
.toolbar{display:flex;gap:9px;flex-wrap:wrap;margin:12px 0;align-items:center}
.toolbar input{max-width:280px}
.toolbar select{width:auto;min-width:130px}
.school-head{display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap}
.school-head h3{margin:0 0 4px;font-size:18px}
.muted{color:var(--muted);font-size:13px}
.usage{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:12px 0}
.usage div{background:#f8f9fc;border-radius:10px;padding:10px}
.usage b{display:block;font-size:16px}
.usage small{color:var(--muted);font-size:12px}
.quick{display:flex;gap:7px;flex-wrap:wrap;border-top:1px solid var(--line);padding-top:10px;margin-top:10px}
.quick .btn{font-size:12px;padding:7px 10px}
#gate{max-width:480px;margin:12vh auto}
.note{padding:10px 12px;border-radius:10px;background:#fff7e7;color:#7b5719;font-size:13px;line-height:1.5}
.secret{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;background:#f7f8fb;border:1px solid var(--line);border-radius:10px;padding:10px;overflow-wrap:anywhere;font-size:13px;white-space:pre-wrap}
.overlay{position:fixed;inset:0;background:rgba(20,27,45,.42);display:none;align-items:flex-end;justify-content:center;z-index:99}
.overlay.show{display:flex}
.modal{background:#fff;width:min(760px,100%);max-height:88dvh;overflow:auto;border-radius:20px 20px 0 0;padding:18px 16px calc(24px + env(safe-area-inset-bottom))}
.event{border-bottom:1px solid var(--line);padding:10px 0}
.event:last-child{border:0}
.json{font:12px ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;background:#f7f8fb;border-radius:10px;padding:9px;margin-top:6px;overflow-wrap:anywhere}
.toast{position:fixed;top:16px;left:50%;transform:translateX(-50%);background:#1f2738;color:#fff;padding:10px 16px;border-radius:10px;font-size:13px;z-index:199;display:none}
.toast.show{display:block}
@media(max-width:720px){
  .kpis{grid-template-columns:repeat(2,minmax(0,1fr))}
  .formgrid{grid-template-columns:1fr}
  .usage{grid-template-columns:repeat(3,1fr)}
  .top h1{font-size:20px}
  .toolbar input{max-width:100%}
}
</style>
</head>
<body>
<div id="toast" class="toast"></div>
<main>
  <section id="gate" class="card">
    <h1 style="margin-top:0">商业运营控制台</h1>
    <p class="muted">仅运营方使用。密钥只保存在当前浏览器会话中。</p>
    <label>COMMERCIAL_ADMIN_KEY
      <input id="key" type="password" autocomplete="off" placeholder="输入 Render 中配置的商业运营密钥">
    </label>
    <div class="actions" style="margin-top:12px">
      <button class="btn primary" onclick="connect()">进入控制台</button>
    </div>
    <p class="note" style="margin-top:12px">请勿把运营密钥发给学校管理员或客户。</p>
  </section>

  <section id="app" style="display:none">
    <div class="top">
      <div>
        <h1>长缨辅学 · 商业运营控制台</h1>
        <p>客户学校 · 16 位授权码/卡密 · 操作留痕</p>
      </div>
      <div class="actions">
        <button class="btn" onclick="reloadAll()">刷新</button>
        <button class="btn danger" onclick="logout()">退出</button>
      </div>
    </div>

    <div class="tabs">
      <button class="tab active" data-tab="schools" onclick="switchTab('schools')">客户与学校</button>
      <button class="tab" data-tab="redeem" onclick="switchTab('redeem')">授权码 / 卡密</button>
      <button class="tab" data-tab="ops" onclick="switchTab('ops')">操作留痕</button>
    </div>

    <!-- Tab 1: 客户与学校 -->
    <div id="tab-schools" class="panel active">
      <div id="kpis" class="grid kpis"></div>
      <div class="toolbar">
        <input id="q" placeholder="搜索学校名称 / 联系人 / 账号" oninput="renderSchools()">
        <select id="fStatus" onchange="renderSchools()">
          <option value="">全部状态</option>
          <option value="active">已开通</option>
          <option value="trial">试用中</option>
          <option value="grace">宽限期</option>
          <option value="expired">已到期</option>
          <option value="suspended">已暂停</option>
        </select>
        <select id="fPlan" onchange="renderSchools()">
          <option value="">全部套餐</option>
          <option value="trial">试用版</option>
          <option value="standard">标准版</option>
          <option value="pro">旗舰版</option>
          <option value="personal_free">个人免费版</option>
        </select>
        <button class="btn primary" onclick="openCreateTrial()">+ 新建试用客户</button>
      </div>
      <div id="schoolList"></div>
    </div>

    <!-- Tab 2: 授权码 / 卡密 -->
    <div id="tab-redeem" class="panel">
      <div class="card">
        <h3 style="margin-top:0">生成 16 位授权码 / 卡密批次</h3>
        <div class="formgrid">
          <label>卡密类型
            <select id="rcType" onchange="toggleRedeemFields()">
              <option value="courseware_pack">课程包解锁（courseware_pack）</option>
              <option value="ai_credit">AI 算力点数（ai_credit）</option>
              <option value="combo_bundle">组合包（combo_bundle）</option>
            </select>
          </label>
          <label id="rcPackWrap">目标课程包
            <select id="rcPack">
              <option value="g5-fall-math">g5-fall-math（五上数学 18课）</option>
              <option value="g5-fall-chinese">g5-fall-chinese（五上语文 18课）</option>
              <option value="g5-fall-english">g5-fall-english（五上英语 18课）</option>
            </select>
          </label>
          <label id="rcCreditWrap" style="display:none">算力点数
            <input id="rcCredits" type="number" value="500" min="1">
          </label>
          <label>生成数量
            <input id="rcQty" type="number" value="1" min="1" max="200">
          </label>
          <label>卡密有效期（天）
            <input id="rcExpires" type="number" value="90" min="1">
          </label>
          <label>渠道标识（选填）
            <input id="rcChannel" placeholder="如 wechat / direct">
          </label>
          <label>备注（选填）
            <input id="rcNote" placeholder="如 钟老师五上三科开通">
          </label>
        </div>
        <div class="actions" style="margin-top:12px">
          <button class="btn primary" onclick="generateRedeem()">生成授权码</button>
        </div>
        <div id="rcOutput" style="display:none;margin-top:12px">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
            <b id="rcBatchTitle">生成结果</b>
            <button class="btn green" onclick="copyCodes()">一键复制全部</button>
          </div>
          <div id="rcCodes" class="secret"></div>
        </div>
      </div>

      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
          <h3 style="margin:0">授权码批次台账（最近 50 批）</h3>
          <button class="btn" onclick="loadBatches()">刷新台账</button>
        </div>
        <div id="batchList"><p class="muted">加载中...</p></div>
      </div>
    </div>

    <!-- Tab 3: 操作留痕 -->
    <div id="tab-ops" class="panel">
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px">
          <h3 style="margin:0">运营操作记录</h3>
          <button class="btn" onclick="loadOps()">刷新记录</button>
        </div>
        <div id="opsList"><p class="muted">加载中...</p></div>
      </div>
    </div>
  </section>
</main>

<div id="overlay" class="overlay" onclick="if(event.target===this)closeModal()">
  <div id="modal" class="modal"></div>
</div>

<script>
const $ = s => document.querySelector(s);
let KEY = sessionStorage.getItem("cy_op_key") || "";
let schools = [];
let lastGeneratedCodes = [];

function esc(v){ return String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }
function toast(msg){ const t=$("#toast"); t.textContent=msg; t.classList.add("show"); setTimeout(()=>t.classList.remove("show"), 2600); }
function openModal(html){ $("#modal").innerHTML=html; $("#overlay").classList.add("show"); }
function closeModal(){ $("#overlay").classList.remove("show"); }
function compactJson(v){ try{ return esc(JSON.stringify(v??{},null,2)); }catch(_){ return esc(String(v)); } }

function statusClass(s){ return s==="active"||s==="completed"?"green":(s==="suspended"||s==="expired"?"red":"amber"); }
function statusLabel(s){ return ({active:"已开通",trial:"试用中",grace:"宽限期",expired:"已到期",suspended:"已暂停"})[s]||s||"未知"; }
function planName(p){ return ({trial:"试用版",standard:"标准版",pro:"旗舰版",personal_free:"个人免费版"})[p]||p||"-"; }

async function op(path, opts={}){
  const headers = Object.assign({"Content-Type":"application/json","X-Commercial-Key":KEY,"X-Commercial-Admin-Key":KEY,"X-Operator-Key":KEY}, opts.headers||{});
  const r = await fetch(path, Object.assign({}, opts, {headers}));
  const txt = await r.text();
  let data = {};
  try{ data = txt ? JSON.parse(txt) : {}; }catch(_){ data = {detail: txt}; }
  if(!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
  return data;
}

async function connect(){
  const k = ($("#key").value || KEY).trim();
  if(!k) return toast("请输入 COMMERCIAL_ADMIN_KEY");
  KEY = k;
  try{
    await reloadAll();
    sessionStorage.setItem("cy_op_key", KEY);
    $("#gate").style.display = "none";
    $("#app").style.display = "block";
  }catch(e){
    KEY = "";
    sessionStorage.removeItem("cy_op_key");
    toast("鉴权失败：" + e.message);
  }
}

function logout(){
  KEY = "";
  sessionStorage.removeItem("cy_op_key");
  $("#app").style.display = "none";
  $("#gate").style.display = "block";
  $("#key").value = "";
}

function switchTab(name){
  document.querySelectorAll(".tab").forEach(b => b.classList.toggle("active", b.dataset.tab===name));
  document.querySelectorAll(".panel").forEach(p => p.classList.toggle("active", p.id===`tab-${name}`));
  if(name==="redeem") loadBatches();
  if(name==="ops") loadOps();
}

async function reloadAll(){
  const data = await op("/operator/schools");
  schools = Array.isArray(data) ? data : (data.schools || []);
  renderKpis();
  renderSchools();
}

function renderKpis(){
  const total = schools.length;
  const active = schools.filter(x => x.status==="active").length;
  const trialOrWarn = schools.filter(x => x.status==="trial"||x.status==="grace"||x.status==="expired").length;
  const teachers = schools.reduce((a,x)=>a+(x.teacherCount||0), 0);
  const students = schools.reduce((a,x)=>a+(x.studentCount||0), 0);
  $("#kpis").innerHTML = `
    <div class="card kpi"><b>${total}</b><small>客户学校</small></div>
    <div class="card kpi"><b>${active}</b><small>已开通</small></div>
    <div class="card kpi"><b>${trialOrWarn}</b><small>试用 / 临期</small></div>
    <div class="card kpi"><b>${teachers} / ${students}</b><small>在用教师 / 学生</small></div>
  `;
}

function renderSchools(){
  const q = ($("#q").value||"").trim().toLowerCase();
  const fs = $("#fStatus").value;
  const fp = $("#fPlan").value;
  const list = schools.filter(s => {
    if(fs && s.status!==fs) return false;
    if(fp && s.planCode!==fp) return false;
    if(q){
      const hay = `${s.schoolName||""} ${s.contactName||""} ${(s.admins||[]).map(a=>a.username).join(" ")}`.toLowerCase();
      if(!hay.includes(q)) return false;
    }
    return true;
  });
  $("#schoolList").innerHTML = list.length ? list.map(s => `
    <div class="card">
      <div class="school-head">
        <div>
          <h3>${esc(s.schoolName)} <span class="badge ${statusClass(s.status)}">${esc(statusLabel(s.status))}</span> <span class="badge">${esc(planName(s.planCode))}</span></h3>
          <div class="muted">ID ${s.schoolID} · 联系人：${esc(s.contactName||"未填")} · 到期：${esc(s.expiresAt||"长期")}</div>
        </div>
      </div>
      <div class="usage">
        <div><b>${s.teacherCount||0} / ${s.maxTeachers||"-"}</b><small>教师</small></div>
        <div><b>${s.studentCount||0} / ${s.maxStudents||"-"}</b><small>学生</small></div>
        <div><b>${(s.admins||[]).map(a=>esc(a.username)).join(", ")||"-"}</b><small>管理员</small></div>
      </div>
      <div class="quick">
        <button class="btn" onclick="resetAdmin(${s.schoolID})">重置密码</button>
        <button class="btn" onclick="showEvents(${s.schoolID})">商业历史</button>
        <button class="btn" onclick="openConvertPersonal(${s.schoolID})">转个人免费版</button>
      </div>
    </div>
  `).join("") : `<div class="card"><p class="muted">没有匹配的客户学校</p></div>`;
}

function toggleRedeemFields(){
  const t = $("#rcType").value;
  $("#rcPackWrap").style.display = (t==="courseware_pack"||t==="combo_bundle") ? "grid" : "none";
  $("#rcCreditWrap").style.display = (t==="ai_credit"||t==="combo_bundle") ? "grid" : "none";
}

async function generateRedeem(){
  const t = $("#rcType").value;
  const body = {
    code_type: t,
    quantity: Number($("#rcQty").value || 1),
    pack_code: (t==="courseware_pack"||t==="combo_bundle") ? $("#rcPack").value : null,
    credit_points: (t==="ai_credit"||t==="combo_bundle") ? Number($("#rcCredits").value || 500) : 0,
    expires_in_days: Number($("#rcExpires").value || 90),
    channel_tag: ($("#rcChannel").value||"").trim(),
    note: ($("#rcNote").value||"").trim(),
  };
  try{
    const res = await op("/operator/redeem-batches/generate", {method:"POST", body:JSON.stringify(body)});
    lastGeneratedCodes = res.codes || [];
    $("#rcBatchTitle").textContent = `批次 ${res.batchNo || ""}（共 ${lastGeneratedCodes.length} 张）`;
    $("#rcCodes").textContent = lastGeneratedCodes.join("\\n");
    $("#rcOutput").style.display = "block";
    toast(`已生成 ${lastGeneratedCodes.length} 张授权码`);
    loadBatches();
  }catch(e){ toast("生成失败：" + e.message); }
}

async function copyCodes(){
  if(!lastGeneratedCodes.length) return;
  try{
    await navigator.clipboard.writeText(lastGeneratedCodes.join("\\n"));
    toast("已复制全部授权码");
  }catch(_){ toast("请手动全选复制上方授权码"); }
}

async function loadBatches(){
  try{
    const d = await op("/operator/redeem-batches");
    const rows = d.batches || [];
    $("#batchList").innerHTML = rows.length ? rows.map(b => `
      <div class="event">
        <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:center">
          <div>
            <b>${esc(b.batchNo)}</b>
            <span class="badge">${esc(b.codeType==="courseware_pack" ? (b.packCode||"courseware_pack") : `${b.creditPoints}点`)}</span>
            <span class="badge ${b.redeemedCount>=b.quantity?"green":"amber"}">已核销 ${b.redeemedCount}/${b.quantity}</span>
          </div>
          ${b.redeemedCount < b.quantity ? `<button class="btn danger" style="padding:6px 10px;font-size:12px" onclick="voidBatch(${b.id})">作废未使用</button>` : ""}
        </div>
        <div class="muted" style="margin-top:4px">创建：${esc(b.createdAt||"")} · 到期：${esc(b.expiresAt||"长期")} ${b.channelTag?`· 渠道：${esc(b.channelTag)}`:""}</div>
      </div>
    `).join("") : `<p class="muted">暂无授权码批次</p>`;
  }catch(e){ $("#batchList").innerHTML = `<p class="muted">加载失败：${esc(e.message)}</p>`; }
}

async function voidBatch(id){
  if(!confirm("确认作废该批次所有未使用的授权码？")) return;
  try{
    const res = await op(`/operator/redeem-batches/${id}/void-unused`, {method:"POST"});
    toast(`已作废 ${res.voidedCount||0} 张未使用授权码`);
    loadBatches();
  }catch(e){ toast(e.message); }
}

async function loadOps(){
  try{
    const rows = await op("/operator/operations?limit=200");
    $("#opsList").innerHTML = rows.length ? rows.map(x => `
      <div class="event">
        <b>${esc(x.actionName)}</b> <span class="badge">${esc(x.schoolName)}</span>
        <div class="muted">${esc(x.createdAt||"")} · ${esc(x.actor||"")}</div>
        ${x.detail?`<div style="margin-top:4px">${esc(x.detail)}</div>`:""}
        <details><summary class="muted">查看修改前 / 修改后</summary><div class="json">修改前\\n${compactJson(x.before)}\\n\\n修改后\\n${compactJson(x.after)}</div></details>
      </div>
    `).join("") : `<p class="muted">暂无运营操作记录</p>`;
  }catch(e){ $("#opsList").innerHTML = `<p class="muted">加载失败：${esc(e.message)}</p>`; }
}

function openCreateTrial(){
  openModal(`<h2>新建试用客户</h2>
    <div class="formgrid">
      <label>学校名称<input id="cName" placeholder="如 启航教育"></label>
      <label>联系人<input id="cContact" placeholder="如 张老师"></label>
      <label>管理员账号<input id="cUser" placeholder="如 qihang_admin"></label>
      <label>临时密码<input id="cPass" placeholder="至少8位含字母数字"></label>
    </div>
    <div class="actions" style="margin-top:14px">
      <button class="btn primary" onclick="doCreateTrial()">创建</button>
      <button class="btn" onclick="closeModal()">取消</button>
    </div>`);
}
async function doCreateTrial(){
  try{
    await op("/operator/schools", {method:"POST", body:JSON.stringify({
      school_name:$("#cName").value.trim(), contact_name:$("#cContact").value.trim(),
      admin_username:$("#cUser").value.trim(), admin_password:$("#cPass").value
    })});
    closeModal(); await reloadAll(); toast("已创建试用客户");
  }catch(e){ toast(e.message); }
}

async function showEvents(id){
  const s = schools.find(x => x.schoolID===id);
  try{
    const rows = await op(`/operator/schools/${id}/events`);
    openModal(`<h2>${esc(s?.schoolName||"客户")} · 商业历史</h2>${rows.length?rows.map(x=>`<div class="event"><b>${esc(x.action)}</b> <span class="badge">${esc(planName(x.planCode))}</span> <span class="badge ${statusClass(x.status)}">${esc(x.status||"")}</span><div class="muted">${esc(x.createdAt||"")}</div><div>${esc(x.detail||"")}</div></div>`).join(""):`<p class="muted">暂无历史</p>`}<div class="actions"><button class="btn" onclick="closeModal()">关闭</button></div>`);
  }catch(e){ toast(e.message); }
}

function resetAdmin(id){
  const s=schools.find(x=>x.schoolID===id), def=s.admins?.[0]?.username||"";
  openModal(`<h2>${esc(s.schoolName)} · 重置管理员密码</h2><p class="note">重置后管理员首次登录必须修改密码。</p><div class="formgrid"><label>管理员账号<input id="rUser" value="${esc(def)}"></label><label>新临时密码<input id="rPass" placeholder="至少8位，含字母和数字"></label></div><div class="actions" style="margin-top:14px"><button class="btn danger" onclick="doReset(${id})">确认重置</button><button class="btn" onclick="closeModal()">取消</button></div>`);
}
async function doReset(id){
  const p=$("#rPass").value;
  if(!confirm("确认重置管理员密码？")) return;
  try{
    const d=await op(`/operator/schools/${id}/reset-admin`,{method:"POST",body:JSON.stringify({username:$("#rUser").value.trim(),new_password:p})});
    openModal(`<h2>重置成功</h2><div class="secret">账号：${esc(d.username)}<br>临时密码：${esc(p)}</div><div class="actions" style="margin-top:12px"><button class="btn" onclick="closeModal()">完成</button></div>`);
  }catch(e){ toast(e.message); }
}

async function openConvertPersonal(id){
  try{
    const p=await op(`/operator/schools/${id}/convert-personal/preview`);
    if(!p.eligible){
      openModal(`<h2>${esc(p.schoolName)} · 无法转为个人免费版</h2><p class="note" style="background:#ffecef;color:var(--red)">${esc(p.reason||"不满足转换条件")}</p><div class="actions"><button class="btn" onclick="closeModal()">关闭</button></div>`);
      return;
    }
    const extras=p.extraAdmins||[];
    const extraHtml=extras.length?`<p class="note">该校存在 ${extras.length} 个旧管理员账号，确认转换时将自动停用。</p>`:``;
    openModal(`<h2>${esc(p.schoolName)} · 转为个人免费版</h2><div class="usage"><div><b>${esc(p.owner.name)}</b><small>唯一负责人（${esc(p.owner.username)}）</small></div><div><b>${p.counts.students} 名学生</b><small>${p.counts.classes} 份班级名单</small></div><div><b>永久免费</b><small>不再受套餐到期限制</small></div></div>${extraHtml}<label style="margin-top:10px">转换备注（选填）<input id="cpNote"></label><div class="actions" style="margin-top:14px"><button class="btn primary" onclick="doConvertPersonal(${id},${extras.length>0})">确认转为个人免费版</button><button class="btn" onclick="closeModal()">取消</button></div>`);
  }catch(e){ toast(e.message); }
}
async function doConvertPersonal(id,hasExtra){
  if(!confirm("确认将该校原地转为个人免费版？")) return;
  try{
    const d=await op(`/operator/schools/${id}/convert-personal`,{method:"POST",body:JSON.stringify({confirm:true,deactivate_extra_admins:Boolean(hasExtra),note:($("#cpNote")?.value||"").trim()})});
    closeModal(); await reloadAll(); toast(`已转为个人免费版，负责人：${d.owner.username}`);
  }catch(e){ toast(e.message); }
}

if(KEY){ $("#key").value=KEY; connect(); }
</script>
</body>
</html>
"""
