# Matching specification

> Matching is **decision support for coordination**, not a clinical decision.
> It ranks already-compatible, consenting, available donors so facility staff can
> invite them. Licensed staff remain responsible for screening and cross-matching.

Implementation: `apps/api/modules/matching/` with compatibility tables in
`apps/api/common/geo.py`. See `ai/matching-explainability.md` for the operator
view; this document is the canonical technical spec.

## 1. Preconditions

A matching run is allowed only when:

- the request exists and is owned by / visible to the caller;
- the request is `verified` and still open (not fulfilled, cancelled or
  expired);
- the facility has coordinates;
- the caller is facility staff for that facility or a regional/super admin.

Violations raise domain errors (`request_not_verified`, `facility_access_denied`,
etc.).

## 2. Candidate discovery

| Database | Method |
| --- | --- |
| PostgreSQL | `ST_DWithin` on the synced `geography(Point,4326)` column with a GIST index |
| SQLite | latitude/longitude bounding box, then Haversine distance |

Radius defaults to 25 km and is clamped to 1–100 km.

## 3. Hard filters

A donor is excluded unless all hold:

1. Clinically compatible for the requested component and recipient group
   (component-specific table).
2. Within the search radius **and** within the donor's own
   `donation_radius_km`.
3. `matching_consent=True` and `is_available=True`.
4. Not deactivated.
5. Active, non-suspended user account.
6. Donation interval met (90 days since `last_donation_date`, if any).
7. Not already invited to this request.

At most 50 candidates are scored; the default returned limit is 30.

## 4. Compatibility

See `common/geo.py`. Rules are component-specific:

- **Red cells / whole blood:** standard ABO/Rh table.
- **Plasma:** plasma table (AB universal donor; O plasma only to O).
- **Platelets:** ABO/Rh-identical only.

These tables require medical-director review before clinical use.

## 5. Score (`rules-1.1.0`)

| Factor | Points |
| --- | --- |
| Blood group | 15 exact / 10 compatible |
| Distance | `30 × (1 − min(distance/radius, 1))` |
| Availability | 12 |
| Contact verification | 10 verified / 2 unverified |
| Donation interval | 10 |
| Response history | `8 × acceptance_rate`, or 4 if no history |
| Profile completeness | `10 × (completeness/100)` |

- Effective maximum: **95.0** (clamped at 100).
- Scores are rounded to two decimals.
- Sort order: score desc, distance asc, id asc (deterministic).

Each candidate stores a factor breakdown:

```json
{
  "score": 80.0,
  "factors": [
    {"factor": "blood_group", "points": 10.0, "detail": "Compatible ABO/Rh group"},
    {"factor": "distance", "points": 24.0, "detail": "5.0 km within 25 km"},
    {"factor": "availability", "points": 12.0, "detail": "Marked available"},
    {"factor": "contact", "points": 10.0, "detail": "Phone verified"},
    {"factor": "interval", "points": 10.0, "detail": "Donation interval met"},
    {"factor": "response", "points": 4.0, "detail": "No acceptance history"},
    {"factor": "profile", "points": 10.0, "detail": "Profile 100% complete"}
  ]
}
```

## 6. Persistence

- `MatchingRun`: request, algorithm version, radius, candidate count, parameters
  (distance method, compatible groups, limit), status, creator.
- `MatchingCandidate`: run, donor, distance, score, rank, explanation,
  `notified_at`.
- Audit events: `matching.run_completed`, `matching.donors_invited`.

Runs are reproducible given the same donor population and inputs.

## 7. Invitations

- Only facility staff or admins.
- Request must still be verified, open, unexpired, within the invitation window.
- Consent and availability are re-checked at invitation time.
- Maximum 50 invitations per batch; deduplicated per request/donor.
- Each invitation creates a notification and a `DonorResponse` awaiting reply.

## 8. Fairness and safety

- Transparent rule set, no learned ranker.
- No protected attributes are scored (gender is stored but unused).
- Missing acceptance history is neutral (4 points), not punitive.
- Distance and profile completeness can disadvantage rural or newly registered
  donors. Monitor and document this in operations.
- A donor is never labelled "eligible"; only "compatible" and "available".

## 9. Changing the algorithm

Any scoring change must:

1. Bump `MATCHING_ALGORITHM_VERSION` in settings.
2. Update `tests/test_matching.py` with the new expected breakdown.
3. Update this document and `ai/matching-explainability.md`.
4. Keep the score deterministic and the explanation complete.

## 10. Failure modes to watch

- Facilities without coordinates cannot match; surface a clear fix in the UI.
- Stale donor availability produces low acceptance; reminders help.
- A small donor pool in a rural radius may return zero candidates; the UI must
  say so and never fabricate candidates.
