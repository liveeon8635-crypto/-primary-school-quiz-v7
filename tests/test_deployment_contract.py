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


def test_production_startup_preserves_import_history_and_regular_vacuum():
    source = (ROOT / "changying" / "production.py").read_text(encoding="utf-8")

    assert "_reclaim_postgres_before_import" not in source
    assert "TRUNCATE TABLE weekend_plan_import_history" not in source
    assert "DELETE FROM weekend_plan_import_history" not in source
    assert "VACUUM" in source


def test_cn_cloud_env_defaults_and_compose_preserves_live_features():
    env_example = (ROOT / "deploy" / "cn-cloud" / ".env.example").read_text(encoding="utf-8")
    compose = (ROOT / "deploy" / "cn-cloud" / "docker-compose.yml").read_text(encoding="utf-8")
    https_template = (ROOT / "deploy" / "cn-cloud" / "nginx.https.conf.template").read_text(encoding="utf-8")
    app_service = compose.split("\n  app:\n", 1)[1].split("\n  nginx:\n", 1)[0]
    nginx_service = compose.split("\n  nginx:\n", 1)[1]

    assert "HTTP_PORT=80" in env_example
    assert "HOMEWORK_ASSISTANT=0" in env_example
    assert "KNOWLEDGE_MAP=0" in env_example
    assert "PLATFORM_AI_ENABLED=0" in env_example
    assert "TEACHING_DOCUMENT_AI_EGRESS_APPROVED=0" in env_example
    assert "AI_CONFIG_SECRET=" in env_example
    assert "HOMEWORK_VISION_PROVIDER=openai_compatible" in env_example
    assert "HOMEWORK_VISION_BASE_URL=" in env_example
    assert "HOMEWORK_VISION_MODEL=" in env_example
    assert "HOMEWORK_VISION_API_KEY=" in env_example
    assert app_service.count("    env_file:\n") == 1
    assert app_service.count("      - .env\n") == 1
    assert "    env_file:\n" not in nginx_service
    assert 'HOMEWORK_ASSISTANT: "${HOMEWORK_ASSISTANT:-1}"' in compose
    assert 'KNOWLEDGE_MAP: "${KNOWLEDGE_MAP:-1}"' in compose
    assert 'PLATFORM_AI_ENABLED: "${PLATFORM_AI_ENABLED:-0}"' in compose
    assert "/health/db" in compose
    assert 'max-size: "10m"' in compose
    assert 'max-file: "3"' in compose
    assert '"${HTTP_PORT:-80}:80"' in compose
    assert "listen 80 default_server;" in https_template
    assert "listen 443 ssl http2 default_server;" in https_template
    assert https_template.count("return 444;") == 2
    assert "/etc/nginx/certs/changyingfuxue.cn_bundle.crt" in https_template
    assert "/etc/nginx/certs/changyingfuxue.cn.key" in https_template


def test_cn_cloud_backup_scripts_restrict_and_verify_backups():
    backup = (ROOT / "deploy" / "cn-cloud" / "backup_db.sh").read_text(encoding="utf-8")
    cron = (ROOT / "deploy" / "cn-cloud" / "install_backup_cron.sh").read_text(encoding="utf-8")

    assert backup.index("umask 077") < backup.index('mkdir -p "${BACKUP_DIR}"')
    assert 'gzip -c > "${TMP}"' in backup
    assert 'gzip -t "${TMP}"' in backup
    assert 'mv "${TMP}" "${OUT}"' in backup
    assert 'trap \'rm -f "${TMP}"\' EXIT' in backup
    assert 'grep -Fv "${BACKUP_SCRIPT}"' in cron
    assert 'printf \'%s\\n\' "${CRON_ENTRY}"' in cron
