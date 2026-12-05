"""Bounded image handling for student weekend answer uploads."""

from __future__ import annotations

import io
import warnings

import anyio
from fastapi import HTTPException, UploadFile

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_STORED_BYTES = 3 * 1024 * 1024
MAX_IMAGE_PIXELS = 16_000_000
MAX_IMAGE_SIDE = 5_000

_IMAGE_PROCESS_LIMITER = anyio.CapacityLimiter(1)


def _normalize_image(raw: bytes) -> tuple[bytes, str]:
    """Validate and normalize a photo without allowing unbounded pixel work."""
    # PNG dimensions are available in the fixed IHDR header. Keep small uploads
    # byte-for-byte compatible without invoking the decoder on the request path.
    if raw.startswith(b"\x89PNG\r\n\x1a\n") and len(raw) >= 33 and b"IEND\xaeB`\x82" in raw[-128:]:
        width = int.from_bytes(raw[16:20], "big")
        height = int.from_bytes(raw[20:24], "big")
        if width < 1 or height < 1 or width > MAX_IMAGE_SIDE or height > MAX_IMAGE_SIDE:
            raise HTTPException(413, "照片尺寸过大，请缩小取景范围后重拍")
        if width * height > MAX_IMAGE_PIXELS:
            raise HTTPException(413, "照片像素过多，请缩小取景范围后重拍")
        trimmed = raw[: raw.rfind(b"IEND\xaeB`\x82") + 8]
        if len(trimmed) <= MAX_STORED_BYTES:
            return trimmed, "image/png"

    try:
        from PIL import Image, ImageOps

        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as source:
                original_format = source.format
                width, height = source.size
                if width < 1 or height < 1 or width > MAX_IMAGE_SIDE or height > MAX_IMAGE_SIDE:
                    raise HTTPException(413, "照片尺寸过大，请缩小取景范围后重拍")
                if width * height > MAX_IMAGE_PIXELS:
                    raise HTTPException(413, "照片像素过多，请缩小取景范围后重拍")
                # Keep ordinary JPEG bytes intact without decoding/re-encoding pixels.
                if original_format == "JPEG" and raw.startswith(b"\xff\xd8\xff") and b"\xff\xd9" in raw[-128:]:
                    trimmed = raw[: raw.rfind(b"\xff\xd9") + 2]
                    if len(trimmed) <= MAX_STORED_BYTES:
                        return trimmed, "image/jpeg"
                source.load()
                image = ImageOps.exif_transpose(source).convert("RGB")
                image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
                for quality in (82, 70, 58):
                    buf = io.BytesIO()
                    image.save(buf, format="JPEG", quality=quality, optimize=False)
                    encoded = buf.getvalue()
                    if len(encoded) <= MAX_STORED_BYTES:
                        return encoded, "image/jpeg"
    except HTTPException:
        raise
    except Exception as exc:
        # Pillow's bomb warning/error and malformed image errors are client input errors.
        if exc.__class__.__name__ in {"DecompressionBombError", "DecompressionBombWarning"}:
            raise HTTPException(413, "照片像素过多，请缩小取景范围后重拍") from None
        if len(raw) > MAX_STORED_BYTES:
            raise HTTPException(413, "照片不能超过3MB，请裁剪后重试") from None
        raise HTTPException(400, "请上传有效的JPEG、PNG或WEBP照片") from None

    if len(raw) > MAX_STORED_BYTES:
        raise HTTPException(413, "照片压缩后仍超过3MB，请缩小取景范围后重拍")
    raise HTTPException(400, "请上传有效的JPEG、PNG或WEBP照片")


async def read_weekend_answer_photo(file_obj: UploadFile) -> tuple[bytes, str]:
    raw = await file_obj.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "照片不能超过8MB，请裁剪后重试")
    # Pillow decoding and encoding are CPU-heavy; keep them off the event loop
    # and serialize image work to avoid concurrent decode memory spikes.
    return await anyio.to_thread.run_sync(_normalize_image, raw, limiter=_IMAGE_PROCESS_LIMITER)


__all__ = [
    "MAX_IMAGE_PIXELS",
    "MAX_IMAGE_SIDE",
    "MAX_STORED_BYTES",
    "MAX_UPLOAD_BYTES",
    "read_weekend_answer_photo",
]
