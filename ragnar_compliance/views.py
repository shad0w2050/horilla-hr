from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from horilla_api.api_methods.base.pagination import HorillaPageNumberPagination
from ragnar_guards.models import GuardProfile
from ragnar_org.models import SecurityPost
from ragnar_org.permissions import assert_branch_access, get_allowed_branch_ids

from .models import (
    BackgroundCheck,
    ComplianceAlert,
    EligibilityAssessment,
    SecurityLicense,
    TrainingRecord,
)
from .serializers import (
    BackgroundCheckSerializer,
    ComplianceAlertSerializer,
    EligibilityAssessmentSerializer,
    SecurityLicenseSerializer,
    TrainingRecordSerializer,
)
from .services import evaluate_guard_eligibility, verify_security_license

COMPLIANCE_SCOPES = ["hr", "operations", "management"]
HR_COMPLIANCE_SCOPES = ["hr", "management"]


def _scope_guard_queryset(qs, user, role_scopes):
    allowed = get_allowed_branch_ids(user, role_scopes=role_scopes)
    if allowed is None:
        return qs
    if allowed:
        return qs.filter(guard_profile__branch_id__in=allowed)
    return qs.filter(guard_profile__employee__employee_user_id=user)


class SecurityLicenseAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        if pk is not None:
            lic = SecurityLicense.objects.select_related("guard_profile", "guard_profile__employee").filter(pk=pk).first()
            if not lic:
                return Response(
                    {"error": "Permission denied or record unavailable."},
                    status=status.HTTP_404_NOT_FOUND if request.user.is_superuser else status.HTTP_403_FORBIDDEN,
                )
            if lic.guard_profile.employee.employee_user_id_id != request.user.id:
                assert_branch_access(request.user, lic.guard_profile.branch_id, role_scopes=COMPLIANCE_SCOPES)
            return Response(SecurityLicenseSerializer(lic).data)
        qs = _scope_guard_queryset(
            SecurityLicense.objects.select_related("guard_profile").all(),
            request.user,
            COMPLIANCE_SCOPES,
        )
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(SecurityLicenseSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_compliance.add_securitylicense")):
            raise PermissionDenied("Insufficient permissions to create security license.")
        serializer = SecurityLicenseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assert_branch_access(
            request.user,
            serializer.validated_data["guard_profile"].branch_id,
            role_scopes=HR_COMPLIANCE_SCOPES,
        )
        lic = serializer.save()
        return Response(SecurityLicenseSerializer(lic).data, status=status.HTTP_201_CREATED)


class SecurityLicenseVerifyAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_compliance.change_securitylicense")):
            raise PermissionDenied("Insufficient permissions to verify security license.")
        lic = SecurityLicense.objects.select_related("guard_profile", "guard_profile__employee").filter(pk=pk).first()
        if not lic:
            return Response(
                {"error": "Not permitted."},
                status=status.HTTP_404_NOT_FOUND if request.user.is_superuser else status.HTTP_403_FORBIDDEN,
            )
        assert_branch_access(request.user, lic.guard_profile.branch_id, role_scopes=HR_COMPLIANCE_SCOPES)
        new_status = request.data.get("verification_status", SecurityLicense.VERIFY_VERIFIED)
        try:
            updated = verify_security_license(
                license_obj=lic,
                verification_status=new_status,
                verified_by=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SecurityLicenseSerializer(updated).data)


class BackgroundCheckAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        if pk is not None:
            chk = BackgroundCheck.objects.select_related("guard_profile", "guard_profile__employee").filter(pk=pk).first()
            if not chk:
                return Response(
                    {"error": "Not permitted."},
                    status=status.HTTP_404_NOT_FOUND if request.user.is_superuser else status.HTTP_403_FORBIDDEN,
                )
            if chk.guard_profile.employee.employee_user_id_id != request.user.id:
                assert_branch_access(request.user, chk.guard_profile.branch_id, role_scopes=HR_COMPLIANCE_SCOPES)
            return Response(BackgroundCheckSerializer(chk).data)
        qs = _scope_guard_queryset(
            BackgroundCheck.objects.select_related("guard_profile").all(),
            request.user,
            HR_COMPLIANCE_SCOPES,
        )
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(BackgroundCheckSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_compliance.add_backgroundcheck")):
            raise PermissionDenied("Insufficient permissions to create background check.")
        serializer = BackgroundCheckSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assert_branch_access(
            request.user,
            serializer.validated_data["guard_profile"].branch_id,
            role_scopes=HR_COMPLIANCE_SCOPES,
        )
        chk = serializer.save()
        return Response(BackgroundCheckSerializer(chk).data, status=status.HTTP_201_CREATED)


class TrainingRecordAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        if pk is not None:
            rec = TrainingRecord.objects.select_related("guard_profile", "guard_profile__employee").filter(pk=pk).first()
            if not rec:
                return Response(
                    {"error": "Not permitted."},
                    status=status.HTTP_404_NOT_FOUND if request.user.is_superuser else status.HTTP_403_FORBIDDEN,
                )
            if rec.guard_profile.employee.employee_user_id_id != request.user.id:
                assert_branch_access(request.user, rec.guard_profile.branch_id, role_scopes=COMPLIANCE_SCOPES)
            return Response(TrainingRecordSerializer(rec).data)
        qs = _scope_guard_queryset(
            TrainingRecord.objects.select_related("guard_profile").all(),
            request.user,
            COMPLIANCE_SCOPES,
        )
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(TrainingRecordSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_compliance.add_trainingrecord")):
            raise PermissionDenied("Insufficient permissions to add training record.")
        serializer = TrainingRecordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assert_branch_access(
            request.user,
            serializer.validated_data["guard_profile"].branch_id,
            role_scopes=COMPLIANCE_SCOPES,
        )
        rec = serializer.save()
        return Response(TrainingRecordSerializer(rec).data, status=status.HTTP_201_CREATED)


class ComplianceAlertAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = _scope_guard_queryset(
            ComplianceAlert.objects.select_related("guard_profile").all(),
            request.user,
            COMPLIANCE_SCOPES,
        )
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(ComplianceAlertSerializer(page, many=True).data)


class GuardEligibilityEvaluateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        guard = GuardProfile.objects.select_related("employee", "branch", "rank").filter(pk=pk).first()
        if not guard:
            return Response(
                {"error": "Not permitted."},
                status=status.HTTP_404_NOT_FOUND if request.user.is_superuser else status.HTTP_403_FORBIDDEN,
            )
        assert_branch_access(request.user, guard.branch_id, role_scopes=COMPLIANCE_SCOPES)
        post_id = request.data.get("target_post")
        target_post = SecurityPost.objects.filter(pk=post_id).first() if post_id else None
        assessment = evaluate_guard_eligibility(
            guard,
            target_post=target_post,
            persist=True,
            assessed_by=request.user,
        )
        return Response(EligibilityAssessmentSerializer(assessment).data, status=status.HTTP_200_OK)
