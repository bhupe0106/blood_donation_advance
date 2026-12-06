"""Account serializers with strict validation."""
from __future__ import annotations

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from modules.accounts.models import LoginAttempt, Role, User, UserSession
from modules.accounts.services import record_login_attempt


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["id", "slug", "name", "description"]


class UserSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()
    primary_role = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "phone",
            "roles",
            "primary_role",
            "is_email_verified",
            "is_phone_verified",
            "is_suspended",
            "preferred_language",
            "mfa_enabled",
            "date_joined",
        ]
        read_only_fields = fields

    def get_roles(self, obj) -> list[str]:
        return obj.role_slugs()


class PublicUserSerializer(serializers.ModelSerializer):
    """Minimal identity for messaging and coordination."""

    class Meta:
        model = User
        fields = ["id", "full_name", "primary_role"]

    primary_role = serializers.CharField(read_only=True)


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=10, max_length=128)
    full_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    role = serializers.ChoiceField(choices=["donor", "patient", "volunteer"])
    language = serializers.ChoiceField(choices=["en", "ta", "hi"], default="en")

    def validate_email(self, value):
        return value.strip().lower()

    def validate_full_name(self, value):
        value = " ".join(value.split())
        if len(value) < 2:
            raise serializers.ValidationError("Enter your full name.")
        return value

    def validate_phone(self, value):
        digits = "".join(c for c in value if c.isdigit() or c == "+")
        if digits and (len(digits) < 10 or len(digits) > 16):
            raise serializers.ValidationError("Enter a valid phone number with country code.")
        return digits

    def validate_password(self, value):
        try:
            validate_password(value)
        except Exception as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    otp = serializers.CharField(required=False, allow_blank=True, max_length=8)

    def validate(self, attrs):
        email = attrs["email"].strip().lower()
        ip = self.context.get("ip")
        if LoginAttempt.recent_failures(email, ip, minutes=15) >= 8:
            raise serializers.ValidationError(
                {"detail": "Too many failed attempts. Try again in 15 minutes."}, code="login_throttled"
            )
        user = authenticate(request=self.context.get("request"), username=email, password=attrs["password"])
        if not user:
            record_login_attempt(email, ip, successful=False)
            raise serializers.ValidationError({"detail": "Invalid email or password."}, code="invalid_credentials")
        if not user.is_active or user.is_suspended:
            record_login_attempt(email, ip, successful=False)
            raise serializers.ValidationError(
                {"detail": "This account is suspended. Contact support."},
                code="account_suspended",
            )
        if user.mfa_enabled:
            from modules.accounts.totp import verify_code

            if not attrs.get("otp"):
                raise serializers.ValidationError(
                    {"detail": "Enter your authenticator code.", "code": "mfa_required"},
                    code="mfa_required",
                )
            if not verify_code(user.mfa_secret, attrs["otp"]):
                raise serializers.ValidationError({"detail": "Invalid authenticator code."}, code="invalid_mfa")
        record_login_attempt(email, ip, successful=True)
        attrs["user"] = user
        return attrs


class ProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["full_name", "phone", "preferred_language"]

    def validate_phone(self, value):
        digits = "".join(c for c in value if c.isdigit() or c == "+")
        if digits and (len(digits) < 10 or len(digits) > 16):
            raise serializers.ValidationError("Enter a valid phone number.")
        return digits


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=10, max_length=128)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField()
    password = serializers.CharField(write_only=True, min_length=10, max_length=128)


class OTPVerifySerializer(serializers.Serializer):
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "Enter the 6-digit code."})


class MFASetupConfirmSerializer(serializers.Serializer):
    code = serializers.RegexField(r"^\d{6}$")


class MFADisableSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True)


class SessionSerializer(serializers.ModelSerializer):
    is_current = serializers.SerializerMethodField()

    class Meta:
        model = UserSession
        fields = ["id", "user_agent", "ip_address", "created_at", "last_seen_at", "expires_at", "revoked_at", "is_current"]

    def get_is_current(self, obj) -> bool:
        jti = self.context.get("current_jti")
        return bool(jti and obj.jti == jti)


class AdminUserSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()
    primary_role = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "phone",
            "roles",
            "primary_role",
            "is_email_verified",
            "is_active",
            "is_suspended",
            "suspension_reason",
            "mfa_enabled",
            "date_joined",
        ]

    def get_roles(self, obj) -> list[str]:
        return obj.role_slugs()


class AdminUserUpdateSerializer(serializers.Serializer):
    is_suspended = serializers.BooleanField(required=False)
    suspension_reason = serializers.CharField(required=False, allow_blank=True, max_length=240)
    roles = serializers.ListField(child=serializers.SlugField(), required=False)
    is_active = serializers.BooleanField(required=False)
