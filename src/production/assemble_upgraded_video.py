"""
Master Upgraded Video Assembler (Phase 3).
Executes high-retention video production:
1. Dynamic Layout State Machine:
   - A_ROLL_WIDE (1.0x baseline vertical crop)
   - A_ROLL_PUNCH (1.20x close-up punch-in)
   - PIP_BUBBLE_BROLL (Full 1080x1920 Envato stock B-roll background + circular face bubble at X:630, Y:1220)
   - PIP_BUBBLE_GRAPHIC (Obsidian glassmorphic card top 60% + circular face bubble at X:630, Y:1220)
2. Frame-Accurate Acoustic Subtitles (-90ms anticipation lead-in, gold active-word highlight).
3. Sample-Accurate Studio Tactile Sound Design (Authentic Envato whooshes, mechanical relay clicks, 808 sub drops, tech pulses).
4. Audio Mastering (Highpass 80Hz, broadcast compand, EBU R128 -14 LUFS, ducked Lo-Fi bed).
5. Clean overlay placement (zero opaque boxes over chest, strict vertical clearance).
"""

import os
import subprocess
import wave
import numpy as np
from pathlib import Path
from typing import Any, Dict, List

from src.production.subtitle_aligner import AcousticSubtitleAligner
from src.production.modern_graphics import generate_all_obsidian_graphics

RAW_DIR = Path("data/input/raw_footage/the_400_dollar_ac_trap")
GRAPHICS_DIR = Path("data/output/graphics/obsidian")
MASKS_DIR = Path("data/output/graphics/masks")
BROLL_DIR = Path("data/assets/envato/video")
SFX_DIR = Path("data/assets/envato/audio")
MUSIC_DIR = Path("data/output/audio/sfx")

SCRATCH_DIR = Path("data/output/scratch_assembly/upgraded_v3")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
EXPORTS_DIR = Path("data/output/exports")
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

SAMPLE_RATE = 48000

