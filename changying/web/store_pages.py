"""Teacher store, 16-char redeem console, one-click courseware installer & brand profile UI (/v1/store)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import HTMLResponse, Response

STORE_CLIENT_JS_PATH = "/v1/store-client.js"

STORE_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>课件包商城与算力兑换 · 长缨辅学</title>
<style>
:root{--ink:#172033;--muted:#5a657d;--line:#e5e9f2;--bg:#f6f8fc;--brand:#b91c1c;--ok:#059669;--card:#fff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
a{color:inherit;text-decoration:none}
.top{background:#fff;border-bottom:1px solid var(--line);padding:12px 16px;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.top b{font-size:17px;color:var(--brand)}
.wrap{max-width:1040px;margin:0 auto;padding:20px 16px 48px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px;margin-bottom:16px}
.card h2{margin:0 0 10px;font-size:18px}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.input{flex:1;min-width:220px;padding:11px 12px;border:1px solid #cbd5e1;border-radius:10px;font-size:15px}
.btn{display:inline-flex;align-items:center;justify-content:center;padding:10px 16px;border-radius:10px;border:1px solid transparent;font-weight:700;font-size:14px;cursor:pointer}
.btn-primary{background:var(--brand);color:#fff}
.btn-ok{background:var(--ok);color:#fff}
.btn-outline{background:#fff;border-color:#cbd5e1;color:var(--ink)}
.btn:disabled{opacity:.55;cursor:not-allowed}
.msg{margin-top:10px;padding:10px 12px;border-radius:10px;font-size:13px;display:none}
.msg.ok{display:block;background:#ecfdf5;color:#065f46;border:1px solid #a7f3d0}
.msg.err{display:block;background:#fef2f2;color:#991b1b;border:1px solid #fecaca}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:14px}
.pack{border:1px solid var(--line);border-radius:14px;padding:16px;display:flex;flex-direction:column;justify-content:space-between;background:#fff}
.tag{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:700;margin-bottom:6px}
.t-free{background:#ecfdf5;color:#047857}
.t-owned{background:#eff6ff;color:#1d4ed8}
.t-locked{background:#fef2f2;color:#b91c1c}
.price{font-size:22px;font-weight:800;color:var(--brand);margin:6px 0}
.muted{color:var(--muted);font-size:13px}
.stat-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin-bottom:12px}
.stat{background:#f8fafc;border:1px solid var(--line);border-radius:12px;padding:12px}
.stat small{display:block;color:var(--muted);font-size:12px}
.stat b{font-size:22px;color:var(--ink)}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:8px 6px;border-bottom:1px solid var(--line);text-align:left}
</style>
</head>
<body>
<header class="top">
  <b>长缨辅学 · 课件包商城与算力兑换</b>
  <div class="row">
    <a class="btn btn-outline" href="/start">返回工作室</a>
    <a class="btn btn-outline" href="/v1/weekend-plan">周末备课与大屏</a>
  </div>
</header>

<main class="wrap">
  <div id="authNotice" class="msg err"></div>

  <section class="card">
    <h2>1. 16 位官方兑换卡密秒核销 &amp; AI 算力钱包</h2>
    <div class="stat-grid">
      <div class="stat"><small>当前官方算力余额</small><b id="walletBal">--</b></div>
      <div class="stat"><small>累计充值点数</small><b id="walletIn">--</b></div>
      <div class="stat"><small>累计消耗点数</small><b id="walletOut">--</b></div>
      <div class="stat"><small>自有 BYO-Key 状态</small><b id="byoState">--</b></div>
    </div>
    <div class="row">
      <input id="codeInput" class="input" maxlength="24" placeholder="输入 16 位卡密，如 AC7K-XXXX-XXXX-9M2W">
      <button id="redeemBtn" type="button" class="btn btn-primary">立即核销激活</button>
    </div>
    <div id="redeemMsg" class="msg"></div>
  </section>

  <section class="card">
    <div class="row" style="justify-content:space-between;margin-bottom:10px">
      <h2 style="margin:0">2. 按次时长包（单次结清 · 未用按剩余可退）</h2>
      <button id="reclaimStorageBtn" type="button" class="btn btn-outline">清理历史快照释放空间</button>
    </div>
    <div id="installMsg" class="msg"></div>
    <div id="packGrid" class="grid"></div>
  </section>

  <section class="card">
    <h2>3. 门店战报海报品牌设置（学生赛后转发自动带门店二维码）</h2>
    <div class="row" style="margin-bottom:8px">
      <input id="brandName" class="input" maxlength="120" placeholder="门店 / 工作室名称（如：长缨阳光晚托中心）">
      <input id="brandSlogan" class="input" maxlength="200" placeholder="宣传副标题（如：晚托错题督学 + 3D 神话知识对战）">
    </div>
    <div class="row">
      <input id="brandQr" class="input" placeholder="服务点联系二维码图片 HTTPS 链接或 Data URL（选填）">
      <button id="saveBrandBtn" type="button" class="btn btn-ok">保存门店品牌</button>
    </div>
    <div id="brandMsg" class="msg"></div>
  </section>

  <section class="card">
    <h2>4. 最近算力流水</h2>
    <div style="overflow-x:auto">
      <table>
        <thead><tr><th>时间</th><th>类型</th><th>点数变动</th><th>余额</th><th>说明</th></tr></thead>
        <tbody id="ledgerBody"><tr><td colspan="5" class="muted">加载中…</td></tr></tbody>
      </table>
    </div>
  </section>
</main>
<script src="/v1/store-client.js?v=2" defer></script>
</body>
</html>
"""

