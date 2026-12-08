#!/usr/bin/env bash
set -euo pipefail

python manage.py check
python manage.py migrate --check || python manage.py migrate
python manage.py test \
  ragnar_org \
  ragnar_guards \
  ragnar_compliance \
  ragnar_deployments \
  ragnar_payroll_ph \
  ragnar_governance
