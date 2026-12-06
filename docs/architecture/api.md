# API reference

- Base URL (dev): `http://localhost:8000/api/v1`
- Health: `GET /api/health/` (outside the versioned prefix)
- OpenAPI JSON: `GET /api/schema/`
- Swagger UI: `GET /api/docs/`
- Generated contract: `packages/api-contracts/openapi.json`

All endpoints are JSON. Authentication uses `Authorization: Bearer <access>`;
the refresh token is carried in an httpOnly cookie (see
`docs/architecture/auth.md`).

## Conventions

### Success and errors

Errors are normalized to:

```json
{
  "error": {
    "code": "request_not_verified",
    "message": "This request must be verified before matching.",
    "fields": null
  }
}
```

- `fields` is populated for validation errors.
- Status codes follow HTTP semantics: `400` validation, `401` unauthenticated,
  `403` forbidden, `404` not found, `409` conflict, `429` throttled.
- Domain errors carry stable `code` values for client branching.

### Pagination

List endpoints return DRF's envelope:

```json
{ "count": 42, "next": "...", "previous": null, "results": [ ... ] }
```

`page` and `page_size` query parameters are supported. The frontend tolerates
partial envelopes via `unwrapList`.

### Filtering and search

Filtering, search and ordering depend on the endpoint; common parameters are
`search`, `ordering`, `page`, `page_size`, and domain filters such as `status`,
`city`, `type`, `component`.

### Throttling

Default scoped rates (per hour, configurable via env):

| Scope | Default |
| --- | --- |
| Anonymous | 60 |
| Authenticated user | 2000 |
| Login | 20 |
| SOS | 10 |
| Assistant | 60 |

### Idempotency

Sensitive POST endpoints accept an `Idempotency-Key` header. The server stores
the response keyed by user + endpoint + key and replays it for repeats.

## Endpoint map

