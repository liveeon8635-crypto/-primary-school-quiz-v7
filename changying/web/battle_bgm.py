"""Local, versioned knowledge-battle music assets and visible attribution."""
from functools import lru_cache
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

_AUDIO_DIR = Path(__file__).resolve().parent / "static" / "battle_bgm"
_SOURCE = "https://incompetech.com/music/royalty-free/index.html?isrc="
_CC_BY = "https://creativecommons.org/licenses/by/4.0/"
_CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
# scene, title, author, source page, license label and license URL
TRACKS = (
    ("kunlun", "Concentration", "Kevin MacLeod", _SOURCE + "USUAN1700022", "CC BY 4.0", _CC_BY),
    ("donghai", "GameOver or Underwater", "Graciano Choc (Bz.gamedev)",
     "https://opengameart.org/content/gameover-or-underwater", "CC0", _CC0),
    ("penglai", "Guzheng City", "Kevin MacLeod", _SOURCE + "USUAN2100001", "CC BY 4.0", _CC_BY),
    ("bronze", "Asian Drums", "Kevin MacLeod", _SOURCE + "USUAN1100396", "CC BY 4.0", _CC_BY),
    ("observatory", "Odyssey", "Kevin MacLeod", _SOURCE + "USUAN1500012", "CC BY 4.0", _CC_BY),
    ("zhongkao", "Clash Defiant", "Kevin MacLeod", _SOURCE + "USUAN1600003", "CC BY 4.0", _CC_BY),
)
_ALLOWED = {f"{scene}.mp3" for scene, *_ in TRACKS}


@lru_cache(maxsize=1)
def battle_bgm_urls_json() -> str:
    urls = {}
    for scene, *_ in TRACKS:
        filename = f"{scene}.mp3"
        path = _AUDIO_DIR / filename
        if path.is_file():
            version = sha256(path.read_bytes()).hexdigest()[:12]
            urls[scene] = f"/v1/battle-bgm/{filename}?v={version}"
    return json.dumps(urls, separators=(",", ":"))


def battle_bgm_credits_html() -> str:
    items = "".join(
        f'<li><a href="{escape(source, quote=True)}" target="_blank" rel="noopener noreferrer">{escape(title)}</a>'
        f' · {escape(author)} · <a href="{escape(license_url, quote=True)}" target="_blank"'
        f' rel="noopener noreferrer">{escape(license_label)}</a></li>'
        for _, title, author, source, license_label, license_url in TRACKS
    )
    return f'<details id="bgmCredits"><summary>配乐来源</summary><ul>{items}</ul><p>本站裁剪、调整响度并制作循环。</p></details>'


def install_battle_bgm_routes(router: APIRouter) -> None:
    @router.get("/v1/battle-bgm/{filename}", include_in_schema=False)
    def serve_battle_bgm(filename: str):
        if filename not in _ALLOWED:
            raise HTTPException(404, "配乐不存在")
        path = _AUDIO_DIR / filename
        if not path.is_file():
            raise HTTPException(404, "配乐不存在")
        return FileResponse(path, media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=86400"})
