"""
Audience Pain Points & Frustration Synthesizer
Clusters comment text, recurring questions, and audience friction points into actionable insight categories.
"""

import re
from typing import Any, Dict, List

# Keyword categories for audience friction & inquiries
FRICTION_CATEGORIES = {
    "IMPLEMENTATION_OBSTACLE": [
        r"\b(?:didn't work|doesn't work|error|stuck|failed|broken|can't get|issue|problem|bug)\b",
        r"\bhow do i fix\b"
    ],
    "CONFUSION_OR_CLARITY": [
        r"\b(?:confused|don't understand|what do you mean|clarify|explain|lost me|too fast)\b",
        r"\bwhich one should i\b"
    ],
    "COST_OR_PRICING": [
        r"\b(?:cost|price|expensive|free|afford|subscription|hidden fee|cheap|pricing)\b"
    ],
    "ALTERNATIVE_OR_COMPARISON": [
        r"\b(?:vs|versus|compared to|better than|alternative|instead of|difference between)\b"
    ],
    "MISSING_TUTORIAL_DEPTH": [
        r"\b(?:part 2|more detail|full tutorial|next step|advanced|in-depth|code example)\b"
    ],
    "EXPLICIT_OFFER_OR_ASSET_REQUEST": [
        r"\b(?:share the|drop the|link to|github|repo|template|checklist|cheat sheet|prompt|config|yaml|json|starter kit|download|blueprint|harness|skills pack|workflow file)\b"
    ]
}


def extract_audience_pain_points(
    comments: List[Dict[str, Any]],
    top_n: int = 5
) -> Dict[str, Any]:
    """Analyze comment threads and cluster friction points, questions, and recurring objections.

    Args:
        comments: List of comment dicts (with 'text', 'like_count', 'author').
        top_n: Number of top questions to highlight per category.

    Returns:
        Dict with categorical breakdown, clustered questions, and top audience desires.
    """
    categorized_feedback: Dict[str, List[Dict[str, Any]]] = {
        cat: [] for cat in FRICTION_CATEGORIES
    }
    general_questions: List[Dict[str, Any]] = []

    for item in comments:
        text = item.get("text", "")
        likes = int(item.get("like_count", 0))
        author = item.get("author", "User")
        lower_text = text.lower()

        matched = False
        for cat, patterns in FRICTION_CATEGORIES.items():
            if any(re.search(pat, lower_text) for pat in patterns):
                categorized_feedback[cat].append({
                    "text": text,
                    "likes": likes,
                    "author": author
                })
                matched = True

        if "?" in text or any(lower_text.startswith(q) for q in ["how", "why", "what", "can you"]):
            general_questions.append({
                "text": text,
                "likes": likes,
                "author": author
            })

    # Sort each category by upvotes/likes
    summary_categories = {}
    for cat, items in categorized_feedback.items():
        sorted_items = sorted(items, key=lambda x: x["likes"], reverse=True)
        summary_categories[cat] = {
            "total_mentions": len(items),
            "top_comments": sorted_items[:top_n]
        }

    # Sort general questions by likes
    top_questions = sorted(general_questions, key=lambda x: x["likes"], reverse=True)[:top_n * 2]
    offer_signals = sorted(
        categorized_feedback.get("EXPLICIT_OFFER_OR_ASSET_REQUEST", []),
        key=lambda x: x["likes"],
        reverse=True,
    )[:top_n * 2]

    return {
        "total_comments_analyzed": len(comments),
        "total_questions_detected": len(general_questions),
        "friction_categories": summary_categories,
        "priority_questions": top_questions,
        "offer_signals": offer_signals,
        "key_takeaways": [
            f"Detected {len(categorized_feedback['IMPLEMENTATION_OBSTACLE'])} implementation roadblocks",
            f"Detected {len(categorized_feedback['CONFUSION_OR_CLARITY'])} areas of concept confusion",
            f"Detected {len(categorized_feedback['ALTERNATIVE_OR_COMPARISON'])} requests for comparative benchmarks",
            f"Detected {len(categorized_feedback['EXPLICIT_OFFER_OR_ASSET_REQUEST'])} explicit viewer requests for templates/repos/assets"
        ]
    }