# 19 Segment Edit Decision List with Envato Stock B-Roll, Obsidian Cards & Tactile SFX
UPGRADED_EDL: List[Dict[str, Any]] = [
    # Take 1 (CAM_20260922170042_0005_D.MP4) - The $400/mo Island AC Hook (0.0s - 15.2s)
    {
        "clip": "CAM_20260922170042_0005_D.MP4",
        "in_sec": 4.50,
        "out_sec": 8.50,
        "layout": "A_ROLL_WIDE",
        "graphic": None,
        "broll": None,
        "sfx": ["sfx_whoosh_punchy.wav"],
        "label": "Hook 1A - Electric bill intro"
    },
    {
        "clip": "CAM_20260922170042_0005_D.MP4",
        "in_sec": 8.50,
        "out_sec": 15.50,
        "layout": "A_ROLL_PUNCH",
        "graphic": None,
        "broll": None,
        "sfx": ["sfx_whoosh_punchy.wav", ("sfx_sub_bass_punchy.wav", 3.7)],
        "label": "Hook 1B - 70% to one machine (punch-in)"
    },
    {
        "clip": "CAM_20260922170042_0005_D.MP4",
        "in_sec": 15.50,
        "out_sec": 19.70,
        "layout": "PIP_BUBBLE_BROLL",
        "graphic": None,
        "broll": "broll_solar_roof.mp4",
        "sfx": ["sfx_pulse_punchy.wav"],
        "label": "Hook 1C - Run directly on solar (PiP Solar B-roll)"
    },

    # Take 2 (CAM_20260922170123_0006_D.MP4) - The $25,000 Battery Myth & Diesel Surcharge (15.2s - 41.3s)
    {
        "clip": "CAM_20260922170123_0006_D.MP4",
        "in_sec": 0.80,
        "out_sec": 9.90,
        "layout": "A_ROLL_WIDE",
        "graphic": None,
        "broll": None,
        "sfx": ["sfx_whoosh_punchy.wav"],
        "label": "Point 1A - $25k battery myth"
    },
    {
        "clip": "CAM_20260922170123_0006_D.MP4",
        "in_sec": 10.70,
        "out_sec": 19.20,
        "layout": "A_ROLL_PUNCH",
        "graphic": None,
        "broll": None,
        "sfx": ["sfx_whoosh_punchy.wav", ("sfx_sub_bass_punchy.wav", 2.0)],
        "label": "Point 1B - Fuel surcharge reality (punch-in)"
    },
    {
        "clip": "CAM_20260922170123_0006_D.MP4",
        "in_sec": 19.20,
        "out_sec": 27.90,
        "layout": "PIP_BUBBLE_GRAPHIC",
        "graphic": "card_rates_obsidian.png",
        "broll": None,
        "sfx": ["sfx_click_punchy.wav"],
        "label": "Point 1C - 25 to 40 cents / diesel (PiP Rates Card)"
    },

    # Take 3 (CAM_20260922170213_0007_D.MP4) - The Solar Salesperson Secret & Sun Alignment (41.3s - 53.7s)
    {
        "clip": "CAM_20260922170213_0007_D.MP4",
        "in_sec": 0.50,
        "out_sec": 8.60,
        "layout": "A_ROLL_WIDE",
        "graphic": None,
        "broll": None,
        "sfx": ["sfx_whoosh_punchy.wav"],
        "label": "Point 2A - Solar salespeople won't tell you"
    },
    {
        "clip": "CAM_20260922170213_0007_D.MP4",
        "in_sec": 8.60,
        "out_sec": 12.90,
        "layout": "A_ROLL_PUNCH",
        "graphic": None,
        "broll": None,
        "sfx": ["sfx_whoosh_punchy.wav", ("sfx_sub_bass_punchy.wav", 1.2)],
        "label": "Point 2B - AC matches the sun (punch-in)"
    },

    # Take 4 (CAM_20260922210303_0008_D.MP4) - Island Weather & Direct DC Hybrid Setup (53.7s - 101.9s)
    {
        "clip": "CAM_20260922210303_0008_D.MP4",
        "in_sec": 3.10,
        "out_sec": 10.60,
        "layout": "PIP_BUBBLE_BROLL",
        "graphic": None,
        "broll": "broll_solar_roof.mp4",
        "sfx": ["sfx_click_punchy.wav"],
        "label": "Point 3A - Weather #1: Hot sun (PiP Solar B-roll)"
    },
    {
        "clip": "CAM_20260922210303_0008_D.MP4",
        "in_sec": 10.60,
        "out_sec": 18.50,
        "layout": "PIP_BUBBLE_BROLL",
        "graphic": None,
        "broll": "broll_caribbean_storm.mp4",
        "sfx": ["sfx_click_punchy.wav"],
        "label": "Point 3B - Weather #2: Rain in hot sun (PiP Storm B-roll)"
    },
    {
        "clip": "CAM_20260922210303_0008_D.MP4",
        "in_sec": 18.50,
        "out_sec": 28.50,
        "layout": "PIP_BUBBLE_GRAPHIC",
        "graphic": "card_schematic_obsidian.png",
        "broll": None,
        "sfx": ["sfx_pulse_punchy.wav"],
        "label": "Point 3C - 3 to 4 panels direct (PiP Schematic)"
    },
    {
        "clip": "CAM_20260922210303_0008_D.MP4",
        "in_sec": 28.50,
        "out_sec": 35.80,
        "layout": "A_ROLL_PUNCH",
        "graphic": None,
        "broll": None,
        "sfx": ["sfx_whoosh_punchy.wav", ("sfx_sub_bass_punchy.wav", 1.0)],
        "label": "Point 3D - Free cooling powered by sun (punch-in)"
    },
    {
        "clip": "CAM_20260922210303_0008_D.MP4",
        "in_sec": 35.80,
        "out_sec": 44.90,
        "layout": "PIP_BUBBLE_BROLL",
        "graphic": None,
        "broll": "broll_ac_condenser.mp4",
        "sfx": ["sfx_click_punchy.wav"],
        "label": "Point 3E - Hybrid grid plug for night (PiP Condenser B-roll)"
    },

    # Take 5 (CAM_20260922210445_0009_D.MP4) - Zero Backfeed, No Bureaucracy & 18-Mo Payback (101.9s - 126.5s)
    {
        "clip": "CAM_20260922210445_0009_D.MP4",
        "in_sec": 0.50,
        "out_sec": 11.20,
        "layout": "PIP_BUBBLE_GRAPHIC",
        "graphic": "card_autonomy_obsidian.png",
        "broll": None,
        "sfx": ["sfx_click_punchy.wav"],
        "label": "Point 4A - Zero backfeed smart system (PiP Autonomy)"
    },
    {
        "clip": "CAM_20260922210445_0009_D.MP4",
        "in_sec": 11.20,
        "out_sec": 19.50,
        "layout": "A_ROLL_PUNCH",
        "graphic": None,
        "broll": None,
        "sfx": ["sfx_whoosh_punchy.wav"],
        "label": "Point 4B - No T&TEC permission needed (punch-in)"
    },
    {
        "clip": "CAM_20260922210445_0009_D.MP4",
        "in_sec": 19.50,
        "out_sec": 25.10,
        "layout": "PIP_BUBBLE_GRAPHIC",
        "graphic": "card_autonomy_obsidian.png",
        "broll": None,
        "sfx": ["sfx_click_punchy.wav"],
        "label": "Point 4C - 1.5 to 2 year payback (PiP Autonomy)"
    },

    # Take 6 (CAM_20260922210748_0010_D.MP4) - Outro & High-Engagement Island CTA (126.5s - 139.1s)
    {
        "clip": "CAM_20260922210748_0010_D.MP4",
        "in_sec": 0.50,
        "out_sec": 7.00,
        "layout": "A_ROLL_WIDE",
        "graphic": None,
        "broll": None,
        "sfx": ["sfx_whoosh_punchy.wav"],
        "label": "CTA 1A - What does your bill look like?"
    },
    {
        "clip": "CAM_20260922210748_0010_D.MP4",
        "in_sec": 7.00,
        "out_sec": 14.50,
        "layout": "A_ROLL_PUNCH",
        "graphic": None,
        "broll": None,
        "sfx": ["sfx_click_punchy.wav"],
        "label": "CTA 1B - Send DM for payback calculation (punch-in)"
    },
    {
        "clip": "CAM_20260922210748_0010_D.MP4",
        "in_sec": 14.50,
        "out_sec": 18.60,
        "layout": "A_ROLL_WIDE",
        "graphic": None,
        "broll": None,
        "sfx": ["sfx_whoosh_punchy.wav"],
        "label": "CTA 1C - Follow for more"
    }
]


