"""Deterministic, explainable matching score.

The score is a transparent weighted sum. It never evaluates clinical
eligibility; it only ranks already-consenting, available donors for a
potential invitation. A licensed facility remains responsible for screening.
"""
from __future__ import annotations

from dataclasses import dataclass, field

MAX_SCORE = 100.0


@dataclass
class ScoreResult:
    score: float
    factors: list[dict] = field(default_factory=list)


def score_candidate(
    *,
    distance_km: float,
    radius_km: float,
    exact_group_match: bool,
    phone_verified: bool,
    interval_met: bool,
    acceptance_rate: float | None,
    completeness: int,
    available: bool,
) -> ScoreResult:
    factors: list[dict] = []

    def add(factor: str, points: float, detail: str) -> None:
        factors.append({"factor": factor, "points": round(points, 2), "detail": detail})

    # Clinical-compatibility pool is already filtered; exact group is a preference.
    add("blood_group", 15 if exact_group_match else 10, "Exact ABO/Rh match" if exact_group_match else "Compatible ABO/Rh group")

    distance_ratio = 0.0 if radius_km <= 0 else min(distance_km / radius_km, 1.0)
    distance_points = 30 * (1 - distance_ratio)
    add("distance", distance_points, f"{distance_km:.1f} km away within {radius_km:.0f} km radius")

    add("availability", 12 if available else 0, "Currently available" if available else "Not available")
    add("contact_verification", 10 if phone_verified else 2, "Phone verified" if phone_verified else "Phone not verified")
    add("donation_interval", 10 if interval_met else 0, "Donation interval met" if interval_met else "Recent donation — interval not met")

    if acceptance_rate is None:
        response_points = 4.0
        response_detail = "No invitation history yet"
    else:
        response_points = 8 * max(0.0, min(acceptance_rate, 1.0))
        response_detail = f"Accepted {int(round(acceptance_rate * 100))}% of past invitations"
    add("response_history", response_points, response_detail)

    completeness_points = 10 * max(0.0, min(completeness / 100, 1.0))
    add("profile_quality", completeness_points, f"Profile {completeness}% complete")

    total = sum(f["points"] for f in factors)
    return ScoreResult(score=round(min(total, MAX_SCORE), 2), factors=factors)
