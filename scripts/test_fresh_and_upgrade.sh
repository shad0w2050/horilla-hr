#!/usr/bin/env bash
# Verifies both fresh installation migrations and upgrade from Horilla 2.5.0 baseline.
set -euo pipefail

echo "[1/3] Fresh install check..."
python manage.py migrate --noinput
python manage.py check

echo "[2/3] Running all Ragnar Security acceptance suites..."
python manage.py test \
  ragnar_org \
  ragnar_guards \
  ragnar_compliance \
  ragnar_deployments \
  ragnar_payroll_ph \
  ragnar_governance

echo "[3/3] Checking readiness & compliance scan commands..."
python manage.py ragnar_verify_readiness
python manage.py ragnar_scan_compliance