def render_individual_segments() -> List[Path]:
    """Renders each segment using the high-retention layout engine, perfectly conformed to 30fps yuv420p."""
    segment_files = []
    print(f"Cutting and compositing {len(UPGRADED_EDL)} layout segments...")

    mask_path = MASKS_DIR / "circle_mask_400.png"
    ring_path = MASKS_DIR / "circle_ring_400.png"

    for i, seg in enumerate(UPGRADED_EDL):
        raw_clip = RAW_DIR / seg["clip"]
        out_clip = SCRATCH_DIR / f"seg_{i:02d}.mp4"
        duration = round(seg["out_sec"] - seg["in_sec"], 2)

        if seg["layout"] == "A_ROLL_WIDE":
            # 1.0x wide vertical center crop
            vf = "crop=2160:3840:(in_w-2160)/2:0,scale=1080:1920,fps=30,format=yuv420p"
            cmd = [
                "ffmpeg", "-y",
                "-ss", str(seg["in_sec"]),
                "-t", str(duration),
                "-i", str(raw_clip),
                "-vf", vf,
                "-r", "30",
                "-pix_fmt", "yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(out_clip)
            ]

        elif seg["layout"] == "A_ROLL_PUNCH":
            # 1.20x close-up punch-in on face
            vf = "crop=1800:3200:(in_w-1800)/2:in_h*0.06,scale=1080:1920,fps=30,format=yuv420p"
            cmd = [
                "ffmpeg", "-y",
                "-ss", str(seg["in_sec"]),
                "-t", str(duration),
                "-i", str(raw_clip),
                "-vf", vf,
                "-r", "30",
                "-pix_fmt", "yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(out_clip)
            ]

        elif seg["layout"] == "PIP_BUBBLE_BROLL":
            # Envato stock B-roll background + creator in circular bubble at X:630, Y:1220
            broll_file = BROLL_DIR / seg["broll"]
            filter_complex = (
                "[0:v]crop=1600:1600:(in_w-1600)/2:in_h*0.12,scale=400:400,fps=30,setpts=PTS-STARTPTS,format=rgba[face];"
                "[2:v]format=gray,fps=30,setpts=PTS-STARTPTS[mask];"
                "[face][mask]alphamerge[face_circ];"
                "[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setpts=PTS-STARTPTS[bg];"
                "[bg][face_circ]overlay=630:1220:format=auto:shortest=1[comp1];"
                "[comp1][3:v]overlay=615:1205:format=auto:shortest=1,fps=30,format=yuv420p[outv]"
            )
            cmd = [
                "ffmpeg", "-y",
                "-ss", str(seg["in_sec"]),
                "-t", str(duration),
                "-i", str(raw_clip),
                "-stream_loop", "-1", "-ss", "1", "-t", str(duration),
                "-i", str(broll_file),
                "-loop", "1", "-t", str(duration),
                "-i", str(mask_path),
                "-loop", "1", "-t", str(duration),
                "-i", str(ring_path),
                "-filter_complex", filter_complex,
                "-map", "[outv]", "-map", "0:a",
                "-r", "30",
                "-pix_fmt", "yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(out_clip)
            ]

        elif seg["layout"] == "PIP_BUBBLE_GRAPHIC":
            # Obsidian glassmorphic card background + creator in circular bubble at X:630, Y:1220
            graphic_file = GRAPHICS_DIR / seg["graphic"]
            filter_complex = (
                "[0:v]crop=1600:1600:(in_w-1600)/2:in_h*0.12,scale=400:400,fps=30,setpts=PTS-STARTPTS,format=rgba[face];"
                "[2:v]format=gray,fps=30,setpts=PTS-STARTPTS[mask];"
                "[face][mask]alphamerge[face_circ];"
                "[1:v]scale=1080:1920,fps=30,setpts=PTS-STARTPTS[bg];"
                "[bg][face_circ]overlay=630:1220:format=auto:shortest=1[comp1];"
                "[comp1][3:v]overlay=615:1205:format=auto:shortest=1,fps=30,format=yuv420p[outv]"
            )
            cmd = [
                "ffmpeg", "-y",
                "-ss", str(seg["in_sec"]),
                "-t", str(duration),
                "-i", str(raw_clip),
                "-loop", "1", "-t", str(duration),
                "-i", str(graphic_file),
                "-loop", "1", "-t", str(duration),
                "-i", str(mask_path),
                "-loop", "1", "-t", str(duration),
                "-i", str(ring_path),
                "-filter_complex", filter_complex,
                "-map", "[outv]", "-map", "0:a",
                "-r", "30",
                "-pix_fmt", "yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(out_clip)
            ]
        else:
            raise ValueError(f"Unknown layout: {seg['layout']}")

        res = subprocess.run(cmd, capture_output=True)
        if res.returncode != 0:
            print(f"Error on segment {i}: {res.stderr.decode('utf-8', errors='ignore')}")
            raise RuntimeError(f"FFmpeg failed on segment {i}")

        segment_files.append(out_clip)
        print(f"  [{i+1:02d}/{len(UPGRADED_EDL)}] {seg['label']} ({duration}s) -> {seg['layout']}")

    return segment_files


