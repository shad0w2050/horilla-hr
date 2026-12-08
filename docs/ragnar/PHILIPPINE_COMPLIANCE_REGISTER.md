# Philippine Regulatory & Privacy Compliance Register

| Requirement | Legal / Regulatory Basis | System Implementation |
|---|---|---|
| **Private Security Licensing & Eligibility** | RA 11917 (Private Security Services Industry Act) & PNP-SOSIA rules | `SecurityLicense` (LESP) expiry & verification, `BackgroundCheck`, `TrainingRecord`, `EligibilityAssessment` blocking deployment on expired LESP or separated status |
| **Hours of Work, Night Shift Diff, OT, Holidays, Rest Days** | Labor Code of the Philippines (Book III) & DOLE Rules | `DutySchedule` + `AttendanceReconciliation` calculating exact 22:00-06:00 Manila ND, OT, rest day, and holiday minutes |
| **Regional Minimum Wage Compliance** | DOLE Regional Tripartite Wages and Productivity Boards (RTWPB) | `Branch.dole_region_code`, `ClientSite.dole_region_code`, effective-dated `StatutoryConfiguration(config_type='dole_wage_order')` floor check |
| **Social Security, Health, Housing** | SSS Act (RA 11199), Universal Health Care Act (RA 11223), HDMF Law (RA 9679) | Effective-dated configurable tables (`sss`, `philhealth`, `pagibig`) approved prior to production payroll |
| **Withholding Tax & MWE Exemption** | NIRC / TRAIN Law (RA 10963) & BIR Revenue Regulations | Effective-dated `bir_withholding` brackets + `PayrollProfile.tax_exempt_minimum_wage` flag |
| **Data Privacy & Confidential HR Protection** | Data Privacy Act of 2012 (RA 10173) | Branch/site RBAC scoping, zero confidential HR fields on client/site/post APIs, `ProtectedDocumentDownloadAPIView`, scrubbed `AuditEvent` metadata |
