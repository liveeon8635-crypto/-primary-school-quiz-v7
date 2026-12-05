from __future__ import annotations

import io

import pytest
from fastapi import HTTPException
from PIL import Image

from changying.services.weekend_photo import MAX_IMAGE_SIDE, MAX_STORED_BYTES, _normalize_image


def _image_bytes(size: tuple[int, int], fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (240, 245, 250)).save(buf, format=fmt)
    return buf.getvalue()


def test_normalize_image_keeps_small_jpeg_and_strips_camera_padding():
    raw = _image_bytes((600, 400), "JPEG") + b"\x00camera-padding"
    result, mime = _normalize_image(raw)
    assert mime == "image/jpeg"
    assert result.endswith(b"\xff\xd9")
    assert len(result) <= MAX_STORED_BYTES


def test_normalize_large_photo_to_bounded_jpeg():
    buf = io.BytesIO()
    Image.effect_noise((1800, 1800), 64.0).convert("RGB").save(buf, format="PNG")
    raw = buf.getvalue()
    assert len(raw) > MAX_STORED_BYTES
    result, mime = _normalize_image(raw)
    assert mime == "image/jpeg"
    assert len(result) <= MAX_STORED_BYTES
    with Image.open(io.BytesIO(result)) as im:
        assert max(im.size) <= 1600


def test_reject_photo_above_image_side_limit():
    raw = _image_bytes((MAX_IMAGE_SIDE + 1, 100))
    with pytest.raises(HTTPException) as exc:
        _normalize_image(raw)
    assert exc.value.status_code == 413


def test_reject_invalid_image_larger_than_storage_limit():
    with pytest.raises(HTTPException) as exc:
        _normalize_image(b"x" * (MAX_STORED_BYTES + 1))
    assert exc.value.status_code == 413
