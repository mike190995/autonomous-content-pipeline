"""
Hook Framework Deconstructor
Classifies and deconstructs the opening 0-5s / 0-15s verbal hooks into structural archetypes.
"""

import re
from typing import Any, Dict, List

# Archetype indicators and definitions
HOOK_FRAMEWORKS = {
    "NEGATIVE_FRAMING": {
        "description": "Highlights mistakes, warnings, risks, or reasons for failure.",
        "patterns": [
            r"\b(?:stop|don't|mistake|wrong|worst|ruining|wasting|danger|quit|fail)\b",
            r"\bwhy (?:you|most people) (?:fail|lose|suck)\b",
            r"\bnever (?:make this mistake|do this|waste|ruin|give up)\b",
        ]
    },
    "CURIOSITY_GAP": {
        "description": "Leaves critical context unsaid to compel the viewer to watch to find out.",
        "patterns": [
            r"\b(?:nobody talks about|the real reason|secret reason|truth about|what happens when|weird reason|secret|hidden)\b",
            r"\bif you know, you know\b"
        ]
    },
    "BOLD_CLAIM": {
        "description": "Makes an extreme, contrarian, or massive quantifiable statement.",
        "patterns": [
            r"\b(?:guaranteed|in 24 hours|in 30 days|made \$\d+|\d+x faster|best in the world)\b",
            r"\bthis will change everything\b"
        ]
    },
    "PATTERN_INTERRUPT": {
        "description": "Uses unexpected phrasing, abrupt contradiction, or visceral exclamation.",
        "patterns": [
            r"\b(?:wait|hold on|listen to me|shut up|forget everything|throw away)\b",
            r"^[\w\s]{1,10}!"
        ]
    },
    "DIRECT_PROMISE": {
        "description": "Offers immediate utility, clear tutorial payoff, or step-by-step resolution.",
        "patterns": [
            r"\b(?:in this video|how to|i will show you|step by step|tutorial|by the end)\b",
            r"\bhere is how\b"
        ]
    },
    "STORY_ANECDOTE": {
        "description": "Opens in media res with personal narrative or dramatic storytelling.",
        "patterns": [
            r"\b(?:yesterday|last week|a year ago|i was broke|when i started|so i decided)\b"
        ]
    }
}


def deconstruct_hook(hook_text: str, intro_text: str = "") -> Dict[str, Any]:
    """Analyze opening text segment and determine primary hook framework archetype.

    Args:
        hook_text: Verbal transcript of the first 0-7 seconds.
        intro_text: Verbal transcript of the first 30 seconds (optional context).

    Returns:
        Dict detailing detected archetypes, primary classification, matched patterns,
        word count, and pacing indicators.
    """
    clean_hook = hook_text.strip()
    target_text = clean_hook if len(clean_hook) > 10 else intro_text.strip()

    detected_archetypes: List[Dict[str, Any]] = []

    for archetype, info in HOOK_FRAMEWORKS.items():
        matches = []
        for pattern in info["patterns"]:
            found = re.findall(pattern, target_text, re.IGNORECASE)
            if found:
                matches.extend(found)

        if matches:
            unique_matches = list(set(matches))
            # Weight multi-word matches more heavily than single word triggers
            weight = sum(len(m.split()) for m in unique_matches)
            confidence = min(1.0, 0.4 + (0.2 * weight))
            detected_archetypes.append({
                "archetype": archetype,
                "matches": unique_matches,
                "weight": weight,
                "confidence": confidence,
                "description": info["description"]
            })

    # Sort detected by weight and confidence
    detected_archetypes.sort(key=lambda x: (x["weight"], x["confidence"]), reverse=True)

    if detected_archetypes:
        primary = detected_archetypes[0]["archetype"]
        confidence = detected_archetypes[0]["confidence"]
    else:
        primary = "UNCONVENTIONAL_OR_CONVERSATIONAL"
        confidence = 0.5

    word_count = len(clean_hook.split())
    # Standard speaking rate is ~2.5 - 3 words per second (12-18 words in 5 seconds)
    pacing = "FAST" if word_count > 18 else ("SLOW" if word_count < 10 else "BALANCED")

    return {
        "hook_text": clean_hook,
        "word_count_5s": word_count,
        "estimated_pacing": pacing,
        "primary_framework": primary,
        "confidence": confidence,
        "all_detected_frameworks": detected_archetypes,
        "hook_summary": f"Classified as '{primary}' with {pacing.lower()} delivery ({word_count} words in opening)."
    }
