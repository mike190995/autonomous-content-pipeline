#!/usr/bin/env python3
"""
Field Coordinator Agent ("The Field Producer") — Campaign Shoot Scheduler & Runbook Generator
==============================================================================================
Ingests an entire campaign directory (e.g., `Organic Launch Campaign/`), parses all Live Reel
Skeletal Scripts (`01_Live_Reels_Scripts/`), Mograph Explainer Scripts (`02_Mograph_Explainers_Scripts/`),
and Motion Carousel Specs (`03_Motion_Carousels_Specs/`), and generates:

1. `<Campaign_Dir>/00_FIELD_COORDINATOR_RUNBOOK.md`:
   - Scope Triage (On-Set Live Capture vs. Studio VO Capture vs. Zero-Filming Code Carousels)
   - Pre-Flight Technical, Acoustic & Framing Guardrails (loaded from `field_lessons_learned.md`)
   - Master Consolidated Prop & Set-Dressing Manifest
   - Time-Boxed 2-Hour (120-Minute) Shoot Schedule batched by Lighting, Framing & Energy Setup
   - Triaged B-Roll Master Lists (`[ON-SET PHYSICAL B-ROLL]`, `[DESK SCREEN-CAPTURE / UI]`, `[STOCK / VERTICAL ARCHIVE]`)
   - Complete Per-Video Director's Cue Cards (Word-for-Word Teleprompter Script + 3-Strike Backup
     Conversational Interview Questions + Mandatory Soundbites + Shot-by-Shot Checklists)
   - Voiceover Booth Annex for Faceless Mograph Explainers

2. `<Campaign_Dir>/04_Raw_Inputs/SHOT_CHECKLIST_TRACKER.csv`:
   - Checkable CSV manifest mapping every A-roll and B-roll beat to its setup batch and input folder.

3. Post-Shoot Retrospective Logger (`--log-retro`):
   - Appends lessons learned from completed shoots directly into
     `.agents/skills/field-coordinator/references/field_lessons_learned.md`.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[2]
LESSONS_LEARNED_PATH = (
    PROJECT_ROOT
    / ".agents"
    / "skills"
    / "field-coordinator"
    / "references"
    / "field_lessons_learned.md"
)


@dataclass
class ShotBeat:
    shot_num: str
    layout_beat: str
    timestamp: str
    spoken_dialogue: str
    visual_action: str
    mograph_cue: str
    sfx_cue: str
    capture_category: str = ""  # A_ROLL_ON_SET | ON_SET_BROLL | SCREEN_CAPTURE | STOCK_ARCHIVE
    overlay_category: str = "NONE"  # NONE | ON_SET_BROLL | SCREEN_CAPTURE | STOCK_ARCHIVE
    is_on_set_spoken: bool = True
    framing_spec: str = ""
    director_direction: str = ""
    broll_sub_notes: str = ""


@dataclass
class LiveReelScript:
    file_path: Path
    video_id: str  # e.g., "01"
    slug: str
    title: str
    client: str
    campaign: str
    category: str
    topic: str
    niche: str
    selected_angle: str
    target_duration: str
    target_duration_sec: int
    target_cadence: str
    speaking_pace_wpm: int
    funnel_stage: str
    archetype: str
    wardrobe: str
    input_dir: str
    verbal_hook: str
    written_hook: str
    visual_hook: str
    shots: List[ShotBeat] = field(default_factory=list)
    outro_dialogue: str = ""
    outro_visual: str = ""
    outro_rule: str = ""
    energy_tone: str = ""
    delivery_cadence: str = ""
    lighting_framing: str = ""
    props_required: str = ""
    setup_batch_id: str = ""
    setup_batch_name: str = ""
    allocated_minutes: int = 7
    interview_questions: List[str] = field(default_factory=list)
    mandatory_soundbites: List[str] = field(default_factory=list)
    must_hit_soundbites: List[str] = field(default_factory=list)


@dataclass
class MographScriptSummary:
    file_path: Path
    video_id: str
    title: str
    category: str
    target_duration: str
    target_duration_sec: int
    speaking_pace_wpm: int
    vo_file_target: str
    vo_output_dir: str
    verbal_hook: str
    outro_vo: str
    full_vo_lines: List[Tuple[str, str]] = field(default_factory=list)  # (timestamp, spoken_line)


# --------------------------------------------------------------------------------------
# Domain Knowledge: Conversational Interview Prompts & Soundbite Targets (Videos 01-12)
# --------------------------------------------------------------------------------------
INTERVIEW_COACHING_DB: Dict[str, Dict[str, List[str]]] = {
    "01": {
        "questions": [
            "Q1 (Hook Prompt — 0:00): \"Hold up that printed $22,500 invoice, rip it cleanly in half right on the phrase 'six weeks', and ask me why Trini business owners are still paying $20,000 for one video that takes six weeks to deliver.\"",
            "Q2 (Mechanism Prompt — 0:04-0:35): \"Tell me what happens when a traditional production house rolls in with 6 guys, 3 light stands, and a microwave-sized cinema camera—why is the sale already over by the time they finish color grading, and what should a business owner look for when auditing a quote?\"",
            "Q3 (Payoff & Close — 0:35-0:48): \"Why do social algorithms reward 10 to 12 high-velocity monthly assets over a quarterly movie trailer—and remind them to save this video before signing their next agency agreement.\"",
        ],
        "soundbites": [
            "\"Why are Trini business owners still paying twenty thousand dollars for a video that takes six weeks to deliver?\" (with clean paper rip)",
            "\"Six guys, three light stands, and a camera package the size of a microwave\"",
            "\"Five-thousand-dollar cinema cameras that look identical to a 4K phone once compressed by Instagram\"",
            "\"Ten to twelve testable assets every single month\"",
            "\"Save this video before you sign your next agency agreement, and audit your production spend today.\"",
        ],
    },
    "02": {
        "questions": [
            "Q1 (Hook Prompt — 0:00): \"Hold up that cluttered graphic flyer, flick it off-camera on the word 'sea', and tell a business owner what they're doing to their money if they're still boosting static flyers on Instagram.\"",
            "Q2 (Mechanism Prompt — 0:04-0:30): \"When you scroll the Trinidad Meta Ad Library right now, why are 70% of businesses running flat JPEG flyers with 5 fonts—and what happens to their click-through rate and cost-per-lead?\"",
            "Q3 (Payoff & Close — 0:30-0:45): \"Give me the 3 simple video elements they should test instead of a flat flyer, and tell them to share this with a fellow business owner.\"",
        ],
        "soundbites": [
            "\"If your business is still boosting static graphic flyers on Instagram, you are literally throwing your marketing dollars in the sea.\" (with card flick)",
            "\"Over seventy percent of local businesses are running flat JPEG flyers with five fonts and zero motion\"",
            "\"Your click-through rate collapses, your cost-per-lead doubles\"",
            "\"An authentic 3-second hook, real video proof of your offer in action, and clean kinetic subtitles\"",
            "\"Share this with a fellow business owner before they waste another dollar boosting flat graphics.\"",
        ],
    },
    "03": {
        "questions": [
            "Q1 (Hook Prompt — 0:00): \"Hold up that calculator and warn a CEO who's thinking of hiring a full-time videographer about the $18,000 monthly math nobody talks about.\"",
            "Q2 (Mechanism Prompt — 0:04-0:36): \"Break down the real cash bleed: $8k–$12k salary, NIS, a $25,000 camera and Mac workstation, Adobe licenses—and what happens when that solo hire burns out or leaves after four months?\"",
            "Q3 (Payoff & Close — 0:36-0:52): \"What is the monthly video break-even number where hiring in-house actually makes sense, versus buying production as an on-demand utility?\"",
        ],
        "soundbites": [
            "\"Thinking of hiring a full-time videographer for your company? Here is the eighteen thousand dollar monthly math nobody warns you about.\"",
            "\"Eight to twelve thousand dollars in baseline monthly salary\"",
            "\"Purchase a twenty-five thousand dollar camera and Mac editing station\"",
            "\"Unless your company produces thirty videos a month, an in-house hire is a capital-heavy trap\"",
            "\"Save this breakdown before you write your next job description, and run the real numbers first.\"",
        ],
    },
    "04": {
        "questions": [
            "Q1 (Hook Prompt — 0:00): \"Push your phone toward the lens showing that unread WhatsApp thread from 18 days ago, shake your head, and describe the nightmare of getting ghosted by your videographer three weeks after the shoot.\"",
            "Q2 (Mechanism Prompt — 0:04-0:36): \"Why do local freelancers collapse under manual editing backlogs—and walk me through your 3-step contract protection checklist on your fingers (1: 50/50 payment, 2: 5-day SLA with 5% daily penalty, 3: 24-hour raw cloud sync).\"",
            "Q3 (Payoff & Close — 0:36-0:42): \"Tell them to steal this 3-step checklist and save the video so they never get ghosted again.\"",
        ],
        "soundbites": [
            "\"You hired a videographer three weeks ago, shot the video, and now they’ve completely ghosted your WhatsApp messages.\"",
            "\"First, never pay 100% upfront. Structure 50% deposit and 50% upon final master delivery\"",
            "\"Second, enforce a mandatory delivery SLA with a five percent daily discount penalty\"",
            "\"Third, mandate raw file cloud sync within 24 hours of wrap\"",
            "\"Steal this 3-step checklist, and save this video so you never get ghosted by a contractor again.\"",
        ],
    },
    "05": {
        "questions": [
            "Q1 (Hook Prompt — 0:00): \"Click that metal stopwatch right on camera and make the bold promise: give our field operator 60 minutes on location, and we hand you an entire month of social content.\"",
            "Q2 (Mechanism Prompt — 0:04-0:31): \"Walk me through the 3 steps: how we script every second before arriving (25 mins A-roll), how we shoot the 35-minute B-roll blitz, and how our assembly engine slices it into 10–12 videos plus 4 carousels.\"",
            "Q3 (Payoff & Close — 0:31-0:46): \"Remind them that one focused hour of structured batching beats filming every day, and tell them to bookmark this schedule.\"",
        ],
        "soundbites": [
            "\"Give our field operator just sixty minutes on location, and we will hand you an entire month of social media content.\" (with stopwatch click)",
            "\"Step one: We script every second before we ever arrive... twenty-five minutes of crisp A-roll\"",
            "\"Step two: The next thirty-five minutes are pure dynamic B-roll\"",
            "\"Step three: Our assembly engine slices the footage, syncs acoustic subtitles, and formats four branded educational carousels\"",
            "\"Bookmark this filming schedule so you can execute your next batch day without burning out.\"",
        ],
    },
    "06": {
        "questions": [
            "Q1 (Hook Prompt — 0:00): \"Hold up the iPhone mounted on the DJI Osmo gimbal right to the lens and tell me why shooting business videos on an iPhone gets more customers than a $100,000 cinema camera.\"",
            "Q2 (Mechanism Prompt — 0:04-0:30): \"What happens when a crew shows up to a restaurant or office with 5 Pelican cases vs. why social algorithms favor native 4K 60fps Log mobile footage over glossy TV ads?\"",
            "Q3 (Payoff & Close — 0:30-0:44): \"Point to the wireless lav mic on your collar, summarize the 3-piece mobile kit, and tell viewers to drop their phone model in the comments for our video settings.\"",
        ],
        "soundbites": [
            "\"Why shooting your business videos on an iPhone will actually get you more customers than a hundred thousand dollar cinema camera.\"",
            "\"Five Pelican cases and massive lighting grids, you disrupt everything and people freeze on camera\"",
            "\"Modern flagship phones shoot 4K sixty frames per second in flat Log profiles\"",
            "\"Clip a 24-bit wireless lavalier to your collar, lock your exposure\"",
            "\"Drop your phone model in the comments below, and I will reply with our recommended video settings.\"",
        ],
    },
    "07": {
        "questions": [
            "Q1 (Hook Prompt — 0:00): \"Snap your fingers sharply at the lens and tell me what percentage of viewers are already gone if you don't hook them in the first 3 seconds.\"",
            "Q2 (Mechanism Prompt — 0:04-0:31): \"Break down the 3 synchronized layers that stop the thumb (Verbal, Written HUD, Visual interrupt), why 'Hey guys, welcome back' is banned, and why we cut the visual layout every 3 seconds.\"",
            "Q3 (Payoff & Close — 0:31-0:46): \"Close with why mastering retention mechanics makes the algorithm do the heavy lifting, and tell them to save this formula.\"",
        ],
        "soundbites": [
            "\"If you don’t hook a viewer within the first three seconds, eighty percent of your audience is already gone.\" (with finger snap)",
            "\"Three synchronized layers firing simultaneously: a verbal hook, a written HUD headline, and a visual pattern interrupt\"",
            "\"Never start with 'Hey guys, welcome back'\"",
            "\"Cut your visual layout every three seconds—punch in on the face, cut to B-roll, or show dynamic data\"",
            "\"Save this video right now, and use this exact three-layer hook formula on your next script.\"",
        ],
    },
    "08": {
        "questions": [
            "Q1 (Hook Prompt — 0:00): \"With that cocktail glass/shaker on the desk, lean in and tell a restaurant or lounge owner on Ariapita Avenue what happens to their weekend tables if they aren't posting these 3 video formats.\"",
            "Q2 (Mechanism Prompt — 0:04-0:33): \"Walk me through the 3 formats: Format 1 (The Sensory Build—5s micro-shots of sizzling skillets & cocktails), Format 2 (The Atmosphere Teaser at 9 PM peak), and Format 3 (The Chef's Signature Feature).\"",
            "Q3 (Payoff & Close — 0:33-0:48): \"Tell them to rotate these 3 videos between Wednesday and Saturday, and ask viewers to tag their favorite local restaurant or bar below.\"",
        ],
        "soundbites": [
            "\"If your restaurant or lounge on the Avenue isn’t posting these three video formats, you are leaving your weekend tables completely empty.\"",
            "\"Format one is The Sensory Build: five-second micro-shots of sizzling skillets, cheese pulls, and craft cocktails\"",
            "\"Format two is The Atmosphere Teaser: slow-mo ambient lighting, music drops, and laughing tables captured right when your room peaks at nine PM\"",
            "\"Format three is The Chef’s Feature: your head chef looking directly into the lens\"",
            "\"Tag your favorite local restaurant or bar below, and save this framework for your weekend planning.\"",
        ],
    },
    "09": {
        "questions": [
            "Q1 (Hook Prompt — 0:00): \"Hold those leather-keychain house keys and state clearly: why does a 60-second vertical property walkthrough sell homes in Trinidad twice as fast as 30 static photos?\"",
            "Q2 (Mechanism Prompt — 0:04-0:34): \"Explain how high-net-worth buyers in Westmoorings, Maraval, and San Fernando browse on mobile—and give me the 3-point walkthrough formula (1: Enter straight into main architectural highlight in 2s, 2: Call out 3 hard specs, 3: State neighborhood & price bracket).\"",
            "Q3 (Payoff & Close — 0:34-0:49): \"How fast does days-on-market drop (from 90 days down to 3 weeks), and tell viewers to send this to a realtor friend.\"",
        ],
        "soundbites": [
            "\"A sixty-second vertical property walkthrough sells homes in Trinidad twice as fast as thirty static photos ever will.\"",
            "\"High-net-worth buyers in Westmoorings, Maraval, or San Fernando aren’t downloading clunky PDF brochures\"",
            "\"First, enter straight through the front door into the main architectural highlight within two seconds\"",
            "\"Days-on-market drops from ninety days down to three weeks\"",
            "\"Send this to a realtor friend who’s still trying to sell multi-million dollar properties with flat photos.\"",
        ],
    },
    "10": {
        "questions": [
            "Q1 (Hook Prompt — 0:00): \"Drop all the hype, look warmly into the lens, and tell me the true story from three years ago: watching a traditional agency charge a small Trini business $25,000 only to deliver two videos six weeks late.\"",
            "Q2 (Mechanism Prompt — 0:04-0:37): \"How did that business missing their holiday campaign inspire you to strip away agency egos, movie cameras, and endless meetings—and automate repetitive assembly so local editors can focus on storytelling and Trini cultural nuances?\"",
            "Q3 (Payoff & Close — 0:37-0:54): \"Define what Pulse Media really is—an on-demand content utility built to give ambitious businesses an unfair advantage—and invite them to follow the page.\"",
        ],
        "soundbites": [
            "\"Three years ago, I watched a traditional agency charge a small Trini business twenty-five thousand dollars, only to deliver two videos six weeks late.\"",
            "\"The business missed their holiday campaign, the agency blamed render delays, and that business owner never trusted video marketing again\"",
            "\"What if we built a company that stripped away all the bloated agency egos, movie cameras, and endless meetings?\"",
            "\"Pulse Media isn’t a traditional marketing agency. We are an on-demand utility\"",
            "\"We're building the future of content production right here in Trinidad. Follow our page to watch the journey unfold.\"",
        ],
    },
    "11": {
        "questions": [
            "Q1 (Hook Prompt — 0:00): \"Hold up that static flyer, snap your fingers, and tell business owners directly: comment the word 'AUDIT' below and we will personally review their current ads and show where they're bleeding cash.\"",
            "Q2 (Mechanism Prompt — 0:04-0:32): \"Walk through what happens in 5 minutes (automated DM sends our Trinidad Ad Optimization Checklist + custom 2-min video diagnosis)—and if they want us to fix it, explain the $1,800 TTD Ad Creative Refresh Pack (60-min shoot, 3 variations testing Fear, Curiosity, and Proof hooks in 5 business days).\"",
            "Q3 (Payoff & Close — 0:32-0:48): \"Emphasize no 6-month contracts and a 5-day SLA guarantee, state that we only accept 4 Ad Refresh sprints per week, and tell them to comment 'AUDIT' right now.\"",
        ],
        "soundbites": [
            "\"Comment the word 'AUDIT' below, and we will personally review your current ads and show you where you're bleeding cash.\" (with finger snap)",
            "\"Trinidad Ad Optimization Checklist, followed by a custom two-minute video diagnosing your hook, layout, and offer\"",
            "\"Ad Creative Refresh Pack. For eighteen hundred dollars, our field operator conducts a sixty-minute shoot\"",
            "\"Three distinct 9:16 ad variations—testing a Fear Hook, a Curiosity Hook, and a Social Proof Hook\"",
            "\"We only accept four Ad Refresh sprints per week. Comment 'AUDIT' below to claim your spot right now.\"",
        ],
    },
    "12": {
        "questions": [
            "Q1 (Hook Prompt — 0:00): \"Look straight into the lens and call out the biggest mistake business owners make with video: spending three months trying to make one perfect masterpiece.\"",
            "Q2 (Mechanism Prompt — 0:04-0:34): \"What happens when someone spends $20,000 and rewrites a script 10 times only for the algorithm to ignore it at 340 views—versus publishing 12 high-retention videos a month to test 12 hooks and find the outlier that drives 80% of revenue?\"",
            "Q3 (Payoff & Close — 0:34-0:50): \"Deliver the three-step mantra ('Volume gives you data. Data gives you clarity. And clarity makes you completely untouchable.') and tell them to drop a rocket emoji in the comments.\"",
        ],
        "soundbites": [
            "\"The biggest mistake business owners make with video is spending three months trying to make one perfect masterpiece.\"",
            "\"Marketing is an empirical science, not an art exhibition\"",
            "\"When you publish twelve high-retention videos a month, you test twelve different hooks, angles, and offers\"",
            "\"Volume gives you data. Data gives you clarity. And clarity makes you completely untouchable in your local market.\"",
            "\"Drop a rocket emoji in the comments if you choose speed over perfection, and share this with your team.\"",
        ],
    },
}


# --------------------------------------------------------------------------------------
# Helper Functions for Parsing Scripts & Classifying Shots
# --------------------------------------------------------------------------------------
def _clean_md(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", text.strip())
    cleaned = cleaned.replace("**", "").replace("`", "")
    # Remove stray italics asterisks around phrases while preserving multiplication/bullets if any
    cleaned = re.sub(r"(?<!\w)\*+|\*+(?!\w)", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _clean_dialogue(text: str) -> str:
    cleaned = _clean_md(text)
    # Strip outer quotes if the entire string is wrapped in quotes
    if len(cleaned) >= 2 and cleaned[0] in ('"', '“', "'") and cleaned[-1] in ('"', '”', "'"):
        cleaned = cleaned[1:-1].strip()
    return cleaned


def _clean_video_title(raw_title: str) -> str:
    cleaned = _clean_md(raw_title)
    # Strip "[SKELETAL SCRIPT & SHOT LIST] Video 01: " or "[FACELESS MOGRAPH SKELETAL SCRIPT] Video 13: "
    cleaned = re.sub(r"^\[[^\]]+\]\s*", "", cleaned)
    cleaned = re.sub(r"^Video\s+\d+\s*:\s*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def _extract_header_field(content: str, label: str) -> str:
    """
    Matches either `**Label:** Value` or `* **Label:** Value` on a single line.
    """
    pattern = rf"^(?:\*\s+)?\*\*{re.escape(label)}:\*\*\s*(.+)$"
    m = re.search(pattern, content, re.MULTILINE)
    if not m:
        return ""
    val = m.group(1).strip()
    # If the line has a pipe `| **OtherLabel:**`, split on `|`
    if "|" in val:
        val = val.split("|")[0].strip()
    return _clean_md(val)


def _extract_inline_or_header_field(content: str, label: str) -> str:
    """
    Matches `**Label:** Value` anywhere in a line (e.g. after a `|`).
    """
    pattern = rf"\*\*{re.escape(label)}:\*\*\s*([^|\n]+)"
    m = re.search(pattern, content)
    return _clean_md(m.group(1)) if m else ""


def _extract_multiline_bullet(content: str, label_prefix: str) -> str:
    """
    Extracts a bullet starting with `* **<label_prefix>...:**` including any indented continuation lines
    until the next `* **` bullet or `---` or `##`.
    """
    lines = content.splitlines()
    capturing = False
    collected: List[str] = []
    for line in lines:
        stripped = line.strip()
        if not capturing:
            if stripped.startswith("* **") and label_prefix.lower() in stripped.lower():
                capturing = True
                # Get anything after `:**` on the same line
                parts = re.split(r":\*\*\s*", stripped, maxsplit=1)
                if len(parts) > 1 and parts[1].strip():
                    collected.append(parts[1].strip())
        else:
            if (
                stripped.startswith("* **")
                or stripped.startswith("---")
                or stripped.startswith("## ")
            ):
                break
            if stripped:
                collected.append(stripped)
    return _clean_md(" ".join(collected))


def _parse_duration_seconds(dur_str: str) -> int:
    m = re.search(r"(\d+)\s*Seconds", dur_str, re.IGNORECASE)
    if m:
        return int(m.group(1))
    return 45


def _parse_wpm(cadence_str: str) -> int:
    m = re.search(r"(\d+)\s*WPM", cadence_str, re.IGNORECASE)
    if m:
        return int(m.group(1))
    return 155


def _infer_wardrobe(video_id: str) -> str:
    if video_id in {"01", "02", "03", "06", "07", "12"}:
        return "Dark matte tailored crew-neck or structured overshirt (high contrast against slate backdrop)"
    if video_id in {"04", "11"}:
        return "Crisp executive smart-casual blazer or collared polo (high-trust advisory tone)"
    if video_id in {"05", "10"}:
        return "Clean studio creative black tee / fitted pullover (authentic founder workstation look)"
    if video_id == "08":
        return "Elevated evening hospitality smart-casual (textured dark shirt under warm 3200K key)"
    if video_id == "09":
        return "Sharp modern architectural smart-casual (clean neutral tones under 5600K daylight)"
    return "Solid dark matte smart-casual top (no tight micro-stripes/moire)"


def classify_shot_beat(video_id: str, shot: ShotBeat) -> Tuple[str, str, str]:
    """
    Classifies a shot row into `(capture_category, overlay_category, broll_sub_notes)`:
      - `capture_category`:
          * `A_ROLL_ON_SET`: Pure talking-head beats (`A_ROLL_PUNCH`, `A_ROLL_WIDE`, `OUTRO_SNAP`)
          * `ON_SET_BROLL`: Beat where a physical studio B-roll insert is also filmed on set (`Block 5`)
          * `SCREEN_CAPTURE`: Beat where a desk UI/screen recording or Remotion mograph overlay is added in post
          * `STOCK_ARCHIVE`: Beat where an external vertical stock/archive clip is overlaid in post
      - `overlay_category`:
          * `NONE` | `ON_SET_BROLL` | `SCREEN_CAPTURE` | `STOCK_ARCHIVE`
      - Note: Because every Live Reel is delivered by the speaker on set as a continuous spoken master take,
        `shot.is_on_set_spoken` is ALWAYS `True` for all beats that have `spoken_dialogue`.
    """
    lb = shot.layout_beat.upper()
    vis = shot.visual_action.lower()

    if "A_ROLL_PUNCH" in lb or "A_ROLL_WIDE" in lb or "OUTRO" in lb:
        return (
            "A_ROLL_ON_SET",
            "NONE",
            "Captured continuously during Master A-Roll Take (+ 1 clean hook insert if prop action at 0:00).",
        )

    on_set_keywords = [
        "calculator counting up",
        "camera kit and laptop on a desk",
        "stressed editor staring at timeline",
        "pulse media workstations",
        "calibrating mobile gimbals",
        "mobile operator filming with 3-axis gimbal",
        "wide shot",
        "founder taking notes",
    ]
    if any(k in vis for k in on_set_keywords):
        return (
            "ON_SET_BROLL",
            "ON_SET_BROLL",
            "Speaker delivers lines continuously in Master A-Roll take; film physical B-roll insert during Block 5 (4K 60fps).",
        )

    stock_keywords = [
        "chaotic crew",
        "c-stands",
        "bartender",
        "sizzling",
        "kitchen shots",
        "edison bulbs",
        "patrons toasting",
        "chef garnishing",
        "luxury home",
        "turning door handle",
        "kitchen island",
        "barista pouring coffee",
        "bulky tripods blocking",
        "dark empty retail store",
    ]
    if any(k in vis for k in stock_keywords):
        return (
            "STOCK_ARCHIVE",
            "STOCK_ARCHIVE",
            "Speaker delivers lines continuously in Master A-Roll take; source B-roll overlay via `visual-asset-matcher` (Envato/Archive).",
        )

    return (
        "SCREEN_CAPTURE",
        "SCREEN_CAPTURE",
        "Speaker delivers lines continuously in Master A-Roll take; capture UI/Mograph plate off-clock at desk.",
    )


def build_director_framing_and_action(
    shot: ShotBeat,
    props_required: str,
    visual_hook: str,
    lighting_framing: str,
) -> Tuple[str, str]:
    """
    Generates:
      1. `framing_spec`: Concise camera & lens badge (e.g. `Medium Shot · 24mm Main Wide Lens (1.0x -> 1.22x Punch)`).
      2. `director_direction`: Explicit, zero-fluff camera, posture, prop, and cue-word direction for the operator & talent
         (NEVER repeats the video title).
    """
    lb = shot.layout_beat.upper()
    raw_vis = _clean_md(shot.visual_action)
    prop_clean = _clean_md(props_required)

    if shot.shot_num == "01":
        framing_spec = "Medium Shot · 24mm Main Wide Lens (1.0x w/ 15% Margin for 1.22x Punch)"
        direction = (
            f"Medium chest-up shot using the main wide-angle lens (locked tripod, eye-level, 15% headroom safety margin). "
            f"Speaker looks directly into the lens with zero pre-speech breath, delivers hook lines, and executes prop action "
            f"with [{prop_clean}] held at collarbone height (above subtitle safe zone): {raw_vis}"
        )
        return framing_spec, direction

    if "OUTRO" in lb:
        framing_spec = "Medium-Close Shot · 24mm Main Wide Lens (1.18x Punch -> Snap-to-Black)"
        direction = (
            f"Medium-close shot on main wide-angle lens. Speaker looks directly into camera, delivers final CTA with decisive authority, "
            f"and freezes eye contact in pure silence for 1.0 full second after the final syllable so editor can snap abruptly to black. ({raw_vis})"
        )
        return framing_spec, direction

    if "A_ROLL_PUNCH" in lb:
        framing_spec = "Medium-Close Punch · 24mm Main Wide Lens (1.20x Digital Punch-In)"
        direction = (
            f"Medium-close shot using main wide-angle lens (framed with 15% margin for 1.20x post punch-in). "
            f"Speaker locks eyes directly with camera, leans slightly forward into the key light, and delivers lines with crisp hand gestures at chest height: {raw_vis}"
        )
        return framing_spec, direction

    if "A_ROLL_WIDE" in lb:
        framing_spec = "Medium Shot · 24mm Main Wide Lens (1.0x Baseline Framing)"
        direction = (
            f"Medium waist-up shot using the main wide-angle lens (1.0x baseline framing). "
            f"Speaker looks directly at camera with open shoulders and grounded posture while delivering lines: {raw_vis}"
        )
        return framing_spec, direction

    if "SPLIT_SCREEN" in lb:
        framing_spec = "Split-Screen Beat · Continuous Master A-Roll (Bottom 50%) + B-Roll Plate (Top 50%)"
        direction = (
            f"ON-SET A-ROLL: Keep camera rolling continuously on Medium Shot (speaker stays centered in lower half of 9:16 frame while delivering lines). "
            f"INSERT PLATE (Top 50%): {raw_vis}"
        )
        return framing_spec, direction

    if "PIP_EXPLAINER" in lb:
        framing_spec = "PiP Explainer Beat · Continuous Master A-Roll (Corner PiP) + Full-Frame Graphic/Plate"
        direction = (
            f"ON-SET A-ROLL: Keep camera rolling continuously on Medium Shot (speaker remains in corner PiP frame maintaining steady eye contact with lens). "
            f"BACKGROUND PLATE: {raw_vis}"
        )
        return framing_spec, direction

    if "FULL_BROLL_CUTAWAY" in lb:
        if shot.overlay_category == "ON_SET_BROLL":
            framing_spec = "Voiceover + On-Set 4K 60fps B-Roll Cutaway (Block 5 Gimbal/Macro)"
            direction = (
                f"ON-SET A-ROLL: Speaker reads lines continuously during Master A-Roll take for seamless vocal cadence. "
                f"ON-SET B-ROLL INSERT (Film in Block 5 @ 4K 60fps): {raw_vis}"
            )
        else:
            framing_spec = "Voiceover + Full-Frame B-Roll Cutaway (Continuous Master Vocal Track)"
            direction = (
                f"ON-SET A-ROLL: Speaker delivers lines continuously during Master A-Roll take (voice plays uninterrupted under cutaway). "
                f"POST CUTAWAY PLATE: {raw_vis}"
            )
        return framing_spec, direction

    framing_spec = f"Medium Shot · Main Wide Lens ({shot.layout_beat})"
    return framing_spec, raw_vis


def assign_setup_batch(script: LiveReelScript) -> Tuple[str, str, int]:
    """
    Assigns each Live Reel to one of the 3 Lighting & Set Batches so we never shoot 1-to-12 sequentially.
    Returns (batch_id, batch_name, allocated_minutes).
    """
    vid = script.video_id
    # Batch A1: High-Energy Executive Set — Villain / Myth-Busters & Financial Hooks (Shoot first while vocal energy is peak)
    if vid in {"01", "02", "03", "06", "07", "12"}:
        return (
            "BATCH_A1",
            "Batch A1 — High-Contrast Executive Set (High-Voltage Myth-Busters & Financial Hooks)",
            7,
        )
    # Batch A2: High-Contrast Executive Set — Freelancer SLA & Direct Conversion Funnel (`04`, `11`)
    if vid in {"04", "11"}:
        return (
            "BATCH_A2",
            "Batch A2 — High-Contrast Executive Set (Contractor Protection & 'AUDIT' Conversion Funnel)",
            7,
        )
    # Batch B: Warm Collaborative / Active Workstation Set (Live Monitors in BG: `05`, `10`)
    if vid in {"05", "10"}:
        return (
            "BATCH_B",
            "Batch B — Active Production Workstation Set (4500K Warm Key + Dual-Monitor Pipeline Depth)",
            8,
        )
    # Batch C: Sector & Atmosphere Context (Warm 3200K Hospitality `08` & 5600K Architectural Real Estate `09`)
    return (
        "BATCH_C",
        "Batch C — Sector Context Setups (3200K Warm Hospitality & 5600K High-Key Real Estate)",
        8,
    )


def parse_live_reel_script(md_path: Path) -> LiveReelScript:
    text = md_path.read_text(encoding="utf-8")
    stem = md_path.stem
    m_id = re.match(r"^(\d+)_(.+)$", stem)
    video_id = m_id.group(1) if m_id else "00"
    slug = m_id.group(2) if m_id else stem

    title_match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    raw_title = title_match.group(1) if title_match else stem
    title = _clean_video_title(raw_title)

    client = _extract_header_field(text, "Client") or "Pulse Media"
    campaign = _extract_header_field(text, "Campaign") or "Organic Launch Campaign"
    category = _extract_header_field(text, "Category") or "[ GIVE ] (Pure Value / Tactical Teardown)"
    topic = _extract_header_field(text, "Topic")
    niche = _extract_header_field(text, "Niche")
    selected_angle = _extract_header_field(text, "Selected Angle")
    target_duration = _extract_inline_or_header_field(text, "Target Duration")
    target_duration_sec = _parse_duration_seconds(target_duration)
    target_cadence = _extract_inline_or_header_field(text, "Target Cadence")
    speaking_pace_wpm = _parse_wpm(target_cadence)
    input_dir = _extract_header_field(text, "Input Footage Directory").strip("`")

    funnel_stage = "GIVE"
    if "SHOW" in category.upper():
        funnel_stage = "SHOW"
    elif "ASK" in category.upper():
        funnel_stage = "ASK"

    archetype = selected_angle.split("(")[0].strip() if selected_angle else "Talking Head + B-Roll"
    wardrobe = _infer_wardrobe(video_id)

    verbal_hook = _clean_dialogue(_extract_multiline_bullet(text, "Verbal Hook"))
    written_hook = _clean_md(_extract_multiline_bullet(text, "Written Hook"))
    visual_hook = _clean_md(_extract_multiline_bullet(text, "Visual Hook"))

    outro_dialogue = _clean_dialogue(_extract_multiline_bullet(text, "Spoken Dialogue"))
    outro_visual = _clean_md(_extract_multiline_bullet(text, "Visual Cue / End Card"))
    outro_rule = _clean_md(_extract_multiline_bullet(text, "Sensory Outro Rule"))

    energy_tone = _clean_md(_extract_multiline_bullet(text, "Energy & Vocal Tone"))
    delivery_cadence = _clean_md(_extract_multiline_bullet(text, "Target Delivery Cadence"))
    lighting_framing = _clean_md(_extract_multiline_bullet(text, "Lighting & Framing"))
    props_required = _clean_md(_extract_multiline_bullet(text, "Props Required on Set"))

    # Parse Section 2 Markdown table rows
    shots: List[ShotBeat] = []
    in_sec2 = False
    for line in text.splitlines():
        if line.strip().startswith("## Section 2:"):
            in_sec2 = True
            continue
        if in_sec2 and line.strip().startswith("## Section 3:"):
            break
        if in_sec2 and line.strip().startswith("|"):
            cols = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cols) >= 7:
                raw_num = cols[0].strip("* ")
                if raw_num.isdigit():
                    shot = ShotBeat(
                        shot_num=raw_num,
                        layout_beat=_clean_md(cols[1].strip("`* ")),
                        timestamp=_clean_md(cols[2].strip("`* ")),
                        spoken_dialogue=_clean_dialogue(cols[3]),
                        visual_action=_clean_md(cols[4]),
                        mograph_cue=_clean_md(cols[5]),
                        sfx_cue=_clean_md(cols[6]),
                    )
                    cat, overlay_cat, notes = classify_shot_beat(video_id, shot)
                    shot.capture_category = cat
                    shot.overlay_category = overlay_cat
                    shot.is_on_set_spoken = True
                    shot.broll_sub_notes = notes
                    f_spec, d_dir = build_director_framing_and_action(
                        shot, props_required, visual_hook, lighting_framing
                    )
                    shot.framing_spec = f_spec
                    shot.director_direction = d_dir
                    shots.append(shot)

    # Append Section 3 (Outro) as the final ShotBeat so 100% of spoken lines flow chronologically
    if outro_dialogue:
        next_num = f"{len(shots) + 1:02d}"
        last_end = "0:42"
        if shots:
            m_end = re.search(r"-\s*(\d+:\d+)", shots[-1].timestamp)
            if m_end:
                last_end = m_end.group(1)
        end_mm = target_duration_sec // 60
        end_ss = target_duration_sec % 60
        outro_ts = f"{last_end} - {end_mm}:{end_ss:02d}"
        outro_shot = ShotBeat(
            shot_num=next_num,
            layout_beat="A_ROLL_PUNCH_OUTRO",
            timestamp=outro_ts,
            spoken_dialogue=outro_dialogue,
            visual_action=outro_visual or "Speaker delivers final CTA directly to lens; hold 1.0s frozen silence after final word for snap-to-black.",
            mograph_cue="CTA Lower-Third + Snap-to-Black on Final Syllable",
            sfx_cue="Music Swell (+20%) -> Abrupt Cut -> 280ms/560ms Reverb Tail",
            capture_category="A_ROLL_ON_SET",
            overlay_category="NONE",
            is_on_set_spoken=True,
            broll_sub_notes="Captured at end of continuous Master A-Roll Take; hold 1.0s frozen silence after final word.",
        )
        f_spec, d_dir = build_director_framing_and_action(
            outro_shot, props_required, visual_hook, lighting_framing
        )
        outro_shot.framing_spec = f_spec
        outro_shot.director_direction = d_dir
        shots.append(outro_shot)

    script_obj = LiveReelScript(
        file_path=md_path,
        video_id=video_id,
        slug=slug,
        title=title,
        client=client,
        campaign=campaign,
        category=category,
        topic=topic,
        niche=niche,
        selected_angle=selected_angle,
        target_duration=target_duration,
        target_duration_sec=target_duration_sec,
        target_cadence=target_cadence,
        speaking_pace_wpm=speaking_pace_wpm,
        funnel_stage=funnel_stage,
        archetype=archetype,
        wardrobe=wardrobe,
        input_dir=input_dir,
        verbal_hook=verbal_hook,
        written_hook=written_hook,
        visual_hook=visual_hook,
        shots=shots,
        outro_dialogue=outro_dialogue,
        outro_visual=outro_visual,
        outro_rule=outro_rule,
        energy_tone=energy_tone,
        delivery_cadence=delivery_cadence,
        lighting_framing=lighting_framing,
        props_required=props_required,
    )

    batch_id, batch_name, mins = assign_setup_batch(script_obj)
    script_obj.setup_batch_id = batch_id
    script_obj.setup_batch_name = batch_name
    script_obj.allocated_minutes = mins

    if video_id in INTERVIEW_COACHING_DB:
        script_obj.interview_questions = INTERVIEW_COACHING_DB[video_id]["questions"]
        script_obj.mandatory_soundbites = INTERVIEW_COACHING_DB[video_id]["soundbites"]
    else:
        script_obj.interview_questions = [
            f"Q1 (Hook Prompt): \"In one punchy sentence, tell a {niche or 'client'} audience the biggest mistake they're making around '{topic}'—starting with: {verbal_hook[:65]}...\"",
            f"Q2 (Mechanism Prompt): \"Walk me through why the traditional approach fails and how our system solves '{topic}' step by step.\"",
            f"Q3 (Payoff & Close Prompt): \"Wrap it up with one clear takeaway ending on: {outro_dialogue}\"",
        ]
        script_obj.mandatory_soundbites = [
            verbal_hook,
            outro_dialogue,
        ]
    script_obj.must_hit_soundbites = list(script_obj.mandatory_soundbites)

    return script_obj


def parse_mograph_script(md_path: Path) -> MographScriptSummary:
    text = md_path.read_text(encoding="utf-8")
    stem = md_path.stem
    m_id = re.match(r"^(\d+)_(.+)$", stem)
    video_id = m_id.group(1) if m_id else "00"

    title_match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    raw_title = title_match.group(1) if title_match else stem
    title = _clean_video_title(raw_title)
    category = _extract_header_field(text, "Category") or "[ GIVE ]"
    target_duration = _extract_inline_or_header_field(text, "Target Duration")
    target_duration_sec = _parse_duration_seconds(target_duration)
    target_cadence = _extract_inline_or_header_field(text, "Target Cadence")
    speaking_pace_wpm = _parse_wpm(target_cadence)
    vo_file_target = (
        _extract_header_field(text, "Target Audio Asset").strip("`")
        or _extract_header_field(text, "Input Audio File").strip("`")
        or f"Organic Launch Campaign/04_Raw_Inputs/voiceovers/VO_Video_{video_id}/vo_video_{video_id}_master.wav"
    )
    vo_output_dir = f"Organic Launch Campaign/04_Raw_Inputs/voiceovers/VO_Video_{video_id}"
    verbal_hook = _clean_dialogue(_extract_multiline_bullet(text, "Verbal Hook"))
    outro_vo = _clean_dialogue(
        _extract_multiline_bullet(text, "Spoken Voiceover")
        or _extract_multiline_bullet(text, "Spoken Dialogue")
    )

    vo_lines: List[Tuple[str, str]] = []
    in_sec2 = False
    for line in text.splitlines():
        if line.strip().startswith("## Section 2:"):
            in_sec2 = True
            continue
        if in_sec2 and line.strip().startswith("## Section 3:"):
            break
        if in_sec2 and line.strip().startswith("|"):
            cols = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cols) >= 4 and cols[0].strip("* ").isdigit():
                vo_lines.append((_clean_md(cols[2].strip("`* ")), _clean_dialogue(cols[3])))

    if outro_vo:
        vo_lines.append(("OUTRO", outro_vo))

    return MographScriptSummary(
        file_path=md_path,
        video_id=video_id,
        title=title,
        category=category,
        target_duration=target_duration,
        target_duration_sec=target_duration_sec,
        speaking_pace_wpm=speaking_pace_wpm,
        vo_file_target=vo_file_target,
        vo_output_dir=vo_output_dir,
        verbal_hook=verbal_hook,
        outro_vo=outro_vo,
        full_vo_lines=vo_lines,
    )


# --------------------------------------------------------------------------------------
# Runbook & CSV Generation Engine
# --------------------------------------------------------------------------------------
def generate_field_runbook(
    campaign_dir: Path,
    shoot_duration_mins: int = 120,
) -> Tuple[Path, Path]:
    live_dir = campaign_dir / "01_Live_Reels_Scripts"
    mograph_dir = campaign_dir / "02_Mograph_Explainers_Scripts"
    carousel_dir = campaign_dir / "03_Motion_Carousels_Specs"

    live_scripts = [
        parse_live_reel_script(p)
        for p in sorted(live_dir.glob("*.md"))
        if p.is_file()
    ]
    mograph_scripts = [
        parse_mograph_script(p)
        for p in sorted(mograph_dir.glob("*.md"))
        if p.is_file()
    ]
    carousel_specs = []
    if carousel_dir.exists():
        carousel_named = [
            p for p in sorted(carousel_dir.glob("*.md"))
            if p.is_file() and re.match(r"^carousel_\d+_", p.name)
        ]
        carousel_specs = carousel_named if carousel_named else [
            p for p in sorted(carousel_dir.glob("*.md"))
            if p.is_file() and re.match(r"^\d+_", p.name) and not p.name.startswith("00_")
        ]

    total_spoken_sec = sum(s.target_duration_sec for s in live_scripts)
    total_spoken_min = round(total_spoken_sec / 60.0, 1)

    # Group live scripts by batch order
    batch_order = ["BATCH_A1", "BATCH_A2", "BATCH_B", "BATCH_C"]
    batches: Dict[str, List[LiveReelScript]] = {b: [] for b in batch_order}
    for s in live_scripts:
        batches.setdefault(s.setup_batch_id, []).append(s)

    # Categorize all shots across the 12 Live Reels
    all_a_roll_shots: List[Tuple[LiveReelScript, ShotBeat]] = []
    on_set_broll_shots: List[Tuple[LiveReelScript, ShotBeat]] = []
    screen_capture_shots: List[Tuple[LiveReelScript, ShotBeat]] = []
    stock_archive_shots: List[Tuple[LiveReelScript, ShotBeat]] = []

    for s in live_scripts:
        for sh in s.shots:
            if sh.capture_category == "A_ROLL_ON_SET":
                all_a_roll_shots.append((s, sh))
            elif sh.capture_category == "ON_SET_BROLL":
                on_set_broll_shots.append((s, sh))
            elif sh.capture_category == "SCREEN_CAPTURE":
                screen_capture_shots.append((s, sh))
            elif sh.capture_category == "STOCK_ARCHIVE":
                stock_archive_shots.append((s, sh))

    now_str = dt.datetime.now().strftime("%Y-%m-%d %H:%M")

    # Build Markdown Runbook
    lines: List[str] = []
    lines.append(f"# 🎬 FIELD COORDINATOR MASTER SHOOT RUNBOOK: `{campaign_dir.name}`")
    lines.append("")
    lines.append(f"* **Generated By:** Field Coordinator Agent (`field-coordinator` v1.0)")
    lines.append(f"* **Generated On:** `{now_str}`")
    lines.append(f"* **Target Shoot Window:** **{shoot_duration_mins} Minutes (2.0 Hours Strict Cap)**")
    lines.append(
        f"* **Total Campaign Volume:** {len(live_scripts) + len(mograph_scripts) + len(carousel_specs)} Assets "
        f"({len(live_scripts)} Live Talking-Head Reels | {len(mograph_scripts)} Faceless Mograph Explainers | {len(carousel_specs)} Code Motion Carousels)"
    )
    lines.append(
        f"* **Total Finished Spoken A-Roll Runtime:** `{total_spoken_sec} seconds (~{total_spoken_min} minutes)` across {len(live_scripts)} Live Reels (`{len(all_a_roll_shots) + len(on_set_broll_shots) + len(screen_capture_shots) + len(stock_archive_shots)}` total scripted shot beats)"
    )
    lines.append("")
    lines.append("---")
    lines.append("")

    # Section 1: Campaign Scope Triage
    lines.append("## 1. Executive Scope Triage (What We Shoot Today vs. Off-Clock)")
    lines.append("")
    lines.append(
        "> [!IMPORTANT]\n"
        "> **Golden Rule of the 2-Hour Shoot:** Never burn on-set lighting and talent energy capturing assets that belong at a desk or in code. All 24 campaign pieces are triaged below so your 120-minute shoot clock is 100% protected."
    )
    lines.append("")
    lines.append("| Asset Tier | Count | Script / Spec IDs | On-Set Camera Time Required? | Execution Protocol |")
    lines.append("| :--- | :---: | :--- | :---: | :--- |")
    lines.append(
        f"| **Tier 1: Live Talking-Head Reels** | **{len(live_scripts)}** | `Videos 01 – 12` | **YES (Primary Focus — ~85 mins)** | Batched into 3 Lighting Setups (`Batch A1/A2`, `Batch B`, `Batch C`) + 15-min On-Set Physical B-Roll Blitz (`{len(on_set_broll_shots)}` inserts + `{len(live_scripts)}` hook prop actions). |"
    )
    lines.append(
        f"| **Tier 2: Faceless Mograph Explainers** | **{len(mograph_scripts)}** | `Videos 13 – 18` | **NO CAMERA (Audio VO Only)** | Zero lighting/camera required. Record clean voiceovers in a quiet 15-min vocal session $\\to$ run through `studio-audio-cleanup` (`5-Stage ClearerVoice + Pedalboard`). |"
    )
    lines.append(
        f"| **Tier 3: Looping Motion Carousels** | **{len(carousel_specs)}** | `Carousels 19 – 24` | **ZERO (100% Code-Rendered)** | Generated entirely in code via `motion-carousels` (`1080x1350` Canvas2D/Remotion). Zero on-set action required. |"
    )
    lines.append("")
    lines.append("---")
    lines.append("")

    # Section 2: Pre-Flight Technical & Acoustic Guardrails (from field_lessons_learned.md)
    lines.append("## 2. Mandatory Pre-Flight Technical & Coaching Guardrails (`field_lessons_learned.md`)")
    lines.append("")
    lines.append("Complete every check below during **Block 0 (`00:00 – 00:15`)** before rolling Take 1:")
    lines.append("")
    lines.append("### A. Microphone & Acoustic Checklist (`studio-audio-cleanup` Standard)")
    lines.append("- [ ] **DJI Mic Mini Off-Axis Placement:** Clip the transmitter **6–8 inches below the chin** on the sternum/lapel (or angle 30–45° off-axis on a boom). **NEVER** hold the mic directly in front of the lips like an ice-cream cone (prevents `82–310 Hz` P-pop capsule clipping).")
    lines.append("- [ ] **Furry Windscreen (\"Deadcat\") Locked On:** Attach the furry windscreen even indoors to diffuse vocal breath gusts before they hit the diaphragm.")
    lines.append("- [ ] **Gain Staging & 32-Bit Float Backup:** Set transmitter/receiver gain to **`-6 dB` to `-9 dB`** so emphatic `0:00` hook lines peak safely between `-12 dBFS` and `-6 dBFS`. Verify internal backup recording LED is active.")
    lines.append("- [ ] **Room Silence & 5-Second Room Tone:** Turn off noisy AC blowers, mini-fridges, and ceiling fans during active takes. Record **5 seconds of pure room silence** at the start of Batch A1.")
    lines.append("")
    lines.append("### B. Camera, Optics & Framing Checklist (`media-assembly-orchestrator` Standard)")
    lines.append("- [ ] **Resolution & Frame Rate:** Set primary camera (iPhone 15/16 Pro or Cinema Mirrorless) to **4K 60fps** (or 4K 30fps for A-roll + 4K 60fps for B-roll blitz) in **Apple Log / Flat Profile**.")
    lines.append("- [ ] **Manual Exposure & White Balance Lock:** Lock White Balance strictly to the batch spec (`5600K` for Batch A, `4500K` for Batch B, `3200K` for Batch C Video 08) and **lock AE/AF** on the speaker's lead eye.")
    lines.append("- [ ] **15% Framing Safety Margin:** Leave **12–15% headroom above the hair** and side margin so post-production `1.22x` punch-ins (`A_ROLL_PUNCH`) and `0.92x` horizon-leveling crops never cut into the forehead or chin.")
    lines.append("- [ ] **Clean Lower-Third Chest Zone:** Coach the speaker to hold props and gesture at **upper-chest / collarbone height** so hands never get covered by kinetic subtitles in the bottom 25% of the frame.")
    lines.append("")
    lines.append("### C. On-Set Director Coaching Rules")
    lines.append("- [ ] **Zero Lead-In Breath at `0:00`:** Have the speaker inhale, pause for half a beat with mouth open, and attack the first word cleanly.")
    lines.append("- [ ] **The \"1.0-Second Frozen Tail\" Law (Sensory Outro Protection):** Every script snaps abruptly to pitch black on the exact final syllable. Coach the talent: *\"After you speak the final word, freeze your eyes on the lens and hold dead silence for 1.0 full second until I say 'Cut'.\"*")
    lines.append("- [ ] **The 3-Strike Teleprompter Pivot:** If the speaker stumbles 3 times on a teleprompter script, **immediately switch to Mode B (Director's Interview Questions)** on that video's cue card below.")
    lines.append("")
    lines.append("---")
    lines.append("")

    # Section 3: Master Consolidated Prop & Set-Dressing Manifest
    lines.append("## 3. Master Consolidated Prop & Set-Dressing Manifest")
    lines.append("")
    lines.append("Stage all physical items below on the **Prop Table** during `00:00 – 00:15` so zero minutes are wasted hunting for objects mid-shoot:")
    lines.append("")
    lines.append("| Check | Video ID | Batch | Prop / Set Item Required on Table | How It Is Used in the `0:00–0:04` Visual Hook |")
    lines.append("| :---: | :---: | :---: | :--- | :--- |")
    for s in live_scripts:
        lines.append(
            f"| [ ] | **Video `{s.video_id}`** | `{s.setup_batch_id}` | **{s.props_required}** | {s.visual_hook} |"
        )
    lines.append("")
    lines.append("---")
    lines.append("")

    # Section 4: Time-Boxed 120-Minute (2-Hour) Master Shoot Schedule
    lines.append("## 4. Time-Boxed 2-Hour (120-Minute) Master Shoot Schedule")
    lines.append("")
    lines.append(
        "> [!TIP]\n"
        "> **Why We Shoot in This Exact Order:** Instead of shooting Videos `01` to `12` sequentially (which requires 9 lighting/set changes), we lock the **5600K High-Contrast Executive Set** once and knock out **8 full scripts (`67%` of the campaign)** in the first 55 minutes while vocal energy is razor-sharp."
    )
    lines.append("")
    lines.append("| Time Block | Duration | Production Phase / Setup Batch | Videos Covered | Lighting & Set Configuration | Target Deliverable |")
    lines.append("| :--- | :---: | :--- | :--- | :--- | :--- |")
    lines.append(
        "| **`00:00 – 00:15`** | `15m` | **Block 0: Pre-Flight, Audio Check & Prop Table Staging** | Setup & Test | Set 5600K Key @ 45°, Cyan/Amber Rim, clip DJI Mic Mini off-axis + furry windscreen, lock 4K Log WB/Exposure, stage all 12 props. | 5s Room Tone + Test Clip verified |"
    )
    lines.append(
        "| **`00:15 – 00:55`** | `40m` | **Block 1: `BATCH_A1` — Executive Set (High-Voltage Myth-Busters)** | **`01, 02, 03, 06, 07, 12`** (6 Reels) | High-Contrast Executive Studio (`5600K` Key, dark slate backdrop, subtle rim light). ~6.5 mins per script (2–3 full A-roll takes + 1 prop hook safety insert). | 6 Master A-Roll Reels + Prop Hook Inserts |"
    )
    lines.append(
        "| **`00:55 – 01:10`** | `15m` | **Block 2: `BATCH_A2` — Executive Set (SLA Proof & 'AUDIT' Funnel)** | **`04, 11`** (2 Reels) | Keep exact same `5600K` Executive lighting; shift tone from industry teardown to operational reassurance (`V04`) and high-conviction offer (`V11`). | 2 Conversion / Funnel Reels |"
    )
    lines.append(
        "| **`01:10 – 01:25`** | `15m` | **Block 3: `BATCH_B` — Active Workstation & Origin Story Set** | **`05, 10`** (2 Reels) | Rotate camera 35° to reveal active workstation/laptop timeline in background; warm key light to `4500K–5000K` (`V05` high-velocity batching + `V10` sincere founder story). | 2 System & Founder `[SHOW]` Reels |"
    )
    lines.append(
        "| **`01:25 – 01:40`** | `15m` | **Block 4: `BATCH_C` — Sector Spotlights (Hospitality & Real Estate)** | **`08, 09`** (2 Reels) | `V08`: Dial key/practical to warm `3200K` tungsten + cocktail shaker. `V09`: High-key `5600K` clean architectural background + leather house keys. | 2 Industry Vertical Spotlight Reels |"
    )
    lines.append(
        f"| **`01:40 – 01:55`** | `15m` | **Block 5: Dedicated On-Set Physical B-Roll Blitz (`4K 60fps`)** | All On-Set B-Roll (`{len(on_set_broll_shots)}` Cuts + Prop Closeups) | Switch camera to handheld gimbal / macro insert mode (`4K 60fps`). Rapid-fire capture of all physical prop & workstation actions listed in Section 5A. | All On-Set Physical B-Roll Clips |"
    )
    lines.append(
        "| **`01:55 – 02:00`** | `05m` | **Block 6: Safety Pickups, Hook Double-Taps & Card Offload** | Wild-Lines / Audit | Re-shoot any stumbled hook (`0:00–0:04`), verify SSD/SD offload to `04_Raw_Inputs/live_reels/`. *(Record Mograph VOs `13–18` in quiet desk session).* | 100% Verified Raw Footage Card |"
    )
    lines.append("")
    lines.append("---")
    lines.append("")

    # Section 5: Triaged B-Roll Master Lists
    lines.append("## 5. Triaged B-Roll Master Manifest (On-Set vs. Desk Screen-Capture vs. Stock)")
    lines.append("")
    lines.append(
        "Every non-A-roll visual beat (`SPLIT_SCREEN`, `PIP_EXPLAINER`, `FULL_BROLL_CUTAWAY`) across all 12 scripts has been separated below so you **only shoot physical studio actions during Block 5 (`01:40 – 01:55`)**."
    )
    lines.append("")
    lines.append(
        "> [!NOTE]\n"
        "> **Continuous A-Roll Rule for `SPLIT_SCREEN` & `PIP_EXPLAINER`:** Because the speaker appears in the bottom 50% (`SPLIT_SCREEN`) or corner circle (`PIP_EXPLAINER`) while speaking those lines, **always record the entire 45–54s script continuously as one unbroken A-Roll master take first**, then overlay the B-roll/screen-capture plates below in post-production."
    )
    lines.append("")

    lines.append(f"### 5A. `[ON-SET PHYSICAL B-ROLL]` — Capture During Block 5 (`{len(on_set_broll_shots)}` Cutaways + 12 Prop Hook Inserts)")
    lines.append("*Film these in **4K 60fps** during the 15-minute B-Roll Blitz (no microphone needed—pure visual inserts):*")
    lines.append("")
    lines.append("| Check | Video ID | Shot # | Layout Beat | Timestamp | Physical Action to Film on Set | Target Folder |")
    lines.append("| :---: | :---: | :---: | :---: | :---: | :--- | :--- |")
    for s, sh in on_set_broll_shots:
        lines.append(
            f"| [ ] | **Video `{s.video_id}`** | Shot `{sh.shot_num}` | `{sh.layout_beat}` | `{sh.timestamp}` | {sh.visual_action} | `{s.input_dir}` |"
        )
    # Also list the 6 high-impact close-up prop action inserts
    lines.append(
        "| [ ] | **Video `01`** | `Hook Insert` | `MACRO_INSERT` | `0:00 - 0:04` | Tight 60fps close-up of hands ripping the printed `$22,500.00 TTD` invoice cleanly in half toward lens. | `Google Drive/Pulse Media/Raw_Captures/Shoot_01/Video_01/` |"
    )
    lines.append(
        "| [ ] | **Video `02`** | `Hook Insert` | `MACRO_INSERT` | `0:00 - 0:04` | Tight 60fps close-up of hand flicking the cluttered cardstock flyer off the desk. | `Google Drive/Pulse Media/Raw_Captures/Shoot_01/Video_02/` |"
    )
    lines.append(
        "| [ ] | **Video `04`** | `Hook Insert` | `MACRO_INSERT` | `0:00 - 0:04` | Over-the-shoulder macro shot of smartphone screen showing WhatsApp thread with 5 unanswered voice notes & blue ticks. | `Google Drive/Pulse Media/Raw_Captures/Shoot_01/Video_04/` |"
    )
    lines.append(
        "| [ ] | **Video `05`** | `Hook Insert` | `MACRO_INSERT` | `0:00 - 0:04` | Macro close-up of thumb clicking metal digital stopwatch start button. | `Google Drive/Pulse Media/Raw_Captures/Shoot_01/Video_05/` |"
    )
    lines.append("")

    lines.append(f"### 5B. `[DESK SCREEN-CAPTURE / UI / MOGRAPH PLATE]` — Capture Off-Clock (`{len(screen_capture_shots)}` Shots)")
    lines.append("*Do **NOT** film these during the 2-hour studio shoot. Capture via screen recorder or generate programmatically via Remotion before/after the shoot:*")
    lines.append("")
    lines.append("| Check | Video ID | Shot # | Layout Beat | Timestamp | Screen / UI / Mograph Plate to Capture Off-Clock | Target Folder |")
    lines.append("| :---: | :---: | :---: | :---: | :---: | :--- | :--- |")
    for s, sh in screen_capture_shots:
        lines.append(
            f"| [ ] | **Video `{s.video_id}`** | Shot `{sh.shot_num}` | `{sh.layout_beat}` | `{sh.timestamp}` | {sh.visual_action} | `{s.input_dir}` |"
        )
    lines.append("")

    lines.append(f"### 5C. `[STOCK / VERTICAL ARCHIVE B-ROLL]` — Source via `visual-asset-matcher` (`{len(stock_archive_shots)}` Shots)")
    lines.append("*Licensed via Envato Elements or pulled from client vertical archive—zero studio time required:*")
    lines.append("")
    lines.append("| Check | Video ID | Shot # | Layout Beat | Timestamp | External B-Roll Footage Spec | Target Folder |")
    lines.append("| :---: | :---: | :---: | :---: | :---: | :--- | :--- |")
    for s, sh in stock_archive_shots:
        lines.append(
            f"| [ ] | **Video `{s.video_id}`** | Shot `{sh.shot_num}` | `{sh.layout_beat}` | `{sh.timestamp}` | {sh.visual_action} | `{s.input_dir}` |"
        )
    lines.append("")
    lines.append("---")
    lines.append("")

    # Section 6: Complete Per-Video Director's Cue Cards (Grouped by Production Batch)
    lines.append("## 6. On-Set Director's Cue Cards (Batched in Exact Shooting Order)")
    lines.append("")
    lines.append(
        "Each cue card below contains **Mode A (Word-for-Word Teleprompter Script)** and **Mode B (Conversational Interview Questions + Mandatory Soundbite Targets)** if the speaker feels stiff reading the prompter."
    )
    lines.append("")

    for b_id in batch_order:
        b_scripts = batches.get(b_id, [])
        if not b_scripts:
            continue
        lines.append(f"### 🎥 {b_scripts[0].setup_batch_name}")
        lines.append("")
        for s in b_scripts:
            lines.append(f"#### 📌 VIDEO `{s.video_id}`: {s.title} — *{s.topic}*")
            lines.append(
                f"* **Category:** {s.category} | **Allocated Shoot Time:** `{s.allocated_minutes} Minutes` | **Finished Runtime:** `{s.target_duration}` | **Target Cadence:** `{s.target_cadence}`"
            )
            lines.append(f"* **Lighting & Framing:** {s.lighting_framing}")
            lines.append(f"* **Energy & Vocal Tone:** {s.energy_tone}")
            lines.append(f"* **Prop Required on Set at `0:00`:** **{s.props_required}**")
            lines.append(f"* **0:00–0:04 Visual Hook Action:** {s.visual_hook}")
            lines.append(f"* **Raw Footage Destination:** `{s.input_dir}`")
            lines.append("")

            # Mode A: Teleprompter Script
            lines.append("##### 📜 MODE A: Word-for-Word Teleprompter Script (Primary — Roll Continuous A-Roll)")
            lines.append("> **Director Cue:** *\"Prop in hand. Inhale, hold half-beat, zero breath noise, attack word one:\"*")
            lines.append(">")
            for sh in s.shots:
                layout_tag = f"[{sh.timestamp} | Shot {sh.shot_num} — {sh.layout_beat}]"
                lines.append(f"> **{layout_tag}** {sh.spoken_dialogue}")
                lines.append(">")
            lines.append(
                f"> **[OUTRO — HOLD 1.0s DEAD SILENCE ON FINAL WORD]** {s.outro_dialogue}  \n"
                f"> *(Sensory Outro Rule: {s.outro_rule})*"
            )
            lines.append("")

            # Mode B: Conversational Interview Prompts
            lines.append("##### 🎙️ MODE B: Conversational Interview Prompts (3-Strike Backup if Talent Freezes on Prompter)")
            lines.append("*Turn off the teleprompter, keep camera rolling in 4K, and ask these 3 prompts from right beside the lens:*")
            for idx, q in enumerate(s.interview_questions, start=1):
                lines.append(f"{idx}. {q}")
            lines.append("")
            lines.append("**Mandatory Soundbite Checklist (Do NOT call 'Moving On' until you hear these phrases):**")
            for sb in s.mandatory_soundbites:
                lines.append(f"- [ ] {sb}")
            lines.append("")

            # Shot-by-Shot Verification Table for this Video
            lines.append(f"##### ✅ Shot-by-Shot Capture Checklist (`Video {s.video_id}`)")
            lines.append("| Check | Shot # | Timestamp | Layout Beat | Capture Bucket | Visual Action & Camera Movement | Mograph / HUD Cue |")
            lines.append("| :---: | :---: | :---: | :---: | :---: | :--- | :--- |")
            for sh in s.shots:
                lines.append(
                    f"| [ ] | `{sh.shot_num}` | `{sh.timestamp}` | `{sh.layout_beat}` | **{sh.capture_category}** | {sh.visual_action} | {sh.mograph_cue} |"
                )
            lines.append("")
            lines.append("---")
            lines.append("")

    # Section 7: Voiceover Booth Annex for Faceless Mograph Explainers (Videos 13-18)
    lines.append("## 7. Studio Voiceover Annex — Faceless Mograph Explainers (`Videos 13 – 18`)")
    lines.append("")
    lines.append(
        "> [!NOTE]\n"
        "> **Zero Camera Needed:** These 6 scripts (`13`–`18`) are 100% Faceless Motion Graphics Reels. Record their audio tracks at a quiet desk using the DJI Mic Mini (6–8 inches off-axis with furry windscreen) and run each `.wav` through `python src/production/studio_audio_cleanup.py`."
    )
    lines.append("")
    for m in mograph_scripts:
        lines.append(f"### 🎧 MOGRAPH VO `{m.video_id}`: {m.title}")
        lines.append(f"* **Category:** {m.category} | **Duration:** `{m.target_duration}` | **Target Audio Asset:** `{m.vo_file_target}`")
        lines.append("* **Complete Voiceover Script Read:**")
        for ts, vo_line in m.full_vo_lines:
            lines.append(f"  - **`[{ts}]`** {vo_line}")
        lines.append("")

    # Section 8: Post-Shoot Retrospective Trigger
    lines.append("---")
    lines.append("")
    lines.append("## 8. Post-Shoot Retrospective & Continuous Improvement Loop")
    lines.append("")
    lines.append("Immediately after wrapping the 2-hour shoot, log what worked and what caused friction so the Field Coordinator permanently upgrades future runbooks:")
    lines.append("```bash")
    lines.append("python src/production/field_coordinator.py \\")
    lines.append("  --log-retro \\")
    lines.append(f"  --campaign \"{campaign_dir.name}\" \\")
    lines.append("  --worked \"<What went smoothly on set>\" \\")
    lines.append("  --hindered \"<What slowed down the shoot or caused retakes>\" \\")
    lines.append("  --rule \"<New permanent guardrail to inject into future runbooks>\"")
    lines.append("```")
    lines.append("")

    runbook_path = campaign_dir / "00_FIELD_COORDINATOR_RUNBOOK.md"
    runbook_path.write_text("\n".join(lines), encoding="utf-8")

    # Write CSV Shot Tracker
    raw_inputs_dir = campaign_dir / "04_Raw_Inputs"
    raw_inputs_dir.mkdir(parents=True, exist_ok=True)
    csv_path = raw_inputs_dir / "SHOT_CHECKLIST_TRACKER.csv"

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "Setup_Batch",
                "Video_ID",
                "Title",
                "Topic",
                "Shot_Num",
                "Timestamp",
                "Layout_Beat",
                "Capture_Mode",
                "Props_Required",
                "Visual_Action",
                "Spoken_Dialogue_Cue",
                "Target_Input_Folder",
                "Captured_Status",
            ]
        )
        for b_id in batch_order:
            for s in batches.get(b_id, []):
                for sh in s.shots:
                    writer.writerow(
                        [
                            s.setup_batch_id,
                            f"Video_{s.video_id}",
                            s.title,
                            s.topic,
                            sh.shot_num,
                            sh.timestamp,
                            sh.layout_beat,
                            sh.capture_category,
                            s.props_required,
                            sh.visual_action,
                            sh.spoken_dialogue,
                            s.input_dir,
                            "PENDING",
                        ]
                    )

    lessons_md = LESSONS_LEARNED_PATH.read_text(encoding="utf-8") if LESSONS_LEARNED_PATH.exists() else ""
    try:
        from src.production.field_coordinator_ui import (
            build_campaign_payload,
            write_frontend_artifacts,
        )
    except ImportError:
        from field_coordinator_ui import (  # type: ignore
            build_campaign_payload,
            write_frontend_artifacts,
        )

    payload = build_campaign_payload(
        campaign_dir=campaign_dir,
        shoot_duration_mins=shoot_duration_mins,
        live_scripts=live_scripts,
        mograph_scripts=mograph_scripts,
        carousel_specs=carousel_specs,
        lessons_learned_md=lessons_md,
    )
    json_path, html_path = write_frontend_artifacts(campaign_dir, payload)

    return runbook_path, csv_path, json_path, html_path, payload


def log_post_shoot_retro(
    campaign: str,
    duration: str,
    worked: str,
    hindered: str,
    rule: str,
) -> Path:
    date_str = dt.datetime.now().strftime("%Y-%m-%d")
    row = f"| `{date_str}` | `{campaign}` | {duration} | {worked} | {hindered} | {rule} |\n"
    if LESSONS_LEARNED_PATH.exists():
        existing = LESSONS_LEARNED_PATH.read_text(encoding="utf-8")
        if not existing.endswith("\n"):
            existing += "\n"
        LESSONS_LEARNED_PATH.write_text(existing + row, encoding="utf-8")
    return LESSONS_LEARNED_PATH


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Field Coordinator Agent — Campaign Shoot Scheduler, Runbook & On-Set UI Deck Generator"
    )
    parser.add_argument(
        "--campaign-dir",
        type=str,
        default="Organic Launch Campaign",
        help="Path to the campaign directory (default: 'Organic Launch Campaign')",
    )
    parser.add_argument(
        "--shoot-duration",
        type=int,
        default=120,
        help="Target physical shoot duration in minutes (default: 120)",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Launch the local On-Set Production Deck HTTP server with live CSV/MD sync",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8765,
        help="Port for the local On-Set Production Deck server (default: 8765)",
    )
    parser.add_argument(
        "--log-retro",
        action="store_true",
        help="Log a post-shoot retrospective entry into field_lessons_learned.md",
    )
    parser.add_argument("--campaign", type=str, default="Organic Launch Campaign")
    parser.add_argument("--duration", type=str, default="120 mins")
    parser.add_argument("--worked", type=str, default="")
    parser.add_argument("--hindered", type=str, default="")
    parser.add_argument("--rule", type=str, default="")

    args = parser.parse_args()

    if args.log_retro:
        updated = log_post_shoot_retro(
            campaign=args.campaign,
            duration=args.duration,
            worked=args.worked,
            hindered=args.hindered,
            rule=args.rule,
        )
        print(f"[FIELD COORDINATOR] Logged post-shoot lesson into: {updated}")
        return

    c_dir = Path(args.campaign_dir)
    if not c_dir.is_absolute():
        c_dir = PROJECT_ROOT / c_dir

    if not c_dir.exists():
        raise FileNotFoundError(f"Campaign directory not found: {c_dir}")

    runbook_path, csv_path, json_path, html_path, payload = generate_field_runbook(
        campaign_dir=c_dir,
        shoot_duration_mins=args.shoot_duration,
    )
    print(f"[FIELD COORDINATOR] Master Shoot Runbook generated: {runbook_path}")
    print(f"[FIELD COORDINATOR] Shot Checklist Tracker generated: {csv_path}")
    print(f"[FIELD COORDINATOR] Campaign JSON Payload generated: {json_path}")
    print(f"[FIELD COORDINATOR] On-Set Production & Teleprompter Web Deck generated: {html_path}")

    if args.serve:
        try:
            from src.production.field_coordinator_ui import serve_field_coordinator_deck
        except ImportError:
            from field_coordinator_ui import serve_field_coordinator_deck  # type: ignore

        serve_field_coordinator_deck(
            campaign_dir=c_dir,
            html_path=html_path,
            csv_path=csv_path,
            payload=payload,
            log_retro_fn=log_post_shoot_retro,
            port=args.port,
        )


if __name__ == "__main__":
    main()

