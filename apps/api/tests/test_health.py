"""Health endpoint regression: must respond without error and disable caching."""
from __future__ import annotations

import pytest
from django.test import Client

pytestmark = pytest.mark.django_db


def test_health_reports_database_and_cache():
    response = Client().get("/api/health/")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["checks"] == {"database": "ok", "cache": "ok"}
    assert payload["service"] == "lifelink-api"
    assert "no-store" in response["Cache-Control"]
