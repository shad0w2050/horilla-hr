# Phase 0: Horilla HR 2.5.0 Technical Audit & Gap Analysis

- **Repository Inspected:** `https://github.com/shad0w2050/horilla-hr` (commit `df40aa1`)
- **Detected Upstream Version:** Horilla HR `2.5.0` (`horilla/__version__.py`)
- **License:** GNU LGPL-2.1 (`LICENSE`)
- **Runtime Baseline:** Django `~=5.2.17`, Python `3.12–3.14`, PostgreSQL (`psycopg2-binary`), Redis (`django-redis`), `django-apscheduler`, DRF + SimpleJWT (`rest_framework_simplejwt` + `token_blacklist`), `django-auditlog`, `django-simple-history`, `django-axes`.

## Existing Capabilities Reused
1. **Authoritative Employee Entity:** `employee.Employee`, `EmployeeWorkInformation`, `EmployeeBankDetails`, `DisciplinaryAction`.
2. **Company Isolation & Audit:** `HorillaModel` (XSS validation, `created_by`, `modified_by`, `AuditlogHistoryField`), `HorillaCompanyManager`, `CompanyMiddleware`, `TenantScopedJWTAuthentication`.
3. **Document Storage:** `horilla_documents.Document` and `DocumentRequest` with extension/size validation and `expiry_date`.
4. **Attendance, Leave, Payroll Baseline:** `attendance.Attendance`, `base.Roster`, `payroll.Contract` (`daily`/`monthly`/`hourly`, `semi_monthly`), `payroll.PayrollBatch`, `payroll.Payslip`.
5. **Versioned API Surface:** `horilla_api` mounted at `/api/v1/` (with deprecated `/api/` alias) and `drf_yasg` Swagger/ReDoc.

## Identified Architectural & Compliance Gaps
1. **Organization & Client Sites:** Missing `Branch` sub-entity (separate from legal `Company`), `ClientAccount`, `ClientSite`, `SecurityPost`, and branch/site RBAC scoping.
2. **RA 11917 Security Personnel & Compliance:** Missing `GuardProfile` (1:1 `Employee`), `SecurityRank`, atomic agency personnel number generation, `SecurityLicense` (LESP), `BackgroundCheck`, `TrainingRecord`, and deployment `EligibilityAssessment`.
3. **Deployments & Scheduling:** `base.Roster` covers single-company/department daily shifts, lacking post assignments, reliever workflows, multi-shift overlap detection, and `DeploymentHistory`.
4. **Philippine Payroll & Immutability:** Upstream `Payslip` uses `FloatField` and `PayrollBatch.ALLOWED_TRANSITIONS` permits `PAID -> APPROVED`. Missing effective-dated SSS/PhilHealth/Pag-IBIG/BIR/DOLE statutory engines, adjustment-only post-finalization corrections, and Philippine bank exports.
5. **Security Hardening:** Upstream `TwoFactorAuthMiddleware` only provides email OTP when enabled globally; lacks privileged-role TOTP MFA, branch/site scope isolation, and per-document confidentiality access enforcement.
