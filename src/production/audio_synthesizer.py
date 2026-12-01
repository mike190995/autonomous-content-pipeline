"""
Audio Synthesizer for Production Media Assembly.
Generates:
1. Ambient Lo-Fi Background Music Bed (Cmaj7 - Am7 - Dm7 - G7 chords, 55 bpm, gentle warmth)
2. Transition SFX (Whoosh, Pop/Click)
"""

import wave
import struct
import math
import numpy as np
from pathlib import Path

AUDIO_DIR = Path("data/output/audio/sfx")
AUDIO_DIR.mkdir(parents=True, exist_ok=True)

SAMPLE_RATE = 44100

def generate_ambient_music_bed(duration_sec: float = 160.0) -> Path:
    """Synthesizes a soothing, warm lo-fi Rhodes-style chord progression at 55 bpm."""
    out_path = AUDIO_DIR / "music_bed_lofi.wav"
    t_total = int(SAMPLE_RATE * duration_sec)
    
    # 4-chord progression: Cmaj7 (C4, E4, G4, B4), Am7 (A3, C4, E4, G4), Dm7 (D4, F4, A4, C5), G11 (G3, F4, A4, C5)
    chords = [
        [261.63, 329.63, 392.00, 493.88],  # Cmaj7
        [220.00, 261.63, 329.63, 392.00],  # Am7
        [293.66, 349.23, 440.00, 523.25],  # Dm7
        [196.00, 349.23, 440.00, 523.25],  # G11
    ]
    chord_len_sec = 4.0  # 4 seconds per chord (~60 bpm)
    samples_per_chord = int(SAMPLE_RATE * chord_len_sec)
    
    full_audio = np.zeros(t_total, dtype=np.float32)
    
    num_cycles = int(np.ceil(duration_sec / (chord_len_sec * len(chords))))
    
    for cycle in range(num_cycles):
        for c_idx, notes in enumerate(chords):
            start_sample = int((cycle * len(chords) + c_idx) * samples_per_chord)
            if start_sample >= t_total:
                break
            chunk_len = min(samples_per_chord, t_total - start_sample)
            t = np.linspace(0, chunk_len / SAMPLE_RATE, chunk_len, endpoint=False)
            
            # Envelope: smooth attack (0.2s), slow exponential decay
            env = np.ones(chunk_len, dtype=np.float32)
            attack_len = int(SAMPLE_RATE * 0.15)
            if chunk_len > attack_len:
                env[:attack_len] = np.sin(np.linspace(0, np.pi / 2, attack_len))
            env = env * np.exp(-t * 0.35)
            
            chord_signal = np.zeros(chunk_len, dtype=np.float32)
            for freq in notes:
                # Add fundamental + warm 2nd harmonic + slight detune for Rhodes character
                s1 = np.sin(2 * np.pi * freq * t)
                s2 = 0.4 * np.sin(2 * np.pi * (freq * 2.001) * t)
                s3 = 0.15 * np.sin(2 * np.pi * (freq * 3.0) * t)
                # Tremolo / subtle vibrato
                vibrato = 1.0 + 0.04 * np.sin(2 * np.pi * 4.5 * t)
                chord_signal += (s1 + s2 + s3) * vibrato
            
            # Add to full audio
            full_audio[start_sample : start_sample + chunk_len] += chord_signal * env * 0.15
            
            # Add a gentle sub bass on beat 1
            root_freq = notes[0] / 2.0  # One octave lower
            sub_env = np.exp(-t * 0.6)
            sub_bass = np.sin(2 * np.pi * root_freq * t) * sub_env * 0.22
            full_audio[start_sample : start_sample + chunk_len] += sub_bass
    
    # Normalize peak to -12 dB (amplitude ~0.25)
    max_val = np.max(np.abs(full_audio))
    if max_val > 0:
        full_audio = (full_audio / max_val) * 0.22
        
    # Convert to 16-bit PCM
    pcm_data = (full_audio * 32767).astype(np.int16)
    
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm_data.tobytes())
        
    print(f"Generated music bed: {out_path} ({duration_sec}s)")
    return out_path

def generate_whoosh_sfx() -> Path:
    """Generates a filtered noise riser/whoosh transition SFX."""
    out_path = AUDIO_DIR / "sfx_whoosh.wav"
    duration = 0.35
    t_samples = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, t_samples, endpoint=False)
    
    # White noise modulated by a sweeping resonance
    noise = np.random.uniform(-1.0, 1.0, t_samples).astype(np.float32)
    # Pitch bend / center frequency sweep from 250Hz to 2200Hz then drop
    envelope = np.sin(np.pi * (t / duration)) ** 2
    sweep_freq = 300 + 1800 * (t / duration)
    mod = np.sin(2 * np.pi * sweep_freq * t)
    
    whoosh = (noise * 0.4 + mod * 0.6) * envelope * 0.45
    pcm_data = (whoosh * 32767).astype(np.int16)
    
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm_data.tobytes())
        
    print(f"Generated whoosh SFX: {out_path}")
    return out_path

def generate_pop_sfx() -> Path:
    """Generates a soft modern UI pop/bubble SFX."""
    out_path = AUDIO_DIR / "sfx_pop.wav"
    duration = 0.12
    t_samples = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, t_samples, endpoint=False)
    
    # Fast pitch drop from 900Hz to 300Hz
    freq = 900.0 * np.exp(-t * 28.0) + 300.0
    env = np.exp(-t * 35.0)
    pop = np.sin(2 * np.pi * freq * t) * env * 0.5
    pcm_data = (pop * 32767).astype(np.int16)
    
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm_data.tobytes())
        
    print(f"Generated pop SFX: {out_path}")
    return out_path

def generate_all_audio_assets():
    generate_ambient_music_bed(160.0)
    generate_whoosh_sfx()
    generate_pop_sfx()

if __name__ == "__main__":
    generate_all_audio_assets()
