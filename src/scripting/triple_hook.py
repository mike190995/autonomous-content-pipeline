"""
Triple-Hook Matrix Engine (Phase 2).
Generates three synchronized, complementary hook layers:
1. Verbal Hook (Audio, 0-3.5s)
2. Written Hook (On-Screen Text, 0-5.0s)
3. Visual Hook / Interrupt (0-2.0s)
"""

from typing import Any, Dict, Optional


HOOK_ARCHETYPE_TEMPLATES = {
    "NEGATIVE_FRAMING": {
        "verbal": [
            "Stop buying {topic_keyword} before you check this fatal flaw.",
            "The biggest mistake people make with {topic_keyword} is costing them thousands.",
            "Almost everything you've been told about {topic_keyword} is dangerously outdated.",
        ],
        "written": [
            "DON'T MAKE THIS MISTAKE (⚠️ Check this first)",
            "THE HIDDEN TRAP WITH {topic_keyword_caps}",
            "WHY 90% FAIL AT THIS",
        ],
        "visual": [
            "Tight camera zoom (1.2x punch-in), desaturated red color tint on warning cue, sudden sound effect riser.",
            "Creator holds up broken component / diagnostic meter directly to camera lens, sudden macro focus.",
            "Fast whip-pan transition into an urgent split-screen comparison.",
        ],
    },
    "CURIOSITY_GAP": {
        "verbal": [
            "There's a secret reason why {topic_keyword} is quietly taking over.",
            "Engineers won't tell you the real reason {topic_keyword} works like this.",
            "This tiny change to {topic_keyword} unlocked something we didn't expect.",
        ],
        "written": [
            "THE SECRET NOBODY DISCUSSES 🤫",
            "THE 1 HIDDEN VARIABLE",
            "LOOK CLOSELY AT THIS NUMBER",
        ],
        "visual": [
            "Prop revelation: creator slowly pulls cloth/cover off hardware under intense spotlight.",
            "Rapid reverse-speed zoom with blurred background, revealing an unexpected technical schematic.",
            "Split-screen comparison: Left blurred with 'CONFIDENTIAL' stamp, Right revealed in 4K.",
        ],
    },
    "BOLD_CLAIM": {
        "verbal": [
            "This will completely replace {topic_keyword} within the next 3 years.",
            "I tested every single {topic_keyword} so you don't waste your money.",
            "This single breakthrough just made traditional {topic_keyword} obsolete.",
        ],
        "written": [
            "IT'S OFFICIALLY OBSOLETE ⚡",
            "I TESTED ALL OF THEM",
            "THE NEW BENCHMARK IS HERE",
        ],
        "visual": [
            "Dramatic side-by-side benchmark bar chart with dynamic upward fill animation and metallic whoosh SFX.",
            "High-contrast lighting, rapid jump-cut from wide shot to extreme close-up eye level.",
            "WebM transparent alpha particle burst as high-voltage metric badge slides in.",
        ],
    },
    "PATTERN_INTERRUPT": {
        "verbal": [
            "Wait, why does nobody talk about this with {topic_keyword}?",
            "Hold on—look at what happens when you push {topic_keyword} to the limit.",
            "Forget everything you know about {topic_keyword} for just 30 seconds.",
        ],
        "written": [
            "WAIT... WATCH THIS 🛑",
            "HOLD ON A SECOND",
            "PAUSE EVERYTHING",
        ],
        "visual": [
            "Sudden black-and-white frame freeze with record scratch audio effect, then immediate color pop back in.",
            "Inverted camera angle flipping 180 degrees into upright frame.",
            "Physical prop toss: creator catches multimeter or battery cell mid-air.",
        ],
    },
    "DIRECT_PROMISE": {
        "verbal": [
            "Here is the exact step-by-step method to master {topic_keyword} for $0.",
            "In the next 60 seconds, you'll know how to optimize {topic_keyword} completely.",
            "How to get maximum performance out of {topic_keyword} without hiring an expert.",
        ],
        "written": [
            "THE $0 BLUEPRINT 📋 (Save This)",
            "COMPLETE SETUP IN 60 SECONDS",
            "STEP-BY-STEP BREAKDOWN",
        ],
        "visual": [
            "Kinetic checklist sliding onto screen with animated green checkmarks and crisp click SFX.",
            "Over-the-shoulder POV shot with clean interactive tablet or diagram highlight.",
            "Screen overlay counter starting at '0:60' running down with ticking pacing indicator.",
        ],
    },
    "STORY_ANECDOTE": {
        "verbal": [
            "Three years ago, I installed my first {topic_keyword}—and it failed catastrophically.",
            "A homeowner sent me this photo of their {topic_keyword}, and I couldn't believe it.",
            "When the power grid collapsed, this was the only {topic_keyword} that stayed online.",
        ],
        "written": [
            "WHAT HAPPENED TO MY SYSTEM 📉",
            "THEY SENT ME THIS PHOTO...",
            "THE DAY THE GRID FAILED",
        ],
        "visual": [
            "Flashback color grade: vintage film grain overlay, camera camera pan across real damage or raw setup.",
            "Creator looking down at phone screen, camera angles over shoulder to reveal customer photo.",
            "Slow atmospheric dolly-in shot with ambient weather audio effects.",
        ],
    },
    "UNCONVENTIONAL_OR_CONVERSATIONAL": {
        "verbal": [
            "Let's be completely honest about what's actually happening with {topic_keyword}.",
            "Everyone thinks {topic_keyword} is ready for prime time—here's the ground reality.",
            "If you live in a tropical or island climate, normal rules for {topic_keyword} do not apply.",
        ],
        "written": [
            "THE UNFILTERED TRUTH 💬",
            "ISLAND REALITY CHECK",
            "WHAT THEY DON'T MENTION",
        ],
        "visual": [
            "Casual, direct handheld camera framing (documentary style) with natural studio or outdoor sunlight.",
            "Quick camera tap / lens tap pattern interrupt before settling into speaking framing.",
            "Split-screen showing island utility bill on left and off-grid monitor on right.",
        ],
    },
}


