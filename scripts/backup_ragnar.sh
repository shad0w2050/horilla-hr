#!/usr/bin/env bash
set -euo pipefail

OUT_DIR="${1:-./backups}"
mkdir -p "$OUT_DIR"
STAMP="$(date +%Y%m%d_%H%M%S)"
DUMP_FILE="$OUT_DIR/ragnar_db_${STAMP}.dump"

docker compose exec -T db pg_dump -U "${POSTGRES_USER:-horilla_user}" -Fc "${POSTGRES_DB:-horilla_db}" > "$DUMP_FILE"
sha256sum "$DUMP_FILE" > "${DUMP_FILE}.sha256"
echo "Created PostgreSQL backup: $DUMP_FILE"
