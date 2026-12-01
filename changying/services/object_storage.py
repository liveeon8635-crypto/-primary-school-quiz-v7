"""Domestic cloud object storage (OSS/COS) dual-read adapter for Render -> China migration."""

from __future__ import annotations

import os
from typing import Any


def object_storage_config() -> dict[str, Any]:
    endpoint = (os.getenv("OSS_ENDPOINT") or "").strip()
    bucket = (os.getenv("OSS_BUCKET") or "").strip()
    cdn_base = (os.getenv("OSS_CDN_BASE_URL") or "").strip().rstrip("/")
    return {
        "enabled": bool(endpoint and bucket),
        "endpoint": endpoint,
        "bucket": bucket,
        "cdnBaseUrl": cdn_base,
    }


def resolve_asset_url(oss_object_key: str | None, fallback_url: str) -> str:
    """Return CDN/OSS URL when configured and key is present, else fallback_url."""
    key = (oss_object_key or "").strip().lstrip("/")
    cfg = object_storage_config()
    if cfg["enabled"] and key:
        if cfg["cdnBaseUrl"]:
            return f"{cfg['cdnBaseUrl']}/{key}"
        return f"https://{cfg['bucket']}.{cfg['endpoint'].replace('https://', '').replace('http://', '')}/{key}"
    return fallback_url


__all__ = ["object_storage_config", "resolve_asset_url"]
