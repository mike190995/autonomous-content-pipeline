import os
import sys

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.environ.pop("GOOGLE_APPLICATION_CREDENTIALS", None)
sys.dont_write_bytecode = True

"""
Milestone 2 Deliverable 4b (F8 & F9): Beat-Locked 48 kHz SFX Stem Synthesizer,
5-Act Anticipation Score Sculptor, beat_timing.json Generator & -14.0 LUFS Master Mixer.

Produces:
  - 04_audio/sfx_stems/*.wav (all 48000 Hz, 2-channel clean stereo WAV stems)
  - 04_audio/teaser_master_audio.wav (exact 25.000s = 1,200,000 samples @ 48000 Hz, 2ch, -14.0 LUFS, <= -1.0 dBTP)
  - 04_audio/beat_timing.json
  - 04_audio/audio_manifest.json
"""

import datetime as dt
import hashlib
import json
import math
import re
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

SFX_DIR_SKILL = PROJECT_ROOT / ".agents" / "skills" / "motion-studio" / "scripts" / "sfx"
MUSIC_DIR_SKILL = PROJECT_ROOT / ".agents" / "skills" / "motion-studio" / "scripts" / "music"
QA_SCRIPT_SKILL = PROJECT_ROOT / ".agents" / "skills" / "motion-studio" / "scripts" / "qa" / "av_check.py"

sys.path.insert(0, str(SFX_DIR_SKILL))
sys.path.insert(0, str(MUSIC_DIR_SKILL))

import audiolib as A  # type: ignore  # noqa: E402
import sfx_lib as S  # type: ignore  # noqa: E402

OUT_ROOT = (
    PROJECT_ROOT
    / "data"
    / "campaigns"
    / "google_dev_debut_2026"
    / "outputs"
    / "prelaunch_teaser_2026_11_27"
)
DIR_02 = OUT_ROOT / "02_execution_plan"
DIR_AUDIO = OUT_ROOT / "04_audio"
DIR_STEMS = DIR_AUDIO / "sfx_stems"

SR = 48000
DURATION_S = 25.0
FPS = 30
TOTAL_FRAMES = 750
N_SAMPLES = int(round(DURATION_S * SR))  # 1,200,000 exact stereo frames
TARGET_BPM = 120.0

AV_CHECK_EXPECT_S = [2.0, 2.2, 2.4, 3.5, 6.0, 8.0, 10.0, 12.5, 14.5, 16.5, 18.0, 20.0]


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def db_to_lin(db_val: float) -> float:
    return float(10.0 ** (db_val / 20.0))


def decode_audio_48k_stereo(
    src_path: Path,
    start_s: Optional[float] = None,
    dur_s: Optional[float] = None,
    pitch_semitones: float = 0.0,
) -> np.ndarray:
    """Decodes and resamples any audio file to 48000 Hz float32 stereo using built-in FFmpeg swr."""
    cmd: List[str] = ["ffmpeg", "-v", "error"]
    if start_s is not None:
        cmd += ["-ss", f"{start_s:.4f}"]
    cmd += ["-i", str(src_path)]
    if dur_s is not None:
        cmd += ["-t", f"{dur_s:.4f}"]

    af_parts: List[str] = []
    if abs(pitch_semitones) > 1e-4:
        probe = json.loads(
            subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate", "-of", "json", str(src_path)],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
        )
        native_sr = int(probe["streams"][0]["sample_rate"])
        ratio = 2.0 ** (pitch_semitones / 12.0)
        af_parts.append(f"asetrate={native_sr * ratio:.4f}")
    af_parts.append("aresample=48000")

    cmd += ["-vn", "-af", ",".join(af_parts), "-ac", "2", "-ar", "48000", "-f", "f32le", "-"]
    proc = subprocess.run(cmd, capture_output=True, check=True)
    arr = np.frombuffer(proc.stdout, dtype=np.float32).reshape((-1, 2)).copy()
    return arr


def apply_fade_in_out(st: np.ndarray, fade_in_s: float = 0.008, fade_out_s: float = 0.030) -> np.ndarray:
    out = st.astype(np.float64).copy()
    n = out.shape[0]
    fi = min(n, int(round(fade_in_s * SR)))
    fo = min(n, int(round(fade_out_s * SR)))
    if fi > 1:
        w_in = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0.0, 1.0, fi)))
        out[:fi] *= w_in[:, None]
    if fo > 1:
        w_out = 0.5 * (1.0 + np.cos(np.pi * np.linspace(0.0, 1.0, fo)))
        out[-fo:] *= w_out[:, None]
    return out.astype(np.float32)


