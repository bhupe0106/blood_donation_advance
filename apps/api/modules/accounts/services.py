"""Account domain services: tokens, verification, sessions, MFA."""
from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from common.audit import log_audit
from common.exceptions import ConflictError, DomainError, NotFoundError
from modules.accounts.models import (
    LoginAttempt,
    PhoneOTP,
    Role,
    User,
    UserRole,
    UserSession,
    VerificationToken,
)

logger = logging.getLogger(__name__)
SELF_SERVICE_ROLES = {"donor", "patient", "volunteer"}


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


@transaction.atomic
def register_user(*, email: str, password: str, full_name: str, role: str, phone: str = "", language: str = "en", request=None) -> tuple[User, str]:
    email = (email or "").strip().lower()
    if role not in SELF_SERVICE_ROLES:
        raise DomainError("Select a valid account type.", code="invalid_role")
    if User.objects.filter(email=email).exists():
        raise ConflictError("An account with this email already exists.", code="email_taken")
    try:
        validate_password(password)
    except Exception as exc:
        raise DomainError(" ".join(exc.messages), code="weak_password") from exc

    user = User.objects.create_user(
        email=email,
        password=password,
        full_name=full_name.strip(),
        phone=phone.strip(),
        preferred_language=language if language in {"en", "ta", "hi"} else "en",
    )
    role_obj, _ = Role.objects.get_or_create(slug=role, defaults={"name": role.replace("_", " ").title()})
    UserRole.objects.create(user=user, role=role_obj)
    token = create_verification_token(user, VerificationToken.Purpose.EMAIL_VERIFY, hours=48)
    send_verification_email(user, token)
    log_audit(actor=user, action="account.registered", entity_type="user", entity_id=user.id, request=request)
    return user, token


def create_verification_token(user: User, purpose: str, hours: int = 24) -> str:
    VerificationToken.objects.filter(user=user, purpose=purpose, used_at__isnull=True).update(used_at=timezone.now())
    raw = secrets.token_urlsafe(32)
    VerificationToken.objects.create(
        user=user,
        purpose=purpose,
        token_hash=_hash(raw),
        expires_at=timezone.now() + timedelta(hours=hours),
    )
    return raw


def consume_verification_token(raw: str, purpose: str) -> User:
    token = (
        VerificationToken.objects.select_related("user")
        .filter(token_hash=_hash(raw or ""), purpose=purpose)
        .first()
    )
    if not token or not token.is_valid():
        raise DomainError("This link is invalid or has expired.", code="invalid_token")
    token.used_at = timezone.now()
    token.save(update_fields=["used_at"])
    return token.user


def send_verification_email(user: User, token: str) -> None:
    link = f"{settings.FRONTEND_BASE_URL}/verify-email?token={token}"
    try:
        send_mail(
            "Verify your LifeLink AI account",
            f"Hello {user.get_short_name()},\n\nVerify your email: {link}\n\nThis link expires in 48 hours.",
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=True,
        )
    except Exception:  # pragma: no cover
        logger.exception("Verification email failed")


def send_password_reset_email(user: User, token: str) -> None:
    link = f"{settings.FRONTEND_BASE_URL}/reset-password?token={token}"
    try:
        send_mail(
            "Reset your LifeLink AI password",
            f"Reset your password: {link}\n\nIf you did not request this, ignore this email.",
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=True,
        )
    except Exception:  # pragma: no cover
        logger.exception("Password reset email failed")


def record_login_attempt(email: str, ip: str | None, *, successful: bool, user_agent: str = "") -> None:
    LoginAttempt.objects.create(
        email=(email or "")[:254].lower(),
        ip_address=ip,
        successful=successful,
        user_agent=user_agent[:300],
    )


def issue_tokens(user: User, *, request=None) -> tuple[RefreshToken, UserSession]:
    refresh = RefreshToken.for_user(user)
    refresh["roles"] = user.role_slugs()
    refresh["email"] = user.email
    session = UserSession.objects.create(
        user=user,
        jti=str(refresh["jti"]),
        user_agent=(request.META.get("HTTP_USER_AGENT", "")[:300] if request else ""),
        ip_address=_client_ip(request),
        expires_at=timezone.now() + settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"],
    )
    return refresh, session


