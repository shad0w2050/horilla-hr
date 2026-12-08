from django.contrib import admin

from .models import (
    PayrollAdjustment,
    PayrollLine,
    PayrollPeriod,
    PayrollProfile,
    StatutoryConfiguration,
)

admin.site.register(StatutoryConfiguration)
admin.site.register(PayrollProfile)
admin.site.register(PayrollPeriod)
admin.site.register(PayrollLine)
admin.site.register(PayrollAdjustment)
