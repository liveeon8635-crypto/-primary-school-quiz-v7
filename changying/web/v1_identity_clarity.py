"""Clarify V1 identity UX while keeping account switching one tap away.

A real account currently maps to one authorized product identity, so the
redundant identity picker remains skipped.  The header action must still offer
"切换账号" because teachers and students routinely share the same device during
acceptance and classroom use.
"""

from __future__ import annotations

from changying.web import v1 as v1_module


V1_IDENTITY_CLARITY_MARKER = "changying_v1_identity_clarity_v1"


def patch_v1_identity_clarity(html: str) -> str:
    if V1_IDENTITY_CLARITY_MARKER in html:
        return html

    choose_marker = "function chooseIdentity(){const choices=identitiesFor(session);identity=null;"
    choose_replacement = (
        "function chooseIdentity(){const choices=identitiesFor(session);"
        "const sl=document.getElementById('signupLink');if(sl)sl.hidden=true;"
        "if(choices.length===1){identity=choices[0];localStorage.setItem(IDENTITY_KEY,identity.key);"
        "chip.textContent=identity.label+' · '+(session.name||'');identityButton.hidden=false;identityButton.textContent='切换账号';"
        "if(identity.mode==='student'&&!pendingIdentityReturnPath){const bl=document.querySelector('.top .brand');if(bl)bl.setAttribute('href','/classic?legacy=1&unified=1&page=practice');openClassic('/v1/tool?page=practice');return}"
        "const fallback=identity.mode==='family'||identity.mode==='student'?'/v1/student':'/v1/workspace?mode='+identity.mode;"
        "const target=pendingIdentityReturnPath||fallback;pendingIdentityReturnPath='';navigate(target);return}"
        "identity=null;"
    )
    if choose_marker not in html:
        raise RuntimeError("V1 identity clarity: chooseIdentity marker not found")
    html = html.replace(choose_marker, choose_replacement, 1)

    button_marker = "identityButton.hidden=false;const path=location.pathname;"
    button_replacement = (
        "identityButton.hidden=false;"
        "identityButton.textContent=choices.length<=1?'切换账号':'切换身份';"
        "const path=location.pathname;"
    )
    if button_marker not in html:
        raise RuntimeError("V1 identity clarity: identity button marker not found")
    html = html.replace(button_marker, button_replacement, 1)

    click_marker = "identityButton.onclick=chooseIdentity;"
    click_replacement = (
        "identityButton.onclick=()=>{"
        "const choices=identitiesFor(session);"
        "if(choices.length<=1){clearAuthStorage();token='';session=null;identity=null;"
        "localStorage.removeItem(IDENTITY_KEY);pendingIdentityReturnPath='';loginView();return}"
        "chooseIdentity()};"
    )
    if click_marker not in html:
        raise RuntimeError("V1 identity clarity: identity click marker not found")
    html = html.replace(click_marker, click_replacement, 1)

    return html.replace(
        "</body>", f"<!-- {V1_IDENTITY_CLARITY_MARKER} --></body>", 1
    )


def install_v1_identity_clarity_patch() -> None:
    if getattr(v1_module, "_identity_clarity_patch_installed", False):
        return
    original = v1_module.v1_html

    def patched_v1_html() -> str:
        return patch_v1_identity_clarity(original())

    v1_module.v1_html = patched_v1_html
    v1_module._identity_clarity_patch_installed = True


__all__ = [
    "V1_IDENTITY_CLARITY_MARKER",
    "install_v1_identity_clarity_patch",
    "patch_v1_identity_clarity",
]
