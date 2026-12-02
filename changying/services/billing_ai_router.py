"""Official domestic compliant AI credit pool router with seamless BYO-Key fallback."""

from __future__ import annotations

import os
import time
from typing import Any

import requests
from fastapi import HTTPException

from changying.services.marketplace_billing import (
    refund_platform_credits,
    register_marketplace_tables,
    reserve_platform_credits,
)


def platform_ai_config() -> dict[str, Any]:
    enabled = (os.getenv("PLATFORM_AI_ENABLED") or "0").strip().lower() in {"1", "true", "yes", "on"}
    api_key = (os.getenv("PLATFORM_AI_API_KEY") or "").strip()
    base_url = (os.getenv("PLATFORM_AI_BASE_URL") or "https://dashscope.aliyuncs.com/compatible-mode/v1").strip().rstrip("/")
    model = (os.getenv("PLATFORM_AI_MODEL") or "qwen-plus").strip()
    vision_model = (os.getenv("PLATFORM_AI_VISION_MODEL") or "qwen-vl-plus").strip()
    return {
        "available": bool(enabled and api_key),
        "enabled": enabled,
        "apiKey": api_key,
        "baseUrl": base_url,
        "model": model,
        "visionModel": vision_model,
    }


def install_billed_ai_router(implementation: Any) -> None:
    """Wrap implementation._ai_call to route through official domestic AI credits first, falling back to BYO-Key."""
    if getattr(implementation, "_billed_ai_router_installed", False):
        return

    original_ai_call = implementation._ai_call
    tables = register_marketplace_tables(implementation)

    def billed_ai_call(db, u, feature, prompt, images=None, timeout=90, rate_check=None, **kwargs):
        cfg = platform_ai_config()
        imgs = images or []
        if cfg["available"] and u is not None and getattr(u, "school_id", None) is not None:
            school_id = int(u.school_id)
            user_id = int(u.id) if getattr(u, "id", None) is not None else None
            deducted, cost, _bal = reserve_platform_credits(
                db, tables, school_id, user_id, feature, has_images=bool(imgs)
            )
            if deducted:
                started = time.time()
                model = cfg["visionModel"] if imgs else cfg["model"]
                status = "ok"
                err = ""
                out = ""
                data: dict[str, Any] = {}
                try:
                    headers = {
                        "Authorization": f"Bearer {cfg['apiKey']}",
                        "Content-Type": "application/json",
                    }
                    content = (
                        [{"type": "text", "text": prompt}]
                        + [{"type": "image_url", "image_url": {"url": x}} for x in imgs]
                        if imgs
                        else prompt
                    )
                    r = requests.post(
                        cfg["baseUrl"] + "/chat/completions",
                        headers=headers,
                        json={
                            "model": model,
                            "messages": [{"role": "user", "content": content}],
                            "temperature": 0.2,
                        },
                        timeout=timeout,
                    )
                    try:
                        data = r.json()
                    except Exception:
                        data = {}
                    if not r.ok:
                        raise HTTPException(502, f"官方算力服务请求失败 HTTP {r.status_code}")
                    out = implementation._ai_extract_text(data)
                    if not out:
                        raise HTTPException(502, "官方算力服务未返回可用文本")
                    return out
                except HTTPException as exc:
                    status = "error"
                    err = str(exc.detail)
                    refund_platform_credits(db, tables, school_id, user_id, feature, cost, reason=f"上游错误自动退点：{err[:120]}")
                    raise
                except requests.Timeout:
                    status = "error"
                    err = "官方算力服务响应超时"
                    refund_platform_credits(db, tables, school_id, user_id, feature, cost, reason="上游超时自动退点")
                    raise HTTPException(504, "AI 服务响应超时，已自动退回本次消耗点数，请稍后重试")
                except requests.RequestException:
                    status = "error"
                    err = "官方算力服务连接失败"
                    refund_platform_credits(db, tables, school_id, user_id, feature, cost, reason="上游网络异常自动退点")
                    raise HTTPException(502, "无法连接官方 AI 服务，已自动退回本次消耗点数")
                finally:
                    latency = int((time.time() - started) * 1000)
                    inp, outp = implementation._ai_usage_values("openai_compatible", data)
                    db.add(
                        implementation.AIUsageLog(
                            school_id=school_id,
                            user_id=user_id,
                            feature=feature,
                            provider="platform_domestic_llm",
                            model=model,
                            status=status,
                            prompt_chars=len(prompt),
                            output_chars=len(out),
                            input_tokens=inp,
                            output_tokens=outp,
                            latency_ms=latency,
                            error=err[:1000],
                        )
                    )
                    try:
                        db.commit()
                    except Exception:
                        db.rollback()

        # Seamless fallback to teacher's own BYO-Key configuration.
        return original_ai_call(db, u, feature, prompt, images=images, timeout=timeout, rate_check=rate_check, **kwargs)

    implementation._ai_call = billed_ai_call
    implementation._billed_ai_router_installed = True


__all__ = ["install_billed_ai_router", "platform_ai_config"]