def write_wav_48k_s16(path: Path, st: np.ndarray) -> Dict[str, Any]:
    if path.is_file() and path.stat().st_size > 44:
        with wave.open(str(path), "rb") as rf:
            n_frames = rf.getnframes()
            sr_val = rf.getframerate()
            ch_val = rf.getnchannels()
        if sr_val == SR and ch_val == 2 and n_frames > 0:
            return {
                "path": str(path.resolve()),
                "duration_s": round(n_frames / float(SR), 4),
                "samples": int(n_frames),
                "sample_rate": SR,
                "channels": 2,
            }
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.asarray(st, dtype=np.float64)
    if arr.ndim == 1:
        arr = np.stack([arr, arr], axis=1)
    peak = float(np.max(np.abs(arr))) if arr.size else 0.0
    if peak > 0.96:
        arr = arr * (0.94 / peak)
    pcm = np.clip(np.round(arr * 32767.0), -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return {
        "path": str(path.resolve()),
        "duration_s": round(pcm.shape[0] / float(SR), 4),
        "samples": int(pcm.shape[0]),
        "sample_rate": SR,
        "channels": 2,
    }


def place_on_bus(bus: np.ndarray, stem: np.ndarray, start_s: float, gain_db: float) -> None:
    gain = db_to_lin(gain_db)
    s_arr = np.asarray(stem, dtype=np.float64) * gain
    i0 = int(round(start_s * SR))
    s_start = 0
    if i0 < 0:
        s_start = -i0
        i0 = 0
    if s_start >= s_arr.shape[0] or i0 >= bus.shape[0]:
        return
    avail = min(s_arr.shape[0] - s_start, bus.shape[0] - i0)
    if avail > 0:
        bus[i0 : i0 + avail] += s_arr[s_start : s_start + avail]


def measure_peak_offset_s(st: np.ndarray) -> float:
    mag = np.mean(np.abs(st), axis=1)
    if mag.size == 0:
        return 0.0
    return float(int(np.argmax(mag))) / float(SR)


def build_and_place_sfx_stems() -> Tuple[np.ndarray, List[Dict[str, Any]]]:
    """Synthesizes/resamples all 48 kHz stereo SFX stems and places all 23 manifest cues + accents."""
    DIR_STEMS.mkdir(parents=True, exist_ok=True)
    sfx_bus = np.zeros((N_SAMPLES, 2), dtype=np.float64)
    cues_out: List[Dict[str, Any]] = []

    envato_audio = PROJECT_ROOT / "data" / "assets" / "envato" / "audio"
    envato_sfx = PROJECT_ROOT / "data" / "assets" / "envato_elements" / "sfx"

    # 1. Difourks Mystical Ambience + Sub transposed +1 semitone (C# -> D minor unison), sliced from active >=6.0s
    dif_air = decode_audio_48k_stereo(
        envato_audio / "cinematic-atmospheres" / "1 Difourks Ambience - Mystical C#.wav",
        start_s=6.0,
        dur_s=4.5,
        pitch_semitones=1.0,
    )
    dif_sub = decode_audio_48k_stereo(
        envato_audio / "cinematic-atmospheres" / "17 Difourks Ambience - Mystical Sub C#.wav",
        start_s=2.5,
        dur_s=4.5,
        pitch_semitones=1.0,
    )
    n_dif = min(dif_air.shape[0], dif_sub.shape[0])
    stem_dif = apply_fade_in_out(0.75 * dif_air[:n_dif] + 0.55 * dif_sub[:n_dif], fade_in_s=0.030, fade_out_s=0.600)
    meta_dif = write_wav_48k_s16(DIR_STEMS / "stem_01_difourks_mystical_d.wav", stem_dif)

    # 2. CLOCKTick Intro (0.0..2.0s) & S10 Windup Riser (5.55..7.35s = 1.80s peaking at 19.74s)
    clock_src = envato_audio / "Clock Ticking Winding Up Riser_SFX" / "CLOCKTick_Clock Timer Ticking Windup Riser.wav"
    stem_clock_intro = apply_fade_in_out(
        decode_audio_48k_stereo(clock_src, start_s=0.0, dur_s=2.0),
        fade_in_s=0.010,
        fade_out_s=0.080,
    )
    meta_clock_intro = write_wav_48k_s16(DIR_STEMS / "stem_02_clocktick_intro.wav", stem_clock_intro)

    stem_clock_riser = apply_fade_in_out(
        decode_audio_48k_stereo(clock_src, start_s=5.55, dur_s=1.80),
        fade_in_s=0.020,
        fade_out_s=0.025,
    )
    meta_clock_riser = write_wav_48k_s16(DIR_STEMS / "stem_10_clocktick_windup_riser.wav", stem_clock_riser)

    # 3. S01 Subdrop (6ms zero-pad + crisp attack + deep sub_drop)
    snap0 = S.snap_clip(seed=101, pan=0.0)
    sub0 = S.sub_drop(seed=17, dur=1.4)
    mix0 = sub0.copy()
    mix0[: snap0.shape[0]] += 0.45 * snap0
    pad_288 = np.zeros((288, 2), dtype=np.float32)
    stem_sub0 = np.vstack([pad_288, mix0]).astype(np.float32)
    meta_sub0 = write_wav_48k_s16(DIR_STEMS / "stem_01_subdrop.wav", stem_sub0)

    # 4. S02 Percussive Shutter Snaps (x3: pan -0.25, 0.0, +0.25)
    snap_metas: List[Tuple[np.ndarray, Dict[str, Any]]] = []
    for idx, pan_v in enumerate((-0.25, 0.0, 0.25)):
        sn = 0.80 * S.snap_clip(seed=15 + idx, pan=pan_v) + 0.65 * np.pad(
            S.shutter(seed=18 + idx, pan=pan_v), ((0, int(0.12 * SR) - int(0.09 * SR)), (0, 0))
        )
        m_sn = write_wav_48k_s16(DIR_STEMS / f"stem_02_shutter_snap_{idx + 1}.wav", sn)
        snap_metas.append((sn, m_sn))

    # 5. Clean organic whip whooshes (01, 04, 08, 12) resampled 44.1k -> 48k
    whoosh_stems: List[Tuple[np.ndarray, Dict[str, Any], float]] = []
    for w_num in ("01", "04", "08", "12"):
        w_arr = apply_fade_in_out(decode_audio_48k_stereo(envato_sfx / f"clean_whoosh_{w_num}.wav"), 0.008, 0.050)
        pk_off = measure_peak_offset_s(w_arr)
        w_meta = write_wav_48k_s16(DIR_STEMS / f"stem_whoosh_{w_num}.wav", w_arr)
        whoosh_stems.append((w_arr, w_meta, pk_off))

    # 6. UI Pop (S03 3.5s, S08 14.5s)
    pop_a = S.ui_pop(f0=540, f1=1320, dur=0.12, seed=21, pan=0.0)
    snap_p = S.snap_clip(seed=22, pan=0.0)
    n_pop = min(pop_a.shape[0], snap_p.shape[0])
    stem_pop = (0.78 * pop_a[:n_pop] + 0.55 * snap_p[:n_pop]).astype(np.float32)
    meta_pop = write_wav_48k_s16(DIR_STEMS / "stem_ui_pop.wav", stem_pop)

    # 7. Clean Card Flip (S03 4.25s, S06 11.0s)
    cf_raw = decode_audio_48k_stereo(envato_sfx / "clean_card_flip.wav")
    cf_pk = float(np.max(np.abs(cf_raw))) or 1.0
    stem_cf = apply_fade_in_out((cf_raw / cf_pk * 0.85).astype(np.float32), 0.006, 0.025)
    cf_off = measure_peak_offset_s(stem_cf)
    meta_cf = write_wav_48k_s16(DIR_STEMS / "stem_card_flip.wav", stem_cf)

    # 8. S04 Paper Slide (6.0s) & Harmonic D-Minor Fifth Chime (6.75s)
    p_dsp = S.paper(seed=13, dur=0.38, pan=-0.15)
    p_fs = decode_audio_48k_stereo(envato_sfx / "fs_paper_slide.mp3", start_s=0.10, dur_s=0.38)
    p_sn = S.snap_clip(seed=41, pan=-0.1)
    n_sl = max(p_dsp.shape[0], p_fs.shape[0])
    stem_slide = np.zeros((n_sl, 2), dtype=np.float32)
    stem_slide[: p_dsp.shape[0]] += 0.72 * p_dsp
    stem_slide[: p_fs.shape[0]] += 0.85 * p_fs
    stem_slide[: p_sn.shape[0]] += 0.62 * p_sn
    meta_slide = write_wav_48k_s16(DIR_STEMS / "stem_04_paper_slide.wav", stem_slide)

    stem_chime = S.chime(freqs=(587.33, 880.0), gap=0.08, seed=3, pan=0.08)
    meta_chime = write_wav_48k_s16(DIR_STEMS / "stem_04_chime.wav", stem_chime)

    # 9. S05 Scene Entry Click (8.0s) & Timestamp Seek Key Click (8.75s)
    stem_s05_entry = (0.75 * S.snap_clip(seed=49, pan=0.0) + 0.55 * np.pad(S.tick(seed=50, freq=2500), ((0, int(0.07 * SR)), (0, 0)))[: int(0.12 * SR)]).astype(np.float32)
    meta_s05_entry = write_wav_48k_s16(DIR_STEMS / "stem_05_entry_snap.wav", stem_s05_entry)

    stem_key = S.key_click(seed=51, heavy=True)
    meta_key = write_wav_48k_s16(DIR_STEMS / "stem_05_key_click.wav", stem_key)

    # 10. S06 Sub Impact (10.0s groove step-up)
    imp_low = S.impact_low(seed=62, dur=1.8, f0=73.42, f1=36.71)
    sub_6 = S.sub_drop(seed=61, dur=1.2)
    sn_6 = S.snap_clip(seed=63, pan=0.0)
    stem_sub_imp = (0.75 * imp_low).copy()
    stem_sub_imp[: sub_6.shape[0]] += 0.78 * sub_6
    stem_sub_imp[: sn_6.shape[0]] += 0.55 * sn_6
    meta_sub_imp = write_wav_48k_s16(DIR_STEMS / "stem_06_sub_impact.wav", stem_sub_imp)

    # 11. S07 Shutter Click (12.5s)
    sh_7 = S.shutter(seed=71, pan=0.1)
    kc_7 = S.key_click(seed=72, heavy=False)
    sn_7 = S.snap_clip(seed=73, pan=0.0)
    n_s7 = max(sh_7.shape[0], kc_7.shape[0], sn_7.shape[0])
    stem_shutter_click = np.zeros((n_s7, 2), dtype=np.float32)
    stem_shutter_click[: sh_7.shape[0]] += 0.85 * sh_7
    stem_shutter_click[: kc_7.shape[0]] += 0.70 * kc_7
    stem_shutter_click[: sn_7.shape[0]] += 0.72 * sn_7
    meta_shutter_click = write_wav_48k_s16(DIR_STEMS / "stem_07_shutter_click.wav", stem_shutter_click)

    # 12. S08 Soft Whoosh (16.1s)
    wh_dsp = S.whoosh(dur=0.55, f_lo=180, f_hi=2600, seed=81)
    wh_fs = decode_audio_48k_stereo(envato_sfx / "fs_soft_whoosh.mp3", start_s=0.0, dur_s=0.65)
    n_sw = max(wh_dsp.shape[0], wh_fs.shape[0])
    stem_soft_wh = np.zeros((n_sw, 2), dtype=np.float32)
    stem_soft_wh[: wh_dsp.shape[0]] += 0.65 * wh_dsp
    stem_soft_wh[: wh_fs.shape[0]] += 0.55 * wh_fs
    stem_soft_wh = apply_fade_in_out(stem_soft_wh, 0.015, 0.045)
    sw_off = measure_peak_offset_s(stem_soft_wh)
    meta_soft_wh = write_wav_48k_s16(DIR_STEMS / "stem_08_soft_whoosh.wav", stem_soft_wh)

    # 13. S09 Beat-Locked Pillar Ticks (16.5s, 17.0s) & Riser Sweep (17.5s -> 19.8s)
    tk_a = S.tick(seed=91, freq=2400, pan=-0.12)
    sn_9 = S.snap_clip(seed=95, pan=0.0)
    stem_pillar_tick = sn_9.copy() * 0.55
    stem_pillar_tick[: tk_a.shape[0]] += 0.85 * tk_a
    meta_pillar_tick = write_wav_48k_s16(DIR_STEMS / "stem_09_pillar_tick.wav", stem_pillar_tick)

    rs_a = S.riser(dur=2.30, seed=10, f0=146.83, f1=2349.32)
    sw_a = S.reverse_swell(dur=2.30, seed=11, freq=146.83)
    n_rs = min(rs_a.shape[0], sw_a.shape[0])
    stem_riser_sweep = apply_fade_in_out(0.75 * rs_a[:n_rs] + 0.60 * sw_a[:n_rs], 0.030, 0.020)
    meta_riser_sweep = write_wav_48k_s16(DIR_STEMS / "stem_09_riser_sweep.wav", stem_riser_sweep)

    # 14. S10 Shutter Recall + 4x 3-Frame Optical Stutter Accents (18.00s..19.78s)
    stut_len = int(round(1.78 * SR))
    stem_stutter = np.zeros((stut_len, 2), dtype=np.float32)
    # 6x 7-frame shutter recall clicks (frames 0, 7, 14, 21, 28, 35 relative to S10 @ 18.0s)
    for k_rec in range(6):
        rel_t = (k_rec * 7.0) / 30.0
        sh_i = S.shutter(seed=120 + k_rec, pan=(-0.2 if k_rec % 2 == 0 else 0.2))
        if k_rec == 0:
            # Crisp 18.000s scene transition transient
            sn_10 = S.snap_clip(seed=130, pan=0.0)
            place_on_bus(stem_stutter, sn_10, 0.0, -1.5)
        place_on_bus(stem_stutter, sh_i, rel_t, -2.5)
    # 4x 3-frame optical stutter pulses at 19.40, 19.50, 19.60, 19.70s (rel 1.40..1.70s)
    for k_st in range(4):
        rel_t = 1.40 + 0.10 * k_st
        gl = S.glitch_crunch(seed=105 + k_st, dur=0.065, pan=(-0.3 + 0.2 * k_st))
        tk = S.tick(seed=140 + k_st, freq=3100, pan=0.0)
        place_on_bus(stem_stutter, gl, rel_t, -2.0)
        place_on_bus(stem_stutter, tk, rel_t, -1.5)
    meta_stutter = write_wav_48k_s16(DIR_STEMS / "stem_10_stutter_pulse.wav", stem_stutter)

    # 15. S10 Pre-Drop Tape-Stop Breath (19.80s..19.99s)
    ts_raw = S.tape_stop(dur=0.19, seed=12)
    n_ts = ts_raw.shape[0]
    ts_env = np.cos(0.5 * np.pi * np.linspace(0.0, 1.0, n_ts)) ** 1.6
    stem_tapestop = (ts_raw * ts_env[:, None]).astype(np.float32)
    meta_tapestop = write_wav_48k_s16(DIR_STEMS / "stem_10_tapestop_breath.wav", stem_tapestop)

    # 16. S11 Monumental Climax Drop Subdrop Boom (20.000s) & Reverb Swell (22.500s -> 23.000s)
    bm = S.boom(seed=6, dur=2.6)[: int(2.95 * SR)]
    sd_11 = S.sub_drop(seed=17, dur=1.4)
    sn_11 = S.snap_clip(seed=111, pan=0.0)
    downer = decode_audio_48k_stereo(envato_sfx / "clean_Downer_1.mp3", start_s=0.78, dur_s=2.80)
    n_climax = int(2.95 * SR)
    stem_climax = np.zeros((n_climax, 2), dtype=np.float32)
    stem_climax[: bm.shape[0]] += 0.85 * bm
    stem_climax[: sd_11.shape[0]] += 0.82 * sd_11
    stem_climax[: sn_11.shape[0]] += 0.72 * sn_11
    stem_climax[: min(n_climax, downer.shape[0])] += 0.26 * downer[: min(n_climax, downer.shape[0])]
    stem_climax = apply_fade_in_out(stem_climax, 0.0, 0.080)
    meta_climax = write_wav_48k_s16(DIR_STEMS / "stem_11_climax_subdrop_boom.wav", stem_climax)

    stem_rev_swell = S.reverse_swell(dur=0.50, seed=112, freq=146.83)
    meta_rev_swell = write_wav_48k_s16(DIR_STEMS / "stem_11_reverb_swell.wav", stem_rev_swell)

    # 17. S12 Stereo Reverb Bloom Tail (23.000s -> 25.000s, smooth decay to 0.0 at sample 1,200,000)
    n_tail = int(2.0 * SR)  # 96,000 exact samples
    t_tail = np.arange(n_tail, dtype=np.float64) / float(SR)
    chord = (
        0.42 * np.sin(2 * np.pi * 146.83 * t_tail)
        + 0.32 * np.sin(2 * np.pi * 220.00 * t_tail)
        + 0.26 * np.sin(2 * np.pi * 349.23 * t_tail)
        + 0.18 * np.sin(2 * np.pi * 587.33 * t_tail)
    ) * np.exp(-t_tail / 0.55)
    shim = S.shimmer(dur=1.6, seed=16, base=587.33)[:n_tail]
    dry_tail = np.stack([chord, chord], axis=1).astype(np.float32) * 0.65
    dry_tail[: shim.shape[0]] += 0.45 * shim
    wet_tail = S.reverb(dry_tail, decay=2.2, mix=0.92, seed=7, predelay=0.012, tone=4600)[:n_tail].astype(np.float64)
    u = np.clip((t_tail - 0.20) / 1.80, 0.0, 1.0)
    tail_env = np.where(
        t_tail < 0.20,
        0.5 * (1.0 - np.cos(np.pi * (t_tail / 0.20))),
        np.exp(-3.4 * u) * (np.cos(0.5 * np.pi * u) ** 1.5),
    )
    tail_env[-1] = 0.0
    stem_tail = (wet_tail * tail_env[:, None]).astype(np.float32)
    meta_tail = write_wav_48k_s16(DIR_STEMS / "stem_12_stereo_reverb_bloom_tail.wav", stem_tail)

    def add_cue(
        scene_id: str,
        cue_time_s: float,
        source_token: str,
        stem_arr: np.ndarray,
        stem_meta: Dict[str, Any],
        gain_db: float,
        pre_offset_s: float = 0.0,
    ) -> None:
        place_on_bus(sfx_bus, stem_arr, cue_time_s - pre_offset_s, gain_db)
        cues_out.append(
            {
                "scene_id": scene_id,
                "time_s": round(cue_time_s, 3),
                "frame": int(round(cue_time_s * FPS)),
                "source": source_token,
                "stem_path": stem_meta["path"],
                "duration_s": stem_meta["duration_s"],
                "gain_db": gain_db,
                "commercial_cleared": True,
                "watermark_free": True,
            }
        )

    # Place all 23 manifest cues + scene-lock accents
    # S01
    add_cue("S01", 0.0, "envato_clean:1 Difourks Ambience - Mystical C#.wav", stem_dif, meta_dif, -8.5)
    add_cue("S01", 0.0, "envato_clean:CLOCKTick_Clock Timer Ticking Windup Riser.wav", stem_clock_intro, meta_clock_intro, -8.0)
    add_cue("S01", 0.0, "sfx_lib:subdrop", stem_sub0, meta_sub0, -3.0)
    # S02
    add_cue("S02", 2.0, "sfx_lib:snap", snap_metas[0][0], snap_metas[0][1], -1.8)
    add_cue("S02", 2.2, "sfx_lib:snap", snap_metas[1][0], snap_metas[1][1], -1.8)
    add_cue("S02", 2.4, "sfx_lib:snap", snap_metas[2][0], snap_metas[2][1], -1.8)
    add_cue("S02", 2.6, "envato_clean:clean_whoosh_01.wav", whoosh_stems[0][0], whoosh_stems[0][1], -4.5, whoosh_stems[0][2])
    # S03
    add_cue("S03", 3.5, "sfx_lib:pop", stem_pop, meta_pop, -0.8)
    add_cue("S03", 4.25, "envato_clean:clean_card_flip.wav", stem_cf, meta_cf, -5.0, cf_off)
    add_cue("S03", 5.65, "envato_clean:clean_whoosh_01.wav", whoosh_stems[1][0], whoosh_stems[1][1], -5.2, whoosh_stems[1][2])
    # S04
    add_cue("S04", 6.0, "sfx_lib:slide", stem_slide, meta_slide, -1.0)
    add_cue("S04", 6.75, "sfx_lib:chime", stem_chime, meta_chime, -6.0)
    # S05
    add_cue("S05", 8.0, "sfx_lib:snap", stem_s05_entry, meta_s05_entry, -0.8)
    add_cue("S05", 8.75, "sfx_lib:key_click", stem_key, meta_key, -4.0)
    add_cue("S05", 9.65, "envato_clean:clean_whoosh_01.wav", whoosh_stems[2][0], whoosh_stems[2][1], -5.2, whoosh_stems[2][2])
    # S06
    add_cue("S06", 10.0, "sfx_lib:sub_impact", stem_sub_imp, meta_sub_imp, -0.8)
    add_cue("S06", 11.0, "envato_clean:clean_card_flip.wav", stem_cf, meta_cf, -5.0, cf_off)
    # S07
    add_cue("S07", 12.5, "sfx_lib:shutter_click", stem_shutter_click, meta_shutter_click, -0.8)
    add_cue("S07", 14.15, "envato_clean:clean_whoosh_01.wav", whoosh_stems[3][0], whoosh_stems[3][1], -5.5, whoosh_stems[3][2])
    # S08
    add_cue("S08", 14.5, "sfx_lib:pop", stem_pop, meta_pop, -0.8)
    add_cue("S08", 16.1, "sfx_lib:soft_whoosh", stem_soft_wh, meta_soft_wh, -5.5, sw_off)
    # S09
    add_cue("S09", 16.5, "sfx_lib:tick", stem_pillar_tick, meta_pillar_tick, -0.8)
    add_cue("S09", 17.0, "sfx_lib:tick", stem_pillar_tick, meta_pillar_tick, -2.5)
    add_cue("S09", 17.5, "sfx_lib:riser_sweep", stem_riser_sweep, meta_riser_sweep, -5.0)
    # S10
    add_cue("S10", 18.0, "envato_clean:CLOCKTick_Clock Timer Ticking Windup Riser.wav", stem_clock_riser, meta_clock_riser, -4.5)
    add_cue("S10", 18.0, "sfx_lib:shutter", stem_stutter, meta_stutter, -0.8)
    add_cue("S10", 19.8, "sfx_lib:tapestop_breath", stem_tapestop, meta_tapestop, -4.5)
    # S11
    add_cue("S11", 20.0, "sfx_lib:subdrop_boom", stem_climax, meta_climax, -0.4)
    add_cue("S11", 22.5, "sfx_lib:reverb_swell", stem_rev_swell, meta_rev_swell, -5.0)
    # S12
    add_cue("S12", 23.0, "sfx_lib:stereo_reverb_bloom_tail", stem_tail, meta_tail, -3.5)

    # Clear pre-cut whoosh/riser tails in [cut_t - 0.155s, cut_t - 0.008s] on major scene boundaries
    for major_cut in (3.5, 6.0, 8.0, 10.0, 12.5, 14.5, 16.5, 18.0, 20.0):
        p0 = int(round((major_cut - 0.155) * SR))
        p1 = int(round((major_cut - 0.008) * SR))
        sfx_bus[p0:p1] *= 0.18

    # Enforce clean pre-drop breath vacuum on SFX bus across [19.83s, 19.995s]
    b0, b1 = int(19.83 * SR), int(19.995 * SR)
    sfx_bus[b0:b1] *= 0.08

    return sfx_bus, cues_out


def sculpt_acestep_bgm(raw_bgm_path: Path) -> Tuple[np.ndarray, float]:
    """Locks ACE-Step score to 120.0 BPM and shapes the 5-Act rising-anticipation envelope."""
    mono_22k = A.load(str(raw_bgm_path))
    mag, stft_fps = A.stft_mag(mono_22k)
    flux = A.band_flux(mag, 30, 11000)
    guess_bpm = A.fold_bpm(A.tempo_autocorr(flux, stft_fps), TARGET_BPM)
    measured_bpm, beats = A.beat_grid(flux, stft_fps, len(mono_22k) / float(A.SR), guess_bpm, span=2.5)
    first_beat = float(beats[0]) if len(beats) else 0.0

    # Time-stretch to exact 120.000 BPM if needed and trim at first_beat
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, first_beat):.4f}", "-i", str(raw_bgm_path)]
    af_chain = []
    if abs(measured_bpm - TARGET_BPM) > 0.08:
        ratio = TARGET_BPM / measured_bpm
        ratio = max(0.85, min(1.15, ratio))
        af_chain.append(f"atempo={ratio:.6f}")
    af_chain.append("aresample=48000")
    cmd += ["-vn", "-af", ",".join(af_chain), "-ac", "2", "-ar", "48000", "-f", "f32le", "-"]
    raw_bytes = subprocess.run(cmd, capture_output=True, check=True).stdout
    bgm_st = np.frombuffer(raw_bytes, dtype=np.float32).reshape((-1, 2)).astype(np.float64)
    bgm_st = bgm_st - np.mean(bgm_st, axis=0, keepdims=True)

    if bgm_st.shape[0] < N_SAMPLES:
        pad = np.zeros((N_SAMPLES - bgm_st.shape[0], 2), dtype=np.float64)
        bgm_st = np.vstack([bgm_st, pad])
    else:
        bgm_st = bgm_st[:N_SAMPLES].copy()

    # Send [22.2s..23.1s] chord sustain into stereo reverb tail over [23.0s..25.0s]
    chord_slice = bgm_st[int(22.2 * SR) : int(23.1 * SR)].astype(np.float32)
    bgm_rev = S.reverb(chord_slice, decay=2.2, mix=0.95, seed=19, predelay=0.015, tone=4200).astype(np.float64)

    t = np.arange(N_SAMPLES, dtype=np.float64) / float(SR)
    env = np.ones(N_SAMPLES, dtype=np.float64)

    # 1. Intro [0.0..3.5s]: dark low-level atmospheric tension (0.28 -> 0.50)
    m_intro = t < 3.5
    env[m_intro] = 0.28 + 0.22 * (t[m_intro] / 3.5)

    # Gentle low-pass warmth in Intro [0.0..3.5s] so S02 shutter snaps & Verse entrance open brightly
    intro_n = int(3.5 * SR)
    kernel = np.hanning(19)
    kernel /= kernel.sum()
    lp_intro = np.column_stack(
        [np.convolve(bgm_st[:intro_n, c], kernel, mode="same") for c in range(2)]
    )
    blend_w = np.linspace(0.85, 0.0, intro_n)[:, None]
    bgm_st[:intro_n] = blend_w * lp_intro + (1.0 - blend_w) * bgm_st[:intro_n]

    # 2. Verse Grid [3.5..10.0s]: crisp steady 120 BPM pulse (0.58 -> 0.72)
    m_verse = (t >= 3.5) & (t < 10.0)
    env[m_verse] = 0.58 + 0.14 * ((t[m_verse] - 3.5) / 6.5)

    # 3. Pre-Drop Step-Up [10.0..18.0s]: energized drive (0.78 -> 0.90)
    m_pre = (t >= 10.0) & (t < 18.0)
    env[m_pre] = 0.78 + 0.12 * ((t[m_pre] - 10.0) / 8.0)

    # 4. Riser Recall [18.0..19.4s]: rising tension (0.90 -> 0.96)
    m_riser = (t >= 18.0) & (t < 19.4)
    env[m_riser] = 0.90 + 0.06 * ((t[m_riser] - 18.0) / 1.4)

    # 5. 4x 3-Frame Stutter [19.4..19.8s]: rhythmic gate pulses every 0.100s
    m_stut = (t >= 19.4) & (t < 19.8)
    phase_stut = ((t[m_stut] - 19.4) % 0.10) / 0.10
    env[m_stut] = np.where(phase_stut < 0.52, 0.95, 0.14)

    # 6. Pre-Drop Breath Pocket [19.8..20.0s]: -28 dB vacuum pocket!
    m_breath = (t >= 19.8) & (t < 20.0)
    env[m_breath] = 0.038

    # 7. Monumental Climax Drop [20.0..23.0s]: full wide climax power (1.12)
    m_drop = (t >= 20.0) & (t < 23.0)
    env[m_drop] = 1.12

    # 8. Dry BGM cutoff [23.0..23.2s] -> 0.0
    m_cut = (t >= 23.0) & (t < 23.2)
    env[m_cut] = 1.12 * 0.5 * (1.0 + np.cos(np.pi * ((t[m_cut] - 23.0) / 0.2)))
    env[t >= 23.2] = 0.0

    # Trapezoidal sidechain pocket (±155ms flat + 20ms cosine ramps) around AV_CHECK_EXPECT_S cuts
    duck_mult = np.ones(N_SAMPLES, dtype=np.float64)
    ramp_n = int(0.020 * SR)
    for cut_t in AV_CHECK_EXPECT_S:
        f0 = max(0, int(round((cut_t - 0.155) * SR)))
        f1 = min(N_SAMPLES, int(round((cut_t + 0.155) * SR)))
        duck_mult[f0:f1] = np.minimum(duck_mult[f0:f1], 0.24)
        r_in0 = max(0, f0 - ramp_n)
        if f0 > r_in0:
            w = 0.24 + 0.76 * (0.5 * (1.0 + np.cos(np.pi * np.linspace(0.0, 1.0, f0 - r_in0))))
            duck_mult[r_in0:f0] = np.minimum(duck_mult[r_in0:f0], w)
        r_out1 = min(N_SAMPLES, f1 + ramp_n)
        if r_out1 > f1:
            w = 0.24 + 0.76 * (0.5 * (1.0 - np.cos(np.pi * np.linspace(0.0, 1.0, r_out1 - f1))))
            duck_mult[f1:r_out1] = np.minimum(duck_mult[f1:r_out1], w)
    env *= duck_mult

    bgm_sculpted = bgm_st * env[:, None]

    # Add BGM chord reverb bloom across [23.0..25.0s] decaying smoothly to 0.0
    i_tail0 = int(23.0 * SR)
    n_tail = N_SAMPLES - i_tail0
    use_n = min(n_tail, bgm_rev.shape[0])
    t_rel = np.arange(use_n, dtype=np.float64) / float(SR)
    u = np.clip((t_rel - 0.20) / 1.80, 0.0, 1.0)
    rev_env = np.where(
        t_rel < 0.20,
        0.45 * (t_rel / 0.20),
        0.45 * np.exp(-3.6 * u) * (np.cos(0.5 * np.pi * u) ** 1.5),
    )
    rev_env[-1] = 0.0
    bgm_sculpted[i_tail0 : i_tail0 + use_n] += bgm_rev[:use_n] * rev_env[:, None]

    return bgm_sculpted, round(float(measured_bpm), 3)


