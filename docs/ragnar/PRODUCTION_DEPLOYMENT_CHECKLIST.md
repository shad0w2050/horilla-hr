# Production Deployment Checklist

- [ ] `DEBUG=0`, `HORILLA_ENV=production`, strong `SECRET_KEY`, `DB_INIT_PASSWORD`, and explicit `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` set.
- [ ] `SECURE_SSL_REDIRECT=1` behind TLS-terminating reverse proxy (`nginx`).
- [ ] `RAGNAR_ENFORCE_PRIVILEGED_MFA=1` enabled and Superuser/HR/Finance/Management TOTP devices enrolled.
- [ ] PostgreSQL migrations verified (`python manage.py migrate --check`) on fresh DB and upgrade snapshot.
- [ ] All automated tests pass (`ragnar_org`, `ragnar_guards`, `ragnar_compliance`, `ragnar_deployments`, `ragnar_payroll_ph`, `ragnar_governance`, plus upstream Horilla tests).
- [ ] Effective-dated `StatutoryConfiguration` tables (`sss`, `philhealth`, `pagibig`, `bir_withholding`, `dole_wage_order`, `dole_premiums`) reviewed, validated by Finance/Compliance, and flagged `approved_for_production=True`.
- [ ] Encrypted media storage / S3 SSE enabled for confidential personnel documents.
- [ ] Automated encrypted PostgreSQL backup + tested restore drill verified.
- [ ] Staging UAT signed off by HR, Operations, Finance, and Executive stakeholders.
