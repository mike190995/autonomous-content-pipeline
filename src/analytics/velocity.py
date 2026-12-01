"""
Velocity & Trend Acceleration Tracker
Analyzes views-per-day velocity and detects 7-day acceleration spikes.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def compute_views_per_day(views: int, published_at_iso: str) -> Dict[str, Any]:
    """Calculate average views per day since upload."""
    try:
        # Parse ISO 8601 timestamp (e.g., 2026-09-10T14:00:00Z)
        clean_iso = published_at_iso.replace("Z", "+00:00")
        pub_date = datetime.fromisoformat(clean_iso)
        now = datetime.now(timezone.utc)
        diff = now - pub_date
        days_live = max(0.04, diff.total_seconds() / 86400.0)  # Min ~1 hour
    except Exception:
        days_live = 1.0

    vpd = round(views / days_live, 1)

    return {
        "views": views,
        "days_live": round(days_live, 2),
        "views_per_day": vpd
    }


def identify_velocity_spikes(
    daily_views_series: List[int],
    spike_threshold_multiplier: float = 1.75
) -> Dict[str, Any]:
    """Analyze a series of sequential daily view increments (up to 7 days) to detect acceleration.

    Args:
        daily_views_series: Sequential daily views gained, e.g., [1000, 1100, 1200, 2500, 4000, 6500, 8000].
        spike_threshold_multiplier: Acceleration multiplier required to flag a spike.

    Returns:
        Dict with acceleration multiplier, trend direction, and spike flag.
    """
    if len(daily_views_series) < 3:
        return {
            "data_points": len(daily_views_series),
            "is_spike": False,
            "acceleration_ratio": 1.0,
            "trend": "INSUFFICIENT_DATA",
            "message": "At least 3 daily data points required for velocity acceleration analysis."
        }

    # Split series into older half and recent half
    mid = len(daily_views_series) // 2
    prior_days = daily_views_series[:mid]
    recent_days = daily_views_series[mid:]

    prior_avg = sum(prior_days) / len(prior_days) if prior_days else 1.0
    recent_avg = sum(recent_days) / len(recent_days) if recent_days else 1.0

    if prior_avg <= 0:
        prior_avg = 1.0

    accel = round(recent_avg / prior_avg, 2)
    is_spike = accel >= spike_threshold_multiplier

    if accel >= 2.0:
        trend = "EXPONENTIAL_GROWTH"
    elif accel >= 1.2:
        trend = "ACCELERATING"
    elif accel >= 0.8:
        trend = "STEADY"
    else:
        trend = "DECELERATING"

    return {
        "data_points": len(daily_views_series),
        "prior_period_daily_avg": round(prior_avg, 1),
        "recent_period_daily_avg": round(recent_avg, 1),
        "acceleration_ratio": accel,
        "trend": trend,
        "is_spike": is_spike,
        "spike_threshold_multiplier": spike_threshold_multiplier
    }
