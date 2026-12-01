"""Three-role public landing page (/welcome and unauthenticated /) for Changying."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

PUBLIC_LANDING_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>长缨辅学 · AI 教学督学与 3D 知识对战数字工具</title>
<style>
:root{--ink:#172033;--muted:#5a657d;--line:#e5e9f2;--bg:#f6f8fc;--brand:#b91c1c;--brand2:#ea580c;--ok:#059669;--card:#fff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
a{color:inherit;text-decoration:none}
.nav{position:sticky;top:0;z-index:20;background:rgba(255,255,255,.94);border-bottom:1px solid var(--line);backdrop-filter:blur(8px)}
.nav-in{max-width:1080px;margin:0 auto;padding:12px 16px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.brand{font-size:18px;font-weight:800;letter-spacing:.5px;color:var(--brand);display:flex;align-items:center;gap:8px}
.brand small{font-size:12px;font-weight:600;color:var(--muted);background:#fef2f2;padding:2px 8px;border-radius:999px}
.nav-links{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.btn{display:inline-flex;align-items:center;justify-content:center;padding:9px 16px;border-radius:10px;font-weight:700;font-size:14px;border:1px solid transparent;cursor:pointer}
.btn-primary{background:linear-gradient(135deg,var(--brand),var(--brand2));color:#fff}
.btn-outline{background:#fff;border-color:var(--line);color:var(--ink)}
.wrap{max-width:1080px;margin:0 auto;padding:24px 16px 40px}
.hero{background:linear-gradient(135deg,#1e293b 0%,#312e81 55%,#7c2d12 100%);color:#fff;border-radius:22px;padding:30px 24px;position:relative;overflow:hidden}
.hero-tag{display:inline-block;padding:4px 12px;border-radius:999px;background:rgba(255,255,255,.14);font-size:12px;font-weight:700;margin-bottom:12px}
.hero h1{margin:0 0 10px;font-size:28px;line-height:1.3}
.hero p{margin:0 0 20px;color:rgba(255,255,255,.88);max-width:680px;font-size:15px}
.hero-cta{display:flex;gap:12px;flex-wrap:wrap}
.hero-meta{margin-top:18px;display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:rgba(255,255,255,.82)}
.section-title{margin:30px 0 14px;font-size:20px;font-weight:800;display:flex;align-items:center;justify-content:space-between;gap:10px}
.section-title small{font-size:13px;font-weight:500;color:var(--muted)}
.grid3{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px;display:flex;flex-direction:column;justify-content:space-between}
.card h3{margin:0 0 8px;font-size:18px}
.card p{margin:0 0 14px;color:var(--muted);font-size:14px}
.badge{display:inline-block;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:700;margin-bottom:10px}
.b-red{background:#fef2f2;color:#b91c1c}
.b-blue{background:#eff6ff;color:#1d4ed8}
.b-green{background:#ecfdf5;color:#047857}
.ul{margin:0 0 16px;padding-left:18px;color:#334155;font-size:13px}
.ul li{margin:4px 0}
.store-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}
.price{font-size:24px;font-weight:800;color:var(--brand);margin:6px 0}
.price small{font-size:13px;color:var(--muted);font-weight:500}
.safe-bar{margin-top:26px;background:#ecfdf5;border:1px solid #a7f3d0;color:#065f46;border-radius:14px;padding:14px 18px;font-size:13px;display:flex;gap:12px;flex-wrap:wrap;align-items:center;justify-content:space-between}
@media (max-width:600px){.hero h1{font-size:22px}.hero{padding:22px 16px}}
</style>
</head>
<body>
<header class="nav">
  <div class="nav-in">
    <a class="brand" href="/welcome">长缨辅学 <small>AI 督学与自主练习工具</small></a>
    <div class="nav-links">
      <a class="btn btn-outline" href="#storefront">课件包与算力</a>
      <a class="btn btn-outline" href="/v1">登录工作台</a>
      <a class="btn btn-primary" href="/signup">免费注册</a>
    </div>
  </div>
</header>

<main class="wrap">
  <section class="hero">
    <span class="hero-tag">基础软件永久免费 · 晚托督学 + 周末大屏互动课件 + 3D 神话知识对战</span>
    <h1>让托管与周末班老师减负增效，让孩子主动爱上复盘错题</h1>
    <p>整合晚托错题督学、跨学科知识地图、6/7 阶互动大屏课件、3D 神话知识对战（1v1 / 2v2 / 战报海报）与免费家长成长报告，全端兼容手机、电脑与老旧 iPad。</p>
    <div class="hero-cta">
      <a class="btn btn-primary" href="/signup">免费开通教师工作台</a>
      <a class="btn btn-outline" style="background:rgba(255,255,255,.12);color:#fff;border-color:rgba(255,255,255,.3)" href="/v1">已有账号直接登录</a>
      <a class="btn btn-outline" style="background:rgba(255,255,255,.12);color:#fff;border-color:rgba(255,255,255,.3)" href="/v1/knowledge-battle">预览 3D 神话竞技场</a>
    </div>
    <div class="hero-meta">
      <span>✅ 基础工作台 / 知识对战 / 家长报告 ¥0 免费</span>
      <span>✅ 22:00-08:00 未成年人夜间防沉迷宵禁</span>
      <span>✅ 学生端 0 氪金 · AI 合成内容显著标识</span>
    </div>
  </section>

  <div class="section-title">
    <span>按角色进入专属入口</span>
    <small>老师、学生、家长各司其职，数据全站联动</small>
  </div>
  <section class="grid3">
    <article class="card">
      <div>
        <span class="badge b-red">托管机构 / 个体工作室老师</span>
        <h3>高效备课督学与口碑交付</h3>
        <p>把日常晚托错题、周末互动大屏与家长周报打通，降低老师重复劳动，直观呈现教学成果。</p>
        <ul class="ul">
          <li>永久免费：学生档案、晚托督学、家长成长报告</li>
          <li>选配增强：语数英学期 6/7 阶互动课件包一键装课</li>
          <li>免配 Key：支持官方国产合规 AI 算力卡密，也支持自填 Key</li>
        </ul>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <a class="btn btn-primary" style="flex:1" href="/signup">免费注册工作台</a>
        <a class="btn btn-outline" href="/v1">老师登录</a>
      </div>
    </article>

    <article class="card">
      <div>
        <span class="badge b-blue">小学生自主练习端</span>
        <h3>3D 神话知识对战 · 越复盘越强</h3>
        <p>用哪吒、马良、精卫、悟空守护三科知识塔！地图越全血越厚，专项越熟技能越强。</p>
        <ul class="ul">
          <li>支持幽灵对战、1v1 真人排位、好友房间码与 2v2 组队</li>
          <li>赛后一键生成专属战报海报与约战海报</li>
          <li>每日 22:00-08:00 自动开启夜间护眼宵禁，保留错题复盘</li>
        </ul>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <a class="btn btn-primary" style="flex:1" href="/v1">学生账号登录</a>
        <a class="btn btn-outline" href="/v1/knowledge-battle">进入竞技场</a>
      </div>
    </article>

    <article class="card">
      <div>
        <span class="badge b-green">家长透明共育端</span>
        <h3>看得见的成长地图与错题闭环</h3>
        <p>告别模糊口头反馈，随时查看孩子的薄弱知识点、晚托巩固进度与对战表现。</p>
        <ul class="ul">
          <li>家长成长报告与家校沟通全面免费开放</li>
          <li>严格执行监护人 AI 授权门禁与儿童隐私保护规则</li>
          <li>零广告、零游戏充值入口，专注学习正向激励</li>
        </ul>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <a class="btn btn-primary" style="flex:1" href="/v1">家长端登录</a>
        <a class="btn btn-outline" href="/legal/children-privacy">儿童隐私规则</a>
      </div>
    </article>
  </section>

  <div class="section-title" id="storefront">
    <span>清晰透明的「免费基础版 + 按需选配」体系</span>
    <small>支持 16 位官方兑换卡密秒开通，零隐藏续费</small>
  </div>
  <section class="store-grid" id="storeGrid">
    <article class="card">
      <div>
        <span class="badge b-green">永久免费</span>
        <h3>基础督学与对战版</h3>
        <div class="price">¥0 <small>/ 永久</small></div>
        <ul class="ul">
          <li>晚托作业与错题督学</li>
          <li>跨学科知识地图 + 3D 神话知识对战</li>
          <li>家长成长报告与家校沟通</li>
          <li>支持老师自填 API Key（0 抽成）</li>
        </ul>
      </div>
      <a class="btn btn-outline" href="/signup">立即免费开通</a>
    </article>
    <article class="card">
      <div>
        <span class="badge b-red">高口碑内容包</span>
        <h3>学期互动课件整包</h3>
        <div class="price">¥299 <small>起 / 学期</small></div>
        <ul class="ul">
          <li>语 / 数 / 英 6–7 阶互动大屏课件</li>
          <li>配套配图、双语音朗读与随堂自测</li>
          <li>输入 16 位卡密一键装课直接开讲</li>
        </ul>
      </div>
      <a class="btn btn-primary" href="/v1">登录后兑换安装</a>
    </article>
    <article class="card">
      <div>
        <span class="badge b-blue">免配 Key 省心充</span>
        <h3>官方国产合规 AI 算力卡</h3>
        <div class="price">¥39 <small>起 / 500 点</small></div>
        <ul class="ul">
          <li>直连国内已备案大模型，开箱即用</li>
          <li>轻文本 1 点 / 长课件 3 点 / 识图 5 点</li>
          <li>上游异常自动冲正退点，余额归零无缝切回自有 Key</li>
        </ul>
      </div>
      <a class="btn btn-primary" href="/v1">登录后充值核销</a>
    </article>
  </section>

  <div class="safe-bar">
    <span>🛡️ <strong>合规承诺</strong>：长缨辅学定位为数字化教学督学与自主练习工具，严守未成年人夜间休息保护（22:00-08:00）、儿童个人信息单独授权及 AI 生成合成内容显著标识规范。</span>
    <a class="btn btn-outline" href="/legal/children-privacy">查看保护规则</a>
  </div>
</main>
</body>
</html>
"""


def install_public_landing_views(implementation: Any) -> Any:
    """Register public three-role landing page route /welcome."""
    app = implementation.app
    if getattr(app.state, "public_landing_installed", False):
        return app

    router = APIRouter()

    @router.get("/welcome", response_class=HTMLResponse, include_in_schema=False)
    def public_landing_page():
        return HTMLResponse(
            PUBLIC_LANDING_HTML,
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "X-Changying-Entry": "public-landing",
            },
        )

    app.include_router(router)
    app.state.public_landing_installed = True
    return router


__all__ = ["PUBLIC_LANDING_HTML", "install_public_landing_views"]