def rotate_session(old_jti: str, refresh: RefreshToken, request=None) -> UserSession:
    session = UserSession.objects.filter(jti=old_jti, revoked_at__isnull=True).first()
    if session:
        session.revoked_at = timezone.now()
        session.save(update_fields=["revoked_at"])
    user = User.objects.get(id=refresh["user_id"])
    return UserSession.objects.create(
        user=user,
        jti=str(refresh["jti"]),
        user_agent=(request.META.get("HTTP_USER_AGENT", "")[:300] if request else ""),
        ip_address=_client_ip(request),
        expires_at=timezone.now() + settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"],
    )


def revoke_session(user: User, jti: str) -> None:
    UserSession.objects.filter(user=user, jti=jti, revoked_at__isnull=True).update(revoked_at=timezone.now())


def blacklist_refresh(raw: str) -> None:
    try:
        RefreshToken(raw).blacklist()
    except TokenError:
        pass


def _client_ip(request):
    if not request:
        return None
    from common.http import client_ip

    return client_ip(request)


def request_phone_otp(user: User, *, request=None) -> str:
    if not user.phone:
        raise DomainError("Add a phone number to your profile first.", code="phone_missing")
    if not user.is_email_verified:
        raise DomainError("Verify your email before verifying your phone.", code="email_unverified")
    recent = PhoneOTP.objects.filter(user=user, created_at__gte=timezone.now() - timedelta(minutes=10)).count()
    if recent >= 5:
        raise DomainError("Too many OTP requests. Try again later.", code="otp_rate_limited", status_code=429)
    code = f"{secrets.randbelow(1_000_000):06d}"
    PhoneOTP.objects.create(
        user=user,
        code_hash=_hash(f"{user.id}:{code}"),
        expires_at=timezone.now() + timedelta(minutes=10),
    )
    if settings.OTP_PROVIDER == "mock":
        logger.info("MOCK OTP for %s: %s", user.phone, code)
    log_audit(actor=user, action="account.otp_requested", entity_type="user", entity_id=user.id, request=request)
    return code


def verify_phone_otp(user: User, code: str, *, request=None) -> None:
    otp = PhoneOTP.objects.filter(user=user, consumed_at__isnull=True).order_by("-created_at").first()
    if not otp or not otp.is_valid():
        raise DomainError("The code is invalid or has expired.", code="invalid_otp")
    otp.attempts += 1
    otp.save(update_fields=["attempts"])
    if not secrets.compare_digest(otp.code_hash, _hash(f"{user.id}:{code}")):
        raise DomainError("The code is invalid or has expired.", code="invalid_otp")
    otp.consumed_at = timezone.now()
    otp.save(update_fields=["consumed_at"])
    user.is_phone_verified = True
    user.save(update_fields=["is_phone_verified"])
    log_audit(actor=user, action="account.phone_verified", entity_type="user", entity_id=user.id, request=request)


@transaction.atomic
def set_password_with_token(raw: str, password: str, *, request=None) -> User:
    user = consume_verification_token(raw, VerificationToken.Purpose.PASSWORD_RESET)
    try:
        validate_password(password, user=user)
    except Exception as exc:
        raise DomainError(" ".join(exc.messages), code="weak_password") from exc
    user.set_password(password)
    user.save(update_fields=["password"])
    UserSession.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=timezone.now())
    log_audit(actor=user, action="account.password_reset", entity_type="user", entity_id=user.id, request=request)
    return user


def change_password(user: User, current: str, new: str, *, request=None) -> None:
    if not user.check_password(current):
        raise DomainError("Current password is incorrect.", code="invalid_password")
    try:
        validate_password(new, user=user)
    except Exception as exc:
        raise DomainError(" ".join(exc.messages), code="weak_password") from exc
    user.set_password(new)
    user.save(update_fields=["password"])
    UserSession.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=timezone.now())
    log_audit(actor=user, action="account.password_changed", entity_type="user", entity_id=user.id, request=request)


def assign_role(user: User, role_slug: str, *, actor: User, request=None) -> None:
    role = Role.objects.filter(slug=role_slug).first()
    if not role:
        raise NotFoundError("Role not found.")
    UserRole.objects.get_or_create(user=user, role=role, defaults={"assigned_by": actor})
    log_audit(
        actor=actor,
        action="account.role_assigned",
        entity_type="user",
        entity_id=user.id,
        metadata={"role": role_slug},
        request=request,
    )
