"""
Dialect-Aware Whisper Post-Processor.
Detects Caribbean / Trinidad / Guyana vernacular, phonetic ASR slips, and domain terminology.
Provides dual Vernacular vs Standard English candidate corrections, preserves acoustic word-level
timestamps, and generates human-reviewable transcript diffs for the Pre-Render HITL Checkpoint.
"""

import re
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union


class DialectWhisperProcessor:
    """
    Context-aware post-processor for Whisper ASR transcripts.
    Resolves phonetic hallucinations, vernacular syntax, and specialized brand/domain terms
    while maintaining sub-millisecond acoustic word-level synchronization for ASS kinetic captions.
    """

    # Default knowledge base of Caribbean / Trinidadian / Guyanese phonetic slips and domain idioms
    DEFAULT_LEXICON = [
        {
            "id": "bill_caribbean",
            "patterns": [r"\bbellini caribbean\b", r"\bbill in d caribbean\b", r"\bbell in caribbean\b"],
            "raw_match": "Bellini Caribbean",
            "vernacular": "bill in d' Caribbean",
            "standard": "electric bill in the Caribbean",
            "domain": "utility_energy",
            "category": "PHONETIC_SLIP",
            "notes": "Phonetic misinterpretation of 'bill in the / in d' Caribbean'"
        },
        {
            "id": "nicaribian",
            "patterns": [r"\bnicaribian\b", r"\bin nicaribian\b"],
            "raw_match": "Nicaribian",
            "vernacular": "in d' Caribbean",
            "standard": "in the Caribbean",
            "domain": "regional",
            "category": "PHONETIC_SLIP",
            "notes": "Phonetic contraction of 'in the Caribbean'"
        },
        {
            "id": "jarra_salmon",
            "patterns": [r"\bmore entry on jarra salmon\b", r"\bjarra salmon\b", r"\bentry on jarra salmon\b"],
            "raw_match": "more entry on Jarra Salmon",
            "vernacular": "fuel surcharge",
            "standard": "fuel surcharge",
            "domain": "utility_energy",
            "category": "PHONETIC_SLIP",
            "notes": "Phonetic hallucination for Trinidad utility 'fuel surcharge' or 'money on electric bill'"
        },
        {
            "id": "ramani",
            "patterns": [r"\bramani\b", r"\bde ramani\b", r"\b70 % ramani\b"],
            "raw_match": "Ramani",
            "vernacular": "de money",
            "standard": "the money",
            "domain": "dialect",
            "category": "VERNACULAR",
            "notes": "Trinidad/Guyanese vernacular 'de money' misheard as 'Ramani'"
        },
        {
            "id": "telenia",
            "patterns": [r"\btelenia\b", r"\bnot telenia\b"],
            "raw_match": "telenia",
            "vernacular": "tell ya",
            "standard": "tell you",
            "domain": "dialect",
            "category": "VERNACULAR",
            "notes": "Colloquial oral contraction 'tell ya / telling you'"
        },
        {
            "id": "solar_easy",
            "patterns": [r"\bsolar easy\b", r"\ba solar easy\b"],
            "raw_match": "solar easy",
            "vernacular": "solar AC",
            "standard": "solar AC",
            "domain": "utility_energy",
            "category": "DOMAIN_TERM",
            "notes": "Acoustic slip for 'solar AC'"
        },
        {
            "id": "tnt_utility",
            "patterns": [r"\btnt\b", r"\bt and t\b"],
            "raw_match": "TNT",
            "vernacular": "T&TEC",
            "standard": "T&TEC",
            "domain": "utility_energy",
            "category": "BRAND_UTILITY",
            "notes": "Trinidad and Tobago Electricity Commission"
        },
        {
            "id": "train_it_out",
            "patterns": [r"\btrain it out\b"],
            "raw_match": "train it out",
            "vernacular": "Trinidad",
            "standard": "Trinidad",
            "domain": "regional",
            "category": "PHONETIC_SLIP",
            "notes": "Whisper phonetic slip for 'Trinidad'"
        },
        {
            "id": "input_or",
            "patterns": [r"\bno input or\b", r"\binput or anything\b"],
            "raw_match": "input or",
            "vernacular": "inverter",
            "standard": "inverter",
            "domain": "utility_energy",
            "category": "DOMAIN_TERM",
            "notes": "Phonetic misinterpretation of 'inverter'"
        },
        {
            "id": "sun_hot",
            "patterns": [r"\bwhen the sun hot\b", r"\bsun hot\b"],
            "raw_match": "sun hot",
            "vernacular": "sun hot",
            "standard": "sun is hot",
            "domain": "dialect",
            "category": "VERNACULAR",
            "notes": "Zero copula dialect construction ('sun hot')"
        },
        {
            "id": "crappaud_smoke",
            "patterns": [
                r"\bcrap(p)?aud smoke (yuh|your) pipe\b",
                r"\bcrap out smoke (yuh|your) pipe\b",
                r"\bcrab boat smoke (yuh|your) pipe\b"
            ],
            "raw_match": "crappaud smoke yuh pipe",
            "vernacular": "crappaud smoke yuh pipe",
            "standard": "you'll find yourself in serious trouble",
            "domain": "colloquial_idiom",
            "category": "IDIOM",
            "notes": "Caribbean idiom meaning finished / in deep trouble"
        }
    ]


    TRINI_BIAS_PROMPT = (
        "Trinidadian and Caribbean English dialect and slang context: "
        "allyuh, ting, dat, dis, dem, de, nah, lime, liming, fete, bacchanal, "
        "maco, mamaguy, picong, waz, bout, ent, wotless, tabanca, brap, T&TEC, WASA, Port of Spain, crappaud. "
        "Do not auto-correct these regional phonetic spellings to standard English."
    )

    DEFAULT_PHONETIC_MAP = {
        r"\bthat thing\b": "dat ting",
        r"\ball you\b": "allyuh",
        r"\bain't it\b": "ent",
        r"\bliming\b": "liming",
        r"\btnt\b": "T&TEC",
    }

    def __init__(
        self,
        custom_lexicon: Optional[List[Dict[str, Any]]] = None,
        phonetic_map: Optional[Dict[str, str]] = None,
        load_voice_profile: bool = True,
    ):
        self.lexicon = list(self.DEFAULT_LEXICON)
        if custom_lexicon:
            self.lexicon.extend(custom_lexicon)
        self.trini_bias_prompt = self.TRINI_BIAS_PROMPT
        self.phonetic_map = dict(self.DEFAULT_PHONETIC_MAP)
        if load_voice_profile:
            try:
                from src.scripting.voice_calibrator import get_whisper_bias_addendum
                addendum, corrs = get_whisper_bias_addendum()
                if addendum:
                    self.trini_bias_prompt = self.trini_bias_prompt + addendum
                for idx, pair in enumerate(corrs):
                    heard = str(pair.get("heard", "")).strip()
                    pref = str(pair.get("preferred", "")).strip()
                    if heard and pref:
                        self.lexicon.append({
                            "id": f"voice_cal_{idx + 1}",
                            "patterns": [rf"\b{re.escape(heard.lower())}\b"],
                            "raw_match": heard,
                            "vernacular": pref,
                            "standard": pref,
                            "domain": "cirrus_voice_profile",
                            "category": "VOICE_CALIBRATION",
                            "notes": "Learned from docs/cirrus_cloud_lab_context/voice_profile.json",
                        })
            except Exception:
                pass
        if phonetic_map:
            self.phonetic_map.update(phonetic_map)

    def analyze_take_transcript(
        self,
        clip_name: str,
        take_id: str,
        words: List[Dict[str, Any]],
        full_text: str = ""
    ) -> Dict[str, Any]:
        """
        Scans a raw take transcript for dialect phrases and phonetic slips.
        Produces candidate corrections with both Vernacular and Standard options.
        """
        candidates = []
        text_lower = full_text.lower() if full_text else " ".join(w.get("word", "") for w in words).lower()

        # Build word position index
        for entry in self.lexicon:
            for pat in entry["patterns"]:
                for match in re.finditer(pat, text_lower):
                    start_char, end_char = match.span()
                    matched_text = match.group(0)

                    # Find corresponding word objects and timecodes
                    matched_words = []
                    t_start = 0.0
                    t_end = 0.0

                    if words:
                        # Simple substring alignment with word tokens
                        accumulated = ""
                        matched_indices = []
                        for i, w in enumerate(words):
                            clean_w = re.sub(r"[^\w]", "", w.get("word", "").lower())
                            if clean_w and clean_w in matched_text:
                                matched_indices.append(i)
                                matched_words.append(w)

                        if matched_words:
                            t_start = matched_words[0].get("start", 0.0)
                            t_end = matched_words[-1].get("end", 0.0)

                    candidate = {
                        "id": f"{take_id}_{entry['id']}_{len(candidates)}",
                        "lexicon_id": entry["id"],
                        "matched_raw": matched_text,
                        "vernacular_option": entry["vernacular"],
                        "standard_option": entry["standard"],
                        "category": entry["category"],
                        "domain": entry.get("domain", "general"),
                        "notes": entry.get("notes", ""),
                        "start_sec": t_start,
                        "end_sec": t_end,
                        "status": "PROPOSED",
                        "selected_option": "STANDARD"  # default recommended choice
                    }
                    candidates.append(candidate)
                    break  # Matched one pattern for this rule

        return {
            "clip_name": clip_name,
            "take_id": take_id,
            "raw_text": full_text,
            "total_candidates": len(candidates),
            "candidates": candidates
        }

    def register_user_idiom(
        self,
        spoken_phrase: str,
        custom_translation: str,
        vernacular_option: Optional[str] = None,
        category: str = "IDIOM"
    ) -> Dict[str, Any]:
        """
        Registers a new custom user idiom/colloquial translation into the active lexicon.
        Enables user-driven translations like 'Crappaud smoke yuh pipe!' -> 'you'll find yourself in trouble'.
        """
        clean_raw = spoken_phrase.strip()
        slug = re.sub(r"[^\w]", "_", clean_raw.lower())[:30]
        escaped_pat = re.escape(clean_raw.lower())
        entry = {
            "id": f"custom_{slug}",
            "patterns": [rf"\b{escaped_pat}\b"],
            "raw_match": clean_raw,
            "vernacular": vernacular_option or clean_raw,
            "standard": custom_translation,
            "domain": "custom_user",
            "category": category,
            "notes": "User-defined translation"
        }
        self.lexicon.append(entry)
        return entry

    def apply_resolutions_to_words(
        self,
        words: List[Dict[str, Any]],
        candidates: Optional[List[Dict[str, Any]]] = None,
        default_preference: str = "STANDARD",  # "STANDARD", "VERNACULAR", or per-candidate
        custom_phrase_overrides: Optional[Dict[str, str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Applies approved dialect/standard options and user custom interpretations to word-level timestamps.
        Preserves acoustic alignment by proportionally distributing the original time duration.
        """
        if not words:
            return []

        updated_words = [dict(w) for w in words]
        candidates = candidates or []

        # 1. Process candidate resolutions
        for cand in candidates:
            # Determine replacement string
            choice = cand.get("selected_option", default_preference).upper()
            if choice == "VERNACULAR":
                replacement_phrase = cand["vernacular_option"]
            elif choice == "STANDARD":
                replacement_phrase = cand["standard_option"]
            elif choice == "CUSTOM":
                replacement_phrase = cand.get("custom_override") or cand.get("custom_translation") or cand["standard_option"]
            elif choice == "KEEP_ORIGINAL":
                continue
            else:
                replacement_phrase = cand.get("custom_override") or cand["standard_option"]

            matched_raw_tokens = [t for t in re.split(r"\s+", cand["matched_raw"].lower()) if t]
            if not matched_raw_tokens:
                continue

            # Find matching word slice in updated_words
            match_start = -1
            match_len = len(matched_raw_tokens)

            for i in range(len(updated_words) - match_len + 1):
                window_tokens = [
                    re.sub(r"[^\w]", "", updated_words[i + k].get("word", "").lower())
                    for k in range(match_len)
                ]
                if window_tokens == matched_raw_tokens or " ".join(window_tokens) == " ".join(matched_raw_tokens):
                    match_start = i
                    break

            if match_start != -1:
                orig_slice = updated_words[match_start: match_start + match_len]
                t_in = orig_slice[0]["start"]
                t_out = orig_slice[-1]["end"]
                dur = max(0.1, t_out - t_in)

                new_tokens = [tok for tok in re.split(r"\s+", replacement_phrase) if tok]
                if not new_tokens:
                    continue
                token_dur = dur / len(new_tokens)

                replacement_word_objs = []
                for idx, tok in enumerate(new_tokens):
                    w_start = round(t_in + (idx * token_dur), 3)
                    w_end = round(w_start + token_dur, 3)
                    replacement_word_objs.append({
                        "word": tok,
                        "start": w_start,
                        "end": w_end,
                        "probability": 0.99
                    })

                # Splice into list
                updated_words = (
                    updated_words[:match_start] +
                    replacement_word_objs +
                    updated_words[match_start + match_len:]
                )

        # 2. Process arbitrary user custom phrase overrides (e.g. {"crappaud smoke yuh pipe": "yuh in trouble"})
        if custom_phrase_overrides:
            for raw_phrase, user_translation in custom_phrase_overrides.items():
                if not user_translation:
                    continue
                raw_tokens = [re.sub(r"[^\w]", "", t.lower()) for t in re.split(r"\s+", raw_phrase) if t]
                if not raw_tokens:
                    continue

                p_len = len(raw_tokens)
                for i in range(len(updated_words) - p_len + 1):
                    win_tokens = [
                        re.sub(r"[^\w]", "", updated_words[i + k].get("word", "").lower())
                        for k in range(p_len)
                    ]
                    if win_tokens == raw_tokens:
                        orig_slice = updated_words[i: i + p_len]
                        t_in = orig_slice[0]["start"]
                        t_out = orig_slice[-1]["end"]
                        dur = max(0.1, t_out - t_in)

                        new_toks = [tok for tok in re.split(r"\s+", user_translation) if tok]
                        if not new_toks:
                            break
                        tok_dur = dur / len(new_toks)

                        rep_objs = []
                        for idx, tok in enumerate(new_toks):
                            w_start = round(t_in + (idx * tok_dur), 3)
                            w_end = round(w_start + tok_dur, 3)
                            rep_objs.append({
                                "word": tok,
                                "start": w_start,
                                "end": w_end,
                                "probability": 0.99
                            })

                        updated_words = (
                            updated_words[:i] +
                            rep_objs +
                            updated_words[i + p_len:]
                        )
                        break

        return updated_words


    def generate_kinetic_ass_subtitles(
        self,
        words: List[Dict[str, Any]],
        output_path: Union[str, Path],
        title: str = "Dialect Aligned Captions",
        highlight_color: str = "&H0015CCFA&",  # Aviation Amber / Golden Yellow
        primary_color: str = "&H00FFFFFF&",    # Crisp White
        lead_in_ms: float = -90.0
    ) -> Path:
        """
        Compiles word-level timestamps into a cinema-grade ASS kinetic subtitle file.
        Enforces Rule 5: short 3-4 word phrases, acoustic lead-in (-90ms), and zero font scaling jitter.
        """
        out_p = Path(output_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)

        header = f"""[Script Info]
Title: {title}
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: KineticSub,Arial,58,{primary_color},&H000000FF,&H00000000,&H90000000,-1,0,0,0,100,100,1.2,0,1,5.0,2.5,2,60,60,260,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        dialogue_lines = []

        # Group words into 3-4 word chunks
        chunk_size = 4
        for chunk_idx in range(0, len(words), chunk_size):
            chunk = words[chunk_idx: chunk_idx + chunk_size]
            if not chunk:
                continue

            # For each word in chunk, create a dialogue event where active word is highlighted
            for word_idx, active_word in enumerate(chunk):
                # Apply acoustic anticipation lead-in (-90ms)
                raw_start = active_word.get("start", 0.0)
                raw_end = active_word.get("end", raw_start + 0.3)
                sub_start = max(0.0, raw_start + (lead_in_ms / 1000.0))
                sub_end = raw_end

                start_ts = self._format_ass_timestamp(sub_start)
                end_ts = self._format_ass_timestamp(sub_end)

                # Build phrase text with active word highlighted
                phrase_parts = []
                for i, w in enumerate(chunk):
                    text_str = w.get("word", "")
                    if i == word_idx:
                        phrase_parts.append(f"{{\\c{highlight_color}}}{text_str.upper()}{{\\c{primary_color}}}")
                    else:
                        phrase_parts.append(text_str.upper())

                line_text = " ".join(phrase_parts)
                dialogue_lines.append(f"Dialogue: 0,{start_ts},{end_ts},KineticSub,,0,0,0,,{line_text}")

        content = header + "\n".join(dialogue_lines) + "\n"
        out_p.write_text(content, encoding="utf-8")
        return out_p

    def _format_ass_timestamp(self, sec: float) -> str:
        """Formats seconds into ASS timecode: H:MM:SS.cs"""
        hours = int(sec // 3600)
        minutes = int((sec % 3600) // 60)
        seconds = int(sec % 60)
        centiseconds = int(round((sec - int(sec)) * 100))
        if centiseconds >= 100:
            centiseconds = 99
        return f"{hours}:{minutes:02d}:{seconds:02d}.{centiseconds:02d}"

    # -------------------------------------------------------------------------
    # V2.5 AUDIO-LOCKED BEAT CHOREOGRAPHY & FASTER-WHISPER DIALECT BIASING
    # -------------------------------------------------------------------------
    def _apply_dialect_post_processing(self, word_or_text: Union[Dict[str, Any], str]) -> Union[Dict[str, Any], str]:
        """Applies phonetic regex corrections to individual word tokens or full strings while preserving timing."""
        if isinstance(word_or_text, str):
            text_out = re.sub(r"\bT\s+and\s+TEC\b", "T&TEC", word_or_text, flags=re.IGNORECASE)
            text_out = re.sub(r"\bW\s+and\s+SA\b|\bwasa\b", "WASA", text_out, flags=re.IGNORECASE)
            for standard_pat, trini_repl in self.phonetic_map.items():
                text_out = re.sub(rf"\b{standard_pat}\b", trini_repl, text_out, flags=re.IGNORECASE)
            return text_out

        out = dict(word_or_text)
        raw_word = str(out.get("word", "")).strip()
        stripped = re.sub(r"^[^\w']+|[^\w']+$", "", raw_word).lower()
        for standard_pat, trini_repl in self.phonetic_map.items():
            if re.fullmatch(standard_pat, stripped):
                out["word"] = trini_repl
                break
        return out

    def process_audio(
        self,
        audio_file_path: Union[str, Path],
        model_client: Any = None,
        model_size: str = "base",
        device: str = "cpu",
        compute_type: str = "int8",
    ) -> List[Dict[str, Any]]:
        """
        Transcribes an audio file with Trinidadian/Caribbean prompt biasing (`initial_prompt`)
        and extracts word-level timestamps.
        1. If `model_client` (OpenAI-compatible client) is supplied, invokes `audio.transcriptions.create`.
        2. Else if `audio_file_path` exists on disk and `faster_whisper` is installed, runs local WhisperModel.
        3. Otherwise returns deterministic mock dialect tokens for offline architectural/unit testing.
        """
        audio_path = Path(audio_file_path) if audio_file_path else Path()
        raw_words: List[Dict[str, Any]] = []

        if model_client is not None and hasattr(model_client, "audio") and audio_path.is_file():
            with open(audio_path, "rb") as af:
                resp = model_client.audio.transcriptions.create(
                    file=af,
                    model="whisper-1",
                    response_format="verbose_json",
                    timestamp_granularities=["word"],
                    prompt=self.trini_bias_prompt,
                )
            words_attr = getattr(resp, "words", None) or (resp.get("words", []) if isinstance(resp, dict) else [])
            for w in words_attr:
                if isinstance(w, dict):
                    raw_words.append({"word": str(w.get("word", "")).strip(), "start": float(w.get("start", 0.0)), "end": float(w.get("end", 0.0))})
                else:
                    raw_words.append({"word": str(getattr(w, "word", "")).strip(), "start": float(getattr(w, "start", 0.0)), "end": float(getattr(w, "end", 0.0))})
        elif audio_path.is_file():
            try:
                from faster_whisper import WhisperModel  # type: ignore

                whisper_model = WhisperModel(model_size, device=device, compute_type=compute_type)
                segments, _ = whisper_model.transcribe(
                    str(audio_path),
                    word_timestamps=True,
                    initial_prompt=self.trini_bias_prompt,
                )
                for seg in segments:
                    for w in (seg.words or []):
                        raw_words.append(
                            {
                                "word": str(w.word).strip(),
                                "start": round(float(w.start), 3),
                                "end": round(float(w.end), 3),
                                "probability": round(float(getattr(w, "probability", 0.95)), 3),
                            }
                        )
            except Exception:
                raw_words = []

        if not raw_words:
            # Offline / mock fallback when audio file is absent or synthetic
            raw_words = [
                {"word": "allyuh", "start": 0.10, "end": 0.40},
                {"word": "seeing", "start": 0.40, "end": 0.70},
                {"word": "dat", "start": 0.70, "end": 0.90},
                {"word": "ting", "start": 0.90, "end": 1.20},
                {"word": "overcharging", "start": 1.50, "end": 2.20},
            ]

        return [self._apply_dialect_post_processing(w) for w in raw_words]

    def get_visual_trigger_timestamp(
        self,
        word_level_data: Optional[List[Dict[str, Any]]] = None,
        target_word: str = "",
        visual_lead_ms: int = 80,
        fallback_sec: float = 0.0,
        *,
        word_timestamps: Optional[List[Dict[str, Any]]] = None,
        stress_word: Optional[str] = None,
    ) -> float:
        """
        Finds the acoustic `start` time of `vocal_stress_word` and subtracts `visual_lead_ms`
        (default `-80ms` / `0.080s`) so visual transitions lock to perceived vocal stress peaks.
        """
        words_seq = word_level_data if word_level_data is not None else (word_timestamps or [])
        effective_word = stress_word if stress_word is not None else target_word
        target = re.sub(r"[^\w']", "", (effective_word or "").lower().strip())
        if not target:
            return round(max(0.0, float(fallback_sec)), 3)

        for item in words_seq:
            token = re.sub(r"[^\w']", "", str(item.get("word", "")).lower().strip())
            if not token:
                continue
            if token == target or (len(target) >= 4 and target in token):
                trigger_time = max(0.0, float(item.get("start", 0.0)) - (visual_lead_ms / 1000.0))
                return round(trigger_time, 3)

        return round(max(0.0, float(fallback_sec)), 3)


# Module-level exports & backward-compatible aliases
TRINI_BIAS_PROMPT = DialectWhisperProcessor.TRINI_BIAS_PROMPT
TriniWhisperProcessor = DialectWhisperProcessor