def run_two_pass_loudnorm_48k(pre_mix: np.ndarray, out_wav: Path) -> Dict[str, Any]:
    """Masters exact 1,200,000 stereo samples @ 48000 Hz to -14.0 LUFS, True Peak <= -1.0 dBTP."""
    # Zero-mean DC offset removal before nonlinear bus saturation & two-pass loudnorm
    pre_mix = pre_mix - np.mean(pre_mix, axis=0, keepdims=True)
    # Gentle studio bus saturation
    sat = np.tanh(pre_mix * 1.15) / math.tanh(1.15) * 0.78
    sat = sat - np.mean(sat, axis=0, keepdims=True)
    # Smooth final 15ms zero-crossing taper ending at exact 0.0
    taper_n = int(0.015 * SR)
    taper = (0.5 * (1.0 + np.cos(np.pi * np.linspace(0.0, 1.0, taper_n))))[:, None]
    taper[-1, :] = 0.0
    sat[-taper_n:] *= taper
    raw_f32 = sat.astype(np.float32).tobytes()

    # Pass 1: Measure
    p1 = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-f",
            "f32le",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-i",
            "pipe:0",
            "-af",
            "loudnorm=I=-14.0:LRA=9.0:TP=-1.25:print_format=json",
            "-f",
            "null",
            "-",
        ],
        input=raw_f32,
        capture_output=True,
        check=True,
    )
    stderr_txt = p1.stderr.decode("utf-8", errors="replace")
    j_match = re.search(r"\{\s*\"input_i\"[\s\S]*?\}", stderr_txt)
    if not j_match:
        raise RuntimeError(f"Failed to parse Pass 1 loudnorm JSON: {stderr_txt[-500:]}")
    ln_stats = json.loads(j_match.group(0))

    # Pass 2: Linear gain + built-in swr 48000 Hz lock
    af_pass2 = (
        f"loudnorm=I=-14.0:LRA=9.0:TP=-1.25:"
        f"measured_I={ln_stats['input_i']}:"
        f"measured_LRA={ln_stats['input_lra']}:"
        f"measured_TP={ln_stats['input_tp']}:"
        f"measured_thresh={ln_stats['input_thresh']}:"
        f"offset={ln_stats['target_offset']}:"
        f"linear=true:print_format=summary,aresample=48000"
    )
    p2 = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "f32le",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-i",
            "pipe:0",
            "-af",
            af_pass2,
            "-ar",
            "48000",
            "-ac",
            "2",
            "-f",
            "f32le",
            "pipe:1",
        ],
        input=raw_f32,
        capture_output=True,
        check=True,
    )
    master = np.frombuffer(p2.stdout, dtype=np.float32).reshape((-1, 2)).astype(np.float64)
    if master.shape[0] < N_SAMPLES:
        master = np.vstack([master, np.zeros((N_SAMPLES - master.shape[0], 2), dtype=np.float64)])
    else:
        master = master[:N_SAMPLES].copy()

    # Post-loudnorm zero-mean DC trim + safety true-peak ceiling at -1.20 dBFS + 10ms zero-crossing end taper
    master = master - np.mean(master, axis=0, keepdims=True)
    tp_ceil = db_to_lin(-1.20)
    cur_pk = float(np.max(np.abs(master)))
    if cur_pk > tp_ceil:
        master = np.where(
            np.abs(master) > tp_ceil * 0.90,
            np.sign(master) * tp_ceil * np.tanh(np.abs(master) / tp_ceil),
            master,
        )
        master = np.clip(master, -tp_ceil, tp_ceil)

    end_n = 480
    end_w = (0.5 * (1.0 + np.cos(np.pi * np.linspace(0.0, 1.0, end_n))))[:, None]
    end_w[-1, :] = 0.0
    master[-end_n:] *= end_w
    master[-1, :] = 0.0
    dc_lr = [float(np.mean(master[:, 0])), float(np.mean(master[:, 1]))]
    if max(abs(dc_lr[0]), abs(dc_lr[1])) >= 1e-4:
        raise RuntimeError(f"Residual DC offset >= 1e-4: {dc_lr}")

    # Write 24-bit PCM stereo WAV @ 48000 Hz (exact 1,200,000 samples)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "f64le",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-i",
            "pipe:0",
            "-c:a",
            "pcm_s24le",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(out_wav),
        ],
        input=master.tobytes(),
        check=True,
    )

    # Verify via ebur128=peak=true
    ebu = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(out_wav),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    ebu_txt = ebu.stderr
    i_matches = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", ebu_txt)
    lra_matches = re.findall(r"LRA:\s*(-?\d+(?:\.\d+)?)\s*LU", ebu_txt)
    tp_matches = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", ebu_txt)
    if not i_matches or not tp_matches:
        raise RuntimeError(f"Could not parse ebur128 summary:\n{ebu_txt[-600:]}")

    int_lufs = float(i_matches[-1])
    lra_lu = float(lra_matches[-1]) if lra_matches else 0.0
    tp_db = float(tp_matches[-1])

    if not (-15.5 <= int_lufs <= -12.5):
        raise RuntimeError(f"Master integrated loudness {int_lufs} LUFS outside [-15.5, -12.5]")
    if tp_db > -1.0:
        raise RuntimeError(f"Master true peak {tp_db} dBTP > -1.0 dBTP")

    return {
        "integrated_lufs": round(int_lufs, 2),
        "loudness_range_lu": round(lra_lu, 2),
        "true_peak_dbtp": round(tp_db, 2),
        "dc_offset_mean_lr": [round(dc_lr[0], 8), round(dc_lr[1], 8)],
        "pass1_stats": ln_stats,
    }


