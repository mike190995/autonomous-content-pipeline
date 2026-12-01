"""
5-Stage Studio Vocal Cleanup & Mastering Pipeline (ClearerVoice-Studio + Spotify Pedalboard).

Combines Alibaba's MossFormer2_SE_48K (Speech Enhancement) and MossFormer2_SR_48K (Speech Super-Resolution)
with surgical DSP:
  Stage 1: Spectral Dynamic Plosive Clamp (82-310 Hz vs 650-4200 Hz vocal core + optional word-timestamp P/B window)
  Stage 2: ClearerVoice MossFormer2_SE_48K Neural Denoising & De-Reverberation (dry/wet parallel blend for close-mic)
  Stage 3: Studio Condenser Harmonic Exciter (v2) OR MossFormer2_SR_48K Super-Resolution + Exciter (v3)
  Stage 4: Spotify Pedalboard Studio Condenser EQ + Split-Band Dynamic De-Esser (5.2-9.8 kHz)
  Stage 5: Smooth Downward Silence Expander + 2-Stage Broadcast Vocal Compressor + -1.0 dBFS True-Peak Limiter

Can be run directly via `.venv_clearvoice\\Scripts\\python -m src.production.studio_audio_cleanup`
or imported from any Python environment (automatically bridges to `.venv_clearvoice` if needed).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
CLEARVOICE_PYTHON = WORKSPACE_ROOT / ".venv_clearvoice" / "Scripts" / "python.exe"
VIDEO_EXTENSIONS = {".mov", ".mp4", ".mkv", ".avi", ".webm"}


def _in_clearvoice_venv() -> bool:
    try:
        import clearvoice  # noqa: F401
        import pedalboard  # noqa: F401
        import scipy  # noqa: F401
        import soundfile  # noqa: F401
        return True
    except ImportError:
        return False


def envelope_follower(signal_abs, sr: int, attack_ms: float, release_ms: float):
    from scipy.ndimage import maximum_filter1d, uniform_filter1d

    win_att = max(1, int((attack_ms / 1000.0) * sr))
    win_rel = max(1, int((release_ms / 1000.0) * sr))
    env = maximum_filter1d(signal_abs, size=win_att)
    env = uniform_filter1d(env, size=win_rel)
    return env


def spectral_deplosive_clamp(
    audio,
    sr: int,
    words_json_path: Optional[Path] = None,
):
    """
    Stage 1 & Post-Comp Safety: Spectral Dynamic Plosive Clamp (82 Hz - 310 Hz).
    Suppresses P/B consonant air blasts by comparing 82-310 Hz low-band energy against
    the 650-4200 Hz upper vocal core envelope and transient onset velocity.
    """
    import numpy as np
    from scipy.ndimage import uniform_filter1d
    from scipy.signal import butter, sosfiltfilt

    is_mono = audio.ndim == 1
    x = audio[:, np.newaxis].astype(np.float64) if is_mono else audio.astype(np.float64)

    # 1. Remove sub-82Hz wind thump / rumble
    sos_hp = butter(4, 82.0, btype="highpass", fs=sr, output="sos")
    x = sosfiltfilt(sos_hp, x, axis=0)

    # 2. Split into Plosive Thump Band (82 - 250 Hz) and Upper Vocal Band (>250 Hz)
    sos_pop = butter(4, 250.0, btype="lowpass", fs=sr, output="sos")
    sos_hi = butter(3, [650.0, 4200.0], btype="bandpass", fs=sr, output="sos")

    pop_band = sosfiltfilt(sos_pop, x, axis=0)
    upper_band = x - pop_band
    hi_ref = sosfiltfilt(sos_hi, x, axis=0)

    pop_abs = np.sqrt(np.mean(pop_band**2, axis=1))
    hi_abs = np.sqrt(np.mean(hi_ref**2, axis=1))

    pop_env = envelope_follower(pop_abs, sr, attack_ms=2.5, release_ms=30.0)
    pop_slow = uniform_filter1d(pop_env, size=max(1, int(0.200 * sr)))
    hi_env = envelope_follower(hi_abs, sr, attack_ms=5.0, release_ms=40.0)

    pop_db = 20.0 * np.log10(pop_env + 1e-9)
    pop_slow_db = 20.0 * np.log10(pop_slow + 1e-9)
    hi_db = 20.0 * np.log10(hi_env + 1e-9)

    ratio_excess_db = np.maximum(0.0, (pop_db - hi_db) - (-2.5))
    onset_spike_db = np.maximum(0.0, pop_db - pop_slow_db - 1.2)
    abs_excess_db = np.maximum(0.0, pop_db - (-16.5))

    active_gate = (pop_db > -32.0).astype(np.float64)
    atten_db = active_gate * np.clip(
        np.maximum(ratio_excess_db * 1.15, onset_spike_db * 1.45) + abs_excess_db * 1.3,
        0.0,
        18.0,
    )

    if words_json_path and words_json_path.exists():
        try:
            wdata = json.loads(words_json_path.read_text(encoding="utf-8"))
            pb_mask = np.zeros(len(x), dtype=np.float64)
            for w in wdata.get("words", []):
                w_str = w.get("word", "").strip().lower().lstrip("\"'([")
                if w_str.startswith(("p", "b")):
                    s_idx = max(0, int((w["start"] - 0.04) * sr))
                    e_idx = min(len(x), int((w["start"] + 0.16) * sr))
                    pb_mask[s_idx:e_idx] = 1.0
            pb_mask = uniform_filter1d(pb_mask, size=int(0.020 * sr))
            pb_ratio_excess = np.maximum(0.0, (pop_db - hi_db) - (-4.5))
            pb_abs_excess = np.maximum(0.0, pop_db - (-21.0))
            pb_atten = pb_mask * np.clip(pb_ratio_excess * 1.25 + pb_abs_excess * 1.35, 0.0, 18.0)
            atten_db = np.maximum(atten_db, pb_atten)
        except Exception as exc:
            print(f"[StudioAudioCleanup] Warning reading words json: {exc}")

    atten_db = uniform_filter1d(atten_db, size=max(1, int(0.008 * sr)))
    gain_lin = (10.0 ** (-atten_db / 20.0))[:, np.newaxis]

    cleaned = (pop_band * gain_lin) + upper_band
    return cleaned[:, 0].astype(np.float32) if is_mono else cleaned.astype(np.float32)


def dynamic_mud_suppressor(audio, sr: int, is_room_mic: bool = False):
    """
    Stage 4A: Dynamic Low-Mid Proximity & Boxiness Suppressor (230 Hz - 640 Hz).
    Eliminates the wooly 'blanket' effect on close-held DJI Mic Mini recordings where
    230-640 Hz energy exceeds the 800-3800 Hz vocal articulation core.
    """
    import numpy as np
    from scipy.ndimage import uniform_filter1d
    from scipy.signal import butter, sosfiltfilt

    is_mono = audio.ndim == 1
    x = audio[:, np.newaxis].astype(np.float64) if is_mono else audio.astype(np.float64)

    sos_mud = butter(4, [230.0, 640.0], btype="bandpass", fs=sr, output="sos")
    sos_core = butter(3, [800.0, 3800.0], btype="bandpass", fs=sr, output="sos")

    mud_band = sosfiltfilt(sos_mud, x, axis=0)
    non_mud = x - mud_band
    core_ref = sosfiltfilt(sos_core, x, axis=0)

    mud_env = envelope_follower(np.sqrt(np.mean(mud_band**2, axis=1)), sr, attack_ms=5.0, release_ms=45.0)
    core_env = envelope_follower(np.sqrt(np.mean(core_ref**2, axis=1)), sr, attack_ms=5.0, release_ms=45.0)

    mud_db = 20.0 * np.log10(mud_env + 1e-9)
    core_db = 20.0 * np.log10(core_env + 1e-9)

    target_offset_db = -1.5 if is_room_mic else -1.0
    mud_excess = np.maximum(0.0, (mud_db - core_db) - target_offset_db)
    active_gate = (mud_db > -38.0).astype(np.float64)
    atten_db = active_gate * np.clip(mud_excess * 0.85, 0.0, 7.5)
    atten_db = uniform_filter1d(atten_db, size=max(1, int(0.010 * sr)))
    gain_lin = (10.0 ** (-atten_db / 20.0))[:, np.newaxis]

    out = non_mud + (mud_band * gain_lin)
    return out[:, 0].astype(np.float32) if is_mono else out.astype(np.float32)


def blend_se_preserving_transients(dry_s1, wet_se, sr: int, is_room_mic: bool = False):
    """
    Stage 2B: Crossover-Split Neural Speech Enhancement Blend (3.4 kHz Crossover).
    For close-mic DJI Mic Mini recordings (is_room_mic=False):
      - Below 3.4 kHz: 72% wet SE + 28% dry (strips room boxiness and HVAC rumble)
      - Above 3.4 kHz: 45% wet SE + 55% dry (retains natural close-mic consonant transient bite)
    """
    import numpy as np
    from scipy.signal import butter, sosfiltfilt

    if is_room_mic:
        return (0.92 * wet_se + 0.08 * dry_s1).astype(np.float32)

    is_mono = dry_s1.ndim == 1
    d = dry_s1[:, np.newaxis].astype(np.float64) if is_mono else dry_s1.astype(np.float64)
    w = wet_se[:, np.newaxis].astype(np.float64) if is_mono else wet_se.astype(np.float64)

    sos_lp = butter(3, 3400.0, btype="lowpass", fs=sr, output="sos")
    d_low = sosfiltfilt(sos_lp, d, axis=0)
    d_high = d - d_low
    w_low = sosfiltfilt(sos_lp, w, axis=0)
    w_high = w - w_low

    out = (0.72 * w_low + 0.28 * d_low) + (0.45 * w_high + 0.55 * d_high)
    return out[:, 0].astype(np.float32) if is_mono else out.astype(np.float32)


def stage3_harmonic_exciter(
    audio,
    sr: int,
    warmth_mix: float = 0.03,
    presence_mix: float = 0.07,
    air_mix: float = 0.08,
):
    """
    Stage 3: 3-Band Studio Condenser Harmonic Exciter (Anti-Aliased Even + Odd Harmonics).
      - Band 1 (110-210 Hz): Subtle chest fundamental warmth below the 250-620 Hz mud zone.
      - Band 2 (2600-5800 Hz): Upper-mid consonant articulation bite (even + odd tube drive).
      - Band 3 (3600-7600 Hz -> 5800-16500 Hz): High-frequency harmonic air restorer using
        bounded tanh + DC-centered full-wave rectification so 2nd (7.2-15.2 kHz) and
        3rd (10.8-22.8 kHz) harmonics reconstruct rolled-off >5.5 kHz sheen without Nyquist aliasing.
    """
    import numpy as np
    from scipy.signal import butter, sosfiltfilt

    is_mono = audio.ndim == 1
    x = audio[:, np.newaxis].astype(np.float64) if is_mono else audio.astype(np.float64)

    rms = np.sqrt(np.mean(x**2)) + 1e-8
    norm_factor = 0.12 / rms
    x_norm = x * norm_factor

    # Band 1: Fundamental Chest Warmth (110 - 210 Hz, avoiding 250-620 Hz mud)
    sos_warm = butter(3, [110.0, 210.0], btype="bandpass", fs=sr, output="sos")
    warm_band = sosfiltfilt(sos_warm, x_norm, axis=0)
    warm_sat = np.tanh(warm_band * 1.6) + 0.10 * np.tanh((warm_band**2) * 2.0)
    warm_sat = sosfiltfilt(sos_warm, warm_sat, axis=0) / norm_factor

    # Band 2: Upper-Mid Articulation Bite (2600 - 5800 Hz -> filtered to 2800 - 8500 Hz)
    sos_pres_in = butter(3, [2600.0, 5800.0], btype="bandpass", fs=sr, output="sos")
    sos_pres_out = butter(3, [2800.0, 8500.0], btype="bandpass", fs=sr, output="sos")
    pres_band = sosfiltfilt(sos_pres_in, x_norm, axis=0)
    pres_rect = np.abs(pres_band) - np.mean(np.abs(pres_band), axis=0, keepdims=True)
    pres_sat = 0.70 * np.tanh(pres_band * 2.2) + 0.30 * np.tanh(pres_rect * 2.5)
    pres_sat = sosfiltfilt(sos_pres_out, pres_sat, axis=0) / norm_factor

    # Band 3: Anti-Aliased Air Restorer (3600 - 7600 Hz -> filtered to 5800 - 16500 Hz)
    sos_air_in = butter(3, [3600.0, 7600.0], btype="bandpass", fs=sr, output="sos")
    sos_air_out = butter(3, [5800.0, 16500.0], btype="bandpass", fs=sr, output="sos")
    air_band = sosfiltfilt(sos_air_in, x_norm, axis=0)
    air_rect = np.abs(air_band) - np.mean(np.abs(air_band), axis=0, keepdims=True)
    air_sat = 0.55 * np.tanh(air_band * 2.6) + 0.45 * np.tanh(air_rect * 3.0)
    air_sat = sosfiltfilt(sos_air_out, air_sat, axis=0) / norm_factor

    out = x + (warmth_mix * warm_sat) + (presence_mix * pres_sat) + (air_mix * air_sat)
    return out[:, 0].astype(np.float32) if is_mono else out.astype(np.float32)


def dynamic_deesser(audio, sr: int):
    """
    Stage 4C: Narrow High-Threshold Split-Band Sibilance Suppressor (6.4 kHz - 10.8 kHz).
    Leaves 3.0-6.4 kHz consonant crispness untouched and only clamps piercing whistle spikes
    when 6.4-10.8 kHz exceeds the 800-4000 Hz vocal core by > -1.0 dB (max 4.0 dB clamp).
    """
    import numpy as np
    from scipy.ndimage import uniform_filter1d
    from scipy.signal import butter, sosfiltfilt

    is_mono = audio.ndim == 1
    x = audio[:, np.newaxis].astype(np.float64) if is_mono else audio.astype(np.float64)

    sos_sib = butter(4, [6400.0, 10800.0], btype="bandpass", fs=sr, output="sos")
    sos_core = butter(3, [800.0, 4000.0], btype="bandpass", fs=sr, output="sos")

    sib_band = sosfiltfilt(sos_sib, x, axis=0)
    non_sib = x - sib_band
    core_ref = sosfiltfilt(sos_core, x, axis=0)

    sib_env = envelope_follower(np.sqrt(np.mean(sib_band**2, axis=1)), sr, attack_ms=2.0, release_ms=25.0)
    core_env = envelope_follower(np.sqrt(np.mean(core_ref**2, axis=1)), sr, attack_ms=8.0, release_ms=50.0)

    sib_db = 20.0 * np.log10(sib_env + 1e-9)
    core_db = 20.0 * np.log10(core_env + 1e-9)

    sib_excess = np.maximum(0.0, (sib_db - core_db) - (-1.0))
    atten_db = (sib_db > -30.0).astype(np.float64) * np.clip(sib_excess * 0.85, 0.0, 4.0)
    atten_db = uniform_filter1d(atten_db, size=max(1, int(0.005 * sr)))
    gain_lin = (10.0 ** (-atten_db / 20.0))[:, np.newaxis]

    out = non_sib + (sib_band * gain_lin)
    return out[:, 0].astype(np.float32) if is_mono else out.astype(np.float32)


def smooth_silence_expander(audio, sr: int, thresh_db: float = -36.0, max_atten_db: float = 18.0):
    """
    Smooth downward expander that keeps inter-phrase pauses silent after broadcast makeup gain.
    """
    import numpy as np
    from scipy.ndimage import uniform_filter1d

    is_mono = audio.ndim == 1
    x = audio[:, np.newaxis].astype(np.float64) if is_mono else audio.astype(np.float64)
    mono_abs = np.sqrt(np.mean(x**2, axis=1))
    env = envelope_follower(mono_abs, sr, attack_ms=5.0, release_ms=95.0)
    env_db = 20.0 * np.log10(env + 1e-9)

    below_db = np.maximum(0.0, thresh_db - env_db)
    atten_db = np.clip(below_db * 1.5, 0.0, max_atten_db)
    atten_db = uniform_filter1d(atten_db, size=max(1, int(0.020 * sr)))
    gain_lin = (10.0 ** (-atten_db / 20.0))[:, np.newaxis]
    out = x * gain_lin
    return out[:, 0].astype(np.float32) if is_mono else out.astype(np.float32)


def stage4_and_5_studio_master(
    audio,
    sr: int,
    words_json_path: Optional[Path] = None,
    is_room_mic: bool = False,
):
    import numpy as np
    from pedalboard import (
        Compressor,
        Gain,
        HighpassFilter,
        HighShelfFilter,
        Limiter,
        PeakFilter,
        Pedalboard,
    )

    is_mono = audio.ndim == 1
    x = audio.copy().astype(np.float32)

    # 1. Downward silence expansion + Dynamic 250-620 Hz proximity mud suppression
    x = smooth_silence_expander(x, sr, thresh_db=-38.0 if is_room_mic else -35.0, max_atten_db=16.0)
    x = dynamic_mud_suppressor(x, sr, is_room_mic=is_room_mic)

    mono_ref = x if is_mono else np.mean(x, axis=1)
    win = int(0.05 * sr)
    n_wins = max(1, len(mono_ref) // win)
    w_rms = np.sqrt(np.mean(mono_ref[: n_wins * win].reshape(n_wins, win) ** 2, axis=1))
    speech_thresh = np.percentile(w_rms, 65) * 0.40
    active_rms = np.mean(w_rms[w_rms > speech_thresh]) + 1e-8
    target_pre_rms = 10.0 ** (-19.0 / 20.0)
    pre_gain_db = float(np.clip(20.0 * np.log10(target_pre_rms / active_rms), -4.0, 18.0))

    board = Pedalboard(
        [
            Gain(gain_db=pre_gain_db),
            HighpassFilter(cutoff_frequency_hz=88.0),
            PeakFilter(cutoff_frequency_hz=155.0, gain_db=0.4 if is_room_mic else -0.8, q=1.2),
            PeakFilter(cutoff_frequency_hz=335.0, gain_db=-6.4 if is_room_mic else -6.0, q=0.95),
            PeakFilter(cutoff_frequency_hz=515.0, gain_db=-3.8 if is_room_mic else -4.0, q=1.15),
            PeakFilter(cutoff_frequency_hz=1350.0, gain_db=2.5, q=0.85),
            PeakFilter(cutoff_frequency_hz=3300.0, gain_db=3.6, q=1.0),
            PeakFilter(cutoff_frequency_hz=5800.0, gain_db=2.2, q=1.1),
            HighShelfFilter(cutoff_frequency_hz=9200.0, gain_db=2.6, q=0.707),
            Compressor(threshold_db=-18.0, ratio=2.6, attack_ms=22.0, release_ms=70.0),
            Compressor(threshold_db=-23.0, ratio=1.8, attack_ms=35.0, release_ms=150.0),
        ]
    )

    pb_in = x[np.newaxis, :] if is_mono else x.T
    pb_out = board(pb_in, sr)
    out = pb_out[0] if is_mono else pb_out.T

    # Single narrow post-EQ de-esser (6.4-10.8 kHz); no redundant 3rd deplosive clamp
    out = dynamic_deesser(out, sr)

    mono_post = out if is_mono else np.mean(out, axis=1)
    w_rms_post = np.sqrt(np.mean(mono_post[: n_wins * win].reshape(n_wins, win) ** 2, axis=1))
    active_post = np.mean(w_rms_post[w_rms_post > (np.percentile(w_rms_post, 65) * 0.40)]) + 1e-8
    target_master_rms = 10.0 ** (-16.2 / 20.0)
    final_gain_db = float(np.clip(20.0 * np.log10(target_master_rms / active_post), -6.0, 10.0))

    out = out * (10.0 ** (final_gain_db / 20.0))
    out = smooth_silence_expander(out, sr, thresh_db=-34.0 if is_room_mic else -32.0, max_atten_db=16.0)

    final_limiter = Pedalboard([Limiter(threshold_db=-1.0, release_ms=45.0)])
    lim_in = out[np.newaxis, :].astype(np.float32) if is_mono else out.T.astype(np.float32)
    lim_out = final_limiter(lim_in, sr)
    res = lim_out[0] if is_mono else lim_out.T
    return np.clip(res, -0.891, 0.891).astype(np.float32)


def compute_audio_metrics(wav_path: Path) -> Dict[str, float]:
    import numpy as np
    import soundfile as sf

    data, sr = sf.read(str(wav_path))
    if data.ndim > 1:
        data = np.mean(data, axis=1)
    data = data.astype(np.float64)
    rms = float(np.sqrt(np.mean(data**2)) + 1e-12)
    rms_db = float(20.0 * np.log10(rms))
    peak_db = float(20.0 * np.log10(np.max(np.abs(data)) + 1e-12))
    win = int(0.05 * sr)
    n_wins = max(1, len(data) // win)
    w_rms = np.sqrt(np.mean(data[: n_wins * win].reshape(n_wins, win) ** 2, axis=1))
    floor_10_db = float(20.0 * np.log10(np.percentile(w_rms, 10) + 1e-9))

    # Active-speech RFFT PSD telemetry (normalized to -16 dBFS reference for EQ curve comparison)
    sig = data * (0.1585 / rms)
    win_size = 4096
    hop = 2048
    window = np.hanning(win_size)
    freqs = np.fft.rfftfreq(win_size, d=1.0 / sr)
    psd_accum = np.zeros(len(freqs), dtype=np.float64)
    count = 0
    for i in range(0, len(sig) - win_size, hop):
        chunk = sig[i : i + win_size]
        if np.sqrt(np.mean(chunk**2)) > 0.08:
            spec = np.abs(np.fft.rfft(chunk * window)) ** 2
            psd_accum += spec
            count += 1
    if count == 0:
        spec = np.abs(np.fft.rfft(sig[:win_size] * window)) ** 2 if len(sig) >= win_size else np.ones(len(freqs))
        psd_mean = spec
    else:
        psd_mean = psd_accum / count

    def _band_db(f_lo: float, f_hi: float) -> float:
        m = (freqs >= f_lo) & (freqs < f_hi)
        return float(10.0 * np.log10(np.mean(psd_mean[m]) + 1e-18))

    centroid_hz = float(np.sum(freqs * psd_mean) / (np.sum(psd_mean) + 1e-18))
    mud_db = _band_db(250.0, 650.0)
    core_db = _band_db(650.0, 2500.0)
    pres_db = _band_db(2500.0, 5200.0)
    crisp_db = _band_db(5200.0, 10000.0)
    air_db = _band_db(10000.0, 18000.0)

    return {
        "rms_db": round(rms_db, 2),
        "peak_db": round(peak_db, 2),
        "silence_floor_10pct_db": round(floor_10_db, 2),
        "spectral_centroid_hz": round(centroid_hz, 1),
        "mud_band_db": round(mud_db, 2),
        "core_band_db": round(core_db, 2),
        "presence_band_db": round(pres_db, 2),
        "crispness_band_db": round(crisp_db, 2),
        "air_band_db": round(air_db, 2),
        "mud_to_core_db_delta": round(mud_db - core_db, 2),
        "crispness_to_core_db_delta": round(crisp_db - core_db, 2),
    }


class StudioAudioCleaner:
    """
    Production wrapper for the 5-Stage Studio Vocal Chain.
    Supports both close-mic voiceovers (`is_room_mic=False`) and ambient/on-camera video audio (`is_room_mic=True`).
    """

    def __init__(self) -> None:
        self._cv_se = None
        self._cv_sr = None

    def _get_se(self):
        if self._cv_se is None:
            from clearvoice import ClearVoice

            self._cv_se = ClearVoice(task="speech_enhancement", model_names=["MossFormer2_SE_48K"])
        return self._cv_se

    def _get_sr(self):
        if self._cv_sr is None:
            from clearvoice import ClearVoice

            self._cv_sr = ClearVoice(task="speech_super_resolution", model_names=["MossFormer2_SR_48K"])
        return self._cv_sr

    def clean_file(
        self,
        input_path: str | Path,
        output_path: Optional[str | Path] = None,
        mode: str = "v2",
        is_room_mic: bool = False,
        words_json_path: Optional[str | Path] = None,
        remux_video: bool = False,
        audio_only: bool = True,
    ) -> Dict[str, Any]:
        """
        Clean an audio (.wav/.mp3) or video (.mov/.mp4/.mkv) file through the 5-Stage Studio Vocal Chain.
        By default (`audio_only=True`, `remux_video=False`), any uploaded video of the speaker delivering
        the script has its camera video stream stripped (`ffmpeg -vn`) so ONLY the cleaned broadcast vocal
        audio (-14 LUFS .wav) is exported and used in faceless reels / masterclasses.
        If called from an environment without `clearvoice`, delegates automatically to `.venv_clearvoice`.
        """
        in_path = Path(input_path).resolve()
        if not in_path.exists():
            raise FileNotFoundError(f"Input file not found: {in_path}")

        if audio_only:
            remux_video = False

        if not _in_clearvoice_venv():
            if not CLEARVOICE_PYTHON.exists():
                raise RuntimeError(f"ClearerVoice venv not found at {CLEARVOICE_PYTHON}")
            cmd = [
                str(CLEARVOICE_PYTHON),
                str(Path(__file__).resolve()),
                "--input",
                str(in_path),
                "--mode",
                mode,
            ]
            if output_path:
                cmd.extend(["--output", str(Path(output_path).resolve())])
            if is_room_mic:
                cmd.append("--room-mic")
            if words_json_path:
                cmd.extend(["--words-json", str(Path(words_json_path).resolve())])
            if audio_only or not remux_video:
                cmd.append("--audio-only")
            else:
                cmd.append("--remux-video")
            proc = subprocess.run(cmd, cwd=str(WORKSPACE_ROOT), capture_output=True, text=True, check=True)
            lines = [line.strip() for line in proc.stdout.splitlines() if line.startswith("RESULT_JSON:")]
            if lines:
                return json.loads(lines[-1].replace("RESULT_JSON:", "", 1))
            return {"status": "completed", "stdout": proc.stdout}

        import numpy as np
        import soundfile as sf

        t0 = time.time()
        is_video = in_path.suffix.lower() in VIDEO_EXTENSIONS
        work_dir = in_path.parent
        stem = in_path.stem

        if is_video:
            extracted_wav = work_dir / f"{stem}_extracted_48k.wav"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-vn",
                    "-i",
                    str(in_path),
                    "-vn",
                    "-ac",
                    "1",
                    "-acodec",
                    "pcm_s16le",
                    "-ar",
                    "48000",
                    str(extracted_wav),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            source_wav = extracted_wav
        else:
            source_wav = in_path

        raw_audio, sr = sf.read(str(source_wav))
        w_json = Path(words_json_path).resolve() if words_json_path else None

        # Stage 1: Single-Pass Spectral Dynamic Plosive Clamp (82-250 Hz)
        s1_audio = spectral_deplosive_clamp(raw_audio, sr, words_json_path=w_json)

        # Stage 2: ClearerVoice MossFormer2_SE_48K + Crossover Transient-Preserving Blend
        tmp_se_in = work_dir / f"_tmp_{stem}_se_in.wav"
        tmp_se_out = work_dir / f"_tmp_{stem}_se_out.wav"
        sf.write(str(tmp_se_in), s1_audio, sr, subtype="PCM_16")
        cv_se = self._get_se()
        se_res = cv_se(input_path=str(tmp_se_in), online_write=False)
        cv_se.write(se_res, output_path=str(tmp_se_out))
        se_raw, _ = sf.read(str(tmp_se_out))
        se_raw = se_raw[: len(s1_audio)]
        for p in (tmp_se_in, tmp_se_out):
            if p.exists():
                p.unlink()

        s2_blended = blend_se_preserving_transients(s1_audio, se_raw, sr, is_room_mic=is_room_mic)

        outputs: Dict[str, Any] = {
            "input": str(in_path),
            "input_was_video": is_video,
            "video_stream_discarded": bool(is_video and (audio_only or not remux_video)),
            "before_metrics": compute_audio_metrics(source_wav),
            "outputs": {},
        }

        modes_to_run = ["v2", "v3"] if mode == "both" else [mode]

        for m in modes_to_run:
            if output_path and mode != "both":
                target_out = Path(output_path).resolve()
                target_wav = target_out.with_suffix(".wav") if target_out.suffix.lower() in VIDEO_EXTENSIONS else target_out
            else:
                target_wav = work_dir / f"{stem}_studio_{m}.wav"

            if m == "v2":
                s3 = stage3_harmonic_exciter(
                    s2_blended, sr, warmth_mix=0.03, presence_mix=0.07, air_mix=0.08
                )
            elif m == "v3":
                tmp_sr_in = work_dir / f"_tmp_{stem}_sr_in.wav"
                tmp_sr_out = work_dir / f"_tmp_{stem}_sr_out.wav"
                sf.write(str(tmp_sr_in), s2_blended, sr, subtype="PCM_16")
                cv_sr = self._get_sr()
                sr_res = cv_sr(input_path=str(tmp_sr_in), online_write=False)
                cv_sr.write(sr_res, output_path=str(tmp_sr_out))
                sr_audio, _ = sf.read(str(tmp_sr_out))
                sr_audio = sr_audio[: len(s1_audio)]
                for p in (tmp_sr_in, tmp_sr_out):
                    if p.exists():
                        p.unlink()
                s3 = (0.65 * sr_audio + 0.35 * s2_blended).astype(np.float32)
                s3 = stage3_harmonic_exciter(
                    s3, sr, warmth_mix=0.03, presence_mix=0.06, air_mix=0.07
                )
            else:
                raise ValueError(f"Unsupported mode '{m}'. Choose 'v2', 'v3', or 'both'.")

            master = stage4_and_5_studio_master(s3, sr, words_json_path=w_json, is_room_mic=is_room_mic)
            sf.write(str(target_wav), master, sr, subtype="PCM_16")

            entry: Dict[str, Any] = {
                "wav_path": str(target_wav),
                "video_stream_discarded": bool(is_video and (audio_only or not remux_video)),
                "after_metrics": compute_audio_metrics(target_wav),
            }

            if is_video and remux_video and not audio_only:
                if output_path and mode != "both" and Path(output_path).suffix.lower() in VIDEO_EXTENSIONS:
                    target_vid = Path(output_path).resolve()
                else:
                    target_vid = work_dir / f"{stem}_studio_{m}{in_path.suffix}"
                subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-i",
                        str(in_path),
                        "-i",
                        str(target_wav),
                        "-map",
                        "0:v:0",
                        "-map",
                        "1:a:0",
                        "-c:v",
                        "copy",
                        "-c:a",
                        "aac",
                        "-b:a",
                        "256k",
                        str(target_vid),
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                entry["video_path"] = str(target_vid)

            outputs["outputs"][m] = entry

        if is_video and source_wav.exists() and source_wav != in_path:
            source_wav.unlink()

        outputs["elapsed_sec"] = round(time.time() - t0, 2)
        return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description="5-Stage Studio Vocal Cleanup & Mastering Pipeline (Audio-Only Extraction Default)")
    parser.add_argument("--input", "-i", required=True, help="Path to input .wav/.mp3 or uploaded self-recorded video (.mov/.mp4/.mkv)")
    parser.add_argument("--output", "-o", default=None, help="Optional explicit output .wav path")
    parser.add_argument(
        "--mode",
        "-m",
        default="v2",
        choices=["v2", "v3", "both"],
        help="v2 = 5-Stage + Harmonic Exciter (fast), v3 = 5-Stage + MossFormer2_SR_48K Super-Resolution, both = generate both",
    )
    parser.add_argument(
        "--room-mic",
        action="store_true",
        help="Enable room/ambient mic profile (100%% wet neural denoising + deeper mud cut & silence expansion)",
    )
    parser.add_argument("--words-json", default=None, help="Optional faster-whisper word timestamps JSON for P/B onset locking")
    parser.add_argument(
        "--audio-only",
        action="store_true",
        default=True,
        help="Strip camera video stream (ffmpeg -vn) when input is a video file and export only cleaned .wav audio (default: True)",
    )
    parser.add_argument("--no-remux", action="store_true", help="Alias for --audio-only (skip remuxing video container)")
    parser.add_argument("--remux-video", action="store_true", help="Explicitly opt in to remuxing cleaned audio back into source video")
    args = parser.parse_args()

    audio_only_mode = False if args.remux_video else True
    cleaner = StudioAudioCleaner()
    res = cleaner.clean_file(
        input_path=args.input,
        output_path=args.output,
        mode=args.mode,
        is_room_mic=args.room_mic,
        words_json_path=args.words_json,
        remux_video=args.remux_video,
        audio_only=audio_only_mode,
    )
    print(json.dumps(res, indent=2))
    print("RESULT_JSON:" + json.dumps(res))


if __name__ == "__main__":
    main()
