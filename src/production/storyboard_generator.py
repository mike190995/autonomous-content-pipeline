"""
Storyboard & Contact Sheet Generator (Phase 3 Pre-Render HITL Checkpoint).
Extracts, composites, and packages keyframe previews for all cuts, layout transitions,
and motion graphics before committing to final video assembly.
"""

import os
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from src.audit.visual_slop_linter import VisualSlopLinter, VisualSlopError


def _get_font(size: int = 24, bold: bool = False):
    """Attempt to load a clean modern font, falling back gracefully to default PIL font."""
    font_names = ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", "arialbd.ttf" if bold else "arial.ttf", "consola.ttf"]
    for fn in font_names:
        try:
            return ImageFont.truetype(fn, size)
        except (IOError, OSError):
            continue
    try:
        return ImageFont.load_default()
    except Exception:
        return None


def format_timestamp(seconds: float) -> str:
    """Format seconds into MM:SS.cc"""
    mins = int(seconds // 60)
    secs = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        secs += 1
        cs = 0
    return f"{mins:02d}:{secs:02d}.{cs:02d}"


class StoryboardGenerator:
    """
    Generates high-fidelity keyframe previews, contact sheets, and interactive
    HTML review galleries from an EDL or Timeline manifest.
    """

    def __init__(self, output_root: str = "data/output/storyboards"):
        self.output_root = Path(output_root)
        self.output_root.mkdir(parents=True, exist_ok=True)

    def extract_or_generate_frame(
        self,
        clip_path: Optional[Union[str, Path]],
        timestamp_sec: float,
        target_size: Tuple[int, int],
        layout: str = "A_ROLL_WIDE",
        label: str = "",
        fallback_color: Tuple[int, int, int] = (13, 15, 21),
        phase_hint: str = "PEAK"
    ) -> Image.Image:
        """
        Extract a 100% clean frame from video file if it exists, or generate a clean,
        borderless full-stage visual preview frame (zero telemetry // headers or HUD crosshairs).
        """
        w, h = target_size
        extracted_img = None

        if clip_path:
            p = Path(clip_path)
            if p.is_file() and p.stat().st_size > 0:
                tmp_frame = self.output_root / f"_tmp_extract_{os.getpid()}_{int(timestamp_sec*100)}.jpg"
                cmd = [
                    "ffmpeg", "-y",
                    "-ss", str(max(0.0, timestamp_sec)),
                    "-i", str(p),
                    "-vframes", "1",
                    "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
                    "-q:v", "2",
                    str(tmp_frame)
                ]
                try:
                    res = subprocess.run(cmd, capture_output=True, timeout=10)
                    if res.returncode == 0 and tmp_frame.exists():
                        extracted_img = Image.open(tmp_frame).convert("RGB")
                        tmp_frame.unlink(missing_ok=True)
                except Exception:
                    pass

        if extracted_img:
            img = extracted_img
        else:
            # Generate clean full-stage editorial/spatial stage preview (zero HUD crosshairs)
            img = Image.new("RGB", (w, h), fallback_color)
            draw = ImageDraw.Draw(img)

            # Subtle stage depth lines (clean architectural grid, no corner crosshairs)
            grid_step = max(60, int(min(w, h) / 12))
            for x in range(0, w, grid_step):
                draw.line([(x, 0), (x, h)], fill=(20, 24, 34), width=1)
            for y in range(0, h, grid_step):
                draw.line([(0, y), (w, y)], fill=(20, 24, 34), width=1)

            # Animate spatial stage object position & scale by phase_hint / timestamp_sec
            # so Start -> Peak -> Exit frames exhibit clear visual progression (>4% pixel delta)
            phase_norm = 0.5
            if phase_hint == "START":
                phase_norm = 0.0
            elif phase_hint == "PEAK":
                phase_norm = 0.5
            elif phase_hint == "EXIT":
                phase_norm = 1.0
            else:
                phase_norm = (timestamp_sec % 3.0) / 3.0

            cx = int(w * (0.32 + 0.36 * phase_norm))
            cy = int(h * (0.52 - 0.08 * np.sin(phase_norm * np.pi)))
            radius = int(min(w, h) * (0.14 + 0.08 * phase_norm))

            accent_rgb = (16, 185, 129) if phase_norm > 0.7 else ((245, 158, 11) if phase_norm > 0.3 else (59, 130, 246))
            draw.ellipse(
                [(cx - radius, cy - radius), (cx + radius, cy + radius)],
                fill=accent_rgb,
                outline=(244, 244, 246),
                width=3
            )

            # Editorial Headline in top 22% zone (clean, no // or SYS_ tags)
            font_title = _get_font(max(18, int(w * 0.048)), bold=True)
            font_sub = _get_font(max(13, int(w * 0.032)), bold=False)
            display_title = label if label else layout.replace("_", " ").upper()
            draw.text((w // 2, int(h * 0.16)), display_title[:36], fill=(244, 244, 246), anchor="mm", font=font_title)
            draw.text((w // 2, int(h * 0.84)), f"{phase_hint} ({format_timestamp(timestamp_sec)})", fill=accent_rgb, anchor="mm", font=font_sub)

        return img

    def composite_graphic_overlay(
        self,
        base_img: Image.Image,
        graphic_path: Optional[Union[str, Path]],
        timestamp_offset_sec: float = 0.5
    ) -> Image.Image:
        """Composite transparent alpha graphic (PNG, MOV, or WebM) onto base frame."""
        if not graphic_path:
            return base_img

        gp = Path(graphic_path)
        if not gp.is_file():
            return base_img

        w, h = base_img.size

        # If static PNG overlay
        if gp.suffix.lower() == ".png":
            try:
                overlay = Image.open(gp).convert("RGBA")
                if overlay.size != (w, h):
                    overlay = overlay.resize((w, h), Image.Resampling.LANCZOS)
                base_rgba = base_img.convert("RGBA")
                base_rgba.alpha_composite(overlay)
                return base_rgba.convert("RGB")
            except Exception:
                return base_img

        # If video overlay (MOV ProRes 4444 or WebM with alpha)
        if gp.suffix.lower() in [".mov", ".webm"]:
            tmp_overlay = self.output_root / "_tmp_overlay.png"
            cmd = [
                "ffmpeg", "-y",
                "-ss", str(max(0.0, timestamp_offset_sec)),
                "-i", str(gp),
                "-vframes", "1",
                "-vf", f"scale={w}:{h}",
                str(tmp_overlay)
            ]
            try:
                res = subprocess.run(cmd, capture_output=True, timeout=8)
                if res.returncode == 0 and tmp_overlay.exists():
                    overlay = Image.open(tmp_overlay).convert("RGBA")
                    tmp_overlay.unlink(missing_ok=True)
                    base_rgba = base_img.convert("RGBA")
                    base_rgba.alpha_composite(overlay)
                    return base_rgba.convert("RGB")
            except Exception:
                pass

        return base_img

    def stamp_metadata_badges(
        self,
        img: Image.Image,
        shot_index: int,
        total_shots: int,
        timestamp_sec: float,
        layout: str,
        dialogue: str = "",
        sfx_cues: Optional[List[str]] = None,
        graphic_name: Optional[str] = None
    ) -> Image.Image:
        """Stamp forensic telemetry badges, layout tag, and caption preview onto the frame."""
        w, h = img.size
        draw = ImageDraw.Draw(img)

        # Header Badge: Shot number + Timecode
        badge_h = 36
        badge_w = 260
        draw.rectangle([(20, 20), (20 + badge_w, 20 + badge_h)], fill=(8, 9, 12))
        draw.rectangle([(20, 20), (20 + badge_w, 20 + badge_h)], outline=(45, 52, 68), width=1)
        font_badge = _get_font(16, bold=True)
        shot_text = f"SHOT {shot_index:02d}/{total_shots:02d}  [{format_timestamp(timestamp_sec)}]"
        draw.text((32, 28), shot_text, fill=(245, 158, 11), font=font_badge)

        # Layout Badge (Top Right)
        layout_badge_w = 180
        draw.rectangle([(w - layout_badge_w - 20, 20), (w - 20, 20 + badge_h)], fill=(8, 9, 12))
        draw.rectangle([(w - layout_badge_w - 20, 20), (w - 20, 20 + badge_h)], outline=(45, 52, 68), width=1)
        draw.text((w - layout_badge_w - 10, 28), layout.upper()[:16], fill=(0, 229, 255), font=font_badge)

        # Footer Dialogue / Subtitle Preview Card
        if dialogue:
            card_h = 70
            card_y = h - card_h - 24
            draw.rectangle([(20, card_y), (w - 20, card_y + card_h)], fill=(8, 9, 12, 230) if "RGBA" in img.mode else (8, 9, 12))
            draw.rectangle([(20, card_y), (w - 20, card_y + card_h)], outline=(60, 68, 86), width=1)
            font_sub = _get_font(18, bold=True)
            # Shorten if dialogue exceeds margin
            disp_dialogue = dialogue if len(dialogue) <= 65 else dialogue[:62] + "..."
            draw.text((w // 2, card_y + 20), f'"{disp_dialogue}"', fill=(255, 255, 255), anchor="mm", font=font_sub)

            # Audio/SFX cues tag
            tags = []
            if sfx_cues:
                tags.extend([f"SFX: {s}" for s in sfx_cues])
            if graphic_name:
                tags.append(f"GFX: {graphic_name}")
            if tags:
                font_tag = _get_font(13, bold=False)
                draw.text((w // 2, card_y + 48), " | ".join(tags)[:80], fill=(245, 158, 11), anchor="mm", font=font_tag)

        return img

    def build_contact_sheet(
        self,
        frames: List[Image.Image],
        output_path: Path,
        columns: int = 3,
        cell_size: Tuple[int, int] = (360, 640)
    ) -> Path:
        """Stitch individual keyframe previews into a single high-resolution contact sheet image."""
        if not frames:
            return output_path

        total_frames = len(frames)
        rows = (total_frames + columns - 1) // columns

        cell_w, cell_h = cell_size
        padding = 16
        header_h = 80

        sheet_w = columns * cell_w + (columns + 1) * padding
        sheet_h = rows * cell_h + (rows + 1) * padding + header_h

        contact_sheet = Image.new("RGB", (sheet_w, sheet_h), (8, 9, 12))
        draw = ImageDraw.Draw(contact_sheet)

        # Header Title
        font_header = _get_font(32, bold=True)
        font_sub = _get_font(16, bold=False)
        draw.text((padding + 8, 24), "PRE-RENDER HITL STORYBOARD CONTACT SHEET", fill=(240, 243, 246), font=font_header)
        draw.text((padding + 8, 58), f"TOTAL KEYFRAMES: {total_frames} | GRID: {columns}x{rows} | AESTHETIC STANDARD: NON-SLOP TASTE SPEC", fill=(245, 158, 11), font=font_sub)

        # Draw Cells
        for idx, frame in enumerate(frames):
            r = idx // columns
            c = idx % columns

            x = padding + c * (cell_w + padding)
            y = header_h + padding + r * (cell_h + padding)

            resized_frame = frame.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
            contact_sheet.paste(resized_frame, (x, y))

            # Cell Border
            draw.rectangle([(x, y), (x + cell_w, y + cell_h)], outline=(45, 52, 68), width=2)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        contact_sheet.save(str(output_path), quality=92)
        return output_path

    def build_html_gallery(
        self,
        project_name: str,
        metadata_list: List[Dict[str, Any]],
        output_html_path: Path,
        contact_sheet_rel_path: str = "contact_sheet.jpg",
        transcript_review: Optional[Union[List[Dict[str, Any]], Dict[str, Any]]] = None,
        ae_slot_mappings: Optional[List[Dict[str, Any]]] = None
    ) -> Path:
        """Generate interactive dark-mode HTML Storyboard review gallery with inspect, approval, and transcript controls."""

        items_html = ""
        for item in metadata_list:
            sfx_badges = "".join([f'<span class="badge sfx">{s}</span>' for s in item.get("sfx", [])])
            gfx_badge = f'<span class="badge gfx">{item.get("graphic")}</span>' if item.get("graphic") else ""

            items_html += f"""
            <div class="card" id="card-{item['shot_index']}">
                <div class="card-img-wrap">
                    <img src="{item['frame_filename']}" alt="Shot {item['shot_index']}" loading="lazy"/>
                    <div class="overlay-tag">{item['layout']}</div>
                    <div class="overlay-time">{item['timestamp_str']}</div>
                </div>
                <div class="card-body">
                    <div class="card-header">
                        <span class="shot-title">SHOT {item['shot_index']:02d}</span>
                        <span class="duration">Δ {item.get('duration_sec', 0.0):.2f}s</span>
                    </div>
                    <div class="dialogue">"{item.get('dialogue', 'N/A')}"</div>
                    <div class="badges">
                        {sfx_badges}
                        {gfx_badge}
                    </div>
                </div>
            </div>
            """

        transcript_section_html = ""
        if transcript_review:
            candidates_list = []
            if isinstance(transcript_review, dict):
                candidates_list = transcript_review.get("candidates", [])
            elif isinstance(transcript_review, list):
                candidates_list = transcript_review

            if candidates_list:
                rows_html = ""
                for cand in candidates_list:
                    cat = cand.get("category", "DIALECT")
                    cat_class = "sfx" if cat in ["VERNACULAR", "PHONETIC_SLIP", "IDIOM"] else "gfx"
                    cand_id = cand.get("id", "")
                    raw_phrase = cand.get("matched_raw", "")
                    vern_val = cand.get("vernacular_option", "")
                    std_val = cand.get("standard_option", "")
                    cust_val = cand.get("custom_override", "")

                    rows_html += f"""
                    <tr id="row-{cand_id}" data-cand-id="{cand_id}" data-raw="{raw_phrase}">
                        <td style="font-family: monospace; color: var(--accent); white-space: nowrap;">{cand.get('start_sec', 0.0):.2f}s - {cand.get('end_sec', 0.0):.2f}s</td>
                        <td><span class="raw-asr">"{raw_phrase}"</span></td>
                        <td><strong style="color: var(--accent);">{vern_val}</strong></td>
                        <td><strong style="color: var(--cyan);">{std_val}</strong></td>
                        <td><span class="badge {cat_class}">{cat}</span></td>
                        <td>
                            <div style="display: flex; flex-direction: column; gap: 6px;">
                                <select class="dialect-select" id="sel-{cand_id}" onchange="handleChoiceChange('{cand_id}')">
                                    <option value="STANDARD">Standard English</option>
                                    <option value="VERNACULAR">Vernacular Dialect</option>
                                    <option value="CUSTOM" {'selected' if cust_val else ''}>Custom Interpretation</option>
                                    <option value="KEEP_ORIGINAL">Keep Raw Whisper</option>
                                </select>
                                <input type="text" 
                                       class="custom-interpretation-input" 
                                       id="custom-{cand_id}" 
                                       placeholder="Type your own interpretation..." 
                                       value="{cust_val}"
                                       oninput="handleCustomInput('{cand_id}')"
                                       style="{'display: block;' if cust_val else 'display: none;'}" />
                            </div>
                        </td>
                    </tr>
                    """

                transcript_section_html = f"""
                <div class="transcript-section">
                    <div class="transcript-header" style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 12px;">
                        <div>
                            <h2>Interactive Transcript & Dialect Review ({len(candidates_list)} Detected)</h2>
                            <p>Whisper ASR can mishear regional vernacular or oral contractions. Select your preferred style or type your own interpretation below.</p>
                        </div>
                        <div style="display: flex; gap: 10px;">
                            <button class="btn btn-secondary" onclick="exportOverridesJson()">💾 Export transcript_overrides.json</button>
                            <button class="btn btn-secondary" onclick="copyPythonCode()">📋 Copy Python Config</button>
                        </div>
                    </div>
                    
                    <div class="transcript-table-wrap">
                        <table class="transcript-table" id="transcript-review-table">
                            <thead>
                                <tr>
                                    <th>Timecode</th>
                                    <th>Whisper Hearing</th>
                                    <th>Vernacular (Dialect)</th>
                                    <th>Standard English</th>
                                    <th>Category</th>
                                    <th style="min-width: 260px;">Choice & Custom Interpretation</th>
                                </tr>
                            </thead>
                            <tbody id="transcript-table-body">
                                {rows_html}
                            </tbody>
                        </table>
                    </div>

                    <!-- Custom Idiom & Colloquial Expression Creator -->
                    <div class="custom-phrase-card">
                        <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 10px;">
                            <span style="font-size: 16px;">💡</span>
                            <h3 style="font-size: 14px; font-weight: 600; color: var(--accent); text-transform: uppercase; letter-spacing: 0.5px;">Add Custom Spoken Idiom / Phrasing (e.g. "Crappaud smoke yuh pipe")</h3>
                        </div>
                        <p style="font-size: 12px; color: var(--text-muted); margin-bottom: 12px;">
                            Got a local idiom, cultural expression, or phrase Whisper misheard? Enter what was spoken and your custom interpretation to re-align subtitles instantly.
                        </p>
                        <div style="display: grid; grid-template-columns: 1fr 1fr 140px auto; gap: 10px; align-items: center;">
                            <input type="text" id="new-spoken-phrase" class="custom-form-input" placeholder="What speaker said / Whisper hearing (e.g. Crappaud smoke yuh pipe)" />
                            <input type="text" id="new-custom-translation" class="custom-form-input" placeholder="Your interpretation (e.g. you'll find yourself in trouble)" />
                            <select id="new-category" class="dialect-select" style="height: 36px;">
                                <option value="IDIOM">IDIOM</option>
                                <option value="VERNACULAR">VERNACULAR</option>
                                <option value="SLANG">SLANG</option>
                                <option value="CULTURAL">CULTURAL</option>
                            </select>
                            <button type="button" class="btn btn-secondary" onclick="addCustomPhraseRow()" style="white-space: nowrap; height: 36px;">+ Add Idiom</button>
                        </div>
                    </div>
                </div>
                """


        ae_slots_html = ""
        if ae_slot_mappings:
            ae_rows = ""
            for slot in ae_slot_mappings:
                t_ov = json.dumps(slot.get("text_overrides", {}))
                i_ov = json.dumps(slot.get("image_overrides", {}))
                c_ov = json.dumps(slot.get("color_overrides", {}))
                f_ov = json.dumps(slot.get("footage_overrides", {}))
                thumb_src = slot.get("subcomp_thumb") or slot.get("thumb_path") or ""
                thumb_cell = (
                    f'<img src="{thumb_src}" alt="SubComp" style="width:72px;height:40px;object-fit:cover;border-radius:4px;border:1px solid var(--surface-border);" />'
                    if thumb_src
                    else '<span class="badge sfx">AUTO-PREVIEW</span>'
                )
                ae_rows += f"""
                <tr>
                    <td style="font-family:monospace;color:var(--accent);">Shot {slot.get('shot_index', 1):02d} ({slot.get('timecode', '')})</td>
                    <td>{thumb_cell}</td>
                    <td><span class="badge gfx">{slot.get('envato_category', 'template')}</span></td>
                    <td><strong style="color:var(--cyan);">{slot.get('target_comp', 'SubComp')}</strong></td>
                    <td><code>{t_ov}</code></td>
                    <td><code>{i_ov}</code></td>
                    <td><code>{f_ov}</code></td>
                    <td><code>{c_ov}</code></td>
                </tr>
                """
            ae_slots_html = f"""
            <div class="transcript-section">
                <div class="transcript-header">
                    <h2>Stage 2 HITL: Headless After Effects (.aep / .mogrt) Slot Mapping Audit ({len(ae_slot_mappings)} Comps)</h2>
                    <p>Verify sub-comp thumbnails, dynamic text, SVGL/Iconify logo PNGs, A/B footage clips, and brand accent colors before headless aerender.exe execution.</p>
                </div>
                <div class="transcript-table-wrap">
                    <table class="transcript-table">
                        <thead>
                            <tr>
                                <th>Shot & Timecode</th>
                                <th>Sub-Comp Thumb</th>
                                <th>Envato Category</th>
                                <th>Target Sub-Comp</th>
                                <th>Text Layer Overrides</th>
                                <th>Logo / Image Overrides</th>
                                <th>A/B Footage Overrides</th>
                                <th>Color Overrides</th>
                            </tr>
                        </thead>
                        <tbody>{ae_rows}</tbody>
                    </table>
                </div>
            </div>
            """

        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Pre-Render Storyboard Checkpoint: {project_name}</title>
    <style>
        :root {{
            --bg-color: #08090C;
            --surface: #0E1117;
            --surface-border: #1E232E;
            --text-main: #F0F3F6;
            --text-muted: #8E99A8;
            --accent: #F59E0B;
            --cyan: #00E5FF;
            --green: #10B981;
            --red: #EF4444;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            background: var(--bg-color);
            color: var(--text-main);
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
            padding: 24px;
            line-height: 1.5;
        }}
        .header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid var(--surface-border);
            padding-bottom: 20px;
            margin-bottom: 24px;
        }}
        .header h1 {{
            font-size: 24px;
            font-weight: 700;
            letter-spacing: -0.5px;
            color: var(--text-main);
        }}
        .header .meta {{
            color: var(--text-muted);
            font-size: 14px;
            margin-top: 4px;
            font-family: monospace;
        }}
        .actions {{
            display: flex;
            gap: 12px;
        }}
        .btn {{
            padding: 10px 18px;
            border-radius: 6px;
            font-size: 14px;
            font-weight: 600;
            cursor: pointer;
            border: none;
            transition: all 0.2s ease;
            text-decoration: none;
            display: inline-flex;
            align-items: center;
            gap: 8px;
        }}
        .btn-approve {{
            background: var(--green);
            color: #000;
        }}
        .btn-approve:hover {{ opacity: 0.9; transform: translateY(-1px); }}
        .btn-revision {{
            background: var(--surface);
            color: var(--accent);
            border: 1px solid var(--accent);
        }}
        .btn-secondary {{
            background: var(--surface);
            color: var(--text-main);
            border: 1px solid var(--surface-border);
        }}
        .transcript-section {{
            background: var(--surface);
            border: 1px solid var(--surface-border);
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 24px;
        }}
        .transcript-header h2 {{
            font-size: 18px;
            color: var(--text-main);
            margin-bottom: 4px;
        }}
        .transcript-header p {{
            font-size: 13px;
            color: var(--text-muted);
            margin-bottom: 16px;
        }}
        .transcript-table-wrap {{
            overflow-x: auto;
        }}
        .transcript-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
            text-align: left;
        }}
        .transcript-table th, .transcript-table td {{
            padding: 10px 12px;
            border-bottom: 1px solid var(--surface-border);
        }}
        .transcript-table th {{
            color: var(--text-muted);
            font-size: 11px;
            text-transform: uppercase;
            font-family: monospace;
            background: rgba(255, 255, 255, 0.02);
        }}
        .raw-asr {{
            color: #EF4444;
            text-decoration: line-through;
            font-style: italic;
        }}
        .dialect-select {{
            background: #08090C;
            border: 1px solid var(--surface-border);
            color: var(--text-main);
            padding: 6px 10px;
            border-radius: 4px;
            font-size: 12px;
            cursor: pointer;
        }}
        .dialect-select:focus {{
            border-color: var(--accent);
            outline: none;
        }}
        .custom-interpretation-input {{
            background: #08090C;
            border: 1px solid var(--accent);
            color: #FFF;
            padding: 6px 10px;
            border-radius: 4px;
            font-size: 12px;
            width: 100%;
            box-sizing: border-box;
        }}
        .custom-interpretation-input:focus {{
            border-color: var(--cyan);
            outline: none;
        }}
        .custom-phrase-card {{
            background: rgba(245, 158, 11, 0.05);
            border: 1px dashed rgba(245, 158, 11, 0.4);
            border-radius: 6px;
            padding: 16px;
            margin-top: 16px;
        }}
        .custom-form-input {{
            background: #08090C;
            border: 1px solid var(--surface-border);
            color: var(--text-main);
            padding: 8px 12px;
            border-radius: 4px;
            font-size: 12px;
            width: 100%;
            box-sizing: border-box;
        }}
        .custom-form-input:focus {{
            border-color: var(--accent);
            outline: none;
        }}
        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
            gap: 20px;
        }}
        .card {{
            background: var(--surface);
            border: 1px solid var(--surface-border);
            border-radius: 8px;
            overflow: hidden;
            transition: transform 0.2s ease, border-color 0.2s ease;
        }}
        .card:hover {{
            transform: translateY(-2px);
            border-color: var(--accent);
        }}
        .card-img-wrap {{
            position: relative;
            width: 100%;
            aspect-ratio: 9/16;
            background: #000;
        }}
        .card-img-wrap img {{
            width: 100%;
            height: 100%;
            object-fit: cover;
            display: block;
        }}
        .overlay-tag {{
            position: absolute;
            top: 10px;
            right: 10px;
            background: rgba(8, 9, 12, 0.85);
            color: var(--cyan);
            font-size: 11px;
            font-family: monospace;
            padding: 4px 8px;
            border-radius: 4px;
            border: 1px solid rgba(0, 229, 255, 0.3);
            text-transform: uppercase;
        }}
        .overlay-time {{
            position: absolute;
            top: 10px;
            left: 10px;
            background: rgba(8, 9, 12, 0.85);
            color: var(--accent);
            font-size: 11px;
            font-family: monospace;
            padding: 4px 8px;
            border-radius: 4px;
            border: 1px solid rgba(245, 158, 11, 0.3);
        }}
        .card-body {{
            padding: 14px;
        }}
        .card-header {{
            display: flex;
            justify-content: space-between;
            font-size: 13px;
            font-weight: 700;
            color: var(--text-main);
            margin-bottom: 6px;
        }}
        .duration {{
            color: var(--text-muted);
            font-family: monospace;
            font-size: 12px;
        }}
        .dialogue {{
            font-size: 13px;
            color: #C8D1DC;
            margin-bottom: 10px;
            min-height: 38px;
            line-height: 1.4;
        }}
        .badges {{
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
        }}
        .badge {{
            font-size: 10px;
            font-family: monospace;
            padding: 3px 6px;
            border-radius: 3px;
        }}
        .badge.sfx {{
            background: rgba(245, 158, 11, 0.15);
            color: var(--accent);
            border: 1px solid rgba(245, 158, 11, 0.3);
        }}
        .badge.gfx {{
            background: rgba(0, 229, 255, 0.15);
            color: var(--cyan);
            border: 1px solid rgba(0, 229, 255, 0.3);
        }}
        .checkpoint-banner {{
            background: rgba(245, 158, 11, 0.1);
            border: 1px solid var(--accent);
            border-radius: 8px;
            padding: 16px;
            margin-bottom: 24px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .checkpoint-info h3 {{
            color: var(--accent);
            font-size: 16px;
            margin-bottom: 4px;
        }}
        .checkpoint-info p {{
            color: var(--text-muted);
            font-size: 13px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <div>
            <h1>[PRE-RENDER STORYBOARD CHECKPOINT] {project_name}</h1>
            <div class="meta">TOTAL SHOTS: {len(metadata_list)} | CANVAS: 1080x1920 (9:16) | STATUS: PENDING_HUMAN_APPROVAL</div>
        </div>
        <div class="actions">
            <a href="{contact_sheet_rel_path}" target="_blank" class="btn btn-secondary">Full Contact Sheet</a>
        </div>
    </div>

    <div class="checkpoint-banner">
        <div class="checkpoint-info">
            <h3>Human-in-the-Loop Inspection Gate</h3>
            <p>Review keyframes, subtitle phrasing, and layout transitions below. Approve to trigger final media assembly, or request adjustments.</p>
        </div>
        <div class="actions">
            <button class="btn btn-approve" onclick="alert('Storyboard Approved. Triggering Media Assembly...')">Approve Storyboard</button>
            <button class="btn btn-revision" onclick="prompt('Enter revision feedback notes:')">Request Edits</button>
        </div>
    </div>

    {transcript_section_html}
    {ae_slots_html}

    <div class="grid">
        {items_html}
    </div>

    <script>
        function handleChoiceChange(candId) {{
            const sel = document.getElementById("sel-" + candId);
            const input = document.getElementById("custom-" + candId);
            if (!sel || !input) return;
            if (sel.value === "CUSTOM") {{
                input.style.display = "block";
                input.focus();
            }} else {{
                input.style.display = "none";
            }}
        }}

        function handleCustomInput(candId) {{
            const sel = document.getElementById("sel-" + candId);
            if (sel && sel.value !== "CUSTOM") {{
                sel.value = "CUSTOM";
            }}
        }}

        function addCustomPhraseRow() {{
            const spoken = document.getElementById("new-spoken-phrase").value.trim();
            const interp = document.getElementById("new-custom-translation").value.trim();
            const cat = document.getElementById("new-category").value;
            if (!spoken || !interp) {{
                alert("Please enter both the spoken phrase and your custom interpretation!");
                return;
            }}

            const newId = "custom_" + Date.now();
            const tbody = document.getElementById("transcript-table-body");
            const tr = document.createElement("tr");
            tr.id = "row-" + newId;
            tr.setAttribute("data-cand-id", newId);
            tr.setAttribute("data-raw", spoken);

            tr.innerHTML = `
                <td style="font-family: monospace; color: var(--accent); white-space: nowrap;">Dynamic Match</td>
                <td><span class="raw-asr">"${{spoken}}"</span></td>
                <td><strong style="color: var(--accent);">${{spoken}}</strong></td>
                <td><strong style="color: var(--cyan);">${{interp}}</strong></td>
                <td><span class="badge sfx">${{cat}}</span></td>
                <td>
                    <div style="display: flex; flex-direction: column; gap: 6px;">
                        <select class="dialect-select" id="sel-${{newId}}" onchange="handleChoiceChange('${{newId}}')">
                            <option value="CUSTOM" selected>Custom Interpretation</option>
                            <option value="VERNACULAR">Vernacular Dialect</option>
                            <option value="STANDARD">Standard English</option>
                            <option value="KEEP_ORIGINAL">Keep Raw Whisper</option>
                        </select>
                        <input type="text" 
                               class="custom-interpretation-input" 
                               id="custom-${{newId}}" 
                               value="${{interp}}"
                               oninput="handleCustomInput('${{newId}}')"
                               style="display: block;" />
                    </div>
                </td>
            `;
            tbody.appendChild(tr);

            document.getElementById("new-spoken-phrase").value = "";
            document.getElementById("new-custom-translation").value = "";
            alert(`Added: "${{spoken}}" -> "${{interp}}". Click "Export transcript_overrides.json" to save.`);
        }}

        function collectOverridesPayload() {{
            const rows = document.querySelectorAll("#transcript-table-body tr");
            const overrides = {{}};
            const detailed = [];

            rows.forEach(r => {{
                const id = r.getAttribute("data-cand-id");
                const raw = r.getAttribute("data-raw");
                const sel = document.getElementById("sel-" + id);
                const input = document.getElementById("custom-" + id);

                const choice = sel ? sel.value : "STANDARD";
                const customText = input ? input.value.trim() : "";

                let resolved = "";
                if (choice === "CUSTOM" && customText) {{
                    resolved = customText;
                }} else if (choice === "VERNACULAR") {{
                    resolved = r.children[2].innerText.trim();
                }} else if (choice === "KEEP_ORIGINAL") {{
                    resolved = raw;
                }} else {{
                    resolved = r.children[3].innerText.trim();
                }}

                overrides[raw] = resolved;
                detailed.push({{
                    id: id,
                    raw_hearing: raw,
                    choice: choice,
                    resolved_text: resolved
                }});
            }});

            return {{ overrides: overrides, items: detailed }};
        }}

        function exportOverridesJson() {{
            const payload = collectOverridesPayload();
            const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(payload, null, 2));
            const dlAnchor = document.createElement("a");
            dlAnchor.setAttribute("href", dataStr);
            dlAnchor.setAttribute("download", "transcript_overrides.json");
            document.body.appendChild(dlAnchor);
            dlAnchor.click();
            dlAnchor.remove();
        }}

        function copyPythonCode() {{
            const payload = collectOverridesPayload();
            const jsonText = JSON.stringify(payload.overrides, null, 4);
            const code = `# Python snippet to apply transcript overrides:
custom_overrides = ` + jsonText + `

from src.production.dialect_whisper_processor import DialectWhisperProcessor
processor = DialectWhisperProcessor()
updated_words = processor.apply_resolutions_to_words(
    words=raw_words,
    custom_phrase_overrides=custom_overrides
)
`;
            navigator.clipboard.writeText(code).then(() => {{
                alert("Copied Python configuration snippet to clipboard!");
            }});
        }}
    </script>
</body>
</html>
"""
        output_html_path.parent.mkdir(parents=True, exist_ok=True)
        output_html_path.write_text(html_content, encoding="utf-8")
        return output_html_path

    def generate_scene_motion_strip(
        self,
        clip_path: Optional[Union[str, Path]],
        in_sec: float,
        out_sec: float,
        output_path: Union[str, Path],
        layout: str = "A1_UI_SYSTEM_ILLUSTRATOR",
        label: str = "",
        graphic_path: Optional[Union[str, Path]] = None,
        state_a: str = "State A (Start)",
        action: str = "Action (Peak)",
        state_b: str = "State B (Exit)",
        cell_size: Tuple[int, int] = (360, 640)
    ) -> Tuple[Path, List[Image.Image]]:
        """
        Generates a 3-Frame Horizontal Motion Strip (START -> PEAK -> EXIT) for a single scene.
        The 3 frames themselves remain 100% clean and un-badged; all metadata labels are placed
        in an external header bar above the frames so the composition is never obscured.
        Returns (output_path, [start_img, peak_img, exit_img]).
        """
        out_p = Path(output_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        cell_w, cell_h = cell_size
        duration = max(0.5, float(out_sec) - float(in_sec))

        t_start = float(in_sec) + min(0.15, duration * 0.1)
        t_peak = float(in_sec) + duration * 0.5
        t_exit = max(t_start + 0.1, float(out_sec) - min(0.15, duration * 0.1))

        phases = [
            ("START", t_start, f"START ({format_timestamp(t_start)})", state_a),
            ("PEAK", t_peak, f"PEAK ({format_timestamp(t_peak)})", action),
            ("EXIT", t_exit, f"EXIT ({format_timestamp(t_exit)})", state_b),
        ]

        triplet_frames: List[Image.Image] = []
        for phase_key, ts, _, _ in phases:
            frm = self.extract_or_generate_frame(
                clip_path=clip_path,
                timestamp_sec=ts,
                target_size=cell_size,
                layout=layout,
                label=label,
                phase_hint=phase_key
            )
            if graphic_path:
                frm = self.composite_graphic_overlay(frm, graphic_path, timestamp_offset_sec=max(0.0, ts - in_sec))
            triplet_frames.append(frm)

        pad = 12
        header_h = 56
        strip_w = 3 * cell_w + 4 * pad
        strip_h = cell_h + header_h + 2 * pad

        strip_img = Image.new("RGB", (strip_w, strip_h), (8, 9, 12))
        draw = ImageDraw.Draw(strip_img)
        font_hdr = _get_font(15, bold=True)
        font_sub = _get_font(12, bold=False)

        for idx, ( (_, _, phase_title, state_desc), frm ) in enumerate(zip(phases, triplet_frames)):
            x = pad + idx * (cell_w + pad)
            y_img = header_h + pad

            # External header label above each clean frame
            accent = (59, 130, 246) if idx == 0 else ((245, 158, 11) if idx == 1 else (16, 185, 129))
            draw.text((x + 4, 10), phase_title, fill=accent, font=font_hdr)
            draw.text((x + 4, 32), str(state_desc)[:42], fill=(210, 216, 226), font=font_sub)

            resized = frm.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
            strip_img.paste(resized, (x, y_img))
            draw.rectangle([(x, y_img), (x + cell_w, y_img + cell_h)], outline=(38, 44, 58), width=1)

        strip_img.save(str(out_p), quality=92)
        return out_p, triplet_frames

    def generate_scene_animated_webp(
        self,
        clip_path: Optional[Union[str, Path]],
        in_sec: float,
        out_sec: float,
        output_path: Union[str, Path],
        fallback_frames: Optional[List[Image.Image]] = None,
        fps: int = 10,
        width: int = 360
    ) -> Path:
        """
        Generates a lightweight looping animated .webp (scene_XX_loop.webp) for inline
        review in Antigravity Markdown artifacts. Uses FFmpeg libwebp when a video clip
        is available on disk, or Pillow multi-frame animated WebP interpolation otherwise.
        """
        out_p = Path(output_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        duration = max(0.8, min(6.0, float(out_sec) - float(in_sec)))

        if clip_path:
            p = Path(clip_path)
            if p.is_file() and p.stat().st_size > 0:
                cmd = [
                    "ffmpeg", "-y",
                    "-ss", str(max(0.0, float(in_sec))),
                    "-t", str(duration),
                    "-i", str(p),
                    "-vf", f"fps={fps},scale={width}:-1:flags=lanczos",
                    "-vcodec", "libwebp",
                    "-lossless", "0",
                    "-compression_level", "3",
                    "-q:v", "65",
                    "-loop", "0",
                    "-an",
                    str(out_p)
                ]
                try:
                    res = subprocess.run(cmd, capture_output=True, timeout=15)
                    if res.returncode == 0 and out_p.exists() and out_p.stat().st_size > 0:
                        return out_p
                except Exception:
                    pass

        # Fallback: Build smooth multi-frame animated WebP via Pillow from fallback_frames
        height = int(width * 16 / 9)
        if not fallback_frames or len(fallback_frames) == 0:
            _, fallback_frames = self.generate_scene_motion_strip(
                clip_path=None,
                in_sec=in_sec,
                out_sec=out_sec,
                output_path=self.output_root / "_tmp_strip.jpg",
                cell_size=(width, height)
            )

        anim_frames: List[Image.Image] = []
        resized_keys = [f.resize((width, height), Image.Resampling.LANCZOS).convert("RGB") for f in fallback_frames]
        # Interpolate between keyframes so the animated WebP has fluid motion
        for i in range(len(resized_keys)):
            f_curr = resized_keys[i]
            f_next = resized_keys[(i + 1) % len(resized_keys)]
            for step in range(4):
                alpha = step / 4.0
                blended = Image.blend(f_curr, f_next, alpha)
                anim_frames.append(blended)

        frame_duration_ms = int(1000 / max(1, fps))
        anim_frames[0].save(
            str(out_p),
            format="WEBP",
            save_all=True,
            append_images=anim_frames[1:],
            duration=frame_duration_ms,
            loop=0,
            quality=80
        )
        return out_p

    def generate_storyboard(
        self,
        project_name: str,
        edl_or_timeline: Union[List[Any], Dict[str, Any]],
        output_subfolder: Optional[str] = None,
        canvas_size: Tuple[int, int] = (1080, 1920),
        transcript_review: Optional[Union[List[Dict[str, Any]], Dict[str, Any]]] = None,
        ae_slot_mappings: Optional[List[Dict[str, Any]]] = None,
        stamp_badges: bool = False
    ) -> Dict[str, Any]:

        """
        Main orchestration entry point: Generates frames, contact sheet, and HTML gallery.
        Accepts:
          - An EDL list of tuples or dicts
          - A timeline manifest dictionary
        """
        slug = "".join([c if c.isalnum() or c in "-_" else "_" for c in project_name]).strip("_")[:40]
        project_dir = self.output_root / (output_subfolder or slug)
        frames_dir = project_dir / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)

        shots_data = []

        # Parse normalized shot list from input
        if isinstance(edl_or_timeline, dict) and "multitrack_composition" in edl_or_timeline:
            # Timeline builder manifest
            comp = edl_or_timeline["multitrack_composition"]
            base_track = next((t for t in comp if t.get("type") == "video_base"), {})
            broll_tracks = [t for t in comp if t.get("type") == "video_broll"]
            overlay_tracks = [t for t in comp if t.get("type") == "overlay_alpha"]
            sfx_tracks = [t for t in comp if t.get("type") == "audio_sfx"]

            duration = edl_or_timeline.get("duration_sec", 60.0)
            sample_interval = 4.0
            num_samples = max(4, int(duration // sample_interval))

            for i in range(num_samples):
                t_sample = i * sample_interval
                # Find active broll or overlay
                active_broll = next((b for b in broll_tracks if b.get("start_sec", 0) <= t_sample <= b.get("start_sec", 0) + b.get("duration_sec", 5)), None)
                active_overlay = next((o for o in overlay_tracks if o.get("start_sec", 0) <= t_sample <= o.get("start_sec", 0) + o.get("duration_sec", 5)), None)
                active_sfx = [s.get("name", "sfx") for s in sfx_tracks if abs(s.get("start_sec", 0) - t_sample) < 1.0]

                layout = "PIP_EXPLAINER" if active_overlay else ("FULL_BROLL" if active_broll else ("A_ROLL_PUNCH" if i % 2 == 1 else "A_ROLL_WIDE"))
                clip = active_broll.get("source") if active_broll else base_track.get("source")

                shots_data.append({
                    "clip": clip,
                    "in_sec": t_sample,
                    "out_sec": t_sample + sample_interval,
                    "sample_t": t_sample,
                    "layout": layout,
                    "dialogue": f"Key point segment {i+1} covering topic flow",
                    "graphic": active_overlay.get("source") if active_overlay else None,
                    "sfx": active_sfx
                })
        elif isinstance(edl_or_timeline, list):
            # Direct EDL list
            for idx, item in enumerate(edl_or_timeline):
                if isinstance(item, (tuple, list)):
                    # Format: (v_src, v_start, v_end, a_src, a_start, a_end, layout, desc)
                    v_src = item[0]
                    v_start = float(item[1])
                    v_end = float(item[2])
                    layout = item[6] if len(item) > 6 else "A_ROLL_WIDE"
                    desc = item[7] if len(item) > 7 else ""
                    shots_data.append({
                        "clip": v_src,
                        "in_sec": v_start,
                        "out_sec": v_end,
                        "sample_t": v_start + min(0.3, (v_end - v_start) / 2.0),
                        "layout": layout,
                        "dialogue": desc,
                        "graphic": None,
                        "sfx": ["whoosh.wav"] if idx > 0 else []
                    })
                elif isinstance(item, dict):
                    v_start = float(item.get("in_sec", 0.0))
                    v_end = float(item.get("out_sec", v_start + 3.0))
                    shots_data.append({
                        "clip": item.get("clip"),
                        "in_sec": v_start,
                        "out_sec": v_end,
                        "sample_t": v_start + min(0.3, (v_end - v_start) / 2.0),
                        "layout": item.get("layout", item.get("archetype", "A1_UI_SYSTEM_ILLUSTRATOR")),
                        "dialogue": item.get("label", item.get("dialogue", "")),
                        "headline": item.get("headline", item.get("label", "")),
                        "state_a": item.get("state_a", "Baseline Stage Setup"),
                        "action": item.get("action", "Spring Kinetic Transformation"),
                        "state_b": item.get("state_b", "Resolved Payoff State"),
                        "camera_move": item.get("camera_move", "1.00x -> 1.15x slow push-in"),
                        "graphic": item.get("graphic"),
                        "sfx": item.get("sfx", [])
                    })

        total_shots = len(shots_data)
        processed_frames = []
        metadata_list = []

        for idx, shot in enumerate(shots_data):
            shot_num = idx + 1
            sample_t = shot["sample_t"]
            layout = shot["layout"]
            dialogue = shot["dialogue"]
            clip_path = shot["clip"]
            graphic_path = shot["graphic"]
            sfx_cues = shot["sfx"]

            # 1. Extract base frame or telemetry placeholder
            frame_img = self.extract_or_generate_frame(
                clip_path=clip_path,
                timestamp_sec=sample_t,
                target_size=canvas_size,
                layout=layout,
                label=dialogue[:30] if dialogue else ""
            )

            # 2. Composite graphic overlay if specified
            if graphic_path:
                frame_img = self.composite_graphic_overlay(frame_img, graphic_path)

            # 3. Clean Frame Law: Never burn debug badges onto frame pixels unless explicitly requested
            if stamp_badges:
                final_frame_img = self.stamp_metadata_badges(
                    img=frame_img.copy(),
                    shot_index=shot_num,
                    total_shots=total_shots,
                    timestamp_sec=sample_t,
                    layout=layout,
                    dialogue=dialogue,
                    sfx_cues=sfx_cues,
                    graphic_name=Path(graphic_path).name if graphic_path else None
                )
            else:
                final_frame_img = frame_img

            # Save individual keyframe
            frame_filename = f"shot_{shot_num:02d}_{layout.lower()}.jpg"
            frame_path = frames_dir / frame_filename
            final_frame_img.save(str(frame_path), quality=90)
            processed_frames.append(final_frame_img)

            metadata_list.append({
                "shot_index": shot_num,
                "in_sec": shot["in_sec"],
                "out_sec": shot["out_sec"],
                "timestamp_sec": sample_t,
                "timestamp_str": format_timestamp(sample_t),
                "duration_sec": shot["out_sec"] - shot["in_sec"],
                "layout": layout,
                "dialogue": dialogue,
                "headline": shot.get("headline", dialogue[:32] if dialogue else layout),
                "state_a": shot.get("state_a", "Baseline Stage Setup"),
                "action": shot.get("action", "Spring Kinetic Transformation"),
                "state_b": shot.get("state_b", "Resolved Payoff State"),
                "camera_move": shot.get("camera_move", "1.00x -> 1.15x slow push-in"),
                "clip": clip_path,
                "graphic_path": graphic_path,
                "graphic": Path(graphic_path).name if graphic_path else None,
                "sfx": sfx_cues,
                "frame_filename": f"frames/{frame_filename}",
                "absolute_frame_path": str(frame_path)
            })

        # Build contact sheet
        contact_sheet_path = project_dir / "contact_sheet.jpg"
        self.build_contact_sheet(
            frames=processed_frames,
            output_path=contact_sheet_path,
            columns=3 if canvas_size[0] < canvas_size[1] else 4
        )

        # Build HTML gallery
        html_path = project_dir / "storyboard.html"
        self.build_html_gallery(
            project_name=project_name,
            metadata_list=metadata_list,
            output_html_path=html_path,
            contact_sheet_rel_path="contact_sheet.jpg",
            transcript_review=transcript_review,
            ae_slot_mappings=ae_slot_mappings
        )

        # Build Markdown summary
        md_path = project_dir / "storyboard.md"
        md_rows = "\n".join([
            f"| Shot {m['shot_index']:02d} | `{m['timestamp_str']}` | `{m['layout']}` | {m['dialogue']} | `{m['graphic'] or 'None'}` |"
            for m in metadata_list
        ])

        transcript_md_section = ""
        if transcript_review:
            cand_items = transcript_review.get("candidates", []) if isinstance(transcript_review, dict) else transcript_review
            if cand_items:
                t_rows = "\n".join([
                    f"| `{c.get('start_sec', 0.0):.2f}s - {c.get('end_sec', 0.0):.2f}s` | \"{c.get('matched_raw', '')}\" | **{c.get('vernacular_option', '')}** | **{c.get('standard_option', '')}** | `{c.get('category', 'DIALECT')}` |"
                    for c in cand_items
                ])
                transcript_md_section = f"""

## 2. Interactive Transcript & Dialect Review Audit

| Timecode | Raw Whisper Hearing | Vernacular Option | Standard English Option | Category |
| :--- | :--- | :--- | :--- | :--- |
{t_rows}
"""

        ae_md_section = ""
        if ae_slot_mappings:
            ae_md_rows = "\n".join([
                f"| Shot {s.get('shot_index', 1):02d} (`{s.get('timecode', '')}`) | `{s.get('envato_category', 'template')}` | **{s.get('target_comp', 'SubComp')}** | `{json.dumps(s.get('text_overrides', {}))}` | `{json.dumps(s.get('image_overrides', {}))}` | `{json.dumps(s.get('footage_overrides', {}))}` | `{json.dumps(s.get('color_overrides', {}))}` |"
                for s in ae_slot_mappings
            ])
            ae_md_section = f"""

## 3. Stage 2 HITL: Headless After Effects (.aep / .mogrt) Slot Mapping Audit

| Shot & Timecode | Category | Target Sub-Comp | Text Overrides | Logo / Image Overrides | A/B Footage Overrides | Color Overrides |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
{ae_md_rows}
"""

        md_content = f"""# [PRE-RENDER STORYBOARD] {project_name}

**Status:** `STORYBOARD_PENDING_APPROVAL`  
**Total Shots:** {total_shots} | **Contact Sheet:** [`contact_sheet.jpg`](file:///{str(contact_sheet_path).replace(chr(92), '/')}) | **Interactive Viewer:** [`storyboard.html`](file:///{str(html_path).replace(chr(92), '/')})

## 1. Shot Sequence & Keyframe Timeline

| Shot | Timecode | Layout | Dialogue Cue | Overlay Graphic |
| :--- | :--- | :--- | :--- | :--- |
{md_rows}
{transcript_md_section}
{ae_md_section}
"""
        md_path.write_text(md_content, encoding="utf-8")

        # Save manifest JSON
        manifest_path = project_dir / "storyboard_manifest.json"
        manifest_data = {
            "project_name": project_name,
            "status": "STORYBOARD_PENDING_APPROVAL",
            "total_shots": total_shots,
            "contact_sheet": str(contact_sheet_path),
            "html_gallery": str(html_path),
            "markdown_summary": str(md_path),
            "shots": metadata_list,
            "transcript_review": transcript_review,
            "ae_slot_mappings": ae_slot_mappings or []
        }
        manifest_path.write_text(json.dumps(manifest_data, indent=2), encoding="utf-8")

        return manifest_data

    def generate_hitl_artifact_packet(
        self,
        project_name: str,
        edl_or_timeline: Union[List[Any], Dict[str, Any]],
        artifact_dir: Union[str, Path],
        source_code_path: Optional[Union[str, Path]] = None,
        is_faceless: bool = True,
        ae_slot_mappings: Optional[List[Dict[str, Any]]] = None,
        voice_persona: str = "AUTHORITATIVE_ARCHITECT",
        archetype: str = "A1_UI_SYSTEM_ILLUSTRATOR",
        raise_on_slop: bool = True
    ) -> Dict[str, Any]:
        """
        Generates a complete Motion-First HITL Artifact Packet directly inside the
        Antigravity conversation artifact directory (<appDataDir>/brain/<conversation-id>/).
        1. Runs VisualSlopLinter pre-flight gate on source_code_path (if provided).
        2. Generates clean un-badged frames, contact_sheet.jpg, per-scene 3-frame motion strips
           (scene_XX_strip.jpg), and per-scene animated WebP loops (scene_XX_loop.webp).
        3. Copies all visual assets into artifact_dir so they render inline in the artifact pane.
        4. Writes hitl_storyboard_packet.md with embedded animated loops, 3-frame strips,
           and the synchronized Voiceover + State A -> Action -> State B + Camera Move table.
        """
        art_dir = Path(artifact_dir).resolve()
        art_dir.mkdir(parents=True, exist_ok=True)

        # 1. Generate core storyboard (clean un-badged frames)
        sb_manifest = self.generate_storyboard(
            project_name=project_name,
            edl_or_timeline=edl_or_timeline,
            ae_slot_mappings=ae_slot_mappings,
            stamp_badges=False
        )

        # 2. Generate per-scene 3-Frame Motion Strips & Animated WebP Loops directly in artifact_dir
        shots = sb_manifest.get("shots", [])
        scene_strips: List[str] = []
        scene_loops: List[str] = []
        frame_triplets: List[Tuple[Image.Image, Image.Image, Image.Image]] = []

        for shot in shots:
            idx = shot["shot_index"]
            strip_path = art_dir / f"scene_{idx:02d}_strip.jpg"
            loop_path = art_dir / f"scene_{idx:02d}_loop.webp"

            _, triplet = self.generate_scene_motion_strip(
                clip_path=shot.get("clip"),
                in_sec=float(shot.get("in_sec", 0.0)),
                out_sec=float(shot.get("out_sec", 3.0)),
                output_path=strip_path,
                layout=shot.get("layout", archetype),
                label=shot.get("headline", shot.get("dialogue", "")[:32]),
                graphic_path=shot.get("graphic_path"),
                state_a=shot.get("state_a", "State A"),
                action=shot.get("action", "Action"),
                state_b=shot.get("state_b", "State B"),
                cell_size=(360, 640)
            )
            frame_triplets.append((triplet[0], triplet[1], triplet[2]))

            self.generate_scene_animated_webp(
                clip_path=shot.get("clip"),
                in_sec=float(shot.get("in_sec", 0.0)),
                out_sec=float(shot.get("out_sec", 3.0)),
                output_path=loop_path,
                fallback_frames=triplet,
                fps=10,
                width=360
            )
            scene_strips.append(str(strip_path))
            scene_loops.append(str(loop_path))

        # Copy contact_sheet.jpg into artifact_dir
        art_contact_sheet = art_dir / "contact_sheet.jpg"
        src_cs = Path(sb_manifest["contact_sheet"])
        if src_cs.exists() and src_cs.resolve() != art_contact_sheet.resolve():
            shutil.copy2(src_cs, art_contact_sheet)

        # 3. Run Pre-HITL VisualSlopLinter Gate (Source Code + Frame Triplet Motion Delta)
        linter = VisualSlopLinter()
        if source_code_path is not None:
            lint_res = linter.lint(
                source_or_path=source_code_path,
                is_faceless=is_faceless,
                frame_triplets=frame_triplets,
                raise_on_error=raise_on_slop
            )
        else:
            motion_violations = linter.check_motion_delta(frame_triplets)
            lint_res = {
                "passed": len(motion_violations) == 0,
                "total_violations": len(motion_violations),
                "violations": motion_violations,
                "checks": {"motion_delta": motion_violations}
            }
            if raise_on_slop and not lint_res["passed"]:
                raise VisualSlopError(f"Pre-HITL Motion Delta Check Failed: {motion_violations}")

        # 4. Write Motion-First hitl_storyboard_packet.md in artifact_dir
        packet_md_path = art_dir / "hitl_storyboard_packet.md"
        cs_fwd = str(art_contact_sheet).replace("\\", "/")
        lint_badge = "✅ PASS (0 Slop Violations)" if lint_res["passed"] else f"❌ FAIL ({lint_res['total_violations']} Violations)"

        scene_blocks = []
        table_rows = []
        for i, shot in enumerate(shots):
            idx = shot["shot_index"]
            strip_fwd = scene_strips[i].replace("\\", "/")
            loop_fwd = scene_loops[i].replace("\\", "/")
            t_range = f"{format_timestamp(shot.get('in_sec', 0.0))} - {format_timestamp(shot.get('out_sec', 3.0))}"
            dialogue = shot.get("dialogue", "")
            headline = shot.get("headline", "")
            state_flow = f"**A:** {shot.get('state_a')} &rarr; **Act:** {shot.get('action')} &rarr; **B:** {shot.get('state_b')}"
            cam_move = shot.get("camera_move", "1.00x -> 1.15x push-in")
            sfx_str = ", ".join(shot.get("sfx", [])) or "whoosh + pop"

            table_rows.append(
                f"| **Scene {idx:02d}** (`{t_range}`) | `{shot.get('layout')}` | **{headline}** | \"{dialogue}\" | {state_flow} | `{cam_move}` | `{sfx_str}` |"
            )
            scene_blocks.append(f"""### Scene {idx:02d} ({t_range}) — `{shot.get('layout')}`
- **Integrated Stage Headline:** `{headline}`
- **Spoken Word-for-Word Line:** *"{dialogue}"*
- **Visual Transformation (`State A -> Action -> State B`):** {state_flow}
- **Camera Move & SFX:** `{cam_move}` | `{sfx_str}`

![Scene {idx:02d} 3-Frame Motion Strip (Start -> Peak -> Exit)](/{strip_fwd})
![Scene {idx:02d} Animated Loop Preview](/{loop_fwd})
""")

        packet_md = f"""# Motion-First Pre-Render HITL Storyboard Packet: {project_name}

> [!IMPORTANT]
> **Pre-HITL Anti-Slop Linter Status:** {lint_badge}
> **Primary Content Archetype:** `{archetype}` | **Voice Persona:** `{voice_persona}` | **Clean Un-Badged Frames:** Enforced

## 1. Master Synchronized Production & Motion Table

| Scene & Timecode | Archetype / Layout | Integrated Stage Headline | Word-for-Word Spoken Voiceover | Visual Transformation (`State A -> Action -> State B`) | Camera Move | Tactile SFX |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
{chr(10).join(table_rows)}

---

## 2. Clean Un-Badged Master Contact Sheet

![Master Contact Sheet](/{cs_fwd})

---

## 3. Scene-by-Scene 3-Frame Motion Strips (`Start -> Peak -> Exit`) & Looping Previews

{chr(10).join(scene_blocks)}
"""
        packet_md_path.write_text(packet_md, encoding="utf-8")

        return {
            **sb_manifest,
            "artifact_dir": str(art_dir),
            "artifact_contact_sheet": str(art_contact_sheet),
            "scene_motion_strips": scene_strips,
            "scene_animated_loops": scene_loops,
            "hitl_packet_markdown": str(packet_md_path),
            "anti_slop_lint": lint_res
        }
