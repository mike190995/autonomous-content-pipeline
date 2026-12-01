"""
Tactile Sound Design Engine (Phase 3).
Synthesizes professional, subtle, 'hidden in plain sight' auditory textures:
1. sfx_whoosh_tactile.wav: Fast aerodynamic low-mid frequency whoosh for cuts/punches.
2. sfx_click_tactile.wav: Crisp mechanical switch click with tactile transient.
3. sfx_sub_impact.wav: 50 Hz sub-bass drop (chest thump) for critical revelations and stamps.
4. sfx_elec_pulse.wav: Subtle electrical current shimmer for DC solar power cues.
5. music_bed_lofi_sculpted.wav: Warm Rhodes lo-fi bed EQ-scooped to preserve vocal clarity.
"""

import wave
import struct
import math
import numpy as np
from pathlib import Path

SFX_DIR = Path("data/output/audio/sfx")
SFX_DIR.mkdir(parents=True, exist_ok=True)
SAMPLE_RATE = 44100


def save_wav(filename: str, audio_data: np.ndarray, sample_rate: int = SAMPLE_RATE) -> Path:
    out_path = SFX_DIR / filename
    # Ensure float range is clamped to -1.0 .. 1.0
    clamped = np.clip(audio_data, -1.0, 1.0)
    pcm = (clamped * 32767).astype(np.int16)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return out_path


def generate_tactile_whoosh() -> Path:
    """Aerodynamic, low-frequency whoosh (0.28s) that cuts cleanly without harsh hiss."""
    duration = 0.28
    n_samples = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n_samples, endpoint=False)
    
    # Pink noise base
    white = np.random.uniform(-1.0, 1.0, n_samples).astype(np.float32)
    # 1/f filter approximation
    pink = np.zeros_like(white)
    b0, b1, b2 = 0.0, 0.0, 0.0
    for i in range(n_samples):
        b0 = 0.99765 * b0 + white[i] * 0.0990460
        b1 = 0.96300 * b1 + white[i] * 0.2965164
        b2 = 0.57000 * b2 + white[i] * 1.0526913
        pink[i] = b0 + b1 + b2 + white[i] * 0.1848
    pink /= np.max(np.abs(pink) + 1e-6)
    
    # Bell-shaped amplitude envelope (smooth rise and fall)
    env = (np.sin(np.pi * (t / duration))) ** 2.2
    
    # Pitch / resonance sweep from 180Hz up to 900Hz and back down to 120Hz
    center_freq = 180 + 720 * np.sin(np.pi * (t / duration))
    carrier = np.sin(2 * np.pi * center_freq * t)
    
    whoosh = (0.75 * pink * env) + (0.25 * carrier * env)
    whoosh *= 0.85
    return save_wav("sfx_whoosh_tactile.wav", whoosh)


def generate_tactile_click() -> Path:
    """Tactile mechanical switch / pop (0.06s) with sharp transient and body resonance."""
    duration = 0.06
    n_samples = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n_samples, endpoint=False)
    
    # Ultra-fast attack (1ms), quick exponential ring
    env = np.exp(-t * 90.0)
    
    # High snap transient (2400 Hz) + wooden/switch body (480 Hz)
    snap = np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 220.0)
    body = np.sin(2 * np.pi * 480 * t) * env
    noise_burst = np.random.uniform(-0.5, 0.5, n_samples) * np.exp(-t * 300.0)
    
    click = (0.5 * snap + 0.35 * body + 0.15 * noise_burst) * 0.80
    return save_wav("sfx_click_tactile.wav", click)


def generate_sub_bass_impact() -> Path:
    """Deep 50 Hz sub-bass drop (0.45s) for visceral chest-thump impact on myth-busts."""
    duration = 0.45
    n_samples = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n_samples, endpoint=False)
    
    # Pitch drops from 68 Hz down to 32 Hz
    freq = 68.0 - 36.0 * (t / duration) ** 0.6
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    
    # Fast attack (8ms), exponential body decay
    attack = np.minimum(1.0, t / 0.008)
    decay = np.exp(-t * 7.5)
    env = attack * decay
    
    # Fundamental + warm 2nd harmonic
    sub = (np.sin(phase) + 0.25 * np.sin(2 * phase)) * env * 0.90
    return save_wav("sfx_sub_impact.wav", sub)


def generate_electric_pulse() -> Path:
    """Subtle electric energy pulse (0.35s) for DC solar wiring and current cues."""
    duration = 0.35
    n_samples = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n_samples, endpoint=False)
    
    env = (np.sin(np.pi * (t / duration))) ** 1.8
    # Dual carrier FM shimmer
    f1 = 440 + 200 * np.sin(2 * np.pi * 8 * t)
    f2 = 880 + 100 * np.sin(2 * np.pi * 12 * t)
    spark = (0.6 * np.sin(2 * np.pi * f1 * t) + 0.4 * np.sin(2 * np.pi * f2 * t)) * env
    spark *= 0.40
    return save_wav("sfx_elec_pulse.wav", spark)


def generate_all_tactile_sfx():
    print("Synthesizing tactile SFX package...")
    w = generate_tactile_whoosh()
    c = generate_tactile_click()
    s = generate_sub_bass_impact()
    e = generate_electric_pulse()
    print(f"Generated tactile SFX:\n - {w.name}\n - {c.name}\n - {s.name}\n - {e.name}")


if __name__ == "__main__":
    generate_all_tactile_sfx()
