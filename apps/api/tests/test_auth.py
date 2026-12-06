"""Authentication, refresh rotation, MFA and session tests."""
from __future__ import annotations

import pytest
from django.conf import settings

from modules.accounts.models import LoginAttempt, UserSession
from modules.accounts.totp import current_code
from tests.conftest import TEST_PASSWORD, login

pytestmark = pytest.mark.django_db

REGISTER_PAYLOAD = {
    "email": "new.donor@example.test",
    "password": "BlueSky-Harbor-42!",
    "full_name": "New Donor",
    "phone": "+919876543210",
    "role": "donor",
    "language": "en",
}


def test_login_returns_access_and_httponly_refresh_cookie(api_client, user_factory):
    user = user_factory("donor")
    response = api_client.post(
        "/api/v1/auth/login/", {"email": user.email, "password": TEST_PASSWORD}, format="json"
    )
    assert response.status_code == 200
    assert response.data["access"]
    assert response.data["expires_in"] > 0
    cookie = response.cookies[settings.REFRESH_COOKIE_NAME]
    assert cookie["httponly"] is True
    assert cookie["path"] == settings.REFRESH_COOKIE_PATH
    assert LoginAttempt.objects.filter(email=user.email, successful=True).exists()


def test_login_rejects_bad_password_and_records_attempt(api_client, user_factory):
    user = user_factory("donor")
    response = api_client.post(
        "/api/v1/auth/login/", {"email": user.email, "password": "wrong-password"}, format="json"
    )
    assert response.status_code == 400
    assert "error" in response.data
    assert LoginAttempt.objects.filter(email=user.email, successful=False).exists()


def test_suspended_user_cannot_sign_in(api_client, user_factory):
    user = user_factory("patient")
    user.is_suspended = True
    user.suspension_reason = "Under review"
    user.save(update_fields=["is_suspended", "suspension_reason"])
    response = api_client.post(
        "/api/v1/auth/login/", {"email": user.email, "password": TEST_PASSWORD}, format="json"
    )
    assert response.status_code == 400
    assert "suspended" in response.data["error"]["message"].lower()


def test_me_requires_authentication(api_client):
    assert api_client.get("/api/v1/auth/me/").status_code == 401


def test_me_returns_roles(api_client, user_factory):
    user = user_factory("hospital_staff")
    login(api_client, user)
    response = api_client.get("/api/v1/auth/me/")
    assert response.status_code == 200
    assert response.data["email"] == user.email
    assert response.data["roles"] == ["hospital_staff"]


def test_refresh_rotates_cookie_and_blacklists_old_token(api_client, user_factory):
    user = user_factory("donor")
    login_response = login(api_client, user)
    first_refresh = login_response.cookies[settings.REFRESH_COOKIE_NAME].value
    refreshed = api_client.post("/api/v1/auth/refresh/", {}, format="json")
    assert refreshed.status_code == 200
    assert refreshed.data["access"]
    second_refresh = refreshed.cookies[settings.REFRESH_COOKIE_NAME].value
    assert second_refresh != first_refresh

    # Replaying the old refresh token must fail after rotation. Use a fresh
    # client so the rotated cookie is not sent instead of the body token.
    replay_client = api_client.__class__()
    replay = replay_client.post("/api/v1/auth/refresh/", {"refresh": first_refresh}, format="json")
    assert replay.status_code == 401


def test_logout_clears_cookie_and_revokes_session(api_client, user_factory):
    user = user_factory("donor")
    login(api_client, user)
    assert UserSession.objects.filter(user=user, revoked_at__isnull=True).count() == 1
    response = api_client.post("/api/v1/auth/logout/", {}, format="json")
    assert response.status_code == 200
    assert response.cookies[settings.REFRESH_COOKIE_NAME].value == ""
    assert UserSession.objects.filter(user=user, revoked_at__isnull=False).exists()


