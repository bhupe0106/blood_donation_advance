# Demand forecasting pipeline

> **Status: synthetic demonstration only.** The model is trained on generated
> data and is not connected to live inventory. It must not be used for clinical
> supply decisions, procurement, or patient safety. A production model requires
> governed historical data, validation, monitoring and medical-operations review.

## Location

- Training and inference: `apps/api/modules/analytics/forecasting.py`
- Snapshot model: `apps/api/modules/analytics/models.py`
- Management command: `apps/api/modules/analytics/management/commands/train_forecast.py`
- API: `GET /api/v1/analytics/forecast/`, `POST /api/v1/analytics/forecast/train/`

## Synthetic dataset

`build_synthetic_dataset(region, component, days=540, seed=7)` creates a daily
series with:

- a component baseline: RBC 12, plasma 5, platelets 4, whole blood 3 units/day;
- a 30.4-day seasonal term (amplitude 8);
- a 7-day weekly term (amplitude 4);
- a small linear trend (`0.01 * t`);
- a +3 unit October–December festival bump;
- Gaussian noise with standard deviation 2.0, clipped at zero.

The seed is fixed, so the demo dataset is reproducible. No real patient,
donor, facility or hospital data is used.

## Features

| Feature | Definition |
| --- | --- |
| `index` | Sequential day index |
| `dow` | Day of week (0–6) |
| `month` | Calendar month |
| `sin_month`, `cos_month` | Annual seasonality encoding |
| `sin_week`, `cos_week` | Weekly seasonality encoding |

## Model and evaluation

- `RandomForestRegressor(n_estimators=80, max_depth=8, random_state=42, n_jobs=-1)`
- 540 days total; the last 30 days form the hold-out set.
- Metrics stored: MAE and RMSE on the hold-out window.
- A second forest is trained on all 540 days for the future horizon.
- Prediction intervals use the 10th and 90th percentiles of per-tree outputs.
- Default horizon: 14 days; model version: `baseline-rf-0.1.0`.

## Output snapshot

`ForecastSnapshot` stores:

- `region`, `component`, `horizon_days`, `trained_until`, `generated_at`;
- `metrics` (`mae`, `rmse`, `training_days`, `test_days`);
- `series.forecast[]` with `date`, `expected_units`, `low`, `high`;
- `series.historical[]` with the last 60 synthetic days;
- `summary` with average/peak expected units and a variability-based
  `shortage_risk` label;
- `is_synthetic=True` and an explanatory note.

The API always returns `is_synthetic` and a disclaimer. The frontend displays a
synthetic-data warning; do not remove it.

## Commands

```powershell
# From apps/api
..\..\.venv\Scripts\python.exe manage.py train_forecast --region Chennai --component rbc --horizon 14
```

Or via API as a regional/super admin:

```http
POST /api/v1/analytics/forecast/train/
{"region": "Chennai", "component": "rbc"}
```

## Promotion checklist (not completed)

A real forecasting capability would need, at minimum:

1. A governed historical demand dataset with data-quality controls.
2. Documented definitions of demand, stock-out censoring and unit accounting.
3. Time-series cross-validation, baseline comparisons and error analysis by
   component, region and season.
4. Backtesting against real inventory and procurement outcomes.
5. Monitoring for drift, bias and degraded accuracy.
6. Human override and explanation in the operational workflow.
7. Clinical-operations, privacy and legal sign-off.

Until all of that is complete, the forecast remains a labelled demo.
