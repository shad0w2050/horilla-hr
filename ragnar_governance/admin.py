from django.contrib import admin

from .models import AuditEvent, DisciplinaryCase, GuardEvaluation, PrivilegedMFADevice

admin.site.register(GuardEvaluation)
admin.site.register(DisciplinaryCase)
admin.site.register(PrivilegedMFADevice)
admin.site.register(AuditEvent)
