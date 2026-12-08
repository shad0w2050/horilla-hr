from django.contrib import admin

from .models import (
    AttendanceReconciliation,
    DeploymentHistory,
    DutySchedule,
    GuardAssignment,
    ReliefAssignment,
)

admin.site.register(GuardAssignment)
admin.site.register(DeploymentHistory)
admin.site.register(DutySchedule)
admin.site.register(ReliefAssignment)
admin.site.register(AttendanceReconciliation)
