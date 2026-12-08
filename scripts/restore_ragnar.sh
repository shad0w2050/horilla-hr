#!/usr/bin/env bash
set -euo pipefail

DUMP_FILE="${1:?Usage: $0 /path/to/ragnar_db.dump}"
sha256sum -c "${DUMP_FILE}.sha256"

docker compose exec -T db pg_restore -U "${POSTGRES_USER:-horilla_user}" -d "${POSTGRES_DB:-horilla_db}" --clean --if-exists < "$DUMP_FILE"
docker compose exec web python manage.py migrate --check
docker compose exec web python manage.py check --deploy
echo "Restore & verification completed for $DUMP_FILE"
