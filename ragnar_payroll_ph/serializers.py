from rest_framework import serializers

from .models import (
    PayrollAdjustment,
    PayrollLine,
    PayrollPeriod,
    PayrollProfile,
    StatutoryConfiguration,
)


class StatutoryConfigurationSerializer(serializers.ModelSerializer):
    class Meta:
        model = StatutoryConfiguration
        fields = "__all__"
        read_only_fields = ["id", "validated_by", "validated_at", "created_at"]


class PayrollProfileSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )

    class Meta:
        model = PayrollProfile
        fields = "__all__"
        read_only_fields = ["id", "created_at"]


class PayrollPeriodSerializer(serializers.ModelSerializer):
    class Meta:
        model = PayrollPeriod
        fields = "__all__"
        read_only_fields = [
            "id",
            "status",
            "finalized_by",
            "finalized_at",
            "paid_by",
            "paid_at",
            "created_at",
        ]


class PayrollLineSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )

    class Meta:
        model = PayrollLine
        fields = "__all__"
        read_only_fields = ["id", "is_locked", "created_at"]


class PayrollAdjustmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = PayrollAdjustment
        fields = "__all__"
        read_only_fields = ["id", "approval_status", "approved_by", "approved_at", "created_at"]
