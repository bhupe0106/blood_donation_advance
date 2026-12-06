# AI components

LifeLink AI uses the word "AI" for three deliberately bounded components. None
of them makes clinical decisions, certifies eligibility, or replaces a
clinician.

| Component | Code | Nature | Data status |
| --- | --- | --- | --- |
| Demand forecasting | `apps/api/modules/analytics/forecasting.py` | scikit-learn Random Forest baseline | **Synthetic** training data; labelled in API and UI |
| Donor matching | `apps/api/modules/matching/` | deterministic weighted sum | Live consented donor profiles |
| Assistant | `apps/api/modules/ai_assistant/` | retrieval over reviewed articles + safety gates | Reviewed knowledge base; optional local LLM rephrasing |

## Non-negotiable boundaries

1. Matching ranks **already consenting, compatible, available donors** for a
   facility invitation. It never confirms that a person may donate.
2. Forecasting predicts demand from generated data only. It is not connected to
   live hospital inventory and must not drive supply decisions.
3. The assistant refuses eligibility, diagnosis, treatment and dosing questions
   and escalates emergency language to local emergency services.
4. The optional local LLM can only rephrase retrieved reviewed passages. It is
   disabled by default and is never asked to decide compatibility.
5. Every synthetic artifact is labelled (`is_synthetic`, notes, UI warning).

## Documents

- [Forecasting pipeline](forecasting.md)
- [Matching explainability reference](matching-explainability.md)
- [Assistant knowledge review workflow](assistant-knowledge-review.md)

## Reproduce the AI checks

```powershell
# From apps/api
..\..\.venv\Scripts\python.exe -m pytest tests/test_matching.py tests/test_assistant.py

# Generate a labelled synthetic forecast snapshot
..\..\.venv\Scripts\python.exe manage.py train_forecast --region Chennai --component rbc

# Seed reviewed articles + a forecast (synthetic demo only)
..\..\.venv\Scripts\python.exe manage.py seed_demo --skip-forecast
```

## What is intentionally not here

- No LLM-based eligibility screening.
- No generative clinical advice.
- No automated donor rejection.
- No real-world forecast accuracy claim.
- No training on patient records.
- No hidden model service dependency for core workflows.
