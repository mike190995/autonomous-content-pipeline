"""
Production Script & Visual Transformation Shot List Builder (Phase 2).
Generates complete, word-for-word, human-cadence Production Scripts (replacing legacy
"skeletal" improvisation outlines) tailored to 5 Scenario Voice Personas and mapped
beat-by-beat to the 8 Content OS Visual Archetypes (`A1`–`A8`).
"""

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from src.scripting.triple_hook import generate_triple_hook_matrix
from src.scripting.angle_selector import select_content_angle
from src.production.creative_director import (
    CreativeDirectorAgent,
    resolve_archetype,
    sanitize_slop_text,
)


VOICE_PERSONAS: Dict[str, Dict[str, Any]] = {
    "INSIDER_SCOOP": {
        "id": "INSIDER_SCOOP",
        "name": "Insider Scoop (Behind-the-Curtain Peer Transparency)",
        "energy_pitch": "Conversational, conspiratorial, peer-to-peer honesty—like pulling a friend aside to show them how the industry actually works.",
        "cadence_rules": "Use natural contractions (here's, don't, you're), short 8-12 word clauses, and candid transitions ('Almost nobody talks about this, but...', 'Here's what actually happens behind closed doors:').",
        "best_for_angles": ["TALKING_HEAD", "CASE_STUDY"],
        "best_for_hooks": ["CURIOSITY_GAP", "NEGATIVE_FRAMING", "CONTRARIAN"],
    },
    "AUTHORITATIVE_ARCHITECT": {
        "id": "AUTHORITATIVE_ARCHITECT",
        "name": "Authoritative Architect (Calm Operator Conviction)",
        "energy_pitch": "Calm, battle-tested engineer/founder authority. Zero hype adjectives—just clear numbers, cause-and-effect, and diagnostic precision.",
        "cadence_rules": "Lead with concrete mechanisms and numbers ('Look at the bottleneck right here.', 'When you remove that middle layer, two things happen immediately.').",
        "best_for_angles": ["VISUAL_ESSAY", "STEP_BY_STEP_TUTORIAL"],
        "best_for_hooks": ["STAT_SHOCK", "BOLD_CLAIM"],
    },
    "FRIENDLY_ADVISOR": {
        "id": "FRIENDLY_ADVISOR",
        "name": "Friendly Advisor (Warm, Practical Mentor)",
        "energy_pitch": "Warm, empathetic, and practical—like sitting across a coffee table helping someone fix a frustrating problem without jargon.",
        "cadence_rules": "Validate frustration first ('If you've ever felt like you're doing everything right and still getting burned, it's not your fault.'), then walk through the fix in plain English.",
        "best_for_angles": ["STEP_BY_STEP_TUTORIAL", "TALKING_HEAD"],
        "best_for_hooks": ["RELATABLE_PAIN", "HOW_TO_FAST"],
    },
    "CONTRARIAN_CHALLENGER": {
        "id": "CONTRARIAN_CHALLENGER",
        "name": "Contrarian Challenger (High-Energy Myth-Buster)",
        "energy_pitch": "Sharp, high-conviction pattern interrupt that calls out a broken industry default and replaces it with a smarter play.",
        "cadence_rules": "Contrast the 'Old Broken Way' vs. the 'Smart Play' in punchy, rhythmic sentences ('Stop paying for X until you check Y.').",
        "best_for_angles": ["TALKING_HEAD", "VISUAL_ESSAY"],
        "best_for_hooks": ["NEGATIVE_FRAMING", "CONTRARIAN", "BOLD_CLAIM"],
    },
    "STORY_INVESTIGATOR": {
        "id": "STORY_INVESTIGATOR",
        "name": "Story Investigator (Documentary Narrative)",
        "energy_pitch": "Investigative documentary storyteller (Vox / MagnatesMedia cadence) uncovering a fascinating chain of cause and effect.",
        "cadence_rules": "Open curiosity loops ('At first glance, that looks harmless. Until you trace where the money actually goes.') and anchor every claim to visible evidence.",
        "best_for_angles": ["CASE_STUDY", "VISUAL_ESSAY"],
        "best_for_hooks": ["CURIOSITY_GAP", "STORY_OPEN", "STAT_SHOCK"],
    },
}


