"""Reference data: platform roles."""
from django.db.models.signals import post_migrate
from django.dispatch import receiver

ROLES = [
    ("donor", "Blood donor", "Consenting blood donor", False),
    ("patient", "Patient / Requester", "Creates and tracks blood requests", False),
    ("volunteer", "Volunteer", "Coordinates verified requests and camps", False),
    ("hospital_staff", "Hospital staff", "Verifies requests for a facility", True),
    ("blood_bank_staff", "Blood bank staff", "Manages inventory for a facility", True),
    ("regional_admin", "Regional administrator", "Oversees a region and its facilities", True),
    ("super_admin", "Super administrator", "Platform configuration and trust review", True),
]


@receiver(post_migrate)
def ensure_roles(sender, **kwargs):
    if sender.label not in {"accounts", "auth"}:
        return
    try:
        from modules.accounts.models import Role

        for slug, name, description, privileged in ROLES:
            Role.objects.update_or_create(
                slug=slug,
                defaults={"name": name, "description": description, "is_privileged": privileged},
            )
    except Exception:
        # During initial migrations the table may not exist yet; a later
        # post_migrate signal from the accounts app will run.
        return
