"""Compliance routes, Children's Privacy Policy page & ES5 compliance shell."""

from __future__ import annotations

import gzip
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response

from changying.services.compliance_copy import (
    compliance_meta,
    public_compliance_copy_enabled,
    soften_public_html,
)

COMPLIANCE_SHELL_MARKER = "/v1/compliance-shell.js"

CHILDREN_PRIVACY_BODY_HTML = (
    "<p>长缨辅学（以下简称“本工具”）高度重视不满 14 周岁未成年人（以下简称“儿童”）的个人信息保护。"
    "本规则依据《中华人民共和国个人信息保护法》《未成年人网络保护条例》《儿童个人信息网络保护规定》制定，"
    "在《隐私政策》基础上就儿童个人信息处理作专门说明。</p>"
    "<h2>一、工具定位与收集最小化原则</h2>"
    "<p>本工具仅为教师、托管机构及家庭提供数字化教学督学与自主练习支持。我们仅在教学与学情记录必需范围内，"
    "收集儿童的姓名（或教学昵称）、年级、所在班级、作业提交记录、错题练习记录及课堂积分数据，"
    "不收集与学习无关的敏感生物识别或精准定位信息。</p>"
    "<h2>二、监护人单独同意与 AI 授权门禁</h2>"
    "<p>1. 教师或机构账号录入儿童信息前，须依法取得该儿童监护人的明示同意；家长注册或绑定学生账号时，须单独勾选同意本规则。</p>"
    "<p>2. 向任何生成式人工智能服务发送儿童作业文本或作答图片前，系统强制校验机构数据开关及监护人单独授权记录（<code>guardian_ai_consents</code>），"
    "未获授权的儿童数据不会外发至外部模型。</p>"
    "<h2>三、未成年人夜间休息保护与纯净互动</h2>"
    "<p>系统知识对战等趣味互动模块默认执行每日 <strong>22:00 至次日 08:00</strong> 夜间休息保护，宵禁时段自动暂停开局与答题竞技，"
    "仅保留错题本安静复盘功能；学生端不设任何付费充值、抽卡或诱导消费入口。</p>"
    "<h2>四、数据存储、安全与 AI 生成合成标识</h2>"
    "<p>我们采用 HTTPS 传输加密、密码哈希、权限隔离与脱敏审计保护儿童数据；所有由人工智能辅助生成的题目解析、课件草稿、评语建议及场景配图/配音均附加显著标识，仅供参考并需教师或监护人人工核验。</p>"
    "<h2>五、监护人权利与注销撤回</h2>"
    "<p>监护人有权随时查阅、复制、更正儿童个人信息，撤回 AI 辅助授权，或在账号设置中发起数据导出与注销申请。"
    "数据仅在教学服务存续期间及法定最短保存期限内留存；收到合法注销申请后，我们将在 <strong>15 个工作日</strong> 内完成审核与匿名化/删除处理。</p>"
)