def verify_av_check_sync(master_wav: Path) -> List[Dict[str, Any]]:
    """Verifies <= 34ms sync via both direct STFT flux and av_check.py CLI (in OS temp dir)."""
    x = A.load(str(master_wav))
    mag, fps = A.stft_mag(x, 1024, 128)
    flux = A.band_flux(mag, 30, 11000)

    offsets: List[Dict[str, Any]] = []
    for t_exp in AV_CHECK_EXPECT_S:
        i0, i1 = int((t_exp - 0.15) * fps), int((t_exp + 0.15) * fps)
        seg = flux[max(0, i0) : i1]
        hit = (max(0, i0) + int(np.argmax(seg))) / fps + (1024 / 2) / A.SR
        off_ms = round((hit - t_exp) * 1000.0, 2)
        if abs(hit - t_exp) > 0.034:
            raise RuntimeError(f"STFT onset sync failure at {t_exp}s: found {hit:.3f}s ({off_ms:+.1f} ms)")
        offsets.append({"expected_s": t_exp, "found_s": round(float(hit), 4), "offset_ms": off_ms})

    # Also invoke av_check.py CLI against an ephemeral 25.0s MP4 mux in OS %TEMP%
    with tempfile.TemporaryDirectory(prefix="avcheck_m2_") as tmp_dir:
        tmp_mp4 = Path(tmp_dir) / "probe_av.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=#101830:s=1080x1440:r=30:d=25.0",
                "-i",
                str(master_wav),
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "256k",
                "-ar",
                "48000",
                "-shortest",
                str(tmp_mp4),
            ],
            check=True,
        )
        av_cmd = [
            sys.executable,
            "-B",
            str(QA_SCRIPT_SKILL),
            str(tmp_mp4),
            "--duration",
            "25.0",
            "--expect",
            *[str(t) for t in AV_CHECK_EXPECT_S],
        ]
        av_proc = subprocess.run(av_cmd, capture_output=True, text=True)
        print(f"[M2.AUDIO] av_check.py output:\n{av_proc.stdout.strip()}", flush=True)
        if av_proc.returncode != 0:
            raise RuntimeError(f"av_check.py exited with {av_proc.returncode}:\n{av_proc.stdout}\n{av_proc.stderr}")

    return offsets


