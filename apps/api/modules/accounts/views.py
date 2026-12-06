"""Authentication and account API views."""
from __future__ import annotations

import logging

from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from common.audit import log_audit
from common.exceptions import DomainError
from common.http import client_ip
from common.permissions import IsSuperAdmin
from modules.accounts.cookies import clear_refresh_cookie, read_refresh_cookie, set_refresh_cookie
from modules.accounts.models import Role, User, UserSession, VerificationToken
from modules.accounts.serializers import (
    AdminUserSerializer,
    AdminUserUpdateSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    MFADisableSerializer,
    MFASetupConfirmSerializer,
    OTPVerifySerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    RoleSerializer,
    SessionSerializer,
    UserSerializer,
)
from modules.accounts.services import (
    assign_role,
    change_password,
    consume_verification_token,
    create_verification_token,
    issue_tokens,
    request_phone_otp,
    revoke_session,
    send_password_reset_email,
    send_verification_email,
    set_password_with_token,
    verify_phone_otp,
)
from modules.accounts.totp import generate_secret, provisioning_uri, verify_code

logger = logging.getLogger(__name__)


def _token_response(user: User, request, *, created: bool = False) -> Response:
    refresh, session = issue_tokens(user, request=request)
    payload = {
        "access": str(refresh.access_token),
        "user": UserSerializer(user).data,
        "expires_in": int(settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()),
    }
    response = Response(payload, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)
    return set_refresh_cookie(response, str(refresh))


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "anon"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        from modules.accounts.services import register_user

        user, token = register_user(request=request, **serializer.validated_data)
        data = {
            "message": "Account created. Check your email to verify your account.",
            "user": UserSerializer(user).data,
        }
        if settings.DEV_EXPOSE_VERIFICATION_TOKENS:
            data["dev_verification_token"] = token
        return Response(data, status=status.HTTP_201_CREATED)


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        token = request.data.get("token", "")
        user = consume_verification_token(token, VerificationToken.Purpose.EMAIL_VERIFY)
        if not user.is_email_verified:
            user.is_email_verified = True
            user.save(update_fields=["is_email_verified"])
        log_audit(actor=user, action="account.email_verified", entity_type="user", entity_id=user.id, request=request)
        return Response({"message": "Email verified.", "user": UserSerializer(user).data})


class ResendVerificationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.is_email_verified:
            return Response({"message": "Email already verified."})
        token = create_verification_token(request.user, VerificationToken.Purpose.EMAIL_VERIFY, hours=48)
        send_verification_email(request.user, token)
        data = {"message": "Verification email sent."}
        if settings.DEV_EXPOSE_VERIFICATION_TOKENS:
            data["dev_verification_token"] = token
        return Response(data)


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(
            data=request.data,
            context={"request": request, "ip": client_ip(request)},
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        user.last_login_ip = client_ip(request)
        user.save(update_fields=["last_login_ip"])
        log_audit(actor=user, action="account.login", entity_type="user", entity_id=user.id, request=request)
        return _token_response(user, request)


class RefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        raw = read_refresh_cookie(request) or request.data.get("refresh", "")
        if not raw:
            return Response(
                {"error": {"code": "refresh_missing", "message": "Your session has expired. Please sign in again."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        old_jti = ""
        try:
            old_jti = str(RefreshToken(raw)["jti"])
        except Exception:
            pass
        serializer = TokenRefreshSerializer(data={"refresh": raw})
        try:
            serializer.is_valid(raise_exception=True)
        except Exception:
            response = Response(
                {"error": {"code": "refresh_invalid", "message": "Your session has expired. Please sign in again."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            return clear_refresh_cookie(response)
        data = serializer.validated_data
        user_id = AccessToken(data["access"])["user_id"]
        user = User.objects.get(id=user_id)
        new_refresh = data.get("refresh")
        if new_refresh:
            try:
                from modules.accounts.services import rotate_session

                rotate_session(old_jti, RefreshToken(new_refresh), request)
            except Exception:
                logger.exception("Session rotation failed")
        response = Response({"access": data["access"], "user": UserSerializer(user).data})
        if new_refresh:
            set_refresh_cookie(response, new_refresh)
        return response


class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        raw = read_refresh_cookie(request) or request.data.get("refresh", "")
        if raw:
            from modules.accounts.services import blacklist_refresh

            try:
                jti = str(RefreshToken(raw)["jti"])
                if request.user and request.user.is_authenticated:
                    revoke_session(request.user, jti)
            except Exception:
                pass
            blacklist_refresh(raw)
        response = Response({"message": "Signed out."})
        return clear_refresh_cookie(response)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        if "phone" in serializer.validated_data:
            request.user.is_phone_verified = False
            request.user.save(update_fields=["is_phone_verified"])
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        change_password(
            request.user,
            serializer.validated_data["current_password"],
            serializer.validated_data["new_password"],
            request=request,
        )
        return Response({"message": "Password updated. Please sign in again."})


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "anon"

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        user = User.objects.filter(email=email, is_active=True).first()
        data = {"message": "If an account exists for that email, a reset link has been sent."}
        if user:
            token = create_verification_token(user, VerificationToken.Purpose.PASSWORD_RESET, hours=2)
            send_password_reset_email(user, token)
            if settings.DEV_EXPOSE_VERIFICATION_TOKENS:
                data["dev_reset_token"] = token
        return Response(data)


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        set_password_with_token(
            serializer.validated_data["token"],
            serializer.validated_data["password"],
            request=request,
        )
        return Response({"message": "Password reset. Sign in with your new password."})


class RequestPhoneOTPView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        code = request_phone_otp(request.user, request=request)
        data = {"message": "Verification code sent."}
        if settings.OTP_PROVIDER == "mock":
            data["dev_otp"] = code
        return Response(data)


class VerifyPhoneOTPView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        verify_phone_otp(request.user, serializer.validated_data["code"], request=request)
        return Response({"message": "Phone verified.", "user": UserSerializer(request.user).data})


class SessionListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        raw = read_refresh_cookie(request)
        current_jti = ""
        try:
            current_jti = str(RefreshToken(raw)["jti"]) if raw else ""
        except Exception:
            pass
        sessions = UserSession.objects.filter(user=request.user, revoked_at__isnull=True)[:50]
        return Response(SessionSerializer(sessions, many=True, context={"current_jti": current_jti}).data)

    def delete(self, request):
        """Revoke every other session for this user."""
        raw = read_refresh_cookie(request)
        current_jti = ""
        try:
            current_jti = str(RefreshToken(raw)["jti"]) if raw else ""
        except Exception:
            pass
        count = UserSession.objects.filter(user=request.user, revoked_at__isnull=True).exclude(jti=current_jti).update(
            revoked_at=timezone.now()
        )
        log_audit(actor=request.user, action="account.sessions_revoked", entity_type="user", entity_id=request.user.id, metadata={"count": count}, request=request)
        return Response({"message": f"Revoked {count} session(s).", "revoked": count})


class SessionRevokeView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, session_id):
        session = UserSession.objects.filter(id=session_id, user=request.user).first()
        if not session:
            return Response(status=status.HTTP_204_NO_CONTENT)
        session.revoked_at = timezone.now()
        session.save(update_fields=["revoked_at"])
        log_audit(actor=request.user, action="account.session_revoked", entity_type="session", entity_id=session.id, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MFASetupView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.user.mfa_enabled:
            raise DomainError("MFA is already enabled.", code="mfa_already_enabled", status_code=409)
        secret = generate_secret()
        request.user.mfa_secret = secret
        request.user.save(update_fields=["mfa_secret"])
        return Response({
            "secret": secret,
            "otpauth_uri": provisioning_uri(secret, request.user.email),
            "message": "Scan the URI with your authenticator, then confirm with a code.",
        })


class MFAConfirmView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = MFASetupConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.mfa_secret:
            raise DomainError("Start MFA setup first.", code="mfa_not_started")
        if not verify_code(request.user.mfa_secret, serializer.validated_data["code"]):
            raise DomainError("Invalid authenticator code.", code="invalid_mfa")
        request.user.mfa_enabled = True
        request.user.save(update_fields=["mfa_enabled"])
        log_audit(actor=request.user, action="account.mfa_enabled", entity_type="user", entity_id=request.user.id, request=request)
        return Response({"message": "Two-factor authentication enabled."})


class MFADisableView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = MFADisableSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["password"]):
            raise DomainError("Incorrect password.", code="invalid_password")
        request.user.mfa_enabled = False
        request.user.mfa_secret = ""
        request.user.save(update_fields=["mfa_enabled", "mfa_secret"])
        log_audit(actor=request.user, action="account.mfa_disabled", entity_type="user", entity_id=request.user.id, request=request)
        return Response({"message": "Two-factor authentication disabled."})


class RoleListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(RoleSerializer(Role.objects.all(), many=True).data)


class OnboardingRoleView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        slug = request.data.get("role", "")
        if slug not in {"patient", "volunteer", "donor"}:
            raise DomainError("You can only self-select patient, donor or volunteer.", code="invalid_role")
        assign_role(request.user, slug, actor=request.user, request=request)
        return Response({"message": "Account type updated.", "user": UserSerializer(request.user).data})


# ---------------------------------------------------------------------------
# Administrative user management (super admin only)
# ---------------------------------------------------------------------------
class AdminUserListView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = User.objects.prefetch_related("roles").order_by("-date_joined")
        search = request.query_params.get("search", "").strip()
        if search:
            from django.db.models import Q

            qs = qs.filter(Q(email__icontains=search) | Q(full_name__icontains=search))
        role = request.query_params.get("role", "").strip()
        if role:
            qs = qs.filter(roles__slug=role)
        if request.query_params.get("suspended") == "true":
            qs = qs.filter(is_suspended=True)
        from common.pagination import StandardResultsSetPagination

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(AdminUserSerializer(page, many=True).data)


class AdminUserDetailView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request, user_id):
        user = User.objects.prefetch_related("roles").filter(id=user_id).first()
        if not user:
            return Response(status=status.HTTP_404_NOT_FOUND)
        return Response(AdminUserSerializer(user).data)

    def patch(self, request, user_id):
        user = User.objects.filter(id=user_id).first()
        if not user:
            return Response(status=status.HTTP_404_NOT_FOUND)
        if user == request.user and request.data.get("is_suspended"):
            raise DomainError("You cannot suspend your own account.", code="self_suspension")
        serializer = AdminUserUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if "is_suspended" in data:
            user.is_suspended = data["is_suspended"]
            user.suspension_reason = data.get("suspension_reason", "") if data["is_suspended"] else ""
            if user.is_suspended:
                UserSession.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=timezone.now())
            log_audit(
                actor=request.user,
                action="admin.user_suspension_updated",
                entity_type="user",
                entity_id=user.id,
                metadata={"is_suspended": user.is_suspended, "reason": user.suspension_reason},
                request=request,
            )
        if "is_active" in data:
            user.is_active = data["is_active"]
        user.save()
        if "roles" in data:
            allowed = set(Role.objects.values_list("slug", flat=True))
            requested = set(data["roles"])
            if not requested.issubset(allowed):
                raise DomainError("Unknown role.", code="invalid_role")
            if request.user == user and "super_admin" not in requested:
                raise DomainError("You cannot remove your own super admin role.", code="self_demotion")
            user.roles.set(Role.objects.filter(slug__in=requested))
            log_audit(
                actor=request.user,
                action="admin.roles_updated",
                entity_type="user",
                entity_id=user.id,
                metadata={"roles": sorted(requested)},
                request=request,
            )
        return Response(AdminUserSerializer(User.objects.prefetch_related("roles").get(id=user.id)).data)
