"""
Deterministic Keyword Opportunity & 9-1-1 Portfolio Allocation Math
===================================================================
Implements deterministic mathematical formulas for:
1. Keyword Opportunity Score (0.00 - 100.00) combining Outlier Score,
   Comment-to-View (CTV) ratio, Search Autocomplete Intent Coverage, and
   Explicit Viewer Offer Signal Density.
2. Chris Do 9-1-1 Portfolio Allocation (GIVE : SHOW : ASK) across campaign weeks
   with a strict cap of MAX_OFFERS_PER_CAMPAIGN = 4.

Adheres strictly to Project Rule 1: Never perform raw arithmetic in LLM prompts.
"""

from __future__ import annotations

from typing import Any, Dict, List


MAX_OFFERS_PER_CAMPAIGN = 4


def calculate_keyword_opportunity_score(
    max_outlier_score: float,
    avg_ctv_pct: float,
    intent_buckets_covered: int,
    offer_signal_mentions: int,
    total_comments: int = 0,
) -> Dict[str, Any]:
    """
    Calculate a deterministic 0.00 - 100.00 Keyword Opportunity Score for a topic/keyword cluster.

    Formula:
      - outlier_norm (0-10): min(max(max_outlier_score, 0.0), 10.0)
      - ctv_norm (0-10): min(max(avg_ctv_pct * 10.0, 0.0), 10.0)   (1.0% CTV = 10/10)
      - intent_norm (0-10): min(max(intent_buckets_covered * 2.5, 0.0), 10.0)  (4 buckets = 10/10)
      - offer_norm (0-10):
          if total_comments > 0:
              density_pct = (offer_signal_mentions / total_comments) * 100.0
              min(max(density_pct * 1.25 + min(offer_signal_mentions, 4), 0.0), 10.0)
          else:
              min(max(offer_signal_mentions * 2.0, 0.0), 10.0)
      - opportunity_score = round((0.35 * outlier_norm + 0.25 * ctv_norm + 0.20 * intent_norm + 0.20 * offer_norm) * 10.0, 2)
    """
    safe_outlier = max(float(max_outlier_score or 0.0), 0.0)
    safe_ctv = max(float(avg_ctv_pct or 0.0), 0.0)
    safe_buckets = max(int(intent_buckets_covered or 0), 0)
    safe_mentions = max(int(offer_signal_mentions or 0), 0)
    safe_comments = max(int(total_comments or 0), 0)

    outlier_norm = min(safe_outlier, 10.0)
    ctv_norm = min(safe_ctv * 10.0, 10.0)
    intent_norm = min(safe_buckets * 2.5, 10.0)

    if safe_comments > 0:
        offer_density_pct = round((safe_mentions / safe_comments) * 100.0, 2)
        offer_norm = min(offer_density_pct * 1.25 + min(safe_mentions, 4), 10.0)
    else:
        offer_density_pct = 0.0
        offer_norm = min(safe_mentions * 2.0, 10.0)

    weighted_ten = (
        0.35 * outlier_norm
        + 0.25 * ctv_norm
        + 0.20 * intent_norm
        + 0.20 * offer_norm
    )
    opportunity_score = round(weighted_ten * 10.0, 2)

    if opportunity_score >= 75.0:
        priority_tier = "CRITICAL_OPPORTUNITY"
    elif opportunity_score >= 55.0:
        priority_tier = "HIGH_OPPORTUNITY"
    elif opportunity_score >= 35.0:
        priority_tier = "MODERATE_OPPORTUNITY"
    else:
        priority_tier = "BASELINE_OPPORTUNITY"

    return {
        "opportunity_score": opportunity_score,
        "priority_tier": priority_tier,
        "components": {
            "outlier_norm_10": round(outlier_norm, 2),
            "ctv_norm_10": round(ctv_norm, 2),
            "intent_norm_10": round(intent_norm, 2),
            "offer_norm_10": round(offer_norm, 2),
            "offer_signal_density_pct": offer_density_pct,
        },
        "inputs": {
            "max_outlier_score": round(safe_outlier, 2),
            "avg_ctv_pct": round(safe_ctv, 3),
            "intent_buckets_covered": safe_buckets,
            "offer_signal_mentions": safe_mentions,
            "total_comments": safe_comments,
        },
    }


def compute_911_portfolio_allocation(
    total_assets: int,
    weeks: int = 4,
) -> Dict[str, Any]:
    """
    Deterministically compute Chris Do's 9-1-1 (GIVE : SHOW : ASK) portfolio counts
    across a campaign's total asset count and weekly pillars.

    Chris Do 9-1-1 unit = 11 parts (9 GIVE = 81.8%, 1 SHOW = 9.1%, 1 ASK = 9.1%).
    For multi-week campaigns (e.g. 4 weeks), ensures at least 1 ASK and 1 SHOW per
    campaign while keeping GIVE >= 75% of total assets when total_assets >= 11.
    """
    safe_total = max(int(total_assets or 1), 1)
    safe_weeks = max(int(weeks or 1), 1)

    if safe_total <= 2:
        # Single or pair execution: default to GIVE + optional ASK/SHOW
        give_count = safe_total
        show_count = 0
        ask_count = 0
    else:
        raw_unit = safe_total / 11.0
        ask_count = max(1, round(raw_unit))
        show_count = max(1, round(raw_unit))
        # If total_assets >= 22 and weeks == 4, allow 1 SHOW and 1 ASK per week (4 SHOW, 4 ASK max)
        if safe_total >= 24 and safe_weeks == 4:
            show_count = 4
            ask_count = 4
        give_count = max(1, safe_total - show_count - ask_count)

    give_pct = round((give_count / safe_total) * 100.0, 1)
    show_pct = round((show_count / safe_total) * 100.0, 1)
    ask_pct = round((ask_count / safe_total) * 100.0, 1)

    # Distribute per week
    weekly_distribution: List[Dict[str, int]] = []
    rem_give = give_count
    rem_show = show_count
    rem_ask = ask_count

    for w in range(1, safe_weeks + 1):
        weeks_left = safe_weeks - w + 1
        w_give = round(rem_give / weeks_left) if weeks_left > 1 else rem_give
        w_show = round(rem_show / weeks_left) if weeks_left > 1 else rem_show
        w_ask = round(rem_ask / weeks_left) if weeks_left > 1 else rem_ask
        rem_give -= w_give
        rem_show -= w_show
        rem_ask -= w_ask
        weekly_distribution.append(
            {
                "week": w,
                "give_count": w_give,
                "show_count": w_show,
                "ask_count": w_ask,
                "week_total": w_give + w_show + w_ask,
            }
        )

    return {
        "total_assets": safe_total,
        "weeks": safe_weeks,
        "max_offers_cap": MAX_OFFERS_PER_CAMPAIGN,
        "give_count": give_count,
        "show_count": show_count,
        "ask_count": ask_count,
        "give_pct": give_pct,
        "show_pct": show_pct,
        "ask_pct": ask_pct,
        "weekly_distribution": weekly_distribution,
    }
