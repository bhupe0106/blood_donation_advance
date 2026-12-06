# Authentication and authorization

## 1. Model

- Custom user model `accounts.User` (email is the login identifier).
- Roles are explicit rows (`Role` + `UserRole`), seeded on migrate.
- Access tokens are short-lived JWTs (`HS256`); refresh tokens are long-lived
  and rotated.
- TOTP MFA is supported per user.
- Sessions are tracked in `accounts.UserSession` by refresh-token `jti`, so they
  can be listed and revoked.

## 2. Token handling

| Token | Lifetime (default) | Storage | Notes |
| --- | --- | --- | --- |
| Access | 30 minutes | SPA memory | `Authorization: Bearer` |
| Refresh | 7 days | httpOnly cookie | path `/api/v1/auth/` |

Configuration lives in `SIMPLE_JWT` and the `REFRESH_COOKIE_*` settings.

### Why the split

- Keeping the access token in memory avoids `localStorage` exposure to XSS.
- Keeping the refresh token in an httpOnly, path-scoped cookie prevents
  JavaScript reads and limits it to auth endpoints.
- Rotation + blacklist means a stolen refresh token is single-use.
- CSRF risk is bounded by the cookie path and `SameSite=Lax`; the API also
  supports session auth with CSRF tokens for the Django admin.

### Login

`POST /api/v1/auth/login/` with `{email, password}`.

- Returns `{access, user, expires_in}` and sets the refresh cookie.
- If MFA is enabled, the response is `400` with code `mfa_required` until an
  `otp` is supplied.
- Repeated failures are rate-limited (scoped throttle + `LoginAttempt` count in
  a 15-minute window).
- Successful and failed attempts are recorded; logins are audited.

### Refresh

`POST /api/v1/auth/refresh/` reads the cookie (or a body `refresh` for
non-browser clients), rotates the token, blacklists the old one and updates the
`UserSession`. Invalid tokens clear the cookie and return `401 refresh_invalid`.

### Logout

`POST /api/v1/auth/logout/` blacklists the refresh token, revokes the session if
the caller is authenticated, and clears the cookie.

### Session management

- `GET /auth/sessions/` lists active sessions; the current one is flagged.
- `DELETE /auth/sessions/` revokes all other sessions.
- `DELETE /auth/sessions/{id}/` revokes one session.
- Changing the password or completing a password reset revokes **all**
  sessions, including the current one, forcing re-login.

## 3. Registration and verification

1. `POST /auth/register/` creates a donor/patient/volunteer account and a
   verification token. Only these three roles can self-register.
2. Email verification: `POST /auth/verify-email/` with the token. In development,
   `DEV_EXPOSE_VERIFICATION_TOKENS=true` returns the token in the response;
   production never does.
3. Phone verification: `POST /auth/phone/request-otp/` then
   `/auth/phone/verify/`. OTP codes are hashed; attempts are limited; the default
   `OTP_PROVIDER=mock` logs instead of sending. Configure a real provider before
   production.
4. Password reset: request → email token (2 hours) → confirm with a new
   password. All sessions are revoked.

## 4. MFA (TOTP)

- `POST /auth/mfa/setup/` generates a secret and `otpauth://` URI.
- `POST /auth/mfa/confirm/` verifies a code and enables MFA.
- `POST /auth/mfa/disable/` requires the account password.
- The TOTP implementation is stdlib-only (`modules/accounts/totp.py`).
- MFA state changes are audited.

## 5. Roles

| Role | Privileged | Scope |
| --- | --- | --- |
| `donor` | no | Own profile, invitations, appointments, camps |
| `patient` | no | Own requests, conversations, support |
| `volunteer` | no | Requests, camps, coordination |
| `hospital_staff` | yes | Assigned facilities only |
| `blood_bank_staff` | yes | Assigned facilities only |
| `regional_admin` | yes | Platform moderation/verification |
| `super_admin` | yes | Full administration |

Roles are additive. A user may hold several. `super_admin` and Django
`is_superuser` both grant administrative access in permission classes.

## 6. Authorization layers

1. **Permission classes** (`common/permissions.py`)
   - `HasRole.of("...")`, `IsSuperAdmin`, `IsAdminOrRegionalAdmin`,
     `IsEmailVerified`, `IsActiveUser`, owner checks.
2. **Service-level object checks**
   - `modules/facilities/services.py`: `require_facility_staff`,
     `staff_membership`, `user_facilities`.
   - `modules/donors/services.py`: ownership and consent checks.
   - Request, appointment, inventory and matching services re-check ownership,
     facility membership and state transitions.
3. **Query scoping**
   - Facility staff queries are filtered to active memberships.
   - Donors only see their own invitations and requests they own.

Frontend role checks only affect navigation and affordances; they are never the
security boundary.

### Facility scoping

Hospital and blood-bank staff can act only for facilities where they have an
active `FacilityStaff` row. Sensitive services call `require_facility_staff`
(and `manager_only=True` for staff management). Regional/super admins bypass
individual facility checks but actions are audited.

## 7. WebSocket authentication

Browsers cannot attach an `Authorization` header to a WebSocket handshake, so
the SPA appends `?token=<access>` to the URL. The Channels middleware decodes the
JWT, loads the user, and rejects anonymous or expired tokens. Channels are
scoped so a user only joins their own notification group or a request group they
participate in.

## 8. Password policy

Django validators apply: minimum length 10, similarity, common-password and
numeric checks. Passwords are never logged or returned.

## 9. Cookies and TLS

| Setting | Development | Production default |
| --- | --- | --- |
| `REFRESH_COOKIE_SECURE` | `false` (`not DEBUG`) | `true` |
| `SESSION_COOKIE_SECURE` | `false` | `true` |
| `CSRF_COOKIE_SECURE` | `false` | `true` |
| `SECURE_SSL_REDIRECT` | `false` | `true` |
| HSTS | off | 1 year, include subdomains, preload |

`prod.py` refuses to start without `DJANGO_ALLOWED_HOSTS` and a real
`DJANGO_SECRET_KEY` of at least 32 characters. The `*_COOKIE_SECURE` and
`SECURE_SSL_REDIRECT` values can be overridden **only** for TLS-terminated
evaluation stacks; never disable them for real data.

## 10. Auditing and abuse response

- Logins, password changes, MFA changes, session revocation, role changes,
  facility verification, request verification, matching runs, invitations,
  inventory movements and admin actions are audited.
- Login failures are counted; repeated failures trigger a temporary lockout.
- Abuse reports and risk signals are explainable and require human review; the
  platform does not auto-ban.

## 11. Known gaps

- No SSO/OIDC for staff organisations.
- No hardware security key (WebAuthn) support.
- TOTP secret is stored in the database (encrypt at rest in a real deployment).
- Refresh cookie path-scoping relies on the API being served under
  `/api/v1/auth/` as configured.
- No device fingerprinting; sessions are identified by `jti` and user agent.