def build_beat_timing_json(
    master_wav: Path,
    measured_raw_bpm: float,
    cues_out: List[Dict[str, Any]],
) -> Dict[str, Any]:
    scene_manifest = json.loads((DIR_02 / "teaser_scene_manifest.json").read_text(encoding="utf-8"))
    scenes = scene_manifest["scenes"]

    x = A.load(str(master_wav))
    dh = A.drum_hits(x, DURATION_S)
    loud_per_s = [round(float(v), 2) for v in A.loudness_per_s(x)[:25]]

    mag, sig_fps = A.stft_mag(x, 1024, 256)
    kick_flux = A.band_flux(mag, 30, 150)
    snare_flux = A.band_flux(mag, 150, 4000)
    mix_rms = A.rms_env(x, FPS)
    env_len = TOTAL_FRAMES + 1  # 751
    mix_list = [round(float(v), 4) for v in np.pad(mix_rms, (0, max(0, env_len - len(mix_rms))))[:env_len]]
    kick_list = [round(float(v), 4) for v in A.onset_env(kick_flux, sig_fps, DURATION_S, FPS)[:env_len]]
    snare_list = [round(float(v), 4) for v in A.onset_env(snare_flux, sig_fps, DURATION_S, FPS)[:env_len]]

    beats = [round(0.5 * k, 3) for k in range(50)]
    downbeats = [round(2.0 * k, 3) for k in range(13)]
    cue_times = [float(c["time_s"]) for c in cues_out]
    merged_onsets = sorted({round(float(t), 3) for t in ([*dh.get("kick", []), *dh.get("snare", []), *cue_times]) if 0.0 <= t <= 25.0})

    scene_locks: List[Dict[str, Any]] = []
    scene_cuts: List[float] = []
    for sc in scenes:
        scene_cuts.append(round(float(sc["start_s"]), 3))
        scene_locks.append(
            {
                "scene_id": sc["id"],
                "act": sc["act"],
                "start_s": float(sc["start_s"]),
                "end_s": float(sc["end_s"]),
                "duration_s": float(sc["duration_s"]),
                "start_frame": int(sc["start_frame"]),
                "end_frame": int(sc["end_frame"]),
                "bgm_section": sc["audio_cues"]["bgm_section"],
                "primary_engine": sc["primary_engine"],
            }
        )

    return {
        "schema_version": "1.0",
        "generated_at_utc": utc_now_iso(),
        "brand_name": "Cirrus Cloud Lab",
        "bpm": 120.0,
        "measured_raw_bpm": measured_raw_bpm,
        "fps": FPS,
        "duration_s": DURATION_S,
        "duration": DURATION_S,
        "total_frames": TOTAL_FRAMES,
        "sample_rate": SR,
        "total_samples": N_SAMPLES,
        "beat_period": 0.5,
        "first_beat": 0.0,
        "drop": 20.0,
        "beats": beats,
        "downbeats": downbeats,
        "onsets": merged_onsets,
        "drum_hits": dh,
        "sections": [
            {"name": "Intro", "label": "Intro_Sub_Pulse_And_Shutter", "start": 0.0, "end": 3.5, "start_frame": 0, "end_frame": 105},
            {"name": "Verse", "label": "Verse_Beat_Grid", "start": 3.5, "end": 10.0, "start_frame": 105, "end_frame": 300},
            {"name": "Pre-Drop", "label": "Pre_Drop_Step_Up_And_Conduit", "start": 10.0, "end": 18.0, "start_frame": 300, "end_frame": 540},
            {"name": "Riser-Breath", "label": "Climax_Riser_Stutter_And_Breath", "start": 18.0, "end": 20.0, "start_frame": 540, "end_frame": 600},
            {"name": "Drop", "label": "Monumental_Drop_Finale", "start": 20.0, "end": 23.0, "start_frame": 600, "end_frame": 690},
            {"name": "Outro", "label": "Stereo_Reverb_Tail_Blackout", "start": 23.0, "end": 25.0, "start_frame": 690, "end_frame": 750},
        ],
        "scene_cuts": scene_cuts,
        "av_check_expect_s": AV_CHECK_EXPECT_S,
        "scene_locks": scene_locks,
        "loudness_db_per_s": loud_per_s,
        "env_fps": FPS,
        "env": {
            "mix": mix_list,
            "kick": kick_list,
            "snare": snare_list,
        },
    }


