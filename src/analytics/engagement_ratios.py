"""
Engagement Ratios Calculator
Calculates Like-to-View (LTV) and Comment-to-View (CTV) ratios with industry benchmark evaluations.
"""

from typing import Any, Dict


def compute_engagement_ratios(views: int, likes: int, comments: int) -> Dict[str, Any]:
    """Calculate deterministic engagement metrics for a video.

    Args:
        views: Total view count.
        likes: Total like count.
        comments: Total comment count.

    Returns:
        Dict with percentages, engagement index, and qualitative benchmark ratings.
    """
    if views <= 0:
        return {
            "views": views,
            "likes": likes,
            "comments": comments,
            "like_to_view_pct": 0.0,
            "comment_to_view_pct": 0.0,
            "total_engagement_pct": 0.0,
            "ltv_rating": "INSUFFICIENT_VIEWS",
            "ctv_rating": "INSUFFICIENT_VIEWS",
            "is_highly_engaging": False
        }

    ltv = round((likes / views) * 100, 3)
    ctv = round((comments / views) * 100, 3)
    total_eng = round(((likes + comments) / views) * 100, 3)

    # Benchmark classifications based on YouTube averages
    # Average LTV: ~3.0 - 4.5%
    if ltv >= 7.0:
        ltv_rating = "ELITE_SATISFACTION"
    elif ltv >= 4.0:
        ltv_rating = "ABOVE_AVERAGE"
    elif ltv >= 2.0:
        ltv_rating = "AVERAGE"
    else:
        ltv_rating = "LOW_SATISFACTION"

    # Average CTV: ~0.15 - 0.40%
    if ctv >= 1.0:
        ctv_rating = "HYPER_DISCUSSED"  # Often signals controversy or deep resonance
    elif ctv >= 0.4:
        ctv_rating = "HIGH_CONVERSATION"
    elif ctv >= 0.15:
        ctv_rating = "AVERAGE"
    else:
        ctv_rating = "PASSIVE_VIEWING"

    is_highly_engaging = (ltv >= 5.0) or (ctv >= 0.5)

    return {
        "views": views,
        "likes": likes,
        "comments": comments,
        "like_to_view_pct": ltv,
        "comment_to_view_pct": ctv,
        "total_engagement_pct": total_eng,
        "ltv_rating": ltv_rating,
        "ctv_rating": ctv_rating,
        "is_highly_engaging": is_highly_engaging
    }
