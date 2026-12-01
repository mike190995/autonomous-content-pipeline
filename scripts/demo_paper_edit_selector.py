"""
Demonstration runner for AI 'Paper Edit' Take Selector.
Ingests real raw footage takes from 'The $400 AC Trap',
strips countdowns and false starts, computes delivery cadence scores,
ranks candidate deliveries, and outputs an automated EDL manifest and Markdown review report.
"""

import sys
import json
from pathlib import Path

# Add project root to path
WORKSPACE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE))

from src.production.paper_edit_selector import PaperEditSelector


def main():
    print("=" * 70)
    print("AI 'PAPER EDIT' TAKE SELECTOR DEMONSTRATION")
    print("=" * 70)

    transcripts_path = WORKSPACE / "data/output/audio/raw_takes_transcripts.json"
    if not transcripts_path.exists():
        print(f"Error: {transcripts_path} not found.")
        return

    with open(transcripts_path, "r", encoding="utf-8") as f:
        raw_takes = json.load(f)

    selector = PaperEditSelector(output_dir=WORKSPACE / "data/output/paper_edits")

    # Target beats to evaluate
    beat_mapping = {
        "CAM_20260922170042_0005_D": ("hook", "CAM_20260922170042_0005_D.MP4"),
        "CAM_20260922170123_0006_D": ("myth_bust", "CAM_20260922170123_0006_D.MP4"),
        "CAM_20260922170213_0007_D": ("explainer", "CAM_20260922170213_0007_D.MP4"),
        "CAM_20260922210303_0008_D": ("weather_reality", "CAM_20260922210303_0008_D.MP4"),
        "CAM_20260922210445_0009_D": ("grid_mechanism", "CAM_20260922210445_0009_D.MP4"),
        "CAM_20260922210748_0010_D": ("call_to_action", "CAM_20260922210748_0010_D.MP4"),
    }

    print(f"\n>>> 1. Ingesting & Evaluating {len(beat_mapping)} Raw Takes...")
    candidate_takes = []

    for clip_key, (beat, mp4_name) in beat_mapping.items():
        take_data = raw_takes.get(clip_key)
        if not take_data:
            continue

        all_words = []
        for seg in take_data.get("segments", []):
            all_words.extend(seg.get("words", []))

        evaluated = selector.evaluate_take(
            clip_name=mp4_name,
            take_id=clip_key,
            words=all_words,
            text=take_data.get("full_text", ""),
            target_beat=beat
        )
        evaluated["clip_path"] = str(WORKSPACE / "data/input/raw_footage/the_400_dollar_ac_trap" / mp4_name)
        candidate_takes.append(evaluated)

        print(f"  [{beat.upper()}] {mp4_name}")
        print(f"    Raw Trim: in={evaluated['in_sec']:.2f}s, out={evaluated['out_sec']:.2f}s (Dur: {evaluated['duration_sec']:.2f}s)")
        print(f"    Pacing: {evaluated['wpm']} WPM (Pacing Score: {evaluated['pacing_score']}) | Score: {evaluated['take_score']}/100")
        print(f"    Clean Speech: \"{evaluated['cleaned_text'][:60]}...\"")

    print("\n>>> 2. Running Multi-Take Beat Optimization & Winner Selection...")
    ordered_beats = ["hook", "myth_bust", "explainer", "weather_reality", "grid_mechanism", "call_to_action"]
    selection_results = selector.select_best_takes_for_beats(candidate_takes, required_beats=ordered_beats)

    print("\n>>> 3. Generating Declarative EDL Manifest with Dynamic Layouts...")
    edl_manifest = selector.generate_edl_manifest(
        project_id="The_400_Dollar_AC_Trap",
        selected_takes=selection_results["selected_takes"],
        niche="Renewable_Energy",
        hook_type="NEGATIVE_FRAMING"
    )

    manifest_path = WORKSPACE / "data/output/paper_edits/The_400_Dollar_AC_Trap_paper_edit_manifest.json"
    manifest_path.write_text(json.dumps(edl_manifest, indent=2), encoding="utf-8")
    print(f"    Saved Manifest: {manifest_path}")

    print("\n>>> 4. Emitting Human-in-the-Loop Markdown Paper Edit Report...")
    report_path = selector.generate_paper_edit_report(
        project_id="The_400_Dollar_AC_Trap",
        evaluation_results=selection_results
    )
    print(f"    Saved Paper Edit Report: {report_path}")

    print("\n" + "=" * 70)
    print("PAPER EDIT PIPELINE COMPLETE!")
    print("=" * 70)


if __name__ == "__main__":
    main()
