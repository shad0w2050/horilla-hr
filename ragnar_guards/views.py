"""DRF API views for Security Ranks, Guard Registry, Personnel History, and Documents."""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from horilla_api.api_methods.base.pagination import HorillaPageNumberPagination
from ragnar_org.models import Branch
from ragnar_org.permissions import (
    assert_branch_access,
    filter_queryset_by_branch,
    get_allowed_branch_ids,
)

from .models import (
    GuardProfile,
    PersonnelDocumentRecord,
    PersonnelHistory,
    SecurityRank,
)
from .serializers import (
    GuardProfileSerializer,
    GuardSeparationSerializer,
    GuardTransferSerializer,
    PersonnelDocumentRecordSerializer,
    PersonnelDocumentVerifySerializer,
    PersonnelHistorySerializer,
    SecurityRankSerializer,
)
from .services import (
    register_guard_profile,
    separate_guard,
    transfer_guard_branch,
    verify_personnel_document,
)

HR_AND_OPS_SCOPES = ["hr", "operations", "management"]
HR_ONLY_SCOPES = ["hr", "management"]


def _is_guard_owner(user, guard_profile: GuardProfile) -> bool:
    return bool(
        user.is_authenticated
        and guard_profile.employee.employee_user_id_id == user.id
    )


def _get_guard_or_403(user, pk: int, role_scopes=None, allow_self: bool = False):
    profile = GuardProfile.objects.select_related("employee", "branch", "rank").filter(pk=pk).first()
    if profile is None:
        if user.is_superuser:
            return None, Response(
                {"error": "GuardProfile does not exist."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return None, Response(
            {"error": "You do not have permission to access this personnel record."},
            status=status.HTTP_403_FORBIDDEN,
        )
    if allow_self and _is_guard_owner(user, profile):
        return profile, None
    assert_branch_access(user, profile.branch_id, role_scopes=role_scopes)
    return profile, None


class SecurityRankAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        if pk is not None:
            rank = SecurityRank.objects.filter(pk=pk).first()
            if not rank:
                return Response({"error": "SecurityRank not found."}, status=status.HTTP_404_NOT_FOUND)
            return Response(SecurityRankSerializer(rank).data)
        qs = SecurityRank.objects.all()
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(SecurityRankSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_guards.add_securityrank")):
            raise PermissionDenied("Insufficient permissions to create security ranks.")
        serializer = SecurityRankSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rank = serializer.save()
        return Response(SecurityRankSerializer(rank).data, status=status.HTTP_201_CREATED)


class GuardProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        if pk is not None:
            profile, err = _get_guard_or_403(
                request.user,
                pk,
                role_scopes=HR_AND_OPS_SCOPES,
                allow_self=True,
            )
            if err:
                return err
            return Response(GuardProfileSerializer(profile).data)

        qs = GuardProfile.objects.select_related("employee", "branch", "rank").all()
        allowed_branches = get_allowed_branch_ids(
            request.user, role_scopes=HR_AND_OPS_SCOPES
        )
        if allowed_branches is None:
            pass
        elif allowed_branches:
            qs = qs.filter(branch_id__in=allowed_branches)
        else:
            # Employee self-service only sees their own guard record
            qs = qs.filter(employee__employee_user_id=request.user)

        branch_id = request.query_params.get("branch")
        if branch_id:
            qs = qs.filter(branch_id=branch_id)
        status_param = request.query_params.get("employment_status")
        if status_param:
            qs = qs.filter(employment_status=status_param)

        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(GuardProfileSerializer(page, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_guards.add_guardprofile")):
            raise PermissionDenied("Insufficient permissions to register guard personnel.")
        serializer = GuardProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        assert_branch_access(request.user, data["branch"].id, role_scopes=HR_ONLY_SCOPES)
        try:
            profile = register_guard_profile(
                employee=data["employee"],
                branch=data["branch"],
                rank=data["rank"],
                employment_status=data.get(
                    "employment_status", GuardProfile.STATUS_PROBATIONARY
                ),
                hire_date=data.get("hire_date"),
                recorded_by=request.user,
                firearm_authorized=data.get("firearm_authorized", False),
                notes=data.get("notes", ""),
            )
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(GuardProfileSerializer(profile).data, status=status.HTTP_201_CREATED)


class GuardTransferAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_guards.change_guardprofile")):
            raise PermissionDenied("Insufficient permissions to transfer guard personnel.")
        profile, err = _get_guard_or_403(request.user, pk, role_scopes=HR_ONLY_SCOPES)
        if err:
            return err
        serializer = GuardTransferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_branch = Branch.objects.filter(pk=serializer.validated_data["new_branch"]).first()
        if not new_branch:
            return Response({"error": "Target branch not found."}, status=status.HTTP_404_NOT_FOUND)
        assert_branch_access(request.user, new_branch.id, role_scopes=HR_ONLY_SCOPES)
        try:
            updated = transfer_guard_branch(
                profile=profile,
                new_branch=new_branch,
                effective_date=serializer.validated_data.get("effective_date"),
                reason=serializer.validated_data.get("reason", ""),
                recorded_by=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(GuardProfileSerializer(updated).data, status=status.HTTP_200_OK)


class GuardSeparateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not (request.user.is_superuser or request.user.has_perm("ragnar_guards.change_guardprofile")):
            raise PermissionDenied("Insufficient permissions to separate guard personnel.")
        profile, err = _get_guard_or_403(request.user, pk, role_scopes=HR_ONLY_SCOPES)
        if err:
            return err
        serializer = GuardSeparationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = separate_guard(
                profile=profile,
                separation_status=serializer.validated_data["separation_status"],
                separation_date=serializer.validated_data.get("separation_date"),
                reason=serializer.validated_data["reason"],
                recorded_by=request.user,
            )
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(GuardProfileSerializer(updated).data, status=status.HTTP_200_OK)


class PersonnelHistoryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        profile, err = _get_guard_or_403(
            request.user, pk, role_scopes=HR_AND_OPS_SCOPES, allow_self=True
        )
        if err:
            return err
        qs = PersonnelHistory.objects.filter(guard_profile=profile).select_related(
            "previous_branch", "new_branch", "previous_rank", "new_rank"
        )
        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(PersonnelHistorySerializer(page, many=True).data)


class PersonnelDocumentRecordAPIView(APIView):
    """Confidential personnel document registry restricted to HR/Management or document owner."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        if pk is not None:
            record = PersonnelDocumentRecord.objects.select_related(
                "guard_profile", "guard_profile__employee", "document"
            ).filter(pk=pk).first()
            if record is None:
                if request.user.is_superuser:
                    return Response({"error": "Document record not found."}, status=status.HTTP_404_NOT_FOUND)
                return Response(
                    {"error": "You do not have permission to access this document."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            if not _is_guard_owner(request.user, record.guard_profile):
                assert_branch_access(
                    request.user,
                    record.guard_profile.branch_id,
                    role_scopes=HR_ONLY_SCOPES,
                )
            return Response(PersonnelDocumentRecordSerializer(record).data)

        qs = PersonnelDocumentRecord.objects.select_related(
            "guard_profile", "guard_profile__employee", "document"
        ).all()
        allowed_branches = get_allowed_branch_ids(request.user, role_scopes=HR_ONLY_SCOPES)
        if allowed_branches is None:
            pass
        elif allowed_branches:
            qs = qs.filter(guard_profile__branch_id__in=allowed_branches)
        else:
            qs = qs.filter(guard_profile__employee__employee_user_id=request.user)

        paginator = HorillaPageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(
            PersonnelDocumentRecordSerializer(page, many=True).data
        )

    def post(self, request):
        serializer = PersonnelDocumentRecordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        guard_profile = serializer.validated_data["guard_profile"]
        if not _is_guard_owner(request.user, guard_profile):
            assert_branch_access(
                request.user, guard_profile.branch_id, role_scopes=HR_ONLY_SCOPES
            )
        try:
            instance = PersonnelDocumentRecord(**serializer.validated_data)
            instance.clean()
            instance.save()
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            PersonnelDocumentRecordSerializer(instance).data,
            status=status.HTTP_201_CREATED,
        )


class PersonnelDocumentVerifyAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if not (
            request.user.is_superuser
            or request.user.has_perm("ragnar_guards.change_personneldocumentrecord")
        ):
            raise PermissionDenied("Insufficient permissions to verify personnel documents.")
        record = PersonnelDocumentRecord.objects.select_related(
            "guard_profile", "guard_profile__employee"
        ).filter(pk=pk).first()
        if record is None:
            if request.user.is_superuser:
                return Response({"error": "Document record not found."}, status=status.HTTP_404_NOT_FOUND)
            return Response(
                {"error": "You do not have permission to verify this document."},
                status=status.HTTP_403_FORBIDDEN,
            )
        assert_branch_access(
            request.user, record.guard_profile.branch_id, role_scopes=HR_ONLY_SCOPES
        )
        serializer = PersonnelDocumentVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = verify_personnel_document(
                doc_record=record,
                verification_status=serializer.validated_data["verification_status"],
                verified_by=request.user,
                notes=serializer.validated_data.get("verification_notes", ""),
            )
        except DjangoValidationError as exc:
            return Response({"error": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
        return Response(PersonnelDocumentRecordSerializer(updated).data)
