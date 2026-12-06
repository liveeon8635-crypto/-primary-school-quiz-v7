#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKUP_DIR="${SCRIPT_DIR}/backups"
mkdir -p "${BACKUP_DIR}"

# Load .env
set -a
source "${SCRIPT_DIR}/.env"
set +a

STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="${BACKUP_DIR}/changying_${STAMP}.sql.gz"

docker exec changying-db pg_dump -U "${POSTGRES_USER:-changying}" "${POSTGRES_DB:-changying}" | gzip > "${OUT}"
echo "[OK] Backup written: ${OUT}"

# Retain last 14 days
find "${BACKUP_DIR}" -name "changying_*.sql.gz" -mtime +14 -delete
