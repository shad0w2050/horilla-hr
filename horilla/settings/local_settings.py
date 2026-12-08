"""
Client-specific overrides.

Imported last from horilla.settings.__init__ (after base + addons).
Override settings here; do NOT use ``from .base import *`` — that re-exports
base MEDIA_* values and wipes AWS S3 paths set by addons.py.

Examples:

    DEBUG = False
    ALLOWED_HOSTS = ["client.example.com"]
    WHITE_LABELLING = True
    DOC_BASE_URL = "https://www.horilla.com"

    # Extend lists via selective import (same list object as base):
    from .base import INSTALLED_APPS, MIDDLEWARE

    INSTALLED_APPS += ["client_portal"]
    MIDDLEWARE += ["client_portal.middleware.ClientTrackingMiddleware"]
"""


import os
from .base import INSTALLED_APPS, MIDDLEWARE

RAGNAR_APPS = [
    "ragnar_org",
    "ragnar_guards",
    "ragnar_compliance",
    "ragnar_deployments",
    "ragnar_payroll_ph",
    "ragnar_governance",
]

for _app in RAGNAR_APPS:
    if _app not in INSTALLED_APPS:
        INSTALLED_APPS.append(_app)

RAGNAR_ENFORCE_PRIVILEGED_MFA = (
    os.environ.get("RAGNAR_ENFORCE_PRIVILEGED_MFA", "0").strip().lower()
    in {"1", "true", "yes"}
)

if "ragnar_governance.middleware.PrivilegedMFAMiddleware" not in MIDDLEWARE:
    MIDDLEWARE.append("ragnar_governance.middleware.PrivilegedMFAMiddleware")

if not os.environ.get("DATABASE_URL"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("PG_DB_NAME", "ragnar_horilla"),
            "USER": os.environ.get("PG_DB_USER", "ragnar_user"),
            "PASSWORD": os.environ.get("PG_DB_PASSWORD", ""),
            "HOST": os.environ.get("PG_DB_HOST", "127.0.0.1"),
            "PORT": os.environ.get("PG_DB_PORT", "5432"),
        }
    }
