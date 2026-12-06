"""Baseline demand forecasting on clearly-labelled synthetic data.

This module exists for operational planning demonstrations. It must not be used
for real clinical supply decisions until trained on governed historical data,
validated, and reviewed by the medical operations team.
"""
from __future__ import annotations

import logging
from datetime import timedelta

import numpy as np
import pandas as pd
from django.utils import timezone
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

from modules.analytics.models import ForecastSnapshot

logger = logging.getLogger(__name__)


def build_synthetic_dataset(region: str, component: str, days: int = 540, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range(end=timezone.localdate(), periods=days, freq="D")
    t = np.arange(days)
    seasonal = 8 * np.sin(2 * np.pi * t / 30.4) + 4 * np.sin(2 * np.pi * t / 7)
    trend = 0.01 * t
    component_factor = {"rbc": 12, "plasma": 5, "platelets": 4, "whole_blood": 3}.get(component, 6)
    festival_bump = np.where((dates.month.isin([10, 11, 12])), 3, 0)
    noise = rng.normal(0, 2.0, days)
    demand = np.maximum(0, component_factor + seasonal + trend + festival_bump + noise)
    return pd.DataFrame({"date": dates, "demand": np.round(demand, 1), "region": region, "component": component})


def _features(frame: pd.DataFrame) -> pd.DataFrame:
    dates = pd.to_datetime(frame["date"])
    return pd.DataFrame(
        {
            "index": np.arange(len(frame)),
            "dow": dates.dt.dayofweek,
            "month": dates.dt.month,
            "sin_month": np.sin(2 * np.pi * dates.dt.dayofyear / 365.25),
            "cos_month": np.cos(2 * np.pi * dates.dt.dayofyear / 365.25),
            "sin_week": np.sin(2 * np.pi * dates.dt.dayofweek / 7),
            "cos_week": np.cos(2 * np.pi * dates.dt.dayofweek / 7),
        }
    )


def train_and_store(*, region: str = "Chennai", component: str = "rbc", horizon_days: int = 14) -> ForecastSnapshot:
    frame = build_synthetic_dataset(region, component)
    X = _features(frame)
    y = frame["demand"].to_numpy()
    split = len(frame) - 30
    model = RandomForestRegressor(n_estimators=80, max_depth=8, random_state=42, n_jobs=-1)
    model.fit(X.iloc[:split], y[:split])
    predictions = model.predict(X.iloc[split:])
    mae = float(mean_absolute_error(y[split:], predictions))
    rmse = float(mean_squared_error(y[split:], predictions) ** 0.5)

    full_model = RandomForestRegressor(n_estimators=80, max_depth=8, random_state=42, n_jobs=-1)
    full_model.fit(X, y)

    future_dates = pd.date_range(start=timezone.localdate() + timedelta(days=1), periods=horizon_days, freq="D")
    future_frame = pd.DataFrame({"date": future_dates})
    future_features = _features(future_frame)
    future_features["index"] = np.arange(len(frame), len(frame) + horizon_days)
    tree_predictions = np.array([tree.predict(future_features.to_numpy()) for tree in full_model.estimators_])
    means = tree_predictions.mean(axis=0)
    lows = np.percentile(tree_predictions, 10, axis=0)
    highs = np.percentile(tree_predictions, 90, axis=0)

    series = [
        {
            "date": date.date().isoformat(),
            "expected_units": round(float(mean), 1),
            "low": round(float(max(0, low)), 1),
            "high": round(float(high), 1),
        }
        for date, mean, low, high in zip(future_dates, means, lows, highs)
    ]
    historical = [
        {"date": row.date.date().isoformat(), "actual_units": float(row.demand)}
        for row in frame.tail(60).itertuples()
    ]
    avg_expected = float(np.mean(means))
    peak_expected = float(np.max(means))
    snapshot = ForecastSnapshot.objects.create(
        region=region,
        component=component,
        horizon_days=horizon_days,
        trained_until=timezone.localdate(),
        metrics={"mae": round(mae, 2), "rmse": round(rmse, 2), "training_days": len(frame), "test_days": 30},
        series={"forecast": series, "historical": historical},
        summary={
            "average_daily_expected_units": round(avg_expected, 1),
            "peak_expected_units": round(peak_expected, 1),
            "shortage_risk": "elevated" if peak_expected > avg_expected * 1.4 else "moderate",
            "risk_basis": "Synthetic forecast variability only; not connected to live hospital inventory.",
        },
        is_synthetic=True,
        notes="Synthetic training data. Demonstration/planning only — not a real hospital prediction.",
    )
    logger.info("Trained synthetic forecast %s/%s MAE=%.2f RMSE=%.2f", region, component, mae, rmse)
    return snapshot


def latest_snapshot(region: str | None = None, component: str | None = None) -> ForecastSnapshot | None:
    qs = ForecastSnapshot.objects.all()
    if region:
        qs = qs.filter(region__iexact=region)
    if component:
        qs = qs.filter(component=component)
    return qs.order_by("-generated_at").first()
