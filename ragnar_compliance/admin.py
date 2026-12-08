from django.contrib import admin

from .models import (
    BackgroundCheck,
    ComplianceAlert,
    EligibilityAssessment,
    SecurityLicense,
    TrainingRecord,
)

admin.site.register(SecurityLicense)
admin.site.register(BackgroundCheck)
admin.site.register(TrainingRecord)
admin.site.register(ComplianceAlert)
admin.site.register(EligibilityAssessment)
