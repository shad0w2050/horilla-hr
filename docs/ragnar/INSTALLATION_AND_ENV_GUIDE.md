# Installation & Environment Variable Guide

## Prerequisites
- Docker & Docker Compose v2.24+ (using Horilla's `Dockerfile`, `docker-compose.yml`, and `docker-compose.prod.yml`)
- PostgreSQL 15+ and Redis 7+

## Environment Variables (in `.env`, derived from `.env.dist`)
- `SECRET_KEY` (unique 50+ char random key; enforced by `horilla/settings/security.py`)
- `ALLOWED_HOSTS` (explicit production hostnames; `*` is rejected)
- `CSRF_TRUSTED_ORIGINS` (explicit `https://` origins)
- `DATABASE_URL` (`postgres://horilla_user:<pass>@db:5432/horilla_db`)
- `DB_INIT_PASSWORD` (non-default strong password)
- `REDIS_URL` (`redis://:<pass>@redis:6379/0`)
- `HORILLA_ENV=production`, `DEBUG=0`, `SECURE_SSL_REDIRECT=1`
- `RAGNAR_ENFORCE_PRIVILEGED_MFA=1` (enforces TOTP MFA for Superuser, HR, Finance, Management sessions)

## Installation & Migration Commands
```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
docker compose exec web python manage.py migrate
docker compose exec web python manage.py collectstatic --noinput
docker compose exec web python manage.py test ragnar_org ragnar_guards ragnar_compliance ragnar_deployments ragnar_payroll_ph ragnar_governance
```
