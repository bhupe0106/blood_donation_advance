"""Backend-enforced role and object permissions.

Frontend checks are advisory only; every sensitive API view relies on these
classes or on service-level object checks.
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission

ADMIN_ROLES = {"super_admin", "regional_admin"}
STAFF_ROLES = {"hospital_staff", "blood_bank_staff", "volunteer"}


def user_has_role(user, *slugs: str) -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.roles.filter(slug__in=slugs).exists()


class HasRole(BasePermission):
    """Usage: ``permission_classes = [HasRole.of("donor")]``."""

    required_roles: tuple[str, ...] = ()

    @classmethod
    def of(cls, *roles: str):
        return type(f"HasRole{'_'.join(roles)}", (cls,), {"required_roles": roles})

    def has_permission(self, request, view):
        return user_has_role(request.user, *self.required_roles) or user_has_role(
            request.user, "super_admin"
        )


class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_superuser) or user_has_role(
            request.user, "super_admin"
        )


class IsAdminOrRegionalAdmin(BasePermission):
    def has_permission(self, request, view):
        return user_has_role(request.user, *ADMIN_ROLES)


class IsEmailVerified(BasePermission):
    message = "Verify your email address to use this feature."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_email_verified)


class IsActiveUser(BasePermission):
    message = "This account is suspended or inactive."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_active and not request.user.is_suspended)


class IsOwner(BasePermission):
    """Object must expose ``owner_field`` (default: user/requester/donor)."""

    owner_field = "user"

    def has_object_permission(self, request, view, obj):
        owner = getattr(obj, self.owner_field, None)
        return owner == request.user


class IsOwnerOrAdmin(BasePermission):
    owner_fields = ("user", "requester", "donor", "created_by")

    def has_object_permission(self, request, view, obj):
        if user_has_role(request.user, *ADMIN_ROLES):
            return True
        if request.method in SAFE_METHODS:
            return any(getattr(obj, f, None) == request.user for f in self.owner_fields)
        return any(getattr(obj, f, None) == request.user for f in self.owner_fields)


class ReadOnly(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS


def active_facility_ids(user):
    """Facility IDs the user is an active staff member of."""
    if not user or not user.is_authenticated:
        return []
    from modules.facilities.models import FacilityStaff

    return list(
        FacilityStaff.objects.filter(user=user, is_active=True).values_list("facility_id", flat=True)
    )