### Root and health

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/v1/` | Service metadata and group list (public) |
| GET | `/api/health/` | Liveness/readiness summary |

### Authentication and account (`/auth`)

| Method | Path | Access |
| --- | --- | --- |
| POST | `/auth/register/` | Public |
| POST | `/auth/verify-email/` | Public (token) |
| POST | `/auth/resend-verification/` | Authenticated |
| POST | `/auth/login/` | Public (rate-limited; MFA `otp` when enabled) |
| POST | `/auth/refresh/` | Public (refresh cookie or body) |
| POST | `/auth/logout/` | Any (blacklists refresh) |
| GET/PATCH | `/auth/me/` | Authenticated |
| POST | `/auth/change-password/` | Authenticated (revokes sessions) |
| POST | `/auth/password-reset/` | Public |
| POST | `/auth/password-reset/confirm/` | Public (token) |
| POST | `/auth/phone/request-otp/` | Authenticated |
| POST | `/auth/phone/verify/` | Authenticated |
| POST | `/auth/mfa/setup/` | Authenticated |
| POST | `/auth/mfa/confirm/` | Authenticated |
| POST | `/auth/mfa/disable/` | Authenticated |
| GET | `/auth/sessions/` | Authenticated |
| DELETE | `/auth/sessions/` | Authenticated (revoke others) |
| DELETE | `/auth/sessions/{session_id}/` | Authenticated |
| GET | `/auth/roles/` | Authenticated |
| POST | `/auth/onboarding/role/` | Authenticated (donor/patient/volunteer only) |
| GET | `/auth/admin/users/` | Super admin |
| GET/PATCH | `/auth/admin/users/{user_id}/` | Super admin |

### Donors (`/donors`)

| Method | Path | Access |
| --- | --- | --- |
| GET | `/donors/` | Staff / admin (directory) |
| GET | `/donors/{donor_id}/` | Staff / admin (privacy-masked) |
| GET/PATCH/POST/DELETE | `/donors/me/` | Donor (own profile) |
| POST | `/donors/me/availability/` | Donor |
| GET/POST | `/donors/me/consent/` | Donor |
| GET | `/donors/me/donations/` | Donor |
| GET | `/donors/me/milestones/` | Donor |
| POST | `/donors/me/self-screen/` | Donor |
| GET | `/donors/me/export/` | Donor |
| GET/POST | `/donors/me/deletion-request/` | Donor |
| GET | `/donors/nearby-facilities/` | Authenticated |
| GET | `/donors/admin/data-requests/` | Super admin |
| PATCH | `/donors/admin/data-requests/{request_id}/` | Super admin |

### Facilities (`/facilities`)

| Method | Path | Access |
| --- | --- | --- |
| GET | `/facilities/` | Public directory |
| GET | `/facilities/{facility_id}/public/` | Public |
| GET | `/facilities/mine/` | Staff |
| GET/PATCH | `/facilities/{facility_id}/` | Facility staff / admin |
| GET | `/facilities/admin/` | Admin |
| POST | `/facilities/admin/create/` | Admin |
| POST | `/facilities/{facility_id}/verify/` | Admin |
| GET | `/facilities/{facility_id}/verify-history/` | Admin |
| GET/POST | `/facilities/{facility_id}/staff/` | Facility manager / admin |
| DELETE | `/facilities/{facility_id}/staff/{user_id}/` | Facility manager / admin |

### Blood requests (`/requests`)

| Method | Path | Access |
| --- | --- | --- |
| GET/POST | `/requests/` | Requester/staff/admin |
| GET/PATCH | `/requests/{request_id}/` | Owner / facility staff / admin |
| POST | `/requests/{request_id}/submit/` | Owner |
| POST | `/requests/{request_id}/verify/` | Facility staff |
| POST | `/requests/{request_id}/reject/` | Facility staff |
| POST | `/requests/{request_id}/cancel/` | Owner / staff |
| POST | `/requests/{request_id}/fulfill/` | Facility staff |
| POST | `/requests/{request_id}/respond/` | Invited donor |
| GET | `/requests/{request_id}/responses/` | Owner / staff |
| GET | `/requests/{request_id}/timeline/` | Owner / staff |
| POST | `/requests/{request_id}/assign-coordinator/` | Facility staff / admin |
| GET | `/requests/invitations/` | Donor |
| POST | `/requests/sos/` | Authenticated (SOS throttle) |

### Matching (`/matches`)

| Method | Path | Access |
| --- | --- | --- |
| GET | `/matches/requests/{request_id}/` | Facility staff / admin |
| POST | `/matches/requests/{request_id}/run/` | Facility staff / admin |
| GET | `/matches/runs/{run_id}/` | Facility staff / admin |
| POST | `/matches/runs/{run_id}/invite/` | Facility staff / admin |

### Inventory (`/inventory`)

| Method | Path | Access |
| --- | --- | --- |
| GET/POST | `/inventory/units/` | Facility staff |
| GET/PATCH | `/inventory/units/{unit_id}/` | Facility staff |
| POST | `/inventory/units/{unit_id}/discard/` | Facility staff |
| GET | `/inventory/units/{unit_id}/movements/` | Facility staff |
| GET/POST | `/inventory/reservations/` | Facility staff |
| GET | `/inventory/reservations/list/` | Facility staff |
| POST | `/inventory/reservations/{reservation_id}/{action}/` | Facility staff |
| GET | `/inventory/movements/` | Facility staff |
| GET | `/inventory/summary/` | Facility staff |
| GET | `/inventory/alerts/` | Facility staff |

### Appointments (`/appointments`)

| Method | Path | Access |
| --- | --- | --- |
| GET/POST | `/appointments/` | Donor / facility staff |
| GET | `/appointments/slots/` | Authenticated |
| GET | `/appointments/{appointment_id}/` | Owner / facility staff |
| POST | `/appointments/{appointment_id}/cancel/` | Owner / facility staff |
| POST | `/appointments/{appointment_id}/reschedule/` | Owner / facility staff |
| POST | `/appointments/{appointment_id}/check-in/` | Facility staff |
| POST | `/appointments/{appointment_id}/complete/` | Facility staff |

### Camps (`/camps`)

| Method | Path | Access |
| --- | --- | --- |
| GET | `/camps/` | Public (published) |
| GET | `/camps/{camp_id}/` | Public/participants |
| POST | `/camps/create/` | Volunteer/staff |
| POST | `/camps/{camp_id}/submit/` | Organizer |
| POST | `/camps/{camp_id}/verify/` | Admin |
| POST | `/camps/{camp_id}/cancel/` | Organizer/admin |
| DELETE/POST | `/camps/{camp_id}/register/` | Donor |
| GET | `/camps/my-registrations/` | Donor |
| GET | `/camps/{camp_id}/registrations/` | Organizer/staff |
| POST | `/camps/{camp_id}/attendance/` | Organizer/staff |
| GET | `/camps/{camp_id}/analytics/` | Organizer/admin |

### Coordination (`/notifications`, `/messages`)

| Method | Path | Access |
| --- | --- | --- |
| GET | `/notifications/` | Authenticated |
| GET | `/notifications/unread-count/` | Authenticated |
| POST | `/notifications/{notification_id}/read/` | Authenticated |
| POST | `/notifications/read-all/` | Authenticated |
| GET | `/notifications/deliveries/` | Authenticated |
| GET/PUT | `/notifications/preferences/` | Authenticated |
| DELETE/POST | `/notifications/push/subscribe/` | Authenticated |
| GET | `/messages/conversations/` | Participant |
| POST | `/messages/requests/{request_id}/conversation/` | Participant |
| GET/POST | `/messages/conversations/{conversation_id}/messages/` | Participant |
| POST | `/messages/conversations/{conversation_id}/read/` | Participant |

### Assistant (`/assistant`)

| Method | Path | Access |
| --- | --- | --- |
| POST | `/assistant/ask/` | Authenticated (assistant throttle) |
| GET | `/assistant/faq/` | Authenticated |
| GET | `/assistant/sessions/` | Authenticated |
| GET | `/assistant/sessions/{session_id}/` | Authenticated |

### Analytics (`/analytics`)

| Method | Path | Access |
| --- | --- | --- |
| GET | `/analytics/public/` | Public (deployment DB counts) |
| GET | `/analytics/donor/` | Donor |
| GET | `/analytics/requester/` | Requester |
| GET | `/analytics/volunteer/` | Volunteer |
| GET | `/analytics/hospital/` | Hospital staff |
| GET | `/analytics/blood-bank/` | Blood bank staff |
| GET | `/analytics/admin/` | Regional/super admin |
| GET | `/analytics/forecast/` | Authenticated (labelled synthetic) |
| POST | `/analytics/forecast/train/` | Regional/super admin |

### Security and support

| Method | Path | Access |
| --- | --- | --- |
| POST | `/security/reports/` | Authenticated |
| GET | `/security/reports/mine/` | Authenticated |
| GET | `/security/admin/reports/` | Admin |
| PATCH | `/security/admin/reports/{report_id}/` | Admin |
| GET | `/security/admin/queue/` | Admin |
| GET | `/security/admin/risk-signals/` | Admin |
| PATCH | `/security/admin/risk-signals/{signal_id}/` | Admin |
| GET | `/security/admin/audit-logs/` | Super admin |
| GET | `/security/admin/login-attempts/` | Super admin |
| GET/POST | `/support/tickets/` | Authenticated |
| GET | `/support/tickets/{ticket_id}/` | Owner/admin |
| POST | `/support/tickets/{ticket_id}/comments/` | Owner/admin |
| GET | `/support/admin/tickets/` | Admin |
| PATCH | `/support/admin/tickets/{ticket_id}/` | Admin |

## WebSockets

| Path | Purpose |
| --- | --- |
| `/ws/requests/{request_id}/?token=<access>` | Request-scoped timeline/events |
| `/ws/notifications/?token=<access>` | Per-user notification stream |

- The access token is passed as a query parameter because browsers cannot set
  custom headers on WebSocket handshakes.
- Invalid/missing tokens are rejected during the handshake.
- The frontend reconnects with backoff and closes on sign-out.

## OpenAPI

Regenerate after any schema change:

```powershell
# From apps/api
..\..\.venv\Scripts\python.exe manage.py spectacular `
  --file ../../packages/api-contracts/openapi.json --format openapi-json
```

CI fails if the checked-in contract drifts. Current generation: 0 errors and 11
expected collision warnings from shared serializers.

## Versioning

The API is versioned under `/api/v1/`. Backward-incompatible changes require a
new prefix. Additive fields are considered non-breaking.