def generate_triple_hook_matrix(
    topic: str,
    archetype: Optional[str] = None,
    audience_question: Optional[str] = None,
    variant_index: int = 0
) -> Dict[str, Any]:
    """Generate a synchronized, multi-layered Triple-Hook Matrix for a given topic.
    
    Args:
        topic: The primary subject or video concept (e.g. 'Solar Battery Lifespan in the Caribbean').
        archetype: Hook framework archetype. If None, defaults to NEGATIVE_FRAMING.
        audience_question: Optional specific viewer question from Phase 1 to anchor the hook.
        variant_index: Index (0-2) to pick variation templates.
        
    Returns:
        Structured dictionary containing:
        - verbal_hook (0.0-3.5s)
        - written_hook (0.0-5.0s)
        - visual_hook (0.0-2.0s)
        - archetype
        - timing_specs
    """
    selected_archetype = (archetype or "NEGATIVE_FRAMING").upper()
    if selected_archetype not in HOOK_ARCHETYPE_TEMPLATES:
        selected_archetype = "NEGATIVE_FRAMING"

    templates = HOOK_ARCHETYPE_TEMPLATES[selected_archetype]
    idx = variant_index % len(templates["verbal"])

    # Clean topic keyword for insertions
    clean_keyword = topic.strip()
    if clean_keyword.lower().startswith("the "):
        clean_keyword = clean_keyword[4:]
    if len(clean_keyword) > 40:
        clean_keyword = clean_keyword[:40].strip()

    topic_caps = clean_keyword.upper()

    verbal_raw = templates["verbal"][idx].format(
        topic_keyword=clean_keyword,
        topic_keyword_caps=topic_caps
    )
    written_raw = templates["written"][idx].format(
        topic_keyword=clean_keyword,
        topic_keyword_caps=topic_caps
    )
    visual_raw = templates["visual"][idx]

    # If a specific high-priority audience question was passed, weave it into verbal context
    if audience_question and len(audience_question) > 10:
        question_cleaned = audience_question.strip().rstrip("?").strip()
        if len(question_cleaned) <= 60:
            verbal_raw = f"Viewers kept asking: '{question_cleaned}?' Here's the brutal truth."

    return {
        "archetype": selected_archetype,
        "variant_index": idx,
        "topic": topic,
        "layers": {
            "verbal_hook": {
                "target_duration": "0.0s - 3.5s",
                "medium": "Spoken Voiceover / Direct-to-Camera Audio",
                "script_line": verbal_raw,
                "pacing_guidance": "High vocal energy, immediate cadence, no introductory filler."
            },
            "written_hook": {
                "target_duration": "0.0s - 5.0s",
                "medium": "On-Screen Dynamic Text Overlay (Remotion / Motion Graphics)",
                "overlay_text": written_raw,
                "styling_rules": "Complementary styling, bold sans-serif, high contrast background container. Never mirror verbal audio verbatim."
            },
            "visual_hook": {
                "target_duration": "0.0s - 2.0s",
                "medium": "Camera Movement / Prop / Alpha WebM Overlay",
                "action_description": visual_raw,
                "interrupt_objective": "Immediate visual disruption within first 60 frames to stop scrolling."
            }
        },
        "synchronization_rule": "Verbal curiosity gap + Written complementary anchor + Visual physical disruption."
    }