STORE_CLIENT_JS = r"""(function(){
  function el(id){ return document.getElementById(id); }
  function getToken(){
    try {
      return sessionStorage.getItem("v717Token") || sessionStorage.getItem("v6Token") ||
             sessionStorage.getItem("cy_token") || sessionStorage.getItem("token") ||
             localStorage.getItem("v717Token") || localStorage.getItem("v6Token") ||
             localStorage.getItem("cy_token") || localStorage.getItem("token") || "";
    } catch (_e) { return ""; }
  }
  function api(url, method, body){
    var tok = getToken();
    var headers = { "Content-Type": "application/json" };
    if (tok) { headers["Authorization"] = "Bearer " + tok; }
    var opts = { method: method || "GET", headers: headers, credentials: "same-origin" };
    if (body !== undefined) { opts.body = JSON.stringify(body); }
    return fetch(url, opts).then(function(r){
      return r.json().catch(function(){ return {}; }).then(function(j){
        if (!r.ok) { throw new Error((j && j.detail) || ("请求失败 HTTP " + r.status)); }
        return j;
      });
    });
  }
  function showMsg(id, text, isErr){
    var box = el(id);
    if (!box) { return; }
    box.className = "msg " + (isErr ? "err" : "ok");
    box.textContent = text;
  }

  var unlockedMap = {};

  function renderPacks(packs){
    var grid = el("packGrid");
    if (!grid) { return; }
    grid.innerHTML = "";
    for (var i = 0; i < packs.length; i++) {
      (function(p){
        var card = document.createElement("div");
        card.className = "pack";
        var isFree = !!p.freeDemo;
        var isOwned = !!unlockedMap[p.packCode];
        var ready = Number(p.readyLessonsOnDisk || 0);
        var tagCls = isFree ? "t-free" : (isOwned ? "t-owned" : "t-locked");
        var tagTxt = isFree ? "免费示范包（可直接体验装课）" : (isOwned ? "已解锁授权" : "需 16 位卡密解锁");
        var priceTxt = p.priceCents ? ("¥" + (p.priceCents / 100).toFixed(0)) : "¥0 免费";
        var readyTxt = ready > 0 ? ("已备妥 " + ready + " 节标准互动课") : "内容包待上传至服务器";

        var top = document.createElement("div");
        top.innerHTML =
          '<span class="tag ' + tagCls + '">' + tagTxt + '</span>' +
          '<h3 style="margin:4px 0 6px;font-size:16px">' + (p.title || p.packCode) + '</h3>' +
          '<div class="price">' + priceTxt + ' <span class="muted">/ ' + (p.units ? (p.units + "次") : (p.semester || "按次")) + '</span></div>' +
          '<p class="muted" style="margin:6px 0">' + (p.summary || "") + '</p>' +
          '<p class="muted" style="margin:4px 0 12px">📦 ' + readyTxt + '</p>';

        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn " + ((isFree || isOwned) && ready > 0 ? "btn-ok" : "btn-outline");
        if (ready <= 0) {
          btn.textContent = "等待课件包内容上架";
          btn.disabled = true;
        } else if (isFree || isOwned) {
          btn.textContent = "选择教学计划与课次";
          btn.onclick = function(){
            btn.disabled = true;
            var base = "/teacher/store/packs/" + encodeURIComponent(p.packCode);
            api(base + "/install-options").then(function(options){
              var area = document.createElement("fieldset");
              var legend = document.createElement("legend");
              legend.textContent = "选择目标教学计划和要导入的课次";
              area.appendChild(legend);
              var plans = document.createElement("select");
              plans.setAttribute("aria-label", "目标教学计划");
              var blank = document.createElement("option");
              blank.value = "";
              blank.textContent = options.programs.length ? "请选择教学计划" : "暂无匹配学期，请在周末备课确认年级与学期";
              plans.appendChild(blank);
              options.programs.forEach(function(plan){
                var op = document.createElement("option");
                op.value = String(plan.id);
                op.textContent = plan.academicYear + "年" + plan.term + " · " + plan.grade + "年级";
                plans.appendChild(op);
              });
              area.appendChild(plans);
              if (options.programs.length) { plans.selectedIndex = 1; }
              var owWrap = document.createElement("label");
              owWrap.style.display = "block";
              owWrap.style.margin = "8px 0";
              owWrap.style.fontWeight = "600";
              var owBox = document.createElement("input");
              owBox.type = "checkbox";
              owBox.checked = true;
              owWrap.appendChild(owBox);
              owWrap.appendChild(document.createTextNode(" 覆盖已有课次（替换旧版课件包）"));
              area.appendChild(owWrap);
              var filter = document.createElement("select");
              filter.setAttribute("aria-label", "按学科选择");
              ["全部学科", "数学", "语文", "英语"].forEach(function(name){
                var op = document.createElement("option");
                op.value = name;
                op.textContent = name;
                filter.appendChild(op);
              });
              var subjSet = {};
              options.lessons.forEach(function(l){ subjSet[l.subject] = true; });
              var multiSubj = Object.keys(subjSet).length > 1;
              if (multiSubj) { area.appendChild(filter); }
              var lessons = [];
              options.lessons.forEach(function(lesson){
                var label = document.createElement("label");
                label.style.display = multiSubj ? "block" : "none";
                var box = document.createElement("input");
                box.type = "checkbox";
                box.checked = true;
                label.appendChild(box);
                label.appendChild(document.createTextNode(" " + lesson.subject + " 第" + lesson.lessonNo + "课 " + lesson.title));
                lessons.push({box: box, key: lesson.key, subject: lesson.subject});
                area.appendChild(label);
              });
              filter.onchange = function(){
                lessons.forEach(function(l){ l.box.checked = filter.value === "全部学科" || l.subject === filter.value; });
              };
              var preview = document.createElement("button");
              preview.type = "button";
              preview.className = "btn";
              preview.textContent = "一键预检并安装";
              preview.disabled = !options.programs.length;
              preview.onclick = function(){
                if (!plans.value) { showMsg("installMsg", "请明确选择目标教学计划", true); return; }
                var picked = lessons.filter(function(l){ return l.box.checked; }).map(function(l){ return l.key; });
                if (!picked.length) { showMsg("installMsg", "请至少选择一课", true); return; }
                var target = plans.options[plans.selectedIndex].textContent;
                var payload = {programId: Number(plans.value), lessonKeys: picked, dryRun: true, on_conflict: owBox.checked ? "overwrite" : "skip"};
                preview.disabled = true;
                preview.textContent = "正在预检，请稍候...";
                api(base + "/install", "POST", payload).then(function(check){
                  var summary = check.lessons.map(function(l){
                    var status = l.action === "ready" ? "可导入" : (l.action === "skipped" ? "保留原课" : "不合格");
                    return "[" + status + "] " + l.subject + " 第" + l.lessonNo + "课 " + l.title + (l.message ? "：" + l.message : "");
                  }).join("\n");
                  var result = document.createElement("pre");
                  result.style.whiteSpace = "pre-wrap";
                  result.textContent = target + "\n" + summary;
                  if (area.lastChild !== preview) area.removeChild(area.lastChild);
                  area.appendChild(result);
                  if (!check.lessons.some(function(l){ return l.action === "ready"; }) ||
                      check.lessons.some(function(l){ return l.action === "invalid"; })) return;
                  if (!window.confirm("确认只向以下教学计划安装草稿，不覆盖已有课次？\n" + target + "\n\n" + summary)) return;
                  payload.dryRun = false;
                  payload.receipt = check.receipt;
                  return api(base + "/install", "POST", payload).then(function(res){
                    var ow = res.overwrittenCount || 0;
                    var msg = "覆盖更新 " + ow + " 节，新增草稿 " + (res.installedCount || 0) + " 节，保留原课 " + (res.skippedCount || 0) + " 节，失败 " + (res.failedCount || 0) + " 节。";
                    var errs = (res.lessons || []).filter(function(l){ return l.message; }).map(function(l){ return "第" + l.lessonNo + "课：" + l.message; });
                    if (errs.length) { msg += "\n" + errs.join("\n"); }
                    result.textContent = msg;
                    showMsg("installMsg", msg.split("\n")[0], Boolean(res.failedCount));
                  });
                }).catch(function(err){
                  showMsg("installMsg", err.message, true);
                  var m = el("installMsg"); if (m && m.scrollIntoView) m.scrollIntoView({behavior:"smooth", block:"center"});
                }).then(function(){ preview.disabled = false; preview.textContent = "一键预检并安装"; });
              };
              if (!options.programs.length && isFree) {
                var demo = document.createElement("button");
                demo.type = "button";
                demo.className = "btn btn-outline";
                demo.textContent = "创建并装入示范计划";
                demo.onclick = function(){
                  if (!window.confirm("没有匹配的计划。创建示范计划并安装示范课？")) return;
                  demo.disabled = true;
                  api(base + "/install", "POST", {}).then(function(res){
                    showMsg("installMsg", "示范计划已安装 " + res.installedCount + " 节，请先核对备课。", false);
                  }).catch(function(err){ showMsg("installMsg", err.message, true); demo.disabled = false; });
                };
                area.appendChild(demo);
              }
              area.appendChild(preview);
              card.appendChild(area);
            }).catch(function(err){
              showMsg("installMsg", err.message, true);
              btn.disabled = false;
            });
          };
        } else {
          btn.textContent = "请先在上方输入 16 位卡密解锁";
          btn.onclick = function(){ if (el("codeInput")) { el("codeInput").focus(); } };
        }
        card.appendChild(top);
        card.appendChild(btn);
        grid.appendChild(card);
      })(packs[i]);
    }
  }

  function loadAll(){
    var catPromise = fetch("/public/storefront/catalog").then(function(r){ return r.json(); }).catch(function(){ return { packs: [] }; });
    var billPromise = api("/teacher/billing/overview").catch(function(err){
      showMsg("authNotice", "提示：" + err.message + "（请先在工作台登录教师账号后再核销卡密或一键装课）", true);
      return null;
    });
    var brandPromise = api("/teacher/brand-profile").catch(function(){ return null; });

    Promise.all([catPromise, billPromise, brandPromise]).then(function(res){
      var cat = res[0] || { packs: [] };
      var bill = res[1];
      var brand = res[2];
      unlockedMap = {};
      if (bill && bill.wallet) {
        el("walletBal").textContent = String(bill.wallet.balancePoints) + " 点";
        el("walletIn").textContent = String(bill.wallet.totalRecharged) + " 点";
        el("walletOut").textContent = String(bill.wallet.totalConsumed) + " 点";
        el("byoState").textContent = bill.byoKeyConfigured ? "已配置自有 Key" : "未配置（可用官方算力）";
        var ents = bill.entitlements || [];
        for (var i = 0; i < ents.length; i++) { unlockedMap[ents[i].packCode] = true; }
        var body = el("ledgerBody");
        var logs = bill.recentLedger || [];
        if (!logs.length) {
          body.innerHTML = '<tr><td colspan="5" class="muted">暂无算力流水</td></tr>';
        } else {
          body.innerHTML = "";
          for (var j = 0; j < logs.length; j++) {
            var tr = document.createElement("tr");
            var l = logs[j];
            tr.innerHTML =
              "<td>" + String(l.createdAt || "").replace("T", " ").slice(0, 16) + "</td>" +
              "<td>" + (l.txType || "") + "</td>" +
              "<td>" + (l.deltaPoints > 0 ? ("+" + l.deltaPoints) : l.deltaPoints) + "</td>" +
              "<td>" + l.balanceAfter + "</td>" +
              "<td>" + (l.note || "") + "</td>";
            body.appendChild(tr);
          }
        }
      }
      if (brand) {
        if (el("brandName")) { el("brandName").value = brand.brandName || ""; }
        if (el("brandSlogan")) { el("brandSlogan").value = brand.slogan || ""; }
        if (el("brandQr")) { el("brandQr").value = brand.qrImageDataUrl || ""; }
      }
      renderPacks((cat.timePacks && cat.timePacks.length) ? cat.timePacks : (cat.packs || []));
    });
  }

  if (el("redeemBtn")) {
    el("redeemBtn").onclick = function(){
      var code = (el("codeInput").value || "").trim();
      if (!code) { showMsg("redeemMsg", "请先输入 16 位官方兑换卡密", true); return; }
      el("redeemBtn").disabled = true;
      api("/teacher/billing/redeem", "POST", { code: code }).then(function(res){
        var parts = ["✅ 核销成功！"];
        if (res.addedPoints) { parts.push("到账算力 +" + res.addedPoints + " 点（当前余额 " + res.balancePoints + " 点）"); }
        if (res.unlockedPack) { parts.push("已解锁课件包：" + res.unlockedPack); }
        showMsg("redeemMsg", parts.join(" "), false);
        el("codeInput").value = "";
        el("redeemBtn").disabled = false;
        if (el("reclaimStorageBtn")) {
    el("reclaimStorageBtn").onclick = function(){
      if (!window.confirm("确认清理历史覆盖导入产生的旧撤销快照以释放数据库磁盘空间？\\n（不会影响当前已导入的任何教案、习题和课件）")) return;
      var btn = el("reclaimStorageBtn");
      btn.disabled = true;
      btn.textContent = "正在释放空间…";
      api("/teacher/store/reclaim-storage", "POST", {}).then(function(res){
        var detail = "已清理 " + (res.clearedSnapshots || 0) + " 条历史导入快照";
        if (res.beforeMB !== null && res.afterMB !== null) {
          detail += "，数据库占用 " + res.beforeMB + " MB → " + res.afterMB + " MB（释放 " + res.freedMB + " MB）。现在可以重新导入课件了。";
        } else {
          detail += "，现在可以重新导入课件了。";
        }
        showMsg("installMsg", "✅ " + detail, false);
        btn.disabled = false;
        btn.textContent = "清理历史快照释放空间";
      }).catch(function(err){
        showMsg("installMsg", err.message, true);
        btn.disabled = false;
        btn.textContent = "清理历史快照释放空间";
      });
    };
  }

  loadAll();
      }).catch(function(err){
        showMsg("redeemMsg", err.message, true);
        el("redeemBtn").disabled = false;
      });
    };
  }

  if (el("saveBrandBtn")) {
    el("saveBrandBtn").onclick = function(){
      el("saveBrandBtn").disabled = true;
      api("/teacher/brand-profile", "PUT", {
        brand_name: el("brandName").value,
        slogan: el("brandSlogan").value,
        qr_image_data_url: el("brandQr").value
      }).then(function(){
        showMsg("brandMsg", "✅ 门店品牌与二维码已保存！学生赛后生成的战报海报将自动带上您的门店信息。", false);
        el("saveBrandBtn").disabled = false;
      }).catch(function(err){
        showMsg("brandMsg", err.message, true);
        el("saveBrandBtn").disabled = false;
      });
    };
  }

  if (el("reclaimStorageBtn")) {
    el("reclaimStorageBtn").onclick = function(){
      if (!window.confirm("确认清理历史覆盖导入产生的旧撤销快照以释放数据库磁盘空间？\\n（不会影响当前已导入的任何教案、习题和课件）")) return;
      var btn = el("reclaimStorageBtn");
      btn.disabled = true;
      btn.textContent = "正在释放空间…";
      api("/teacher/store/reclaim-storage", "POST", {}).then(function(res){
        var detail = "已清理 " + (res.clearedSnapshots || 0) + " 条历史导入快照";
        if (res.beforeMB !== null && res.afterMB !== null) {
          detail += "，数据库占用 " + res.beforeMB + " MB → " + res.afterMB + " MB（释放 " + res.freedMB + " MB）。现在可以重新导入课件了。";
        } else {
          detail += "，现在可以重新导入课件了。";
        }
        showMsg("installMsg", "✅ " + detail, false);
        btn.disabled = false;
        btn.textContent = "清理历史快照释放空间";
      }).catch(function(err){
        showMsg("installMsg", err.message, true);
        btn.disabled = false;
        btn.textContent = "清理历史快照释放空间";
      });
    };
  }

  loadAll();
})();
"""


def install_store_pages(implementation: Any) -> Any:
    app = implementation.app
    if getattr(app.state, "store_pages_installed", False):
        return app

    router = APIRouter()

    @router.get("/v1/store", response_class=HTMLResponse, include_in_schema=False)
    def teacher_store_page():
        return HTMLResponse(STORE_HTML, headers={"Cache-Control": "no-store"})

    @router.get(STORE_CLIENT_JS_PATH, include_in_schema=False)
    def teacher_store_client_js():
        return Response(
            STORE_CLIENT_JS,
            media_type="application/javascript; charset=utf-8",
            headers={"Cache-Control": "public, max-age=300"},
        )

    app.include_router(router)
    app.state.store_pages_installed = True
    return router


__all__ = ["STORE_CLIENT_JS_PATH", "STORE_HTML", "install_store_pages"]
