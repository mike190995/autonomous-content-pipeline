"""
Deterministic unit and regression suite for the 5-Stage Studio Vocal Cleanup & Mastering Pipeline.
Automatically bridges to `.venv_clearvoice` if executed from an interpreter missing `pedalboard`/`scipy`.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
CLEARVOICE_PYTHON = WORKSPACE_ROOT / ".venv_clearvoice" / "Scripts" / "python.exe"


def _has_dsp_deps() -> bool:
    try:
        import numpy  # noqa: F401
        import pedalboard  # noqa: F401
        import scipy  # noqa: F401
        return True
    except ImportError:
        return False


if not _has_dsp_deps():
    if CLEARVOICE_PYTHON.exists():
        res = subprocess.run(
            [str(CLEARVOICE_PYTHON), "-m", "pytest", str(Path(__file__).resolve()), "-q"],
            cwd=str(WORKSPACE_ROOT),
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            pytest.fail(f".venv_clearvoice pytest failed:\n{res.stdout}\n{res.stderr}")

        def test_delegated_to_clearvoice_venv():
            assert True
    else:
        pytest.skip("Neither local DSP dependencies nor .venv_clearvoice found.", allow_module_level=True)
else:
    import numpy as np
    from scipy.signal import butter, sosfiltfilt

    from src.production.studio_audio_cleanup import (
        dynamic_mud_suppressor,
        spectral_deplosive_clamp,
        stage3_harmonic_exciter,
        stage4_and_5_studio_master,
    )

    def _band_rms_db(sig: np.ndarray, sr: int, f_lo: float, f_hi: float) -> float:
        sos = butter(4, [f_lo, f_hi], btype="bandpass", fs=sr, output="sos")
        band = sosfiltfilt(sos, sig.astype(np.float64))
        return float(20.0 * np.log10(np.sqrt(np.mean(band**2)) + 1e-12))

    def test_spectral_deplosive_clamp_attenuates_p_pop_without_dulling_highs():
        sr = 48000
        dur = 1.5
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)

        # Steady vocal core (1.5 kHz + 6.5 kHz crispness)
        vocal = 0.08 * np.sin(2 * np.pi * 1500.0 * t) + 0.03 * np.sin(2 * np.pi * 6500.0 * t)

        # Inject a strong 140 Hz P-pop burst between 0.30s and 0.42s
        pop_env = np.zeros_like(t)
        s_idx, e_idx = int(0.30 * sr), int(0.42 * sr)
        pop_env[s_idx:e_idx] = np.hanning(e_idx - s_idx)
        pop_burst = 0.65 * np.sin(2 * np.pi * 140.0 * t) * pop_env

        raw = (vocal + pop_burst).astype(np.float32)
        cleaned = spectral_deplosive_clamp(raw, sr)

        raw_pop_db = _band_rms_db(raw[s_idx:e_idx], sr, 85.0, 240.0)
        clean_pop_db = _band_rms_db(cleaned[s_idx:e_idx], sr, 85.0, 240.0)

        raw_hi_db = _band_rms_db(raw, sr, 3500.0, 10000.0)
        clean_hi_db = _band_rms_db(cleaned, sr, 3500.0, 10000.0)

        assert (raw_pop_db - clean_pop_db) >= 8.0, f"Expected >= 8 dB plosive clamp, got {raw_pop_db - clean_pop_db:.2f} dB"
        assert abs(raw_hi_db - clean_hi_db) < 0.2, f"Highs >3.4 kHz altered by {abs(raw_hi_db - clean_hi_db):.3f} dB"

    def test_dynamic_mud_suppressor_reduces_boxy_proximity_band():
        sr = 48000
        dur = 1.5
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)

        # Boxy 380 Hz proximity signal (-10 dBFS) + 2.0 kHz vocal core (-22 dBFS)
        mud_sig = (10.0 ** (-10.0 / 20.0)) * np.sin(2 * np.pi * 380.0 * t)
        core_sig = (10.0 ** (-22.0 / 20.0)) * np.sin(2 * np.pi * 2000.0 * t)
        raw = (mud_sig + core_sig).astype(np.float32)

        cleaned = dynamic_mud_suppressor(raw, sr, is_room_mic=False)

        raw_mud_db = _band_rms_db(raw, sr, 260.0, 600.0)
        clean_mud_db = _band_rms_db(cleaned, sr, 260.0, 600.0)

        raw_core_db = _band_rms_db(raw, sr, 1500.0, 2500.0)
        clean_core_db = _band_rms_db(cleaned, sr, 1500.0, 2500.0)

        assert (raw_mud_db - clean_mud_db) >= 5.0, f"Expected >= 5.0 dB mud reduction, got {raw_mud_db - clean_mud_db:.2f} dB"
        assert abs(raw_core_db - clean_core_db) <= 0.3, f"2.0 kHz core drifted by {abs(raw_core_db - clean_core_db):.3f} dB"

    def test_stage3_and_stage4_crispness_restoration():
        sr = 48000
        dur = 2.0
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)

        # Simulate close-held DJI Mic Mini: heavy 350 Hz mud + core harmonics + rolled off >5.5 kHz
        env = 0.5 + 0.5 * np.sin(2 * np.pi * 3.0 * t)
        sig = (
            0.32 * np.sin(2 * np.pi * 160.0 * t)
            + 0.42 * np.sin(2 * np.pi * 350.0 * t)
            + 0.25 * np.sin(2 * np.pi * 500.0 * t)
            + 0.09 * np.sin(2 * np.pi * 1200.0 * t)
            + 0.05 * np.sin(2 * np.pi * 3400.0 * t)
            + 0.03 * np.sin(2 * np.pi * 4800.0 * t)
            + 0.004 * np.sin(2 * np.pi * 6800.0 * t)
            + 0.001 * np.sin(2 * np.pi * 11500.0 * t)
        ) * env
        raw = (sig * 0.25).astype(np.float32)

        s3 = stage3_harmonic_exciter(raw, sr, warmth_mix=0.03, presence_mix=0.14, air_mix=0.22)
        master = stage4_and_5_studio_master(s3, sr, is_room_mic=False)

        # Normalize both to identical overall RMS so spectral band deltas are purely tonal
        raw_norm = raw / (np.sqrt(np.mean(raw**2)) + 1e-12) * 0.1585
        mas_norm = master / (np.sqrt(np.mean(master**2)) + 1e-12) * 0.1585

        raw_mud = _band_rms_db(raw_norm, sr, 250.0, 650.0)
        raw_core = _band_rms_db(raw_norm, sr, 650.0, 2500.0)
        raw_crisp = _band_rms_db(raw_norm, sr, 5200.0, 10000.0)
        raw_air = _band_rms_db(raw_norm, sr, 10000.0, 18000.0)

        mas_mud = _band_rms_db(mas_norm, sr, 250.0, 650.0)
        mas_core = _band_rms_db(mas_norm, sr, 650.0, 2500.0)
        mas_crisp = _band_rms_db(mas_norm, sr, 5200.0, 10000.0)
        mas_air = _band_rms_db(mas_norm, sr, 10000.0, 18000.0)

        crisp_gain = mas_crisp - raw_crisp
        air_gain = mas_air - raw_air
        mud_to_core_improvement = (raw_mud - raw_core) - (mas_mud - mas_core)
        peak_dbfs = 20.0 * np.log10(np.max(np.abs(master)) + 1e-12)

        assert crisp_gain >= 6.0, f"Expected >= +6.0 dB crispness boost, got {crisp_gain:.2f} dB"
        assert air_gain >= 8.0, f"Expected >= +8.0 dB air boost, got {air_gain:.2f} dB"
        assert mud_to_core_improvement >= 6.0, f"Expected >= 6.0 dB mud-to-core improvement, got {mud_to_core_improvement:.2f} dB"
        assert peak_dbfs <= -0.95, f"Expected true peak <= -0.95 dBFS, got {peak_dbfs:.2f} dBFS"

    def test_transient_preservation_on_consonant_onsets():
        sr = 48000
        dur = 1.5
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)

        # Realistic speech-like cadence (35% active vowel phrases, 65% natural pauses) with 15 ms 4.5 kHz consonant bursts
        env = np.zeros_like(t)
        for p_s, p_e in ((0.15, 0.35), (0.60, 0.80), (1.05, 1.25)):
            i0, i1 = int(p_s * sr), int(p_e * sr)
            env[i0:i1] = np.hanning(i1 - i0)
        sig = 0.08 * np.sin(2 * np.pi * 900.0 * t) * env
        burst_len = int(0.015 * sr)
        for onset_sec in (0.16, 0.61, 1.06):
            s = int(onset_sec * sr)
            sig[s : s + burst_len] += 0.11 * np.sin(2 * np.pi * 4500.0 * t[s : s + burst_len]) * np.hanning(burst_len)

        raw = sig.astype(np.float32)
        master = stage4_and_5_studio_master(raw, sr, is_room_mic=False)

        raw_crest = (np.max(np.abs(raw)) / (np.sqrt(np.mean(raw**2)) + 1e-12))
        mas_crest = (np.max(np.abs(master)) / (np.sqrt(np.mean(master**2)) + 1e-12))

        assert mas_crest >= 0.85 * raw_crest, f"Consonant crest factor crushed: {mas_crest:.2f} vs {0.85 * raw_crest:.2f}"
