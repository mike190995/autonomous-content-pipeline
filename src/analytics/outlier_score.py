"""
Deterministic Outlier Score Calculator
Computes video performance multiplier against channel historical baseline:
Outlier Score = V_video / V_avg_last_10_videos
"""

from typing import Any, Dict, List, Union


def classify_outlier_tier(score: float) -> str:
    """Categorize the statistical significance of an outlier score."""
    if score >= 5.0:
        return "VIRAL_ANOMALY"
    elif score >= 3.0:
        return "BREAKOUT_OUTLIER"
    elif score >= 1.5:
        return "HIGH_PERFORMER"
    elif score >= 0.7:
        return "AVERAGE"
    else:
        return "UNDERPERFORMING"


def calculate_outlier_score(
    video_views: int,
    recent_videos: List[Union[int, Dict[str, Any]]],
    baseline_window: int = 10
) -> Dict[str, Any]:
    """Calculate the deterministic Outlier Score for a video against recent uploads.

    Args:
        video_views: Total views of the target video.
        recent_videos: List of integer view counts OR list of video dicts containing 'view_count'.
        baseline_window: Number of recent videos to average (default 10).

    Returns:
        Dict containing:
            - video_views: Target video view count
            - baseline_window: Number of videos used
            - baseline_avg_views: Mean views of the baseline
            - outlier_score: Float multiplier rounded to 2 decimals
            - tier: Categorical performance classification
            - is_outlier: Boolean flag (True if score >= 2.0)
    """
    if video_views < 0:
        raise ValueError(f"video_views cannot be negative: {video_views}")

    # Extract integer view counts if dicts provided
    view_history: List[int] = []
    for item in recent_videos:
        if isinstance(item, dict):
            view_history.append(int(item.get("view_count", 0)))
        elif isinstance(item, (int, float)):
            view_history.append(int(item))
        else:
            raise TypeError(f"Invalid type in recent_videos: {type(item)}")

    # Slice to baseline window
    window_data = view_history[:baseline_window]

    if not window_data:
        # No baseline data available
        return {
            "video_views": video_views,
            "baseline_window": 0,
            "baseline_avg_views": 0.0,
            "outlier_score": 1.0,
            "tier": "UNASSESSED_NO_BASELINE",
            "is_outlier": False,
            "note": "No previous videos provided to establish a baseline."
        }

    baseline_avg = sum(window_data) / len(window_data)

    if baseline_avg == 0:
        score = float(video_views) if video_views > 0 else 1.0
    else:
        score = round(video_views / baseline_avg, 2)

    tier = classify_outlier_tier(score)
    is_outlier = score >= 2.0

    return {
        "video_views": video_views,
        "baseline_window": len(window_data),
        "baseline_avg_views": round(baseline_avg, 2),
        "outlier_score": score,
        "tier": tier,
        "is_outlier": is_outlier,
        "recent_views_sample": window_data
    }
