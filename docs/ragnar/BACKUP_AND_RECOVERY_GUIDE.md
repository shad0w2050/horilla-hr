# Backup & Recovery Guide

## PostgreSQL Logical Backup
```bash
docker compose exec -T db pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB" > "ragnar_backup_$(date +%Y%m%d_%H%M%S).dump"
```
Encrypt backup artifacts at rest (GPG / KMS-encrypted bucket) before off-site archival.

## Media / Confidential Documents Backup
Back up the `media` Docker volume (or configure S3 encrypted storage via `AWS_ACCESS_KEY_ID` / `AWS_STORAGE_BUCKET_NAME` in `horilla/settings/addons.py`).

## Verified Restoration Drill Procedure
1. Provision a clean staging PostgreSQL instance.
2. Restore dump: `pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists ragnar_backup.dump`.
3. Run `python manage.py migrate --check` and `python manage.py check --deploy`.
4. Verify historical `PersonnelHistory`, `DeploymentHistory`, finalized `PayrollPeriod`/`PayrollLine`, and `AuditEvent` row counts match source checksums.
