# Clinical safety checklist

> **Status: not clinically certified.** LifeLink AI is a coordination
> reference implementation. Every item below must be reviewed and signed off by
> a qualified medical director, transfusion specialist and the operating
> facility before any real-world clinical use. Nothing in this document is a
> certification or a substitute for local blood-safety regulation.

## 1. What the platform does and does not do

| The platform does | The platform does **not** |
| --- | --- |
| Record donor-declared profile data | Decide whether a person may donate |
| Show ABO/Rh compatibility for ranking | Replace cross-matching or lab testing |
| Require facility verification of requests | Guarantee blood availability |
| Track operational inventory states | Certify a unit as safe for transfusion |
| Rank consenting donors for invitation | Diagnose, treat, prescribe or dose |
| Route emergencies to emergency numbers | Dispatch an ambulance |

The application must never be described to users as making a clinical
determination. UI copy and assistant answers are written to preserve this
boundary; any change to that copy needs safety review.

## 2. ABO/Rh compatibility tables

Location: `apps/api/common/geo.py`.

- **Red cells / whole blood** use the standard red-cell table. O− is treated as
  the universal red-cell donor and AB+ as the universal red-cell recipient.
- **Plasma** uses the plasma table (AB plasma compatible with all groups; O
  plasma only with O).
- **Platelets** only auto-match ABO/Rh-identical units. ABO-incompatible
  platelet transfusion is intentionally excluded and left to clinicians.

**Review required:**

- [ ] Medical director confirms each donor→recipient pair for red cells.
- [ ] Transfusion specialist confirms the plasma table.
- [ ] Haematology confirms the platelet policy (including the decision to
      exclude ABO-incompatible platelets rather than flag them).
- [ ] Confirm how RhD-negative recipients and RhD-positive platelets/plasma are
      handled in the target jurisdiction.
- [ ] Add any local rules (for example antigen-negative requirements such as
      Kell, Duffy, Kidd) if the service will claim to support them. The current
      code does **not** model extended antigen matching.

The matching pool is filtered for compatibility before scoring. Scoring only
ranks already-compatible, consenting, available donors; it is not a clinical
decision.

## 3. Donor eligibility and screening

- Age gate: 18–65 inclusive (`DONOR_MIN_AGE` / `DONOR_MAX_AGE`).
- Donation interval: 90 days (`DONOR_MIN_INTERVAL_DAYS`), enforced at booking
  and during matching. This is a coordination default, **not** a clinical rule.
- Self-screen: the donor answers a questionnaire; the app only records whether
  any flag was reported (`no_flags_reported` / `flags_reported`). It does not
  clear or reject the donor.
- Screening records are private to clinical staff; notes are stored in
  `notes_private`.

**Review required:**

- [ ] Replace the demo questionnaire with a validated donor health questionnaire
      approved for the jurisdiction.
- [ ] Confirm age limits (some regions allow 16–17 with consent, or 66–70 with
      medical approval).
- [ ] Confirm interval rules by sex/component (many regions use different
      intervals for whole blood, platelets and plasma).
- [ ] Confirm haemoglobin, weight, blood-pressure and travel/malaria criteria are
      captured by the real questionnaire, not inferred by the platform.
- [ ] Define what staff must do with `flags_reported` (the app intentionally
      takes no automatic action).
- [ ] Confirm donor adverse-event reporting and deferral workflows exist outside
      this platform or are added before go-live.

## 4. Request verification

- A request is created against a **verified** facility.
- Donor invitations are blocked until facility staff verify the request.
- Emergency (`SOS`) requests still require verification; they are prioritised,
  not auto-approved.
- Requesters cannot verify their own requests.
- Patient identity is represented by an opaque `patient_reference`; the API
  rejects descriptions that look like personal identifiers.

**Review required:**

- [ ] Define the facility verification standard (registration number, licence,
      contact validation, site visit).
- [ ] Define who may verify requests and the acceptable turnaround for emergency
      requests.
- [ ] Confirm the identifier-screening rules are sufficient for the jurisdiction
      and do not create false reassurance.