COMPLIANCE_SHELL_JS = r"""(function(){
  if (window.__cyComplianceShellLoaded) { return; }
  window.__cyComplianceShellLoaded = true;

  var DEFAULT_PAIRS = [
    ["强应试全真模考", "单元综合限时挑战"],
    ["应试专项冲刺", "素养阶段自测"],
    ["应试专项", "素养阶段自测"],
    ["强应试", "限时达标"],
    ["冲刺提分", "薄弱点巩固"],
    ["真题密卷", "精选同步练习"],
    ["押题", "精选同步练习"],
    ["提分", "掌握度提升"]
  ];

  function softenTextNodes(root, pairs) {
    if (!root || !pairs || !pairs.length) { return; }
    var walker;
    try {
      walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null, false);
    } catch (_e) { return; }
    var node;
    while ((node = walker.nextNode())) {
      var p = node.parentNode;
      if (!p) { continue; }
      var tag = (p.tagName || "").toUpperCase();
      if (tag === "SCRIPT" || tag === "STYLE" || tag === "TEXTAREA" || tag === "INPUT" || tag === "CODE") {
        continue;
      }
      var val = node.nodeValue;
      if (!val) { continue; }
      var next = val;
      for (var i = 0; i < pairs.length; i++) {
        if (next.indexOf(pairs[i][0]) !== -1) {
          next = next.split(pairs[i][0]).join(pairs[i][1]);
        }
      }
      if (next !== val) { node.nodeValue = next; }
    }
  }

  function injectStyles() {
    if (document.getElementById("cy-compliance-style")) { return; }
    var st = document.createElement("style");
    st.id = "cy-compliance-style";
    st.textContent =
      ".cy-compliance-footer{max-width:1120px;margin:28px auto 16px;padding:12px 16px;border-top:1px solid rgba(31,39,56,.08);color:#6b7280;font-size:12px;line-height:1.7;text-align:center}" +
      ".cy-compliance-footer a{color:#4b5563;text-decoration:none;margin:0 6px}" +
      ".cy-compliance-footer a:hover{text-decoration:underline}" +
      ".cy-ai-badge{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:999px;background:rgba(15,23,42,.06);border:1px solid rgba(15,23,42,.12);color:#475569;font-size:11px;font-weight:600;line-height:1.4;margin-left:6px;vertical-align:middle}";
    (document.head || document.documentElement).appendChild(st);
  }

  function renderFooter(meta) {
    if (!document.body || document.getElementById("cy-compliance-footer")) { return; }
    if (document.body.getAttribute("data-hide-compliance-footer") === "1") { return; }
    var ft = document.createElement("footer");
    ft.id = "cy-compliance-footer";
    ft.className = "cy-compliance-footer";
    var parts = [];
    parts.push("<span>长缨辅学 · " + (meta.productRole || "AI 教学督学与自主练习数字工具") + "</span>");
    parts.push("<a href=\"/legal/terms\" target=\"_blank\" rel=\"noopener\">用户协议</a>");
    parts.push("<a href=\"/legal/privacy\" target=\"_blank\" rel=\"noopener\">隐私政策</a>");
    parts.push("<a href=\"/legal/children-privacy\" target=\"_blank\" rel=\"noopener\">儿童个人信息保护规则</a>");
    if (meta.icpFilingNo) {
      parts.push("<a href=\"" + (meta.icpFilingUrl || "https://beian.miit.gov.cn/") + "\" target=\"_blank\" rel=\"noopener\">" + meta.icpFilingNo + "</a>");
    }
    if (meta.psbFilingNo) {
      parts.push("<span>" + meta.psbFilingNo + "</span>");
    }
    if (meta.eduAppFilingNo) {
      parts.push("<span>" + meta.eduAppFilingNo + "</span>");
    }
    if (meta.aiAlgorithmFilingNo) {
      parts.push("<span>" + meta.aiAlgorithmFilingNo + "</span>");
    }
    ft.innerHTML = parts.join(" · ");
    document.body.appendChild(ft);
  }

  function markAiContainers(label) {
    var nodes = document.querySelectorAll("[data-ai-generated='1'], .ai-result-card");
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i];
      if (n.getAttribute("data-ai-badged") === "1") { continue; }
      n.setAttribute("data-ai-badged", "1");
      var badge = document.createElement("span");
      badge.className = "cy-ai-badge";
      badge.textContent = "✨ " + (label || "AI 生成合成内容 · 需人工核验");
      n.insertBefore(badge, n.firstChild);
    }
  }

  function boot() {
    injectStyles();
    fetch("/public/compliance-meta")
      .then(function(r){ return r.ok ? r.json() : {}; })
      .then(function(meta){
        if (meta && meta.publicComplianceCopyMode !== false) {
          softenTextNodes(document.body, (meta && meta.copyPairs) || DEFAULT_PAIRS);
        }
        renderFooter(meta || {});
        markAiContainers(meta && meta.aiLabel);
      })
      .catch(function(){
        softenTextNodes(document.body, DEFAULT_PAIRS);
        renderFooter({});
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
"""


