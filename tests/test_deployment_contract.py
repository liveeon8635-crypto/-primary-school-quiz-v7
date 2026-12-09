from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _string_assignment(source: str, name: str) -> str:
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    value = ast.literal_eval(node.value)
                    assert isinstance(value, str)
                    return value
    raise AssertionError(f"missing string assignment: {name}")


def test_render_uses_permanent_entrypoint():
    render_yaml = (ROOT / "render.yaml").read_text(encoding="utf-8")
    assert "startCommand: uvicorn app:app --host 0.0.0.0 --port $PORT" in render_yaml
    assert "healthCheckPath: /health" in render_yaml
    assert "uvicorn app_v" not in render_yaml


def test_app_py_stays_thin_and_version_agnostic():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert len(source.splitlines()) <= 12
    assert "from changying.production import app" in source
    assert "app_v" not in source


def test_production_module_and_asset_version_move_together():
    source = (ROOT / "changying" / "production.py").read_text(encoding="utf-8")
    production_module = _string_assignment(source, "PRODUCTION_MODULE")
    asset_version = _string_assignment(source, "ASSET_VERSION")

    assert production_module.startswith("app_v")
    assert asset_version == production_module.removeprefix("app_v")
    assert (ROOT / f"{production_module}.py").is_file()



def test_postgres_startup_maintenance_preserves_undo_history(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    import sqlalchemy

    path = ROOT / "changying" / "production.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    maintenance = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                       and node.name == "_reclaim_postgres_before_import")
    ns = {}
    exec(compile(ast.Module(body=[maintenance], type_ignores=[]), str(path), "exec"), ns)

    engine = MagicMock()
    connected = engine.connect.return_value
    connected.execution_options.return_value = connected
    connection = connected.__enter__.return_value
    statements = []

    def execute(statement, *args, **kwargs):
        query = str(statement)
        statements.append(query)
        # Simulate an existing table with live rows. No database is contacted.
        return SimpleNamespace(scalar=lambda: 5 if "COUNT(" in query else 100)

    connection.execute.side_effect = execute
    monkeypatch.setenv("DATABASE_URL", "postgresql://discarded:discarded@invalid.example/test")
    monkeypatch.setattr(sqlalchemy, "create_engine", lambda *args, **kwargs: engine)

    ns[maintenance.name]()
    assert "VACUUM weekend_plan_import_history" in statements
    assert all(sql.startswith(("SELECT ", "VACUUM ")) for sql in statements)
    engine.dispose.assert_called_once()
