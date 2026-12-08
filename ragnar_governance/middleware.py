"""Optional privileged MFA enforcement middleware for Ragnar Security Group."""

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import redirect

from .services import user_requires_privileged_mfa


class PrivilegedMFAMiddleware:
    """Enforce TOTP MFA verification for privileged users when RAGNAR_ENFORCE_PRIVILEGED_MFA=True."""

    EXEMPT_PREFIXES = (
        "/login",
        "/logout",
        "/admin/login",
        "/api/v1/auth/",
        "/api/v1/mfa/",
        "/health/",
        "/ready/",
        "/static/",
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not getattr(settings, "RAGNAR_ENFORCE_PRIVILEGED_MFA", False):
            return self.get_response(request)

        path = request.path
        if any(path.startswith(prefix) for prefix in self.EXEMPT_PREFIXES):
            return self.get_response(request)

        user = getattr(request, "user", None)
        if user and user.is_authenticated and user_requires_privileged_mfa(user):
            if not request.session.get("ragnar_mfa_verified", False):
                if path.startswith("/api/"):
                    return JsonResponse(
                        {"error": "Privileged TOTP MFA verification is required."},
                        status=403,
                    )
                return redirect("/api/v1/mfa/status/")
        return self.get_response(request)