- [ ] Confirm request fields match clinical ordering practice (component,
      units, required-by, urgency).

## 5. Inventory and traceability

- Component shelf life used for defaults: whole blood 35 days, red cells 42,
  platelets 5, plasma 365.
- Units carry `processing_status`, `testing_status`, `storage_status`,
  `reservation_status`, a traceability reference and free-text notes.
- A unit is only treated as available when it is in storage, testing passed, not
  reserved, not expired.
- Failed testing moves a unit to quarantine; reservations are row-locked and a
  partial unique constraint prevents double active reservation.
- `InventoryMovement` is append-only (updates and deletes raise).
- Reservation actions are recorded with actor, reason and metadata.

**Review required:**

- [ ] Confirm shelf life and storage conditions per component and jurisdiction.
- [ ] Confirm that "testing passed" can only be recorded by authorised lab staff
      and that the app does not imply it performed the test.
- [ ] Confirm labelling, barcode/ISBT 128, cold-chain and look-back procedures
      (not modelled here).
- [ ] Confirm discard, transfer and issue workflows against local SOPs.
- [ ] Confirm the audit/ledger satisfies the local traceability requirement.
- [ ] Confirm inventory counts are never presented as a guarantee of
      transfusable stock.

## 6. Appointments and camps

- 30-minute slots, capacity 4 per slot, overlapping appointments for the same
  donor are rejected, bookings limited to 90 days ahead.
- Request-linked appointments must be at the requesting facility.
- Donation interval is enforced at booking; clinic staff can override clinically
  outside the app.
- Camps move draft → submitted → verified → published; registration and
  attendance are tracked; certificates are generated for attendance.

**Review required:**

- [ ] Confirm slot length/capacity against facility capacity and staffing.
- [ ] Confirm check-in, identity verification and consent capture at the site.
- [ ] Confirm camp health-and-safety, staffing and consent requirements.
- [ ] Confirm certificate wording and whether it makes any clinical claim.

## 7. Assistant and emergency handling

- Emergency language → escalation with local emergency numbers (108 / 112 in
  India) and no medical advice.
- Clinical/eligibility language → refusal to assess and direction to clinicians.
- Answers come only from `reviewed=True` knowledge articles.
- Optional local LLM may only rephrase reviewed text; disabled by default.
- English and Tamil safety replies exist; other accepted language codes fall
  back to English safe replies.

**Review required:**

- [ ] Clinical review of every seeded knowledge article and its source.
- [ ] Tamil-language review by a fluent clinical reviewer.
- [ ] Confirm emergency numbers and wording per deployment region.
- [ ] Define the incident process for an unsafe answer (see
      `ai/assistant-knowledge-review.md`).
- [ ] Confirm the assistant is clearly labelled as non-clinical in the UI.

## 8. Privacy and consent (clinical-facing summary)

- Matching requires explicit `matching_consent`; contact sharing is a separate
  consent.
- Contact details are masked by default in donor projections.
- Donors can withdraw consent, deactivate, export their data and request
  deletion.
- Clinical notes are private fields, not shown to other donors or requesters.

**Review required:**

- [ ] Confirm consent text and versioning with the data protection officer.
- [ ] Confirm retention periods for donations, screening and audit records.
- [ ] Confirm the deletion workflow against legal retention obligations (some
      records may need to be retained despite a deletion request).
- [ ] Confirm cross-border data-transfer constraints.

## 9. Go-live blockers (must all be closed)

- [ ] Named clinical safety officer and deputy.
- [ ] Signed review of compatibility tables and eligibility rules.
- [ ] Validated questionnaire and SOPs for staff.
- [ ] Facility identity-proofing standard.
- [ ] Tested backup/restore and incident response.
- [ ] TLS, secret management and monitoring in place.
- [ ] Real provider integrations (email/OTP) verified.
- [ ] Training for facility staff and support team.
- [ ] Clear public wording that the service does not guarantee blood and is not
      emergency dispatch.

Until every box is ticked, treat this repository as a functional demonstration
and engineering baseline, **not** a clinical product.