def install_compliance_views(implementation: Any) -> Any:
    """Install compliance pages, metadata endpoint & lightweight HTML shell middleware."""
    app = implementation.app
    if getattr(app.state, "compliance_views_installed", False):
        return app

    router = APIRouter()

    @router.get("/legal/children-privacy", response_class=HTMLResponse)
    def children_privacy_policy():
        return implementation.legal_page("儿童个人信息保护规则", CHILDREN_PRIVACY_BODY_HTML)

    @router.get("/public/compliance-meta")
    def public_compliance_meta():
        return compliance_meta()

    @router.get(COMPLIANCE_SHELL_MARKER, include_in_schema=False)
    def compliance_shell_js():
        return Response(
            COMPLIANCE_SHELL_JS,
            media_type="application/javascript; charset=utf-8",
            headers={"Cache-Control": "public, max-age=300"},
        )

    app.include_router(router)

    @app.middleware("http")
    async def compliance_html_middleware(request: Request, call_next):
        response = await call_next(request)
        ctype = (response.headers.get("content-type") or "").lower()
        if "text/html" not in ctype:
            return response
        # Skip streaming responses without body attribute or empty redirects.
        if response.status_code < 200 or response.status_code >= 300:
            return response
        body_bytes = getattr(response, "body", None)
        if not body_bytes:
            chunks = []
            async for chunk in response.body_iterator:
                chunks.append(chunk)
            body_bytes = b"".join(chunks)
        is_gzip = (response.headers.get("content-encoding") or "").lower() == "gzip"
        try:
            raw_bytes = gzip.decompress(body_bytes) if is_gzip else body_bytes
            html = raw_bytes.decode("utf-8")
        except Exception:
            return Response(
                content=body_bytes,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )

        changed = False
        if public_compliance_copy_enabled():
            softened = soften_public_html(html)
            if softened != html:
                html = softened
                changed = True
        if COMPLIANCE_SHELL_MARKER not in html and "</body>" in html:
            meta = compliance_meta()
            ssr_parts = [
                f"<span>长缨辅学 · {meta.get('productRole', 'AI 教学督学与自主练习数字工具')}</span>",
                '<a href="/legal/terms" target="_blank" rel="noopener">用户协议</a>',
                '<a href="/legal/privacy" target="_blank" rel="noopener">隐私政策</a>',
                '<a href="/legal/children-privacy" target="_blank" rel="noopener">儿童个人信息保护规则</a>',
            ]
            if meta.get("operatorName"):
                ssr_parts.append(f"<span>运营主体：{meta['operatorName']}</span>")
            if meta.get("supportContact"):
                ssr_parts.append(f"<span>客服/投诉：{meta['supportContact']}</span>")
            if meta.get("businessLicenseUrl"):
                ssr_parts.append(f'<a href="{meta["businessLicenseUrl"]}" target="_blank" rel="noopener">电子亮照</a>')
            if meta.get("icpFilingNo"):
                ssr_parts.append(f'<a href="{meta.get("icpFilingUrl") or "https://beian.miit.gov.cn/"}" target="_blank" rel="noopener">{meta["icpFilingNo"]}</a>')
            if meta.get("psbFilingNo"):
                ssr_parts.append(f"<span>{meta['psbFilingNo']}</span>")
            ssr_footer = (
                '<footer id="cy-compliance-footer" class="cy-compliance-footer" '
                'style="max-width:1120px;margin:28px auto 16px;padding:12px 16px;border-top:1px solid rgba(31,39,56,.08);color:#6b7280;font-size:12px;line-height:1.7;text-align:center">'
                + " · ".join(ssr_parts)
                + "</footer>"
            )
            html = html.replace(
                "</body>",
                f'{ssr_footer}<script src="{COMPLIANCE_SHELL_MARKER}" defer></script></body>',
                1,
            )
            changed = True

        headers = dict(response.headers)
        if changed:
            headers.pop("content-length", None)
            headers.pop("etag", None)
            encoded = html.encode("utf-8")
            out_bytes = gzip.compress(encoded) if is_gzip else encoded
        else:
            out_bytes = body_bytes
        return Response(
            content=out_bytes,
            status_code=response.status_code,
            headers=headers,
            media_type=response.media_type,
        )

    app.state.compliance_views_installed = True
    return router


__all__ = [
    "CHILDREN_PRIVACY_BODY_HTML",
    "COMPLIANCE_SHELL_MARKER",
    "install_compliance_views",
]
