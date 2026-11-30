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
    assert '.ph-entry-grid{margin-top:12px;padding-bottom:84px}' in html
    assert ".ph-grade-selector{display:flex!important;flex:1 1 auto;min-width:0;flex-wrap:nowrap!important;width:100%" in html
    assert ".ph-subject-row button{flex:1 1 0;min-height:44px!important" in html
    assert 'phGradeBtn" data-grade="' in html
    assert 'aria-pressed="' in html
    assert 'class="ph-grade-row"' in html
    practice_ui = html.split("const baseGradeLabel=", 1)[1].split('const bm=$("#phSubjMath")', 1)[0]
    assert '练习概览' not in practice_ui
    assert 'tierShort' not in practice_ui and 'relText' not in practice_ui
    assert "全站积分 '+Number(pts.balance" not in practice_ui
    assert 'class="card ph-entry-card ph-map-card" href="' in practice_ui
    assert 'class="card ph-entry-card ph-sprint-card" href="' in practice_ui
    assert '<h2>知识地图</h2>' in practice_ui
    assert '<h2>应试专项</h2>' in practice_ui
    assert 'ph-entry-subtitle' in practice_ui and 'esc(conf.name)' in practice_ui
    assert 'ph-entry-action' not in practice_ui
    assert '打开'+"'+conf.mapTitle+'" not in practice_ui
    assert "conf.mapHref" in html
    assert "conf.spHref" in html
    assert ".ph-entry-card:active{transform:translateY(4px)" in html
    assert ".ph-entry-grid{display:flex!important;flex-direction:column" in html
    assert ".ph-grade-row{flex-direction:row!important" in html
print("OK")
''',
    )
