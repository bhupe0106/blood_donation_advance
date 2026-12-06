# Assistant knowledge review workflow

## Safety order

The assistant applies these gates in order (`modules/ai_assistant/services.py`):

1. **Emergency language** → immediate escalation, emergency numbers, no advice.
2. **Clinical/eligibility language** → refusal to assess, direct to clinicians.
3. **Off-topic language** → scope refusal.
4. **Reviewed knowledge retrieval** → answer with citations.
5. If no reviewed article clears the minimum score → safe fallback.
6. Optional local LLM may rephrase reviewed passages only.

Safety replies exist for English and Tamil. Other accepted language codes fall
back to the English safe reply instead of failing. The UI offers English and
Tamil only.

## Retrieval

- Only `reviewed=True` articles in the requested language are eligible.
- If no reviewed articles exist for a non-English language, reviewed English
  articles are used.
- Tokenisation: `[A-Za-z\u0B80-\u0BFF]{3,}` (Latin and Tamil letters).
- Score: `(titleAndSummaryOverlap × 3 + contentOverlap) / (queryTokens + 1)`.
- Top 3 articles are returned; the minimum score is `0.08`.
- Citations include title, URL, article title and reviewed status.

## Required article metadata

| Field | Requirement |
| --- | --- |
| `slug` + `language` | Unique pair |
| `title`, `summary`, `content` | Plain language, no eligibility decision |
| `category` | One of the model choices |
| `source_title`, `source_url` | Public, authoritative source |
| `reviewed` | Must be `True` before retrieval |
| `reviewed_by` | Named clinician/operations reviewer |

## Review workflow

1. **Draft** — author writes the article and cites a public source.
2. **Clinical review** — a named clinician checks accuracy, scope and wording.
3. **Safety review** — confirm the article does not imply eligibility, dosing,
   diagnosis or treatment, and that emergencies are redirected.
4. **Language review** — a fluent reviewer checks Tamil (and any future locale).
5. **Publish** — set `reviewed=True` and `reviewed_by`.
6. **Re-review** — at least annually, after source changes, or after any
   incident. Record the review date in the source/version notes.

Unreviewed articles are never served, even if they match the question.

## Test cases that must keep passing

- Emergency phrase → escalation, emergency number present.
- Eligibility question → refusal, clinician/doctor mentioned.
- Reviewed article → cited, escalation false.
- Unreviewed article → never used.
- Off-topic → fallback, no escalation.
- Tamil answer and Tamil emergency.
- Unsupported language code → English safe reply, no 500.
- Session continuity and per-user isolation.

## Optional LLM

`ASSISTANT_LLM_ENABLED=false` by default. When enabled, the prompt:

- includes only retrieved reviewed passages;
- forbids medical advice and eligibility decisions;
- says "I do not know" when the answer is absent;
- uses temperature 0.1 and a short timeout;
- falls back to the deterministic top article on any failure.

The LLM must be treated as untrusted infrastructure. Do not send patient data,
donor contact details or secrets. Prefer a local model with egress disabled.

## Incident handling

If an unsafe answer is observed:

1. Disable the article (`reviewed=False`) or the LLM flag.
2. Preserve the conversation ID and audit records.
3. Notify the clinical safety owner.
4. Add the case to the test suite.
5. Re-review before re-enabling.

This workflow supports safety review; it is not a substitute for regulatory or
clinical certification.