def sanitize_filename(name: str) -> str:
    """Sanitize string for filesystem paths."""
    clean = re.sub(r"[^\w\-_.]", "_", name)
    return clean[:60].strip("_")


_STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "your", "you", "are", "was",
    "were", "have", "has", "had", "into", "when", "what", "where", "which", "they",
    "them", "their", "most", "more", "just", "about", "there", "here", "look", "comes",
}


def select_vocal_stress_word(dialogue: str) -> str:
    """
    Deterministically selects the primary acoustic stress keyword from a spoken beat sentence
    so Phase 3 can lock transitions `-80ms` ahead of its Whisper onset timestamp.
    """
    tokens = [re.sub(r"[^\w']", "", w) for w in (dialogue or "").split()]
    candidates = [
        t for t in tokens
        if len(t) >= 5 and t.lower() not in _STOPWORDS and "'" not in t
    ]
    if candidates:
        # Prefer strong action/stress verbs or concrete nouns near the middle/climax of the clause
        priority_stems = ("overcharg", "bottleneck", "choke", "break", "percent", "pocket", "opposite", "architect", "blueprint", "benchmark", "comment")
        for c in candidates:
            if any(c.lower().startswith(stem) for stem in priority_stems):
                return c.lower()
        return candidates[min(len(candidates) - 1, len(candidates) // 2)].lower()
    return (tokens[0].lower() if tokens else "now")


def select_voice_persona(
    topic: str,
    angle: str = "TALKING_HEAD",
    hook_archetype: Optional[str] = None,
    preferred_persona: Optional[str] = None,
) -> Dict[str, Any]:
    """Deterministically selects the most natural human Voice Persona for the scenario."""
    if preferred_persona and preferred_persona.upper() in VOICE_PERSONAS:
        return VOICE_PERSONAS[preferred_persona.upper()]

    haystack = f"{topic} {angle} {hook_archetype or ''}".lower()
    if any(k in haystack for k in ["secret", "hidden", "scam", "nobody tells", "trap", "truth"]):
        return VOICE_PERSONAS["INSIDER_SCOOP"]
    if any(k in haystack for k in ["how to", "step by step", "guide", "help", "fix", "beginner"]):
        return VOICE_PERSONAS["FRIENDLY_ADVISOR"]
    if any(k in haystack for k in ["stop", "never", "mistake", "wrong", "myth"]):
        return VOICE_PERSONAS["CONTRARIAN_CHALLENGER"]
    if any(k in haystack for k in ["history", "happened", "failed", "case study", "investigation", "bill"]):
        return VOICE_PERSONAS["STORY_INVESTIGATOR"]

    for persona in VOICE_PERSONAS.values():
        if angle in persona["best_for_angles"]:
            return persona
    return VOICE_PERSONAS["AUTHORITATIVE_ARCHITECT"]


def _craft_persona_beats(
    topic: str,
    persona_id: str,
    q1: str,
    q2: str,
) -> List[Dict[str, str]]:
    """Generates word-for-word human spoken dialogue lines tailored to the selected Voice Persona."""
    clean_topic = sanitize_slop_text(topic)
    clean_q1 = sanitize_slop_text(q1).rstrip("?")
    clean_q2 = sanitize_slop_text(q2).rstrip("?")

    if persona_id == "INSIDER_SCOOP":
        b1_spoken = (
            f"Almost nobody in the industry admits this out loud, but when it comes to {clean_topic}, "
            f"most people get tripped up by one thing: {clean_q1.lower()}."
        )
        b2_spoken = (
            f"Here's what actually happens behind closed doors. You think you're buying capacity on paper, "
            f"but {clean_q2.lower()} quietly eats away thirty to forty percent of your real-world output."
        )
        b3_spoken = (
            f"If you want to protect your pocket, flip the sequence. Lock in your baseline load first, "
            f"size for the worst-case peak, and never pay for oversized hardware you don't actually use."
        )
    elif persona_id == "FRIENDLY_ADVISOR":
        b1_spoken = (
            f"If you've been looking at {clean_topic} and feeling overwhelmed by conflicting advice, "
            f"take a breath—it's actually much simpler when you focus on {clean_q1.lower()}."
        )
        b2_spoken = (
            f"Think about it like this: most setups struggle because they ignore {clean_q2.lower()}. "
            f"Once that bottleneck hits, even expensive equipment starts working against you."
        )
        b3_spoken = (
            f"If I were sitting across from you setting this up today, I'd start with a clean three-step check: "
            f"measure your real daily draw, buffer for heat and surge, and keep the layout simple."
        )
    elif persona_id == "CONTRARIAN_CHALLENGER":
        b1_spoken = (
            f"Everyone tells you to just throw more money at {clean_topic}. "
            f"That's backwards—and it completely ignores {clean_q1.lower()}."
        )
        b2_spoken = (
            f"Look at what happens in the real world: the moment {clean_q2.lower()} kicks in, "
            f"the standard setup chokes and you're left paying twice for the same result."
        )
        b3_spoken = (
            f"Do the exact opposite instead. Strip out the bloated middle steps, wire the system around "
            f"your true peak load, and watch your efficiency jump from day one."
        )
    elif persona_id == "STORY_INVESTIGATOR":
        b1_spoken = (
            f"At first glance, {clean_topic} looks straightforward on a spec sheet. "
            f"Until you ask the question nobody wants to answer: {clean_q1}?"
        )
        b2_spoken = (
            f"When we traced the actual numbers on the ground, a clear pattern jumped off the page—{clean_q2.lower()} "
            f"was the exact point where the math broke down."
        )
        b3_spoken = (
            f"The setups that actually survive and pay for themselves all share one blueprint: "
            f"they engineer around that failure point before spending a single dollar."
        )
    else:  # AUTHORITATIVE_ARCHITECT
        b1_spoken = (
            f"Look at how {clean_topic} actually performs under load. "
            f"The first variable you have to account for is {clean_q1.lower()}."
        )
        b2_spoken = (
            f"Here is the trade-off on the numbers: if you don't engineer for {clean_q2.lower()}, "
            f"your efficiency drops sharply right when you need the system most."
        )
        b3_spoken = (
            f"The fix is architectural. Balance your primary capacity against real environmental stress, "
            f"verify the load curve upfront, and the system runs cleanly for years."
        )

    return [
        {"spoken_dialogue": b1_spoken, "focus_concept": clean_q1},
        {"spoken_dialogue": b2_spoken, "focus_concept": clean_q2},
        {"spoken_dialogue": b3_spoken, "focus_concept": f"The 3-step blueprint for {clean_topic}"},
    ]


def generate_core_body_points(
    topic: str,
    angle: str,
    friction_points: Optional[List[Dict[str, Any]]] = None,
    audience_questions: Optional[List[str]] = None,
    voice_persona: str = "INSIDER_SCOOP",
    content_archetype: str = "A1_UI_SYSTEM_ILLUSTRATOR",
    portfolio_role: str = "GIVE",
    core_value_prop: Optional[str] = None,
    aligned_offer: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Generates 3 complete, word-for-word human dialogue beats paired with
    explicit 8-Archetype Visual Transformations (`State A -> Action -> State B`) and Camera Moves.
    Threads Chris Do's 9-1-1 role (GIVE / SHOW / ASK) and Core Value Proposition into Beat 3.
    """
    q_list = audience_questions or []
    f_list = friction_points or []

    q1 = q_list[0] if len(q_list) > 0 else (
        f_list[0].get("theme") if f_list else f"Why standard {topic} setups underperform"
    )
    q2 = q_list[1] if len(q_list) > 1 else (
        f_list[1].get("theme") if len(f_list) > 1 else "The hidden bottleneck that drains efficiency"
    )

    arch = resolve_archetype(content_archetype)
    short_code = arch["short_code"]
    persona_beats = _craft_persona_beats(topic, voice_persona, str(q1), str(q2))

    role_norm = (portfolio_role or "GIVE").upper().strip()
    clean_topic = sanitize_slop_text(topic)
    val_prop_text = sanitize_slop_text(core_value_prop) if core_value_prop else f"mastering {clean_topic} without wasted overhead"

    if role_norm == "SHOW":
        beat3_headline = "The *live* benchmark proof"
        beat3_dialogue = (
            f"Look at the side-by-side numbers when we apply this exact architecture to {clean_topic}. "
            f"That's how we deliver on {val_prop_text} in production without touching brittle workarounds."
        )
        beat3_state_b = f"Verified Before vs. After benchmark validating: {val_prop_text[:48]}"
    elif role_norm == "ASK" and aligned_offer:
        offer_name = sanitize_slop_text(aligned_offer.get("offer_name", "Master Campaign Harness"))
        deliverable = sanitize_slop_text(aligned_offer.get("deliverable", val_prop_text))
        beat3_headline = f"Inside the *{offer_name[:22]}*"
        beat3_dialogue = (
            f"Instead of wiring all of this from scratch, we packaged the entire {offer_name}—including "
            f"{deliverable}—so you can drop it straight into your workspace today."
        )
        beat3_state_b = f"Open architecture view of {offer_name[:38]} ready to deploy"
    else:
        beat3_headline = "The *smarter* 3-step blueprint"
        beat3_dialogue = persona_beats[2]["spoken_dialogue"]
        beat3_state_b = "Resolved high-efficiency system state locked in green/accent glow"

    is_faceless_arch = bool(arch.get("is_faceless", True))

    # Build explicit State A -> Action -> State B visual transformations + Audio-Locked Beat Choreography
    beats_spec = [
        {
            "beat_id": "01",
            "timestamp": "0:05 - 0:18",
            "archetype": short_code,
            "archetype_code": f"{short_code} ({arch['id']})",
            "voice_persona": voice_persona,
            "editorial_headline": f"The *hidden* bottleneck in {clean_topic[:28]}",
            "dialogue": persona_beats[0]["spoken_dialogue"],
            "spoken_dialogue": persona_beats[0]["spoken_dialogue"],
            "talking_point": persona_beats[0]["spoken_dialogue"],
            "vocal_stress_word": select_vocal_stress_word(persona_beats[0]["spoken_dialogue"]),
            "visuals": {
                "editorial_headline": f"The *hidden* bottleneck in {clean_topic[:28]}",
                "data_callout": None,
                "karaoke_subtitle_bar": not is_faceless_arch,
            },
            "motion_grammar": {
                "transition_in": "hard_cut",
                "camera_rig": "z_push_in_1.15x",
                "transformation": (
                    f"State A (Nominal {clean_topic[:20]} setup) -> "
                    f"Action (Toggle exposes friction) -> "
                    f"State B ({sanitize_slop_text(str(q1))[:44]})"
                ),
            },
            "visual_transformation": {
                "state_a": f"Clean stage showing standard {clean_topic[:24]} assumption at 100% nominal rating",
                "action": "Highlighter / interactive toggle exposes the real-world friction point",
                "state_b": f"Active callout locks onto: {sanitize_slop_text(str(q1))[:48]}",
            },
            "camera_move": "Virtual camera push-in 1.00x -> 1.15x onto primary friction node",
            "visual_cue": (
                f"[{short_code}] Headline: 'The *hidden* bottleneck' | "
                f"State A: Nominal setup -> Action: Toggle exposes friction -> State B: {sanitize_slop_text(str(q1))[:44]} | "
                f"Camera: Push-in 1.00x -> 1.15x"
            ),
        },
        {
            "beat_id": "02",
            "timestamp": "0:18 - 0:35",
            "archetype": short_code,
            "archetype_code": f"{short_code} ({arch['id']})",
            "voice_persona": voice_persona,
            "editorial_headline": "Where the *real* cost hides",
            "dialogue": persona_beats[1]["spoken_dialogue"],
            "spoken_dialogue": persona_beats[1]["spoken_dialogue"],
            "talking_point": persona_beats[1]["spoken_dialogue"],
            "vocal_stress_word": select_vocal_stress_word(persona_beats[1]["spoken_dialogue"]),
            "visuals": {
                "editorial_headline": "Where the *real* cost hides",
                "data_callout": "-30% to -40% Output",
                "karaoke_subtitle_bar": not is_faceless_arch,
            },
            "motion_grammar": {
                "transition_in": "seamless_pan",
                "camera_rig": "continuous_2d_pan",
                "transformation": (
                    f"State A (Baseline flow) -> Action (Stress spike triggers bottleneck) -> "
                    f"State B ({sanitize_slop_text(str(q2))[:40]})"
                ),
            },
            "visual_transformation": {
                "state_a": "Baseline flow running smoothly before stress condition hits",
                "action": "Load spike triggers bottleneck valve; efficiency meter drops",
                "state_b": f"Side-by-side Before vs. After impact of {sanitize_slop_text(str(q2))[:42]}",
            },
            "camera_move": "Smooth 2D lateral pan from Baseline node to Bottleneck impact state",
            "visual_cue": (
                f"[{short_code}] Headline: 'Where the *real* cost hides' | "
                f"State A: Baseline flow -> Action: Stress bottleneck triggers -> State B: Impact revealed | "
                f"Camera: Lateral pan Left -> Right"
            ),
        },
        {
            "beat_id": "03",
            "timestamp": "0:35 - 0:48",
            "archetype": short_code,
            "archetype_code": f"{short_code} ({arch['id']})",
            "voice_persona": voice_persona,
            "editorial_headline": beat3_headline,
            "dialogue": beat3_dialogue,
            "spoken_dialogue": beat3_dialogue,
            "talking_point": beat3_dialogue,
            "vocal_stress_word": select_vocal_stress_word(beat3_dialogue),
            "visuals": {
                "editorial_headline": beat3_headline,
                "data_callout": None,
                "karaoke_subtitle_bar": not is_faceless_arch,
            },
            "motion_grammar": {
                "transition_in": "scale_slam" if short_code in {"A1", "A4"} else "seamless_pan",
                "camera_rig": "z_pull_back_1.00x",
                "transformation": f"State A (Dimmed legacy path) -> Action (Optimized blueprint draws in) -> State B ({beat3_state_b[:38]})",
            },
            "visual_transformation": {
                "state_a": "Bottlenecked path dimmed at 30% opacity",
                "action": "Clean optimized path draws in with spring-physics checkmarks",
                "state_b": beat3_state_b,
            },
            "camera_move": "Camera pulls back 1.15x -> 1.00x to reveal the complete working architecture",
            "visual_cue": (
                f"[{short_code}] Headline: '{beat3_headline}' | "
                f"State A: Dimmed old path -> Action: Optimized path draws in -> State B: {beat3_state_b[:38]} | "
                f"Camera: Pull-back 1.15x -> 1.00x"
            ),
        },
    ]

    return beats_spec


def build_skeletal_script(
    topic: str,
    niche: str = "AI Engineering & Autonomous Workflows",
    target_duration_sec: int = 60,
    preferred_angle: Optional[str] = None,
    preferred_archetype: Optional[str] = None,
    preferred_voice_persona: Optional[str] = None,
    preferred_visual_archetype: Optional[str] = None,
    is_faceless: Optional[bool] = None,
    audience_questions: Optional[List[str]] = None,
    friction_points: Optional[List[Dict[str, Any]]] = None,
    drive_input_folder: Optional[str] = None,
    output_dir: str = "./data/output/scripts",
    portfolio_role: str = "GIVE",
    core_value_prop: Optional[str] = None,
    aligned_offer: Optional[Dict[str, Any]] = None,
    weekly_pillar_topic: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Assemble a complete, word-for-word human-cadence Production Script and
    8-Archetype Visual Transformation Shot List aligned to Chris Do's 9-1-1
    (GIVE : SHOW : ASK) framework and the locked Campaign Offer.
    """
    role_norm = (portfolio_role or "GIVE").upper().strip()
    if role_norm not in ("GIVE", "SHOW", "ASK"):
        raise ValueError(f"Invalid portfolio_role '{portfolio_role}'. Must be one of ('GIVE', 'SHOW', 'ASK').")
    if role_norm == "ASK" and not aligned_offer:
        raise ValueError(
            "ASK scripts require an explicit `aligned_offer` dict (offer_name, trigger_keyword, deliverable) "
            "from CampaignOfferAligner so random offers are never invented."
        )

    # 1. Determine Narrative Angle
    angle_data = select_content_angle(
        topic=topic,
        target_duration_sec=target_duration_sec,
        friction_keywords=[f.get("theme", "") for f in (friction_points or [])],
        preferred_angle=preferred_angle
    )
    selected_angle = angle_data["selected_angle"]
    angle_profile = angle_data["profile"]

    # 2. Generate Synchronized Triple-Hook
    first_question = audience_questions[0] if (audience_questions and len(audience_questions) > 0) else None
    hook_data = generate_triple_hook_matrix(
        topic=topic,
        archetype=preferred_archetype,
        audience_question=first_question
    )

    # 3. Select Scenario Voice Persona & Content OS Visual Archetype (A1-A8)
    persona = select_voice_persona(
        topic=topic,
        angle=selected_angle,
        hook_archetype=hook_data["archetype"],
        preferred_persona=preferred_voice_persona,
    )
    director = CreativeDirectorAgent()
    if preferred_visual_archetype:
        arch_spec = resolve_archetype(preferred_visual_archetype)
        archetype_selection = {
            "selected_archetype_id": arch_spec["id"],
            "short_code": arch_spec["short_code"],
            "archetype_name": arch_spec["name"],
            "caption_mode": arch_spec["caption_mode"],
            "stage_mode": arch_spec["stage_mode"],
            "is_faceless": arch_spec["is_faceless"],
        }
    else:
        archetype_selection = director.select_archetype_for_script(
            topic=topic,
            niche=niche,
            angle=selected_angle,
            is_faceless=is_faceless if is_faceless is not None else (selected_angle != "TALKING_HEAD"),
        )

    # 4. Generate Word-for-Word Body Beats & State A -> Action -> State B Shot List
    body_points = generate_core_body_points(
        topic=topic,
        angle=selected_angle,
        friction_points=friction_points,
        audience_questions=audience_questions,
        voice_persona=persona["id"],
        content_archetype=archetype_selection["selected_archetype_id"],
        portfolio_role=role_norm,
        core_value_prop=core_value_prop,
        aligned_offer=aligned_offer,
    )

    # 5. Role-Aligned CTA and Director Cues (Chris Do 9-1-1 Law)
    hook_verbal = sanitize_slop_text(hook_data["layers"]["verbal_hook"]["script_line"])
    hook_written = sanitize_slop_text(hook_data["layers"]["written_hook"]["overlay_text"])
    hook_visual = sanitize_slop_text(hook_data["layers"]["visual_hook"]["action_description"])

    clean_topic = sanitize_slop_text(topic)
    pillar_context = sanitize_slop_text(weekly_pillar_topic or topic)
    resolved_value_prop = sanitize_slop_text(
        core_value_prop or f"Practical, high-leverage {niche} execution"
    )

    if role_norm == "GIVE":
        # Pure value close: zero premature sales pitch or random keyword trigger
        cta_verbal = (
            f"Save this breakdown before your next {clean_topic} build, and tell me in the comments "
            f"which part of {pillar_context} is slowing your workflow down the most right now."
        )
        cta_visual = (
            f"[{archetype_selection['short_code']}] Clean final architecture summary hold with bookmark prompt "
            f"(zero gated keyword pitch; zero bottom subtitle bar on faceless reels)."
        )
        aligned_offer_header = "NONE (Pure 9-1-1 GIVE Asset — Value Continuity & Bookmark Close)"
    elif role_norm == "SHOW":
        cta_verbal = (
            f"That's the live benchmark behind {resolved_value_prop}. Follow for the full architectural walkthrough, "
            f"and drop which edge case you want us to stress-test next."
        )
        cta_visual = (
            f"[{archetype_selection['short_code']}] Final Before vs. After proof card hold bridging to the weekly deep-dive."
        )
        offer_label = (aligned_offer or {}).get("offer_name", "Campaign Architecture Proof")
        aligned_offer_header = f"SHOW Proof Bridge -> {offer_label}"
    else:
        # role_norm == "ASK" (verified aligned_offer present)
        offer_name = sanitize_slop_text(aligned_offer.get("offer_name", "Master Campaign Harness"))
        trigger_kw = sanitize_slop_text(aligned_offer.get("trigger_keyword", "GEMINI")).upper().strip()
        deliverable = sanitize_slop_text(aligned_offer.get("deliverable", resolved_value_prop))
        cta_verbal = (
            f"Want the complete {offer_name}—including {deliverable}? "
            f"Comment '{trigger_kw}' below and I'll send the direct repo and setup guide straight over."
        )
        cta_visual = (
            f"[{archetype_selection['short_code']}] Clean offer showcase stage highlighting '{offer_name}' "
            f"with bold editorial trigger callout: Comment '{trigger_kw}'."
        )
        aligned_offer_header = f"{offer_name} (Trigger Keyword: `{trigger_kw}`)"

    full_spoken_script = "\n\n".join([
        f"[0:00 - 0:05 | HOOK] \"{hook_verbal}\"",
        f"[0:05 - 0:18 | BEAT 1] \"{body_points[0]['spoken_dialogue']}\"",
        f"[0:18 - 0:35 | BEAT 2] \"{body_points[1]['spoken_dialogue']}\"",
        f"[0:35 - 0:48 | BEAT 3] \"{body_points[2]['spoken_dialogue']}\"",
        f"[0:48 - 0:60 | CTA] \"{cta_verbal}\"",
    ])

    director_cues = {
        "voice_persona": f"{persona['id']} — {persona['name']}",
        "energy_pitch": persona["energy_pitch"],
        "cadence_rules": persona["cadence_rules"],
        "visual_archetype": f"{archetype_selection['short_code']} — {archetype_selection['archetype_name']}",
        "caption_mode": archetype_selection["caption_mode"],
        "pacing_wpm": f"{angle_profile['target_pacing_wpm']} WPM (natural human cadence, zero robotic filler)",
        "lighting_framing": "Subject centered in vertical 9:16 frame (or 60/40 Split Stage). Clean negative space for top editorial headline.",
        "broll_ratio": angle_profile["broll_ratio"],
    }

    drive_folder = drive_input_folder or os.getenv("GOOGLE_DRIVE_FOLDER_ID", "local://data/input/raw_footage/")

    # 6. Format Complete Production Script Markdown Document
    script_markdown = f"""# [PRODUCTION SCRIPT] Title: {topic}
<!-- Legacy Compatibility Tag: # [SKELETAL SCRIPT] Title: {topic} -->
**Niche:** {niche} | **Angle:** {selected_angle} | **Estimated Length:** {target_duration_sec}s  
**Portfolio Role (9-1-1):** `[ {role_norm} ]` | **Weekly Pillar:** {pillar_context}  
**Core Value Proposition:** {resolved_value_prop}  
**Aligned Campaign Offer:** {aligned_offer_header}  
**Voice Persona:** {director_cues['voice_persona']}  
**Visual Archetype:** {director_cues['visual_archetype']} | **Caption Mode:** `{director_cues['caption_mode']}`  
**Google Drive Input Folder:** {drive_folder}  
**Document Status:** DRAFT  
**Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}  

---

## Full Word-for-Word Spoken Read-Through (Ready to Record / Synthesize)
{full_spoken_script}

---

## Section 1: The Triple-Hook (0:00 - 0:05)
* **Verbal Line (Word-for-Word Audio):** "{hook_verbal}"
* **On-Screen Editorial Headline (Written):** "{hook_written}"
* **Visual Transformation (`State A -> Action -> State B`):** {hook_visual}

---

## Section 2: Core Body Points & Shot List (0:05 - 0:48)
*(Complete Word-for-Word Spoken Dialogue + 8-Archetype Visual Transformation Spec)*

| Timestamp | Archetype & Editorial Headline | Spoken Word-for-Word Dialogue | Visual Transformation (`State A -> Action -> State B`) & Camera Move |
| :--- | :--- | :--- | :--- |
| **{body_points[0]['timestamp']}** | `{body_points[0]['archetype_code']}`<br>**"{body_points[0]['editorial_headline']}"** | "{body_points[0]['spoken_dialogue']}" | **State A:** {body_points[0]['visual_transformation']['state_a']}<br>**Action:** {body_points[0]['visual_transformation']['action']}<br>**State B:** {body_points[0]['visual_transformation']['state_b']}<br>**Camera:** {body_points[0]['camera_move']} |
| **{body_points[1]['timestamp']}** | `{body_points[1]['archetype_code']}`<br>**"{body_points[1]['editorial_headline']}"** | "{body_points[1]['spoken_dialogue']}" | **State A:** {body_points[1]['visual_transformation']['state_a']}<br>**Action:** {body_points[1]['visual_transformation']['action']}<br>**State B:** {body_points[1]['visual_transformation']['state_b']}<br>**Camera:** {body_points[1]['camera_move']} |
| **{body_points[2]['timestamp']}** | `{body_points[2]['archetype_code']}`<br>**"{body_points[2]['editorial_headline']}"** | "{body_points[2]['spoken_dialogue']}" | **State A:** {body_points[2]['visual_transformation']['state_a']}<br>**Action:** {body_points[2]['visual_transformation']['action']}<br>**State B:** {body_points[2]['visual_transformation']['state_b']}<br>**Camera:** {body_points[2]['camera_move']} |

---

## Section 3: Call To Action & Outro (0:48 - 0:60)
* **Verbal Line (Word-for-Word Audio):** "{cta_verbal}"
* **Visual Cue:** {cta_visual}

---

## Director's Filming Cues
* **Voice Persona:** {director_cues['voice_persona']}
* **Energy / Pitch:** {director_cues['energy_pitch']}
* **Spoken Cadence Rules:** {director_cues['cadence_rules']}
* **Visual Archetype & Stage Mode:** {director_cues['visual_archetype']} (`{archetype_selection['stage_mode']}`)
* **Pacing:** {director_cues['pacing_wpm']}
* **Lighting & Framing:** {director_cues['lighting_framing']}
* **Recommended B-Roll Balance:** {director_cues['broll_ratio']}
"""

    # 7. Save locally (both human Markdown Production Script + Audio-Locked Beats JSON)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = sanitize_filename(topic.lower())
    target_file = out_dir / f"{slug}_skeletal_script.md"
    target_file.write_text(script_markdown, encoding="utf-8")

    is_faceless_final = bool(archetype_selection.get("is_faceless", True))
    hook_beat = {
        "beat_id": "00_hook",
        "archetype": archetype_selection["short_code"],
        "voice_persona": persona["id"],
        "dialogue": hook_verbal,
        "vocal_stress_word": select_vocal_stress_word(hook_verbal),
        "visuals": {
            "editorial_headline": hook_written,
            "data_callout": None,
            "karaoke_subtitle_bar": not is_faceless_final,
        },
        "motion_grammar": {
            "transition_in": "scale_slam",
            "camera_rig": "z_push_in_1.15x",
            "transformation": hook_visual,
        },
    }
    cta_beat = {
        "beat_id": "04_cta",
        "archetype": archetype_selection["short_code"],
        "voice_persona": persona["id"],
        "dialogue": cta_verbal,
        "vocal_stress_word": select_vocal_stress_word(cta_verbal),
        "visuals": {
            "editorial_headline": sanitize_slop_text(topic[:40]),
            "data_callout": aligned_offer.get("trigger_keyword") if (role_norm == "ASK" and aligned_offer) else None,
            "karaoke_subtitle_bar": not is_faceless_final,
        },
        "motion_grammar": {
            "transition_in": "seamless_pan",
            "camera_rig": "locked_tripod",
            "transformation": cta_visual,
        },
    }
    audio_locked_beats = [hook_beat, *body_points, cta_beat]
    beats_json_file = out_dir / f"{slug}_beats.json"
    beats_json_file.write_text(json.dumps(audio_locked_beats, indent=2), encoding="utf-8")

    return {
        "status": "SUCCESS",
        "document_status": "DRAFT",
        "topic": topic,
        "niche": niche,
        "portfolio_role": role_norm,
        "core_value_prop": resolved_value_prop,
        "aligned_offer": aligned_offer,
        "cta_verbal": cta_verbal,
        "selected_angle": selected_angle,
        "voice_persona": persona["id"],
        "visual_archetype": archetype_selection["selected_archetype_id"],
        "visual_archetype_short": archetype_selection["short_code"],
        "caption_mode": archetype_selection["caption_mode"],
        "target_duration_sec": target_duration_sec,
        "local_file_path": str(target_file),
        "beats_json_path": str(beats_json_file),
        "audio_locked_beats": audio_locked_beats,
        "hook_matrix": hook_data,
        "body_points": body_points,
        "full_spoken_script": full_spoken_script,
        "director_cues": director_cues,
        "markdown_content": script_markdown,
    }


# Clean alias for callers moving away from "skeletal" naming
build_production_script = build_skeletal_script
