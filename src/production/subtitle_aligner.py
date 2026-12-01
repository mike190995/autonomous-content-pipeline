"""
Acoustic Subtitle Aligner (Phase 3).
Generates frame-accurate, lag-free kinetic subtitles by:
1. Mapping Whisper word-level timestamps directly to concatenated timeline offsets.
2. Applying an acoustic anticipation lead-in (-90ms) so words illuminate right as vocal chords engage.
3. Grouping words into short, high-retention phrases (2-4 words).
4. Generating word-by-word active gold highlights (Alex Hormozi / CapCut kinetic style).
5. Correcting regional Caribbean phonetic mis-transcriptions while preserving exact acoustic timings.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple


def format_ass_time(seconds: float) -> str:
    """Format seconds into ASS timestamp format: H:MM:SS.cs"""
    seconds = max(0.0, seconds)
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        secs += 1
        cs = 0
    return f"{hrs}:{mins:02d}:{secs:02d}.{cs:02d}"


# Phonetic / context dictionary to fix raw speech-to-text slips on Caribbean dialect
VOCAL_CORRECTIONS = {
    "bellini": "electric bill",
    "jarra": "fuel",
    "salmon.": "surcharge.",
    "salmon": "surcharge",
    "remani": "of that money",
    "t&tec": "T&TEC",
    "ttec": "T&TEC",
    "kwh": "kWh",
    "ac": "AC",
    "dc": "DC",
    "rumour": "Roamer",
    "rumor": "Roamer",
    "5k": "5K",
    "5k,": "5K,",
    "beacon": "Beacon",
    "beacon!": "Beacon!",
    "lenscape": "Lenscape",
    "kristen": "Kristen",
    "kristen!": "Kristen!",
    "paint": "VEINTE",
    "toss": "MINUTOS!",
    "alliance": "Alliance",
    "front": "Française",
    "says": "",
    "fed": "FIT!"
}



class AcousticSubtitleAligner:
    """Aligns speech-to-text words to concatenated video timeline with zero lag."""

    def __init__(self, transcripts_json_path: str = "data/output/audio/raw_takes_transcripts.json"):
        self.transcripts_path = Path(transcripts_json_path)
        with open(self.transcripts_path, "r", encoding="utf-8") as f:
            self.transcripts = json.load(f)

    def extract_segment_words(self, clip_name: str, in_sec: float, out_sec: float) -> List[Dict[str, Any]]:
        """Extracts words from Whisper transcript that fall within the cut window."""
        clip_key = Path(clip_name).stem
        take_data = self.transcripts.get(clip_key, {})
        raw_words = []
        for seg in take_data.get("segments", []):
            for w in seg.get("words", []):
                # Filter out count-in numbers if they bleed in
                clean_word = w["word"].strip()
                if clean_word in ["3,", "2,", "1.", "3", "2", "1", "4", "3, 4"]:
                    continue
                if in_sec <= w["start"] < out_sec:
                    raw_words.append(w)
        return raw_words

    def align_edl_to_timeline(
        self,
        edl_segments: List[Dict[str, Any]],
        lead_in_offset: float = -0.09
    ) -> List[Dict[str, Any]]:
        """Maps all segment words onto the absolute concatenated timeline."""
        timeline_words = []
        current_timeline_time = 0.0

        for seg_idx, seg in enumerate(edl_segments):
            duration = seg["out_sec"] - seg["in_sec"]
            seg_words = self.extract_segment_words(seg["clip"], seg["in_sec"], seg["out_sec"])
            
            for w in seg_words:
                rel_start = w["start"] - seg["in_sec"]
                rel_end = w["end"] - seg["in_sec"]
                abs_start = max(0.0, current_timeline_time + rel_start + lead_in_offset)
                abs_end = max(abs_start + 0.08, current_timeline_time + rel_end + lead_in_offset)
                
                clean_word = w["word"].strip().upper()
                # Apply vocabulary correction if needed
                lower_key = clean_word.lower().strip(".,!?")
                if lower_key in VOCAL_CORRECTIONS:
                    clean_word = VOCAL_CORRECTIONS[lower_key].upper()

                timeline_words.append({
                    "word": clean_word,
                    "start": round(abs_start, 3),
                    "end": round(abs_end, 3),
                    "duration": round(abs_end - abs_start, 3),
                    "seg_idx": seg_idx
                })

            current_timeline_time += duration

        return timeline_words

    def group_words_into_phrases(
        self,
        timeline_words: List[Dict[str, Any]],
        max_words_per_phrase: int = 3,
        max_pause_sec: float = 0.40
    ) -> List[Dict[str, Any]]:
        """Groups words into short, dynamic 2-4 word phrase cards."""
        phrases = []
        if not timeline_words:
            return phrases

        current_phrase = [timeline_words[0]]
        for i in range(1, len(timeline_words)):
            prev = timeline_words[i - 1]
            curr = timeline_words[i]
            pause = curr["start"] - prev["end"]

            # Break phrase if: too many words, long pause, or punctuation break
            ends_sentence = prev["word"].endswith((".", "!", "?"))
            if len(current_phrase) >= max_words_per_phrase or pause > max_pause_sec or ends_sentence:
                phrases.append({
                    "start": current_phrase[0]["start"],
                    "end": current_phrase[-1]["end"],
                    "words": current_phrase
                })
                current_phrase = [curr]
            else:
                current_phrase.append(curr)

        if current_phrase:
            phrases.append({
                "start": current_phrase[0]["start"],
                "end": current_phrase[-1]["end"],
                "words": current_phrase
            })

        return phrases

    def generate_kinetic_ass(
        self,
        edl_segments: List[Dict[str, Any]],
        output_ass_path: str,
        lead_in_offset: float = -0.09
    ) -> Path:
        """Generates an ASS subtitle file with frame-accurate gold active-word highlights."""
        out_file = Path(output_ass_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)

        timeline_words = self.align_edl_to_timeline(edl_segments, lead_in_offset)
        phrases = self.group_words_into_phrases(timeline_words, max_words_per_phrase=3)

        header = """[Script Info]
