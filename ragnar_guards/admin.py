from django.contrib import admin

from .models import (
    GuardProfile,
    PersonnelDocumentRecord,
    PersonnelHistory,
    PersonnelNumberSequence,
    SecurityRank,
)

admin.site.register(SecurityRank)
admin.site.register(PersonnelNumberSequence)
admin.site.register(GuardProfile)
admin.site.register(PersonnelHistory)
admin.site.register(PersonnelDocumentRecord)
