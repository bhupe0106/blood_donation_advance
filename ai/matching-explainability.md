# Matching explainability reference

> Matching is decision support for coordination. It does not determine clinical
> eligibility. A licensed facility performs screening, testing and cross-matching.

## Pipeline

1. The request must be `verified`, open, and linked to a facility with coordinates.
2. Radius defaults to 25 km (configurable 1–100 km).
3. Candidate discovery uses PostGIS `ST_DWithin` on PostgreSQL, or a bounding
   box + Haversine calculation on SQLite.
4. Hard filters remove anyone who is not:
   - clinically compatible for the requested component and recipient group;
   - within the search radius **and** within their own donation radius;
   - `matching_consent=True`, `is_available=True`, not deactivated;
   - an active, non-suspended user;
   - outside the 90-day donation interval;
   - not already invited to this request.
5. At most 50 candidates are scored; the default returned limit is 30.
6. Candidates are sorted by score descending, then distance ascending, then ID.
7. Each candidate stores a factor breakdown in `MatchingCandidate.explanation`.

## Score (algorithm `rules-1.1.0`)

| Factor | Points | Explanation |
| --- | --- | --- |
| Blood group | 15 exact / 10 compatible | Compatibility pool is pre-filtered; exact group is a preference |
| Distance | `30 × (1 − min(distance/radius, 1))` | Closer donors score higher |
| Availability | 12 | Currently marked available |
| Contact verification | 10 verified / 2 unverified | Verified phone improves reachability |
| Donation interval | 10 | Met at scoring time |
| Response history | 8 × acceptance rate, or 4 if none | Acceptance of past invitations |
| Profile quality | `10 × (completeness/100)` | Completeness checklist, not clinical quality |

The effective maximum is **95.0** (15 + 30 + 12 + 10 + 10 + 8 + 10) even though
the clamp is 100. Scores are rounded to two decimals.

### Worked example

A compatible (not exact) O− donor, 5 km away in a 25 km radius, phone verified,
interval met, 50% past acceptance, 100% profile completeness:

```
blood_group        10.00   compatible
distance           30 * (1 - 5/25) = 24.00
availability       12.00
contact            10.00
interval           10.00
response            8 * 0.50 = 4.00
profile            10.00
total              80.00
```

The API response includes each factor and a human-readable `detail` so a
coordinator can see why the donor ranked where they did.

## Component compatibility

Rules live in `apps/api/common/geo.py`:

- **Red cells / whole blood:** standard ABO/Rh red-cell table; O− is the
  universal red-cell donor.
- **Plasma:** AB plasma is compatible with all groups; O plasma only with O.
- **Platelets:** only ABO/Rh-identical units are auto-matched. ABO-incompatible
  platelet transfusion is a clinician decision and is intentionally excluded.

These tables were implemented from published transfusion references and still
require medical-director review before clinical use.

## Invitations

- Only facility staff (or regional/super admins) can invite.
- The request must still be verified, open, unexpired and within the last
  invitation window.
- Consent and availability are re-checked at invitation time.
- A maximum of 50 candidates per batch.
- Each invitation is deduplicated per request/donor and creates a notification.

## Audit and versioning

- `MatchingRun` stores algorithm version, radius, candidate count, parameters
  (distance method, compatible groups, limit) and creator.
- `MatchingCandidate` stores score, rank, distance and explanation.
- `matching.run_completed` and `matching.donors_invited` audit events are written.
- Any scoring change must bump `MATCHING_ALGORITHM_VERSION` and update tests.

## Fairness and safety notes

- The model is a transparent rule set, not a learned ranker.
- No protected attributes are used (gender is stored but not scored).
- A missing acceptance history is treated as neutral (4 points), not negative.
- Distance and profile completeness can disadvantage rural or less-complete
  profiles; this is a known product limitation to monitor.
- The platform never contacts a donor without consent, and never labels a donor
  "eligible".
