from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("practice_hub_test_helpers", ROOT / "tests/test_homework_solve.py")
helpers = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = helpers
spec.loader.exec_module(helpers)


def test_practice_hub_mobile_layout_is_rendered_by_the_classic_route(tmp_path):
    helpers.run_isolated(
        tmp_path,
        helpers.COMMON
        + r'''
with TestClient(app) as client:
    response = client.get(
        "/classic?legacy=1&unified=1&page=practice",
        headers={"Accept-Encoding": "identity"},
    )
    assert response.status_code == 200, response.text
    html = response.text

    assert 'head("自主练习"' not in html
    assert '<style>@media (max-width:640px)' in html
    assert ".ph-grade-selector{display:flex!important;flex-wrap:nowrap!important;width:100%" in html
    assert ".ph-subject-row button{flex:1 1 0;min-height:44px!important" in html
    assert 'phGradeBtn" data-grade="' in html
    assert 'aria-pressed="' in html
    assert 'class="card ph-entry-card" href="' in html
    assert "conf.mapHref" in html
    assert "conf.spHref" in html
    assert ".ph-entry-card:active{transform:translateY(2px)" in html
print("OK")
''',
    )
