#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKUP_SCRIPT="${SCRIPT_DIR}/backup_db.sh"
CRON_ENTRY="30 3 * * * ${BACKUP_SCRIPT} >> /var/log/changying-backup.log 2>&1"
CURRENT_CRONTAB="$(crontab -l 2>/dev/null || true)"

{
    printf '%s\n' "${CURRENT_CRONTAB}" | grep -Fv "${BACKUP_SCRIPT}" || true
    printf '%s\n' "${CRON_ENTRY}"
} | crontab -
