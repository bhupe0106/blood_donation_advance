from django.apps import AppConfig


class DonorsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "modules.donors"
    label = "donors"
    verbose_name = "Donors"