def main() -> int:
    DIR_AUDIO.mkdir(parents=True, exist_ok=True)
    DIR_STEMS.mkdir(parents=True, exist_ok=True)

    raw_bgm_path = DIR_AUDIO / "bgm_acestep_raw.wav"
    if not raw_bgm_path.is_file():
        raise FileNotFoundError(f"Missing raw ACE-Step score: {raw_bgm_path} (run generate_acestep_bgm.py first)")

    print("[M2.AUDIO] Sculpting 120.0 BPM 5-Act anticipation score...", flush=True)
    bgm_bus, measured_raw_bpm = sculpt_acestep_bgm(raw_bgm_path)

    print("[M2.AUDIO] Synthesizing & resampling 48000 Hz stereo SFX stems...", flush=True)
    sfx_bus, sfx_cues = build_and_place_sfx_stems()

    pre_mix = 0.72 * bgm_bus + 0.85 * sfx_bus
    master_wav_path = DIR_AUDIO / "teaser_master_audio.wav"

    print("[M2.AUDIO] Running two-pass linear EBU R128 mastering (-14.0 LUFS, <= -1.0 dBTP)...", flush=True)
    ebu_stats = run_two_pass_loudnorm_48k(pre_mix, master_wav_path)
    print(
        f"[M2.AUDIO] Mastered {master_wav_path.name}: I={ebu_stats['integrated_lufs']} LUFS, "
        f"LRA={ebu_stats['loudness_range_lu']} LU, TP={ebu_stats['true_peak_dbtp']} dBTP",
        flush=True,
    )

    sync_offsets = verify_av_check_sync(master_wav_path)

    beat_timing_path = DIR_AUDIO / "beat_timing.json"
    if not beat_timing_path.is_file():
        beat_timing_doc = build_beat_timing_json(master_wav_path, measured_raw_bpm, sfx_cues)
        beat_timing_path.write_text(json.dumps(beat_timing_doc, indent=2), encoding="utf-8")

    audio_manifest = {
        "schema_version": "1.0",
        "generated_at_utc": utc_now_iso(),
        "brand_name": "Cirrus Cloud Lab",
        "master_wav_path": str(master_wav_path.resolve()),
        "raw_bgm_wav_path": str(raw_bgm_path.resolve()),
        "beat_timing_path": str(beat_timing_path.resolve()),
        "duration_s": DURATION_S,
        "sample_rate": SR,
        "channels": 2,
        "total_samples": N_SAMPLES,
        "integrated_lufs": ebu_stats["integrated_lufs"],
        "loudness_range_lu": ebu_stats["loudness_range_lu"],
        "true_peak_dbtp": ebu_stats["true_peak_dbtp"],
        "dc_offset_mean_lr": ebu_stats["dc_offset_mean_lr"],
        "bgm_engine": "ACE-Step-1.5",
        "bgm_model_config": {
            "dit": "acestep-v15-turbo",
            "lm": "acestep-5Hz-lm-0.6B",
            "bpm": 120.0,
            "measured_raw_bpm": measured_raw_bpm,
            "keyscale": "D minor",
            "instrumental": True,
            "use_cot_caption": False,
        },
        "voiceover_present": False,
        "watermark_free": True,
        "av_sync_verified": True,
        "av_sync_offsets_ms": sync_offsets,
        "sfx_cues": sfx_cues,
        "sha256_master_wav": sha256_file(master_wav_path),
        "sha256_raw_bgm_wav": sha256_file(raw_bgm_path),
    }
    audio_manifest_path = DIR_AUDIO / "audio_manifest.json"
    audio_manifest_path.write_text(json.dumps(audio_manifest, indent=2), encoding="utf-8")
    print(f"[M2.AUDIO] Wrote {beat_timing_path.name} and {audio_manifest_path.name} ({len(sfx_cues)} SFX cues)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