def concatenate_segments(segment_files: List[Path]) -> Path:
    """Concatenates all segments into rough cut."""
    concat_list = SCRATCH_DIR / "concat_list.txt"
    with open(concat_list, "w") as f:
        for seg in segment_files:
            f.write(f"file '{seg.name}'\n")

    rough_cut = SCRATCH_DIR / "rough_cut_upgraded.mp4"
    print(f"Concatenating all segments into {rough_cut}...")
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_list),
        "-c", "copy",
        str(rough_cut)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return rough_cut


def build_tactile_sfx_track(total_duration_sec: float) -> Path:
    """Creates a sample-accurate, mixed tactile SFX audio track matching every cut and key revelation."""
    out_sfx = SCRATCH_DIR / "sfx_composite.wav"
    total_samples = int(SAMPLE_RATE * (total_duration_sec + 2.0))
    sfx_track = np.zeros(total_samples, dtype=np.float32)

    # Preload punchy normalized SFX waveforms
    sfx_cache = {}
    for sfx_name in ["sfx_whoosh_punchy.wav", "sfx_click_punchy.wav", "sfx_sub_bass_punchy.wav", "sfx_pulse_punchy.wav"]:
        sfx_path = SFX_DIR / sfx_name
        if sfx_path.exists():
            with wave.open(str(sfx_path), "rb") as wf:
                data = wf.readframes(wf.getnframes())
                sfx_cache[sfx_name] = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32767.0
        else:
            print(f"Warning: SFX file not found: {sfx_path}")

    current_time = 0.0
    for seg in UPGRADED_EDL:
        duration = seg["out_sec"] - seg["in_sec"]
        for item in seg.get("sfx", []):
            if isinstance(item, tuple):
                name, offset = item
                event_time = current_time + offset
            else:
                name = item
                event_time = current_time

            if name in sfx_cache:
                waveform = sfx_cache[name]
                start_sample = int(event_time * SAMPLE_RATE)
                end_sample = min(total_samples, start_sample + len(waveform))
                copy_len = end_sample - start_sample
                if copy_len > 0:
                    sfx_track[start_sample:end_sample] += waveform[:copy_len] * 0.90

        current_time += duration

    # Clamp and save
    sfx_track = np.clip(sfx_track, -1.0, 1.0)
    pcm_data = (sfx_track * 32767).astype(np.int16)
    with wave.open(str(out_sfx), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm_data.tobytes())

    print(f"Built sample-accurate studio tactile SFX track: {out_sfx}")
    return out_sfx


