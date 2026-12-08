from django.contrib import admin

from .models import (
    Branch,
    ClientAccount,
    ClientSite,
    SecurityPost,
    UserBranchScope,
    UserSiteScope,
)

admin.site.register(Branch)
admin.site.register(UserBranchScope)
admin.site.register(ClientAccount)
admin.site.register(ClientSite)
admin.site.register(SecurityPost)
admin.site.register(UserSiteScope)
