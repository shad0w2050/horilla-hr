"""DRF serializers for Security Ranks, Guard Registry, Personnel History, and Documents."""

from rest_framework import serializers

from .models import (
    GuardProfile,
    PersonnelDocumentRecord,
    PersonnelHistory,
    SecurityRank,
)


class SecurityRankSerializer(serializers.ModelSerializer):
    class Meta:
        model = SecurityRank
        fields = [
            "id",
            "company",
            "code",
            "name",
            "rank_order",
            "requires_lesp",
            "is_supervisory",
            "description",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate(self, attrs):
        instance = self.instance or SecurityRank(**attrs)
        if self.instance:
            for k, v in attrs.items():
                setattr(instance, k, v)
        instance.clean()
        return attrs


class GuardProfileSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    employee_is_active = serializers.BooleanField(
        source="employee.is_active", read_only=True
    )
    branch_code = serializers.CharField(source="branch.code", read_only=True)
    rank_code = serializers.CharField(source="rank.code", read_only=True)
    rank_name = serializers.CharField(source="rank.name", read_only=True)
    is_separated = serializers.BooleanField(read_only=True)

    class Meta:
        model = GuardProfile
        fields = [
            "id",
            "employee",
            "employee_name",
            "employee_is_active",
            "branch",
            "branch_code",
            "rank",
            "rank_code",
            "rank_name",
            "personnel_number",
            "employment_status",
            "is_separated",
            "hire_date",
            "regularization_date",
            "separation_date",
            "separation_reason",
            "firearm_authorized",
            "driver_license_no",
            "height_cm",
            "blood_type",
            "notes",
            "is_active",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "personnel_number",
            "is_separated",
            "created_at",
        ]

    def get_employee_name(self, obj) -> str:
        return obj.employee.get_full_name()


class GuardTransferSerializer(serializers.Serializer):
    new_branch = serializers.IntegerField()
    effective_date = serializers.DateField(required=False)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True)


class GuardSeparationSerializer(serializers.Serializer):
    separation_status = serializers.ChoiceField(
        choices=[(s, s) for s in sorted(GuardProfile.SEPARATED_STATUSES)]
    )
    separation_date = serializers.DateField(required=False)
    reason = serializers.CharField(max_length=500)


class PersonnelHistorySerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )
    previous_branch_code = serializers.CharField(
        source="previous_branch.code", read_only=True, default=None
    )
    new_branch_code = serializers.CharField(
        source="new_branch.code", read_only=True, default=None
    )
    previous_rank_code = serializers.CharField(
        source="previous_rank.code", read_only=True, default=None
    )
    new_rank_code = serializers.CharField(
        source="new_rank.code", read_only=True, default=None
    )

    class Meta:
        model = PersonnelHistory
        fields = [
            "id",
            "guard_profile",
            "guard_personnel_number",
            "event_type",
            "previous_branch",
            "previous_branch_code",
            "new_branch",
            "new_branch_code",
            "previous_rank",
            "previous_rank_code",
            "new_rank",
            "new_rank_code",
            "previous_status",
            "new_status",
            "effective_date",
            "reason",
            "recorded_by",
            "created_at",
        ]
        read_only_fields = fields


class PersonnelDocumentRecordSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )
    document_title = serializers.CharField(source="document.title", read_only=True)
    expiry_date = serializers.DateField(source="document.expiry_date", read_only=True)

    class Meta:
        model = PersonnelDocumentRecord
        fields = [
            "id",
            "guard_profile",
            "guard_personnel_number",
            "document",
            "document_title",
            "expiry_date",
            "category",
            "document_number",
            "verification_status",
            "verified_by",
            "verified_at",
            "verification_notes",
            "is_confidential",
            "is_active",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "verification_status",
            "verified_by",
            "verified_at",
            "created_at",
        ]


class PersonnelDocumentVerifySerializer(serializers.Serializer):
    verification_status = serializers.ChoiceField(
        choices=[
            (PersonnelDocumentRecord.VERIFY_VERIFIED, "Verified"),
            (PersonnelDocumentRecord.VERIFY_REJECTED, "Rejected"),
            (PersonnelDocumentRecord.VERIFY_EXPIRED, "Expired"),
        ]
    )
    verification_notes = serializers.CharField(
        max_length=1000, required=False, allow_blank=True
    )
