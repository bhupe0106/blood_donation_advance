from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Role, User, UserSession


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("-date_joined",)
    list_display = ("email", "full_name", "is_email_verified", "is_suspended", "date_joined")
    search_fields = ("email", "full_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("full_name", "phone", "preferred_language")}),
        ("Status", {"fields": ("is_active", "is_staff", "is_superuser", "is_suspended", "is_email_verified", "is_phone_verified")}),
        ("Security", {"fields": ("mfa_enabled", "mfa_secret")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "full_name", "password1", "password2")}),)


admin.site.register(Role)
admin.site.register(UserSession)
admin.site.site_header = "LifeLink AI Administration"
admin.site.site_title = "LifeLink AI"