Title: Acoustic Aligned Island Solar AC Kinetic Captions
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: KineticWord,Arial,56,&H00FFFFFF,&H000000FF,&H00000000,&H90000000,-1,0,0,0,100,100,1.2,0,1,5.0,2.5,2,40,40,220,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        events = []
        for phrase in phrases:
            # For each word in the phrase, render a sub-event where that word is active/highlighted
            words_in_phrase = phrase["words"]
            for active_idx, active_word in enumerate(words_in_phrase):
                w_start = active_word["start"]
                w_end = active_word["end"]
                t_start_ass = format_ass_time(w_start)
                t_end_ass = format_ass_time(w_end)

                # Assemble line with active word highlighted in gold
                line_parts = []
                for idx, w in enumerate(words_in_phrase):
                    if idx == active_idx:
                        # Gold highlight with slight scale emphasis
                        line_parts.append(r"{\c&H0015CCFA&\fscx106\fscy106}" + w["word"] + r"{\c&H00FFFFFF&\fscx100\fscy100}")
                    else:
                        line_parts.append(w["word"])

                text_line = " ".join(line_parts)
                events.append(f"Dialogue: 0,{t_start_ass},{t_end_ass},KineticWord,,0,0,0,,{text_line}")

        out_file.write_text(header + "\n".join(events), encoding="utf-8")
        print(f"Generated acoustic aligned ASS subtitles: {out_file} ({len(events)} active events)")
        return out_file


if __name__ == "__main__":
    # Test on existing assemble_real_video EDL
    from src.production.assemble_real_video import EDL_SEGMENTS
    aligner = AcousticSubtitleAligner()
    out = aligner.generate_kinetic_ass(EDL_SEGMENTS, "data/output/scratch_assembly/subtitles_acoustic.ass")
    print(f"Success! Output ASS file: {out}")
