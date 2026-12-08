from rest_framework import serializers

from .models import AuditEvent, DisciplinaryCase, GuardEvaluation


class GuardEvaluationSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )

    class Meta:
        model = GuardEvaluation
        fields = "__all__"
        read_only_fields = ["id", "overall_score", "created_at"]


class DisciplinaryCaseSerializer(serializers.ModelSerializer):
    guard_personnel_number = serializers.CharField(
        source="guard_profile.personnel_number", read_only=True
    )

    class Meta:
        model = DisciplinaryCase
        fields = "__all__"
        read_only_fields = ["id", "resolved_by", "resolved_at", "created_at"]


class AuditEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditEvent
        fields = "__all__"
        read_only_fields = fields
