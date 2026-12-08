from rest_framework import serializers

from .models import (
    BackgroundCheck,
    ComplianceAlert,
    EligibilityAssessment,
    SecurityLicense,
    TrainingRecord,
)


class SecurityLicenseSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )

    class Meta:
        model = SecurityLicense
        fields = [
            "id",
            "guard_profile",
            "guard_personnel_number",
            "license_number",
            "license_category",
            "issuing_authority",
            "issued_date",
            "expiry_date",
            "firearm_permit_no",
            "firearm_permit_expiry",
            "verification_status",
            "verified_by",
            "verified_at",
            "notify_days_before",
            "document",
            "notes",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "verification_status", "verified_by", "verified_at", "created_at"]


class BackgroundCheckSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )

    class Meta:
        model = BackgroundCheck
        fields = [
            "id",
            "guard_profile",
            "guard_personnel_number",
            "check_type",
            "reference_number",
            "issued_date",
            "expiry_date",
            "result",
            "verified_by",
            "verified_at",
            "document",
            "notes",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "verified_by", "verified_at", "created_at"]


class TrainingRecordSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )

    class Meta:
        model = TrainingRecord
        fields = [
            "id",
            "guard_profile",
            "guard_personnel_number",
            "training_type",
            "course_name",
            "provider",
            "certificate_number",
            "completed_date",
            "expiry_date",
            "hours_completed",
            "passed",
            "document",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class ComplianceAlertSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )

    class Meta:
        model = ComplianceAlert
        fields = [
            "id",
            "guard_profile",
            "guard_personnel_number",
            "alert_type",
            "severity",
            "reference_model",
            "reference_id",
            "due_date",
            "message",
            "is_resolved",
            "resolved_at",
            "resolved_by",
            "created_at",
        ]
        read_only_fields = fields


class EligibilityAssessmentSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )

    class Meta:
        model = EligibilityAssessment
        fields = [
            "id",
            "guard_profile",
            "guard_personnel_number",
            "target_post",
            "effective_date",
            "is_eligible",
            "blocking_reasons",
            "warnings",
            "assessed_by",
            "assessed_at",
        ]
        read_only_fields = fields
