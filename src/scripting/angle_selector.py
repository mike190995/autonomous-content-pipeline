"""
Narrative Angle Selector Engine (Phase 2).
Selects the optimal video presentation format based on topic properties,
audience friction points, and creator goals.

Formats Supported:
- TALKING_HEAD ("Yap" Style): High authority, opinionated breakdowns, raw advisory.
- VISUAL_ESSAY: B-roll heavy, fast cuts, overlay graphics, VO-driven deep dive.
- STEP_BY_STEP_TUTORIAL: Structured walkthrough, kinetic text, numbered checklists.
- CASE_STUDY: Story-driven contrast (Failure vs. Success).
"""

from typing import Any, Dict, List, Optional


ANGLE_PROFILES = {
    "TALKING_HEAD": {
        "label": "Talking Head / Direct Authority ('Yap' Style)",
        "best_for": "Opinionated hot-takes, debunking myths, unfiltered advice, brand connection.",
        "target_pacing_wpm": 160,
        "primary_visual": "Creator on camera with punch-in jump cuts and kinetic text overlays.",
        "broll_ratio": "20% B-roll, 80% A-roll dialogue",
        "recommended_duration_sec": 45,
    },
    "VISUAL_ESSAY": {
        "label": "Visual Essay / Cinematic Deep Dive",
        "best_for": "Complex technical breakdowns, high-concept explainers, macro industry analysis.",
        "target_pacing_wpm": 140,
        "primary_visual": "High-density B-roll sequences, dynamic charts, motion graphics overlays.",
        "broll_ratio": "75% B-roll & graphics, 25% A-roll anchor",
        "recommended_duration_sec": 60,
    },
    "STEP_BY_STEP_TUTORIAL": {
        "label": "Step-by-Step Tutorial / Implementation Blueprint",
        "best_for": "Practical how-tos, calculator walkthroughs, setup guides, zero-dollar blueprints.",
        "target_pacing_wpm": 150,
        "primary_visual": "Screen captures, kinetic numbered steps, UI highlights, bulleted lists.",
        "broll_ratio": "50% Screen recording / graphics, 50% A-roll / voiceover",
        "recommended_duration_sec": 60,
    },
    "CASE_STUDY": {
        "label": "Case Study / Contrast Blueprint (Failure vs. Success)",
        "best_for": "Real customer stories, disaster post-mortems, before-and-after transformations.",
        "target_pacing_wpm": 145,
        "primary_visual": "Archival footage, real site photos, financial invoice comparisons, dramatic pacing.",
        "broll_ratio": "60% Evidence/photos/B-roll, 40% Narrator framing",
        "recommended_duration_sec": 55,
    },
}


def select_content_angle(
    topic: str,
    target_duration_sec: int = 60,
    friction_keywords: Optional[List[str]] = None,
    preferred_angle: Optional[str] = None
) -> Dict[str, Any]:
    """Select the optimal narrative angle format deterministically.
    
    Args:
        topic: Concept title or topic string.
        target_duration_sec: Target video length (default 60s for vertical).
        friction_keywords: Optional list of identified audience pain points.
        preferred_angle: Explicit creator override if requested.
        
    Returns:
        Structured profile with format details, rationale, and production parameters.
    """
    if preferred_angle and preferred_angle.upper() in ANGLE_PROFILES:
        selected_key = preferred_angle.upper()
        rationale = f"Creator explicitly specified preferred angle: {selected_key}"
        confidence = 1.0
        return {
            "selected_angle": selected_key,
            "confidence": confidence,
            "rationale": rationale,
            "profile": ANGLE_PROFILES[selected_key],
            "target_duration_sec": target_duration_sec,
        }

    topic_lower = topic.lower()
    friction_tokens = [f.lower() for f in (friction_keywords or [])]
    all_context = topic_lower + " " + " ".join(friction_tokens)

    # Scoring engine
    scores = {
        "TALKING_HEAD": 1.0,
        "VISUAL_ESSAY": 1.0,
        "STEP_BY_STEP_TUTORIAL": 1.0,
        "CASE_STUDY": 1.0,
    }

    # Tutorial indicators
    tutorial_signals = ["how to", "step", "guide", "setup", "build", "blueprint", "for $0", "diy", "calculate", "mistakes"]
    if any(sig in all_context for sig in tutorial_signals):
        scores["STEP_BY_STEP_TUTORIAL"] += 3.0

    # Talking Head / Opinion indicators
    talking_signals = ["truth", "unfiltered", "stop buying", "don't make", "scam", "honest", "my opinion", "brutal", "why i"]
    if any(sig in all_context for sig in talking_signals):
        scores["TALKING_HEAD"] += 3.5

    # Case Study indicators
    case_signals = ["what happened", "failed", "disaster", "story", "installed", "customer", "before and after", "collapse"]
    if any(sig in all_context for sig in case_signals):
        scores["CASE_STUDY"] += 3.0

    # Visual Essay indicators
    essay_signals = ["breakthrough", "future of", "technology", "physics", "chemistry", "market", "revolution", "solar panel that"]
    if any(sig in all_context for sig in essay_signals):
        scores["VISUAL_ESSAY"] += 3.2

    best_angle = max(scores, key=lambda k: scores[k])
    total_score = sum(scores.values())
    confidence = round(scores[best_angle] / total_score, 2)

    return {
        "selected_angle": best_angle,
        "confidence": confidence,
        "rationale": f"Selected {best_angle} based on semantic context cues matching {ANGLE_PROFILES[best_angle]['best_for']}",
        "profile": ANGLE_PROFILES[best_angle],
        "target_duration_sec": target_duration_sec,
    }