def master_audio(rough_cut: Path, total_duration_sec: float) -> Path:
    """Master multi-track broadcast audio: Voice (-14 LUFS) + Lo-Fi bed (-24 dB) + Tactile SFX (-8 dBFS)."""
    # 1. Extract voice audio
    voice_raw = SCRATCH_DIR / "voice_raw.wav"
    subprocess.run([
        "ffmpeg", "-y", "-i", str(rough_cut),
        "-vn", "-ac", "1", "-ar", "48000",
        str(voice_raw)
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 2. Master dialogue with 80Hz highpass, compand, and loudnorm (-14.0 LUFS)
    voice_mastered = SCRATCH_DIR / "voice_mastered.wav"
    subprocess.run([
        "ffmpeg", "-y", "-i", str(voice_raw),
        "-af", "highpass=f=80,compand=attacks=0.02:decays=0.15:points=-60/-60|-24/-18|-12/-8|0/-2,loudnorm=I=-14.0:LRA=10.0:TP=-1.0",
        str(voice_mastered)
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # 3. Build tactile SFX track
    sfx_track = build_tactile_sfx_track(total_duration_sec)

    # 4. Lo-Fi music bed
    lofi_bed = MUSIC_DIR / "music_bed_lofi.wav"

    # 5. Composite audio mix
    final_audio = SCRATCH_DIR / "master_audio_composite.wav"
    mix_filter = (
        "[0:a]volume=1.0[voice];"
        "[1:a]volume=0.05[lofi];"
        "[2:a]volume=0.95[sfx];"
        "[voice][lofi][sfx]amix=inputs=3:duration=first:dropout_transition=2[aout]"
    )
    cmd = [
        "ffmpeg", "-y",
        "-i", str(voice_mastered),
        "-stream_loop", "-1", "-i", str(lofi_bed),
        "-i", str(sfx_track),
        "-filter_complex", mix_filter,
        "-map", "[aout]",
        "-t", str(total_duration_sec),
        str(final_audio)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Mastered multi-track composite audio: {final_audio}")
    return final_audio


def assemble_final_video():
    print("=" * 65)
    print("STARTING UPGRADED HIGH-RETENTION MASTER VIDEO ASSEMBLY (CUT V3)")
    print("=" * 65)

    # 1. Generate obsidian graphics suite
    generate_all_obsidian_graphics()

    # 2. Render each calibrated layout segment
    segment_files = render_individual_segments()

    # 3. Concatenate video rough cut
    rough_cut = concatenate_segments(segment_files)

    # Calculate total duration
    total_dur = sum(seg["out_sec"] - seg["in_sec"] for seg in UPGRADED_EDL)
    print(f"Total video duration: {total_dur:.2f} seconds")

    # 4. Generate frame-accurate acoustic ASS subtitles (-90ms lead-in)
    aligner = AcousticSubtitleAligner()
    ass_path = SCRATCH_DIR / "subtitles_acoustic.ass"
    aligner.generate_kinetic_ass(UPGRADED_EDL, str(ass_path), lead_in_offset=-0.09)

    # 5. Master composite audio
    master_audio_file = master_audio(rough_cut, total_dur)

    # 6. Final composite pass with burned acoustic subtitles and obsidian header/CTA pills
    export_path = EXPORTS_DIR / "2026-09-22_Renewable_Energy_NEGATIVE_FRAMING_APPROVED.mp4"
    hook_pill = GRAPHICS_DIR / "card_hook_pill.png"
    cta_pill = GRAPHICS_DIR / "card_cta.png"

    # ASS subtitles path formatted for ffmpeg (escaped colons and backslashes)
    ass_filter_path = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")

    filter_complex = (
        f"[0:v]subtitles='{ass_filter_path}'[vsub];"
        f"[vsub][2:v]overlay=0:0:enable='between(t,0,15.2)'[v1];"
        f"[v1][3:v]overlay=0:0:enable='between(t,126.5,{total_dur})'[vout]"
    )

    print(f"\nRendering final master delivery -> {export_path}...")
    cmd = [
        "ffmpeg", "-y",
        "-i", str(rough_cut),
        "-i", str(master_audio_file),
        "-i", str(hook_pill),
        "-i", str(cta_pill),
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-map", "1:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(export_path)
    ]

    subprocess.run(cmd, check=True)
    file_size_mb = export_path.stat().st_size / (1024 * 1024)
    print(f"\nUPGRADED PRODUCTION MASTER RENDER COMPLETE!")
    print(f"File: {export_path} ({file_size_mb:.2f} MB, {total_dur:.2f}s)")

    # 7. Extract verification frames
    print("Extracting verification review frames...")
    test_stamps = [
        (2.0, "frame_01_hook_wide.jpg"),
        (7.0, "frame_02_hook_punch.jpg"),
        (13.0, "frame_03_pip_solar_roof.jpg"),
        (37.0, "frame_04_pip_rates_card.jpg"),
        (57.5, "frame_05_pip_hotsun_solar.jpg"),
        (65.0, "frame_06_pip_storm_rain.jpg"),
        (74.5, "frame_07_pip_schematic_card.jpg"),
        (91.0, "frame_08_pip_ac_condenser.jpg"),
        (100.0, "frame_09_pip_autonomy_card.jpg"),
        (130.0, "frame_10_cta_punch_pill.jpg")
    ]
    for ts, fname in test_stamps:
        out_f = EXPORTS_DIR / fname
        subprocess.run([
            "ffmpeg", "-y", "-accurate_seek", "-ss", str(ts), "-i", str(export_path),
            "-vframes", "1", str(out_f)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"  Captured: {out_f}")


if __name__ == "__main__":
    assemble_final_video()
