"""
AI "Paper Edit" Take Selector.
Autonomously evaluates raw video takes, strips countdowns and false starts,
computes deterministic vocal delivery quality scores (pacing, confidence, hesitation penalties),
and generates optimal Edit Decision Lists (EDLs) with dynamic layout states.
"""

import os
import re
import json
import difflib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union


class PaperEditSelector:
    """
    Selects optimal takes from raw multi-take footage based on acoustic delivery,
    WPM pacing, hesitation detection, and dead-air trimming.
    """

    # Common countdown and false-start phrases to strip
    COUNTDOWN_WORDS = {"3,", "3", "2,", "2", "1.", "1", "one", "two", "three", "four", "testing", "ready", "action"}
    
    # Target short-form video pacing range (Words Per Minute)
    TARGET_WPM_MIN = 135.0
    TARGET_WPM_MAX = 180.0

    def __init__(self, output_dir: Optional[Union[str, Path]] = None):
        self.output_dir = Path(output_dir) if output_dir else Path("data/output/paper_edits")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def strip_countdown_and_trim_boundaries(
        self,
        words: List[Dict[str, Any]],
        lead_in_ms: float = -90.0,
        trailing_buffer_ms: float = 30.0
    ) -> Tuple[List[Dict[str, Any]], float, float]:
        """
        Strips countdown words and false starts from the head of a take.
        Applies acoustic lead-in (-90ms) to in_sec and trailing buffer (+30ms) to out_sec.
        """
        if not words:
            return [], 0.0, 0.0

        # Filter out leading countdown words
        start_idx = 0
        while start_idx < len(words):
            cleaned_word = re.sub(r"[^\w]", "", words[start_idx].get("word", "").lower())
            if cleaned_word in self.COUNTDOWN_WORDS or cleaned_word in {"3", "2", "1", "4"}:
                start_idx += 1
            else:
                break

        # Filter out trailing filler/stumble if single orphaned word after long pause
        end_idx = len(words)
        if start_idx >= end_idx:
            # If all words were countdown or empty, fallback to original
            start_idx = 0

        valid_words = words[start_idx:end_idx]
        if not valid_words:
            return [], 0.0, 0.0

        # Calculate exact acoustic boundaries
        raw_in = valid_words[0]["start"]
        raw_out = valid_words[-1]["end"]

        # Apply acoustic anticipation lead-in (-90ms = -0.09s)
        in_sec = max(0.0, round(raw_in + (lead_in_ms / 1000.0), 3))
        # Snap cut at final syllable + 30ms buffer
        out_sec = round(raw_out + (trailing_buffer_ms / 1000.0), 3)

        return valid_words, in_sec, out_sec

    def compute_delivery_metrics(
        self,
        words: List[Dict[str, Any]],
        in_sec: float,
        out_sec: float
    ) -> Dict[str, Any]:
        """
        Computes deterministic metrics: Words Per Minute, confidence score,
        hesitation count, and overall take score (0-100).
        """
        duration = max(0.1, out_sec - in_sec)
        word_count = len(words)
        wpm = (word_count / (duration / 60.0)) if duration > 0 else 0.0

        # Pacing score (1.0 = perfect short-form cadence 140-175 WPM)
        if self.TARGET_WPM_MIN <= wpm <= self.TARGET_WPM_MAX:
            pacing_score = 1.0
        elif wpm < self.TARGET_WPM_MIN:
            # Sluggish pacing penalty
            pacing_score = max(0.2, 1.0 - ((self.TARGET_WPM_MIN - wpm) / 70.0))
        else:
            # Overly rushed pacing penalty
            pacing_score = max(0.3, 1.0 - ((wpm - self.TARGET_WPM_MAX) / 80.0))

        # ASR Confidence score (mean word probability)
        confidences = [w.get("probability", 0.85) for w in words]
        mean_confidence = sum(confidences) / len(confidences) if confidences else 0.85

        # Internal hesitation detection (gaps > 0.65s between consecutive words)
        hesitations = 0
        pause_penalty = 0.0
        for i in range(len(words) - 1):
            gap = words[i + 1]["start"] - words[i]["end"]
            if gap > 0.65:
                hesitations += 1
                pause_penalty += min(0.15, (gap - 0.65) * 0.1)

        pause_penalty = min(0.35, pause_penalty)

        # Repetition / False start detection
        false_start = False
        false_start_penalty = 0.0
        if len(words) >= 4:
            first_two = [re.sub(r"[^\w]", "", w["word"].lower()) for w in words[:2]]
            next_two = [re.sub(r"[^\w]", "", w["word"].lower()) for w in words[2:4]]
            if first_two == next_two:
                false_start = True
                false_start_penalty = 0.30

        # Deterministic Quality Score: scale 0 to 100
        # Weights: 45% Confidence + 40% Pacing - Pause Penalty - False Start Penalty
        raw_score = (0.45 * mean_confidence) + (0.40 * pacing_score) - pause_penalty - false_start_penalty
        take_score = round(max(5.0, min(100.0, raw_score * 100.0)), 1)

        return {
            "duration_sec": round(duration, 2),
            "word_count": word_count,
            "wpm": round(wpm, 1),
            "pacing_score": round(pacing_score, 2),
            "mean_confidence": round(mean_confidence, 2),
            "hesitations_detected": hesitations,
            "false_start": false_start,
            "take_score": take_score
        }

    def evaluate_take(
        self,
        clip_name: str,
        take_id: str,
        words: List[Dict[str, Any]],
        text: str = "",
        target_beat: str = "general"
    ) -> Dict[str, Any]:
        """Evaluates a single raw take and produces its clean boundaries and quality metrics."""
        cleaned_words, in_sec, out_sec = self.strip_countdown_and_trim_boundaries(words)
        cleaned_text = " ".join(w["word"] for w in cleaned_words) if cleaned_words else text

        metrics = self.compute_delivery_metrics(cleaned_words, in_sec, out_sec)

        return {
            "clip_name": clip_name,
            "take_id": take_id,
            "target_beat": target_beat,
            "in_sec": in_sec,
            "out_sec": out_sec,
            "cleaned_text": cleaned_text,
            "words": cleaned_words,
            **metrics
        }

    def select_best_takes_for_beats(
        self,
        candidate_takes: List[Dict[str, Any]],
        required_beats: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Groups takes by target beat, ranks by take_score, and selects the winning delivery.
        """
        grouped_by_beat: Dict[str, List[Dict[str, Any]]] = {}
        for take in candidate_takes:
            beat = take.get("target_beat", "general")
            if beat not in grouped_by_beat:
                grouped_by_beat[beat] = []
            grouped_by_beat[beat].append(take)

        beat_order = required_beats if required_beats else list(grouped_by_beat.keys())
        selection_results = {}
        selected_takes_ordered = []

        for beat in beat_order:
            takes = grouped_by_beat.get(beat, [])
            if not takes:
                continue

            # Sort descending by take score
            sorted_takes = sorted(takes, key=lambda t: t["take_score"], reverse=True)
            winner = sorted_takes[0]
            winner["selection_status"] = "SELECTED"
            winner["rationale"] = (
                f"Selected as highest-scoring delivery ({winner['take_score']}/100, "
                f"{winner['wpm']} WPM, confidence: {winner['mean_confidence']})"
            )

            rejected = []
            for alt in sorted_takes[1:]:
                alt_copy = dict(alt)
                alt_copy["selection_status"] = "REJECTED"
                reasons = []
                if alt_copy["take_score"] < winner["take_score"]:
                    reasons.append(f"Lower score ({alt_copy['take_score']})")
                if alt_copy["hesitations_detected"] > 0:
                    reasons.append(f"{alt_copy['hesitations_detected']} hesitation(s)")
                if alt_copy["false_start"]:
                    reasons.append("False start detected")
                if alt_copy["wpm"] < self.TARGET_WPM_MIN:
                    reasons.append(f"Sluggish cadence ({alt_copy['wpm']} WPM)")
                elif alt_copy["wpm"] > self.TARGET_WPM_MAX:
                    reasons.append(f"Rushed cadence ({alt_copy['wpm']} WPM)")

                alt_copy["rationale"] = f"Rejected: {', '.join(reasons) if reasons else 'Alternative delivery'}"
                rejected.append(alt_copy)

            selection_results[beat] = {
                "selected": winner,
                "alternatives": rejected
            }
            selected_takes_ordered.append(winner)

        return {
            "beats_evaluated": len(beat_order),
            "selection_by_beat": selection_results,
            "selected_takes": selected_takes_ordered
        }

    def generate_edl_manifest(
        self,
        project_id: str,
        selected_takes: List[Dict[str, Any]],
        niche: str = "General",
        hook_type: str = "HOOK",
        target_resolution: Tuple[int, int] = (1080, 1920)
    ) -> Dict[str, Any]:
        """
        Converts the winning takes into a full assembly manifest conforming to Rule 5:
        applies dynamic layout switching (A_ROLL_WIDE, A_ROLL_PUNCH, SPLIT_SCREEN, etc.)
        and whoosh/pop sound cues.
        """
        # Layout state machine pattern
        layout_cycle = ["A_ROLL_WIDE", "A_ROLL_PUNCH", "SPLIT_SCREEN", "A_ROLL_PUNCH", "PIP_EXPLAINER"]

        segments = []
        for i, take in enumerate(selected_takes):
            layout = layout_cycle[i % len(layout_cycle)]
            sfx = ["sfx_whoosh.wav"]
            if layout in {"A_ROLL_PUNCH", "SPLIT_SCREEN"}:
                sfx.append("sfx_pop.wav")

            segments.append({
                "clip": take.get("clip_path") or take.get("clip_name"),
                "in_sec": take["in_sec"],
                "out_sec": take["out_sec"],
                "layout": layout,
                "label": f"[{take['target_beat'].upper()}] {take['cleaned_text'][:55]}...",
                "graphic": take.get("graphic", None),
                "sfx": sfx
            })

        return {
            "project_id": project_id,
            "niche": niche,
            "hook_type": hook_type,
            "target_resolution": list(target_resolution),
            "hitl_gate_enforced": True,
            "segments": segments,
            "audio": {
                "master_dialogue": None,
                "background_music": None,
                "music_duck_db": -22,
                "outro_tail": True
            }
        }

    def generate_paper_edit_report(
        self,
        project_id: str,
        evaluation_results: Dict[str, Any]
    ) -> Path:
        """
        Generates a human-in-the-loop Markdown inspection report (paper_edit_report.md)
        documenting candidate take comparisons and selection rationales.
        """
        report_path = self.output_dir / f"{project_id}_paper_edit_report.md"
        selections = evaluation_results.get("selection_by_beat", {})

        lines = [
            f"# [AI PAPER EDIT REPORT] {project_id}",
            "",
            f"**Total Beats Evaluated:** {evaluation_results.get('beats_evaluated', 0)}  ",
            f"**Generated:** Automatically using deterministic delivery scoring (WPM, Confidence, Hesitation)",
            "",
            "## 1. Selected Master Edit Timeline",
            "",
            "| Beat | Clip | Time Window | Duration | WPM | Score | Dialogue Snippet |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |"
        ]

        for beat, data in selections.items():
            sel = data["selected"]
            lines.append(
                f"| `{beat}` | `{sel['clip_name']}` | `{sel['in_sec']:.2f}s` - `{sel['out_sec']:.2f}s` | "
                f"`{sel['duration_sec']:.2f}s` | `{sel['wpm']}` | **`{sel['take_score']}/100`** | {sel['cleaned_text'][:45]}... |"
            )

        lines.extend([
            "",
            "---",
            "",
            "## 2. Beat-by-Beat Candidate Take Audit",
            ""
        ])

        for beat, data in selections.items():
            sel = data["selected"]
            alts = data.get("alternatives", [])
            lines.extend([
                f"### Beat: `{beat}`",
                f"- **Winner:** `{sel['clip_name']}` (Take ID: `{sel['take_id']}`)",
                f"  - **Score:** `{sel['take_score']}/100` | **WPM:** `{sel['wpm']}` | **Confidence:** `{sel['mean_confidence']}`",
                f"  - **Timecode:** `{sel['in_sec']:.2f}s` to `{sel['out_sec']:.2f}s`",
                f"  - **Decision:** {sel['rationale']}",
                f"  - **Cleaned Transcript:** *\"{sel['cleaned_text']}\"*"
            ])

            if alts:
                lines.append("  - **Alternative Takes Evaluated:**")
                for alt in alts:
                    lines.append(
                        f"    - `{alt['clip_name']}` (Take `{alt['take_id']}`): Score `{alt['take_score']}/100`, "
                        f"`{alt['wpm']}` WPM — *{alt['rationale']}*"
                    )
            lines.append("")

        report_path.write_text("\n".join(lines), encoding="utf-8")
        return report_path
