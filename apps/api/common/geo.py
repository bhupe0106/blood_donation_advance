"""Geospatial helpers and clinically-reviewed ABO/Rh compatibility rules.

These rules are deliberately conservative and component-specific. They are
implemented from published transfusion references and must be reviewed by a
medical director before clinical use (see docs/product/clinical-checklist.md).
The platform never certifies eligibility or replaces cross-matching.
"""
from __future__ import annotations

import math

BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")

# Red cell compatibility: donor -> eligible recipients (ABO + Rh)
_RBC = {
    "O-": {"A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"},
    "O+": {"A+", "B+", "AB+", "O+"},
    "A-": {"A+", "A-", "AB+", "AB-"},
    "A+": {"A+", "AB+"},
    "B-": {"B+", "B-", "AB+", "AB-"},
    "B+": {"B+", "AB+"},
    "AB-": {"AB+", "AB-"},
    "AB+": {"AB+"},
}

# Plasma compatibility (donor plasma antibodies must not target recipient cells)
_PLASMA = {
    "AB+": set(BLOOD_GROUPS),
    "AB-": set(BLOOD_GROUPS),
    "A+": {"A+", "A-", "O+", "O-"},
    "A-": {"A+", "A-", "O+", "O-"},
    "B+": {"B+", "B-", "O+", "O-"},
    "B-": {"B+", "B-", "O+", "O-"},
    "O+": {"O+", "O-"},
    "O-": {"O+", "O-"},
}

# Platelets: platform only auto-matches ABO/Rh identical units. ABO-incompatible
# platelet transfusion is a clinician decision and is not automated here.
_PLATELETS = {group: {group} for group in BLOOD_GROUPS}


def donor_can_donate(component: str, donor_group: str, recipient_group: str) -> bool:
    if donor_group not in BLOOD_GROUPS or recipient_group not in BLOOD_GROUPS:
        return False
    if component == "rbc":
        return recipient_group in _RBC[donor_group]
    if component == "plasma":
        return recipient_group in _PLASMA[donor_group]
    if component == "platelets":
        return recipient_group in _PLATELETS[donor_group]
    if component == "whole_blood":
        # Whole blood follows red cell compatibility and is separated before use.
        return recipient_group in _RBC[donor_group]
    return False


def compatible_donor_groups(component: str, recipient_group: str) -> list[str]:
    return [g for g in BLOOD_GROUPS if donor_can_donate(component, g, recipient_group)]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = phi2 - phi1
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return round(2 * radius * math.asin(math.sqrt(a)), 2)


def bounding_box(lat: float, lon: float, radius_km: float) -> tuple[float, float, float, float]:
    """Return (min_lat, max_lat, min_lon, max_lon) for a cheap SQL pre-filter."""
    lat_delta = radius_km / 111.32
    lon_delta = radius_km / max(0.01, 111.32 * math.cos(math.radians(lat)))
    return (lat - lat_delta, lat + lat_delta, lon - lon_delta, lon + lon_delta)
