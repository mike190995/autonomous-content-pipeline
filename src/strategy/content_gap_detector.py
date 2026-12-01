"""
Content Gap Detector
Identifies audience demand and unmet questions not addressed in the source video.
Generates structured content opportunity briefs.
"""

from typing import Any, Dict, List, Optional


def detect_content_gaps(
    source_title: str,
    pain_points_summary: Dict[str, Any],
    existing_catalog_titles: Optional[List[str]] = None
) -> Dict[str, Any]:
    """Identify unmet audience needs and formulate content opportunity proposals.

    Args:
        source_title: The title of the analyzed video.
        pain_points_summary: Output from extract_audience_pain_points.
        existing_catalog_titles: Optional list of previous video titles on the channel.

    Returns:
        Dict with identified content gaps and actionable video concept recommendations.
    """
    existing_catalog = existing_catalog_titles or []
    catalog_keywords = set()
    for t in existing_catalog:
        catalog_keywords.update(t.lower().split())

    gaps: List[Dict[str, Any]] = []
    priority_questions = pain_points_summary.get("priority_questions", [])
    friction_cats = pain_points_summary.get("friction_categories", {})

    # Generate opportunities based on top friction categories
    for cat_name, cat_data in friction_cats.items():
        if cat_data.get("total_mentions", 0) > 0:
            top_cmts = cat_data.get("top_comments", [])
            exemplar_question = top_cmts[0]["text"] if top_cmts else "Audience need"

            if cat_name == "IMPLEMENTATION_OBSTACLE":
                gaps.append({
                    "gap_theme": "Troubleshooting & Common Failure Modes",
                    "audience_trigger": exemplar_question,
                    "suggested_title": f"The 5 Biggest Mistakes When Doing {source_title[:40]} (And How To Fix Them)",
                    "recommended_hook": "NEGATIVE_FRAMING",
                    "angle": "Show the exact error points where viewers get stuck and the step-by-step fix."
                })
            elif cat_name == "ALTERNATIVE_OR_COMPARISON":
                gaps.append({
                    "gap_theme": "Tool / Method Comparison & Benchmarks",
                    "audience_trigger": exemplar_question,
                    "suggested_title": f"I Tested Every Alternative to {source_title[:35]} So You Don't Have To",
                    "recommended_hook": "BOLD_CLAIM",
                    "angle": "Provide real side-by-side data, pricing breakdown, and honest trade-offs."
                })
            elif cat_name == "COST_OR_PRICING":
                gaps.append({
                    "gap_theme": "Budget / Free Alternatives",
                    "audience_trigger": exemplar_question,
                    "suggested_title": f"How to Build {source_title[:40]} for $0 (No Expensive Tools)",
                    "recommended_hook": "DIRECT_PROMISE",
                    "angle": "Democratize the process using open-source, free tiers, or lightweight workflows."
                })
            elif cat_name == "MISSING_TUTORIAL_DEPTH":
                gaps.append({
                    "gap_theme": "Advanced Deep-Dive / Part 2",
                    "audience_trigger": exemplar_question,
                    "suggested_title": f"Advanced {source_title[:45]}: The Complete Blueprint",
                    "recommended_hook": "CURIOSITY_GAP",
                    "angle": "Take intermediate users into production-ready implementation."
                })
            elif cat_name == "EXPLICIT_OFFER_OR_ASSET_REQUEST":
                gaps.append({
                    "gap_theme": "High-Demand Lead Magnet / Downloadable Asset Offer",
                    "audience_trigger": exemplar_question,
                    "suggested_title": f"Inside the {source_title[:38]} Starter Repo & Config Pack",
                    "recommended_hook": "DIRECT_PROMISE",
                    "angle": "Package the exact templates, configs, or checklists viewers are requesting into a high-value campaign offer."
                })

    # If no specific friction found, take top upvoted questions
    if not gaps and priority_questions:
        for q in priority_questions[:3]:
            gaps.append({
                "gap_theme": "Direct Audience Question Answered",
                "audience_trigger": q["text"],
                "suggested_title": f"Answering the #1 Question: {q['text'][:50]}...",
                "recommended_hook": "DIRECT_PROMISE",
                "angle": "Directly address this high-demand inquiry with an actionable breakdown."
            })

    return {
        "source_video_title": source_title,
        "total_gaps_identified": len(gaps),
        "content_opportunities": gaps
    }
