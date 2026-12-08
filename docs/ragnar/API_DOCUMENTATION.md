# Ragnar Security Workforce Management System - REST API v1 Reference

Base URL: `/api/v1/` (authenticated with Horilla `TenantScopedJWTAuthentication` Bearer token; OpenAPI/Swagger available at `/api/v1/swagger/` and `/api/v1/redoc/`).

## Organization & Sites (`ragnar_org`)
- `GET/POST /api/v1/branches/`, `GET/PUT /api/v1/branches/<pk>/`
- `GET/POST /api/v1/branch-scopes/`, `GET /api/v1/branch-scopes/<pk>/`
- `GET/POST /api/v1/clients/`, `GET/PUT /api/v1/clients/<pk>/`
- `GET/POST /api/v1/sites/`, `GET/PUT /api/v1/sites/<pk>/`
- `GET/POST /api/v1/posts/`, `GET/PUT/DELETE /api/v1/posts/<pk>/`
- `POST /api/v1/site-scopes/`
- `GET /api/v1/org-hierarchy/`

## Security Personnel (`ragnar_guards`)
- `GET/POST /api/v1/ranks/`, `GET /api/v1/ranks/<pk>/`
- `GET/POST /api/v1/personnel/`, `GET /api/v1/personnel/<pk>/`
- `POST /api/v1/personnel/<pk>/transfer/`
- `POST /api/v1/personnel/<pk>/separate/`
- `GET /api/v1/personnel/<pk>/history/`
- `GET/POST /api/v1/personnel-documents/`, `GET /api/v1/personnel-documents/<pk>/`
- `POST /api/v1/personnel-documents/<pk>/verify/`
- `GET /api/v1/personnel-documents/<pk>/download/` (access-controlled attachment download)

## Security Compliance (`ragnar_compliance`)
- `GET/POST /api/v1/licenses/`, `GET /api/v1/licenses/<pk>/`, `POST /api/v1/licenses/<pk>/verify/`
- `GET/POST /api/v1/background-checks/`, `GET /api/v1/background-checks/<pk>/`
- `GET/POST /api/v1/training/`, `GET /api/v1/training/<pk>/`
- `GET /api/v1/compliance-alerts/`
- `POST /api/v1/personnel/<pk>/evaluate-eligibility/`

## Deployments, Scheduling & DOLE Attendance (`ragnar_deployments`)
- `GET/POST /api/v1/assignments/`, `GET /api/v1/assignments/<pk>/`, `POST /api/v1/assignments/<pk>/approve/`
- `GET /api/v1/deployments/history/`
- `GET/POST /api/v1/schedules/`
- `GET/POST /api/v1/relievers/`
- `GET/POST /api/v1/attendance-reconciliation/`

## Philippine Payroll (`ragnar_payroll_ph`)
- `GET/POST /api/v1/payroll-ph/statutory-configs/`
- `GET/POST /api/v1/payroll-ph/profiles/`
- `GET/POST /api/v1/payroll-ph/periods/`, `GET /api/v1/payroll-ph/periods/<pk>/`
- `POST /api/v1/payroll-ph/periods/<pk>/compute/`
- `POST /api/v1/payroll-ph/periods/<pk>/finalize/`
- `POST /api/v1/payroll-ph/periods/<pk>/mark-paid/`
- `GET /api/v1/payroll-ph/periods/<pk>/register/` (CSV)
- `GET /api/v1/payroll-ph/periods/<pk>/bank-export/` (CSV, finalized/paid only)
- `GET /api/v1/payroll-ph/payslips/`
- `GET/POST /api/v1/payroll-ph/adjustments/`

## Performance, Discipline, Analytics, MFA & Integration (`ragnar_governance`)
- `GET/POST /api/v1/evaluations/`
- `GET/POST /api/v1/disciplinary-cases/`
- `GET /api/v1/analytics/hr/`, `/operations/`, `/finance/`, `/compliance/`, `/executive/`
- `GET /api/v1/audit-events/`
- `GET/POST /api/v1/mfa/status/`, `POST /api/v1/mfa/verify/`
- `GET /api/v1/integrations/shadow-nexus/manifest/` (decoupled contract only; `live_integration_enabled: false`)