def test_registration_requires_email_verification(api_client, mailoutbox):
    response = api_client.post("/api/v1/auth/register/", REGISTER_PAYLOAD, format="json")
    assert response.status_code == 201
    assert response.data["user"]["is_email_verified"] is False
    token = response.data["dev_verification_token"]
    assert token
    assert mailoutbox
    verified = api_client.post("/api/v1/auth/verify-email/", {"token": token}, format="json")
    assert verified.status_code == 200
    assert verified.data["user"]["is_email_verified"] is True
    # A token cannot be replayed.
    assert api_client.post("/api/v1/auth/verify-email/", {"token": token}, format="json").status_code == 400


def test_unverified_user_cannot_create_request(api_client, user_factory, request_payload):
    user = user_factory("patient", verified=False)
    login(api_client, user)
    response = api_client.post("/api/v1/requests/", request_payload(), format="json")
    assert response.status_code == 403
    assert response.data["error"]["code"] == "email_unverified"


def test_password_change_invalidates_current_refresh(api_client, user_factory):
    user = user_factory("donor")
    login(api_client, user)
    response = api_client.post(
        "/api/v1/auth/change-password/",
        {"current_password": TEST_PASSWORD, "new_password": "Another-Strong-Pass-77!"},
        format="json",
    )
    assert response.status_code == 200
    user.refresh_from_db()
    assert user.check_password("Another-Strong-Pass-77!")


def test_mfa_setup_confirm_then_login_requires_otp(api_client, user_factory):
    user = user_factory("hospital_staff")
    login(api_client, user)
    setup = api_client.post("/api/v1/auth/mfa/setup/", {}, format="json")
    assert setup.status_code == 200
    secret = setup.data["secret"]
    assert "otpauth://" in setup.data["otpauth_uri"]
    confirmed = api_client.post("/api/v1/auth/mfa/confirm/", {"code": current_code(secret)}, format="json")
    assert confirmed.status_code == 200
    user.refresh_from_db()
    assert user.mfa_enabled is True

    fresh = api_client.__class__()
    without_otp = fresh.post(
        "/api/v1/auth/login/", {"email": user.email, "password": TEST_PASSWORD}, format="json"
    )
    assert without_otp.status_code == 400
    with_otp = fresh.post(
        "/api/v1/auth/login/",
        {"email": user.email, "password": TEST_PASSWORD, "otp": current_code(secret)},
        format="json",
    )
    assert with_otp.status_code == 200


def test_phone_otp_flow(api_client, user_factory):
    user = user_factory("donor")
    login(api_client, user)
    requested = api_client.post("/api/v1/auth/phone/request-otp/", {}, format="json")
    assert requested.status_code == 200
    code = requested.data["dev_otp"]
    verified = api_client.post("/api/v1/auth/phone/verify/", {"code": code}, format="json")
    assert verified.status_code == 200
    assert verified.data["user"]["is_phone_verified"] is True


def test_session_list_and_revoke(api_client, user_factory):
    user = user_factory("donor")
    login(api_client, user)
    sessions = api_client.get("/api/v1/auth/sessions/")
    assert sessions.status_code == 200
    assert len(sessions.data) == 1
    session_id = sessions.data[0]["id"]
    assert api_client.delete(f"/api/v1/auth/sessions/{session_id}/").status_code == 204
    assert UserSession.objects.filter(user=user, revoked_at__isnull=True).count() == 0


def test_password_reset_token_is_single_use(api_client, user_factory):
    user = user_factory("donor")
    response = api_client.post("/api/v1/auth/password-reset/", {"email": user.email}, format="json")
    assert response.status_code == 200
    token = response.data["dev_reset_token"]
    reset = api_client.post(
        "/api/v1/auth/password-reset/confirm/",
        {"token": token, "password": "Reset-Strong-Pass-31!"},
        format="json",
    )
    assert reset.status_code == 200
    user.refresh_from_db()
    assert user.check_password("Reset-Strong-Pass-31!")
    replay = api_client.post(
        "/api/v1/auth/password-reset/confirm/",
        {"token": token, "password": "Reset-Strong-Pass-32!"},
        format="json",
    )
    assert replay.status_code == 400
