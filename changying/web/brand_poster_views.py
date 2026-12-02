"""School brand profile & Safari-12-safe ES5 Canvas 2D battle poster generator."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import Column, DateTime, Integer, String, Table, Text, insert, select, update

BATTLE_POSTER_JS_PATH = "/v1/battle-poster.js"


class BrandProfileBody(BaseModel):
    brand_name: str = ""
    slogan: str = ""
    qr_image_data_url: str = ""


def register_brand_profile_table(implementation: Any) -> Table:
    meta = implementation.Base.metadata
    if "school_brand_profiles" in meta.tables:
        return meta.tables["school_brand_profiles"]
    return Table(
        "school_brand_profiles",
        meta,
        Column("id", Integer, primary_key=True),
        Column("school_id", Integer, nullable=False, unique=True, index=True),
        Column("brand_name", String(120), nullable=False, default=""),
        Column("slogan", String(200), nullable=False, default=""),
        Column("qr_image_data_url", Text, nullable=False, default=""),
        Column("updated_at", DateTime, nullable=False, default=datetime.utcnow),
    )


BATTLE_POSTER_JS = r"""(function(){
  if (window.cyGenerateBattlePoster) { return; }

  function drawRoundedRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function showPosterModal(dataUrl, titleText) {
    var old = document.getElementById("cyPosterOverlay");
    if (old && old.parentNode) { old.parentNode.removeChild(old); }
    var ov = document.createElement("div");
    ov.id = "cyPosterOverlay";
    ov.style.cssText = "position:fixed;inset:0;z-index:9999;background:rgba(15,23,42,.82);display:flex;align-items:center;justify-content:center;padding:16px";
    var box = document.createElement("div");
    box.style.cssText = "background:#fff;border-radius:16px;padding:14px;max-width:360px;width:100%;text-align:center;color:#1e293b;font-family:-apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif";
    var tip = document.createElement("div");
    tip.style.cssText = "font-size:13px;font-weight:700;margin-bottom:8px;color:#0f172a";
    tip.textContent = titleText || "长按图片保存战报海报，分享给好友或家长群";
    var img = document.createElement("img");
    img.src = dataUrl;
    img.alt = "战报海报";
    img.style.cssText = "width:100%;border-radius:10px;border:1px solid #e2e8f0;display:block";
    var bar = document.createElement("div");
    bar.style.cssText = "display:flex;gap:8px;margin-top:10px";
    var dl = document.createElement("a");
    dl.href = dataUrl;
    dl.download = "changying-battle-poster.png";
    dl.textContent = "保存图片";
    dl.style.cssText = "flex:1;padding:9px 12px;border-radius:10px;background:#b91c1c;color:#fff;font-weight:700;text-decoration:none;font-size:14px";
    var closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.textContent = "关闭";
    closeBtn.style.cssText = "padding:9px 14px;border-radius:10px;border:1px solid #cbd5e1;background:#f8fafc;color:#334155;font-weight:700;font-size:14px;cursor:pointer";
    closeBtn.onclick = function() { if (ov.parentNode) { ov.parentNode.removeChild(ov); } };
    bar.appendChild(dl);
    bar.appendChild(closeBtn);
    box.appendChild(tip);
    box.appendChild(img);
    box.appendChild(bar);
    ov.appendChild(box);
    ov.onclick = function(e) { if (e.target === ov && ov.parentNode) { ov.parentNode.removeChild(ov); } };
    document.body.appendChild(ov);
  }

  function renderPosterCanvas(opts, brand) {
    var W = 750, H = 1120;
    var canvas = document.createElement("canvas");
    canvas.width = W;
    canvas.height = H;
    var ctx = canvas.getContext("2d");

    var grad = ctx.createLinearGradient(0, 0, W, H);
    grad.addColorStop(0, "#1e1b4b");
    grad.addColorStop(0.55, "#4c1d95");
    grad.addColorStop(1, "#9a3412");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, W, H);

    // Decorative stars
    ctx.fillStyle = "rgba(255,255,255,0.12)";
    for (var i = 0; i < 24; i++) {
      ctx.beginPath();
      ctx.arc((i * 97) % W, (i * 61) % 420, 2 + (i % 3), 0, Math.PI * 2);
      ctx.fill();
    }

    // Top badge
    drawRoundedRect(ctx, 48, 46, 360, 48, 24);
    ctx.fillStyle = "rgba(255,255,255,0.16)";
    ctx.fill();
    ctx.fillStyle = "#fde68a";
    ctx.font = "bold 24px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif";
    ctx.fillText("⚔️ 长缨辅学 · 3D神话知识竞技场", 70, 78);

    // Main title
    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 54px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif";
    ctx.fillText(opts.title || "知识对战战报", 48, 172);

    ctx.fillStyle = "#fef3c7";
    ctx.font = "28px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif";
    ctx.fillText(opts.subtitle || "以题会友 · 边复盘错题边升级守护塔", 48, 222);

    // Score card
    drawRoundedRect(ctx, 48, 268, W - 96, 360, 28);
    ctx.fillStyle = "rgba(255,255,255,0.96)";
    ctx.fill();

    ctx.fillStyle = "#0f172a";
    ctx.font = "bold 36px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif";
    ctx.fillText(opts.headline || "本场战绩汇总", 86, 336);

    ctx.fillStyle = "#b91c1c";
    ctx.font = "bold 46px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif";
    ctx.fillText(opts.scoreLine || "表现出色 · 持续进阶", 86, 412);

    ctx.fillStyle = "#475569";
    ctx.font = "26px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif";
    var detail = (opts.detail || "知识地图与专项双线联动，越复盘越强！").slice(0, 34);
    ctx.fillText(detail, 86, 476);

    ctx.fillStyle = "#059669";
    ctx.font = "bold 26px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif";
    ctx.fillText("🛡️ 纯净益智无氪金 · 22:00-08:00 夜间护眼宵禁", 86, 560);

    // Bottom store / brand footer card
    drawRoundedRect(ctx, 48, 676, W - 96, 360, 28);
    ctx.fillStyle = "#ffffff";
    ctx.fill();

    ctx.fillStyle = "#0f172a";
    ctx.font = "bold 34px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif";
    ctx.fillText((brand && brand.brandName) || "长缨辅学合作教学点", 86, 754);

    ctx.fillStyle = "#64748b";
    ctx.font = "24px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif";
    ctx.fillText((brand && brand.slogan) || "晚托错题督学 + 3D 神话知识对战", 86, 808);
    ctx.fillText("扫码了解体验 · 与同学一起组队复盘", 86, 860);

    function finishDraw() {
      ctx.fillStyle = "rgba(255,255,255,0.75)";
      ctx.font = "20px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif";
      ctx.fillText("由长缨辅学数字督学工具生成", 48, 1082);
      try {
        showPosterModal(canvas.toDataURL("image/png"), opts.modalTip);
      } catch (_e) {
        alert("海报生成失败，请检查浏览器权限");
      }
    }

    if (brand && brand.qrImageDataUrl) {
      var qrImg = new Image();
      qrImg.crossOrigin = "anonymous";
      qrImg.onload = function() {
        try {
          ctx.drawImage(qrImg, W - 270, 728, 190, 190);
        } catch (_err) {}
        finishDraw();
      };
      qrImg.onerror = finishDraw;
      qrImg.src = brand.qrImageDataUrl;
    } else {
      drawRoundedRect(ctx, W - 266, 736, 180, 180, 16);
      ctx.fillStyle = "#f1f5f9";
      ctx.fill();
      ctx.fillStyle = "#475569";
      ctx.font = "bold 22px -apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif";
      ctx.fillText("门店二维码位", W - 242, 834);
      finishDraw();
    }
  }

  window.cyGenerateBattlePoster = function(opts) {
    var payload = opts || {};
    var tok = "";
    try {
      tok = localStorage.getItem("cy_token") || localStorage.getItem("token") || "";
    } catch (_e) {}
    var headers = tok ? { "Authorization": "Bearer " + tok } : {};
    fetch("/student/brand-profile", { headers: headers })
      .then(function(r){ return r.ok ? r.json() : {}; })
      .then(function(brand){ renderPosterCanvas(payload, brand || {}); })
      .catch(function(){ renderPosterCanvas(payload, {}); });
  };
})();
"""


def install_brand_poster_views(implementation: Any) -> Any:
    """Install school brand profile CRUD and ES5 battle poster script."""
    app = implementation.app
    if getattr(app.state, "brand_poster_installed", False):
        return app

    table = register_brand_profile_table(implementation)
    router = APIRouter()
    current_user = implementation.current_user
    get_db = implementation.get_db
    need = implementation.need

    def _ensure(db: Any) -> None:
        table.create(bind=db.get_bind(), checkfirst=True)

    def _profile_payload(db: Any, school_id: int) -> dict[str, Any]:
        _ensure(db)
        row = db.execute(select(table).where(table.c.school_id == school_id)).first()
        school = db.scalar(select(implementation.School).where(implementation.School.id == school_id))
        default_name = getattr(school, "name", "") or "长缨辅学合作教学点"
        if row is None:
            return {
                "schoolId": school_id,
                "brandName": default_name,
                "slogan": "晚托错题督学 + 3D 神话知识对战",
                "qrImageDataUrl": "",
            }
        return {
            "schoolId": school_id,
            "brandName": row.brand_name or default_name,
            "slogan": row.slogan or "晚托错题督学 + 3D 神话知识对战",
            "qrImageDataUrl": row.qr_image_data_url or "",
        }

    @router.get("/teacher/brand-profile")
    def get_teacher_brand_profile(user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "teacher", "admin")
        return _profile_payload(db, int(user.school_id))

    @router.put("/teacher/brand-profile")
    def put_teacher_brand_profile(
        body: BrandProfileBody,
        user: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(user, "teacher", "admin")
        _ensure(db)
        brand_name = (body.brand_name or "").strip()[:120]
        slogan = (body.slogan or "").strip()[:200]
        from changying.services.content_safety import assert_safe_text
        try:
            assert_safe_text(brand_name, field_label="机构名称", check_ad_law=True)
            assert_safe_text(slogan, field_label="宣传标语", check_ad_law=True)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        qr = (body.qr_image_data_url or "").strip()
        if qr and len(qr) > 280000:
            raise HTTPException(400, "二维码图片过大，请控制在 200KB 以内")
        if qr and not (qr.startswith("data:image/") or qr.startswith("https://") or qr.startswith("/")):
            raise HTTPException(400, "二维码仅支持图片 Data URL 或 HTTPS 链接")
        now = datetime.utcnow()
        existing = db.execute(select(table).where(table.c.school_id == int(user.school_id))).first()
        if existing is None:
            db.execute(
                insert(table).values(
                    school_id=int(user.school_id),
                    brand_name=brand_name,
                    slogan=slogan,
                    qr_image_data_url=qr,
                    updated_at=now,
                )
            )
        else:
            db.execute(
                update(table)
                .where(table.c.school_id == int(user.school_id))
                .values(brand_name=brand_name, slogan=slogan, qr_image_data_url=qr, updated_at=now)
            )
        db.commit()
        return {"ok": True, **_profile_payload(db, int(user.school_id))}

    @router.get("/student/brand-profile")
    def get_student_brand_profile(user: Any = Depends(current_user), db: Any = Depends(get_db)):
        # 教育部门合规红线（CY-BOARD-2026-001）：学生端禁止展示商业招生二维码与广告标语
        return {
            "brandName": "",
            "slogan": "",
            "qrImageDataUrl": "",
            "updatedAt": None,
            "disabledForStudent": True,
        }

    @router.get(BATTLE_POSTER_JS_PATH, include_in_schema=False)
    def battle_poster_js():
        return Response(
            BATTLE_POSTER_JS,
            media_type="application/javascript; charset=utf-8",
            headers={"Cache-Control": "public, max-age=300"},
        )

    app.include_router(router)
    app.state.brand_poster_installed = True
    return router


__all__ = [
    "BATTLE_POSTER_JS_PATH",
    "install_brand_poster_views",
    "register_brand_profile_table",
]
