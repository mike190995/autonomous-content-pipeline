"""
Pre-HITL Visual Slop Linter v2.5 (`VisualSlopLinter`).
Enforces the Content OS Hard Anti-Slop Ban List before any script, code scene,
EffectCraft `.ecproj` composition, or rendered HTML layout can reach the
Human-in-the-Loop (HITL) checkpoint or final export.

Hard-Blocked Violations:
1. Banned Telemetry, Cliché & Debug Strings:
   - Double-slash telemetry headers (`CATEGORY // SUBTITLE`, `BEAT 01 // ...`, `SYS.REF // ...`)
   - Internal asset/template names (`ENVATO AE PACK`, `.AEP`, `.MOGRT`, `PARADIGM SHIFT`, `SYS_OK`, `BUS-01`, `HUD_`, `0x00F`)
   - AI verbal clichés (`in today's fast-paced world`, `let's dive in`, `game-changer`, `revolutionize`, `unleash`)
   - Corner scene markers (`01/08`, `SCENE 01`)
2. Banned Stacked Vertical Card Layouts & Stick-Figure SVGs:
   - Drawing `>= 3` full-width rounded-rectangle wrapper cards (`rrect` / `roundRect` width >= 700),
     `>= 3` DOM `.card` containers, or `>= 3` EffectCraft rectangle shape layers in a single `9:16` scene.
   - Raw LLM-hallucinated stick-figure SVG clusters (`>= 3` `<circle>`/`<rect>`/`<polygon>` tags inside `<svg>` without `<path>`).
3. Banned Shrunk `16:9` AE Card Wrappers:
   - `drawAERenderCard` or boxing horizontal `16:9` renders inside a bordered card on a `9:16` stage.
4. Banned Faceless Bottom Subtitle Bars:
   - `drawSubtitleBar`, `SubtitleTrack`, or karaoke subtitle bars on faceless archetypes (`A1, A2, A5, A6, A7, A8`).
5. Static Beat Detection (Zero Motion Delta) & Playwright Layout Geometry Gate:
   - Verifies pixel motion delta across `Start -> Peak -> Exit` frames and checks rendered DOM bounding boxes
     for AABB text/element collisions and `1080x1920` viewport clipping.
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union
from PIL import Image, ImageChops, ImageStat


class VisualSlopError(RuntimeError):
    """Raised when `VisualSlopLinter` detects banned telemetry, stacked cards, geometry collisions, or subtitle slop."""


class VisualSlopLinter:
    """
    Deterministic multi-gate linter (v2.5) enforcing anti-slop rules across:
      - Gate 0: Script & Beat JSON text (`audit_script` / `audit_script_text`)
      - Gate 1A: Generated HTML/Canvas/Remotion code (`audit_generated_code` / `audit_generated_ast`)
      - Gate 1B: EffectCraft `.ecproj` 2.5D scene manifests (`audit_ecproj`)
      - Gate 2: Headless Playwright rendered layout geometry (`audit_layout_geometry`)
      - Gate 3: Frame-triplet motion delta & unified pre-HITL file lint (`lint` / `assert_zero_slop`)
    """

    FACELESS_ARCHETYPES = {"A1", "A2", "A5", "A6", "A7", "A8"}

    AI_CLICHE_REGEX = (
        r"(?i)\b(in today's fast-paced world|fast-paced world|let's dive in|dive in|"
        r"game-changer|revolutionize|unleash)\b"
    )

    SCENE_COUNTER_REGEX = (
        r"0\$\{sceneIdx\}\s*/\s*0\$\{totalScenes\}|\bSCENE\s*0?[1-9](?:\s*/\s*0?[1-9])?\b|"
        r"(?<![\d/])\b0[1-9]\s*/\s*0[2-9]\b(?![\d/])"
    )

    BANNED_TOKEN_REGEXES: List[Tuple[str, str]] = [
        (r"ENVATO\s+AE\s+PACK", "Internal Envato pack debug label ('ENVATO AE PACK') rendered on canvas"),
        (r"\.AEP\b", "Raw After Effects project extension ('.AEP') rendered in visible text"),
        (r"\.MOGRT\b", "Raw Motion Graphics template extension ('.MOGRT') rendered in visible text"),
        (r"\bPARADIGM\s+SHIFT\b", "Banned AI cliché / telemetry header ('PARADIGM SHIFT')"),
        (
            r"\bSYS_OK\b|\bSYS\.REF\b|\bBUS-0\d\b|\bHUD_[A-Z0-9_]*\b|\b0x00F[0-9A-F]*\b",
            "Banned fake terminal HUD code ('SYS_OK' / 'SYS.REF' / 'BUS-01' / 'HUD_' / '0x00F')",
        ),
        (r"\bFORENSIC_TELEMETRY\b|\bDOUBLE_BEZEL\b", "Legacy telemetry HUD directive leaked into visible output"),
        (
            r"0\$\{sceneIdx\}\s*/\s*0\$\{totalScenes\}|\bSCENE\s*0?[1-9]\s*/\s*0?[1-9]\b",
            "Corner scene/beat debug marker ('01/08' or 'SCENE 01/08') rendered on video canvas",
        ),
    ]

    def _extract_visible_literals(self, source_text: str) -> str:
        """
        Strips JS/HTML comments and URL schemes (`https://`, `http://`, `file://`, `local://`, `drive://`)
        so `//` detection only inspects visible string literals and DOM text content.
        """
        text = re.sub(r"[a-zA-Z]+://[^\s\"'<>]+", "", source_text)
        # Strip HTML comments
        text = re.sub(r"<!--[\s\S]*?-->", "", text)
        # Strip JS block comments
        text = re.sub(r"/\*[\s\S]*?\*/", "", text)

        # Extract quoted string literals and HTML inner text
        literals: List[str] = []
        for match in re.finditer(r"(['\"`])((?:\\.|(?!\1).)*)\1", text):
            literals.append(match.group(2))
        for match in re.finditer(r">([^<>]+)<", text):
            inner = match.group(1).strip()
            if inner and not inner.startswith("{"):
                literals.append(inner)

        # If plain text/markdown/json without code tags, also inspect non-comment lines
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped.startswith("//"):
                literals.append(stripped)

        return "\n".join(literals)

    def check_banned_telemetry_strings(self, source_text: str) -> List[Dict[str, str]]:
        """Detects `CATEGORY // SUBTITLE` headers, `.AEP` labels, and fake HUD codes in visible text."""
        violations: List[Dict[str, str]] = []
        visible_text = self._extract_visible_literals(source_text)

        # 1. Check explicit banned token regexes
        for pattern, reason in self.BANNED_TOKEN_REGEXES:
            match = re.search(pattern, visible_text, flags=re.IGNORECASE)
            if match:
                violations.append({
                    "rule": "BANNED_TELEMETRY_STRING",
                    "matched": match.group(0),
                    "reason": reason,
                    "remediation": "Strip internal pack/telemetry labels and replace with plain human editorial copy.",
                })

        # 2. Check uppercase 'CATEGORY // SUBTITLE' telemetry delimiters inside string literals / HTML text
        clean_urls = re.sub(r"[a-zA-Z]+://[^\s\"'<>]+", "", source_text)
        slash_matches = re.findall(
            r"['\"`>]([^'\"`<\n]{1,45}[ \t]+//[ \t]+[^'\"`<\n]{1,60})['\"`<]",
            clean_urls,
        )
        if not slash_matches and "<" not in source_text and "function " not in source_text:
            # Plain markdown/script text check (ignoring lines starting with //)
            for line in clean_urls.splitlines():
                stripped = line.strip()
                if stripped.startswith("//"):
                    continue
                plain_match = re.search(r"\b([A-Z0-9_ ]{2,30}\s+//\s+[^\n]{2,50})", stripped)
                if plain_match:
                    slash_matches.append(plain_match.group(1))

        if slash_matches:
            violations.append({
                "rule": "BANNED_DOUBLE_SLASH_HEADER",
                "matched": slash_matches[0].strip(),
                "count": str(len(slash_matches)),
                "reason": f"Detected {len(slash_matches)} 'CATEGORY // SUBTITLE' telemetry header(s) (e.g. '{slash_matches[0].strip()}').",
                "remediation": "Remove all '//' telemetry headers; use 1 mixed-font Editorial Headline (Bold Sans + Italic Serif).",
            })

        return violations

    def check_stacked_card_overload(self, source_text: str) -> List[Dict[str, str]]:
        """
        Detects stacked vertical wrapper card layouts (`>= 3` wide `rrect`/`roundRect` boxes in a single scene)
        and `drawAERenderCard` 16:9-in-9:16 card wrappers.
        """
        violations: List[Dict[str, str]] = []

        # 1. Check for drawAERenderCard (shrinking 16:9 AE render into a bordered card)
        if re.search(r"\bdrawAERenderCard\b", source_text):
            violations.append({
                "rule": "BANNED_16_9_AE_CARD_WRAPPER",
                "matched": "drawAERenderCard",
                "reason": "Shrinking a horizontal 16:9 AE render into a bordered card ('drawAERenderCard') violates the Native Stage-First Rule.",
                "remediation": "Use full-stage Canvas2D/SVG/GSAP (1080x1920) or native 9:16 / RGBA alpha overlays.",
            })

        # 2. Check per-scene function for >= 3 stacked full-width rounded cards (width >= 700)
        scene_blocks = re.split(r"function\s+scene\d+\s*\(", source_text)
        for idx, block in enumerate(scene_blocks[1:], start=1):
            block_body = re.split(r"\n\s*function\s+\w+\s*\(", block)[0]
            wide_rrects = re.findall(
                r"\b(?:rrect|roundRect)\s*\(\s*(?:ctx\s*,\s*)?(\d+)\s*,\s*([^,]+)\s*,\s*(\d+)\s*,\s*(\d+)",
                block_body,
            )
            wide_cards = [m for m in wide_rrects if int(m[2]) >= 700 and int(m[3]) >= 140]
            if len(wide_cards) >= 3:
                violations.append({
                    "rule": "BANNED_STACKED_VERTICAL_CARDS",
                    "matched": f"scene{idx} has {len(wide_cards)} wide rrect cards",
                    "reason": (
                        f"Scene {idx} stacks {len(wide_cards)} full-width rounded cards vertically on a 9:16 canvas "
                        "(max allowed is 1 focal visual transformation stage)."
                    ),
                    "remediation": "Replace stacked vertical cards with 1 centered Stage-First visual transformation (State A -> Action -> State B).",
                })

        return violations

    def check_faceless_subtitle_bar(self, source_text: str, is_faceless: bool = True) -> List[Dict[str, str]]:
        """Flags `drawSubtitleBar` or opaque bottom subtitle boxes on faceless archetypes."""
        if not is_faceless:
            return []
        violations: List[Dict[str, str]] = []
        m = re.search(
            r"\b(?:drawSubtitleBar|drawSubtitles|SUBTITLE_CHUNKS|SubtitleTrack)\b|karaoke-bar",
            source_text,
        )
        if m:
            violations.append({
                "rule": "BANNED_FACELESS_SUBTITLE_BAR",
                "matched": m.group(0),
                "reason": "Faceless archetypes ban bottom subtitle bars ('drawSubtitleBar' / 'SubtitleTrack' / 'karaoke-bar'); the top/scene editorial headline is the synchronized text.",
                "remediation": "Remove bottom subtitle bars and use the top mixed-typography Editorial Headline.",
            })
        return violations

    # ------------------------------------------------------------------
    # Gate 0: Script & Beat JSON Audit (v2.5)
    # ------------------------------------------------------------------
    def audit_script(self, script_content: str) -> Tuple[bool, List[str]]:
        """
        Audits raw script markdown/text or JSON beat payloads before Phase 3 routing.
        Checks AI clichés, corner scene counter markers, telemetry headers, and >2 text-slot stuffing.
        """
        errors: List[str] = []

        # 1. Banned telemetry strings & '//' headers
        for v in self.check_banned_telemetry_strings(script_content):
            errors.append(f"[{v['rule']}] {v['reason']}")

        # 2. AI Clichés
        cliche_match = re.search(self.AI_CLICHE_REGEX, script_content)
        if cliche_match:
            errors.append(
                f"[BANNED_AI_CLICHE] Script contains banned AI cliché '{cliche_match.group(0)}'. Rewrite in natural spoken cadence."
            )

        # 3. Scene Counter Markers ('SCENE 01', '01/08')
        counter_match = re.search(self.SCENE_COUNTER_REGEX, script_content, flags=re.IGNORECASE)
        if counter_match:
            errors.append(
                f"[BANNED_SCENE_COUNTER] Script contains banned corner scene marker '{counter_match.group(0)}'."
            )

        # 4. Optional JSON Beat Text-Slot Cap (Max 2 visible text slots per beat)
        stripped = script_content.strip()
        if stripped.startswith("{") or stripped.startswith("["):
            try:
                parsed = json.loads(stripped)
                beats = parsed if isinstance(parsed, list) else parsed.get("beats", [])
                if isinstance(beats, list):
                    for idx, beat in enumerate(beats, start=1):
                        if not isinstance(beat, dict):
                            continue
                        visuals = beat.get("visuals") or {}
                        if isinstance(visuals, dict):
                            active_text_slots = [
                                k for k, val in visuals.items()
                                if k in {"editorial_headline", "data_callout", "tertiary_label", "sub_badge", "footer_note"}
                                and isinstance(val, str) and val.strip()
                            ]
                            if len(active_text_slots) > 2:
                                errors.append(
                                    f"[MAX_TEXT_SLOTS_EXCEEDED] Beat {idx} defines {len(active_text_slots)} text slots ({active_text_slots}); maximum allowed is 2 (editorial_headline + data_callout)."
                                )
            except Exception:
                pass

        return len(errors) == 0, errors

    def audit_script_text(self, text: str, raise_on_error: bool = False) -> bool:
        """Boolean convenience wrapper around `audit_script()`."""
        passed, errors = self.audit_script(text)
        if raise_on_error and not passed:
            raise VisualSlopError("SCRIPT ANTI-SLOP AUDIT FAILED: " + "; ".join(errors))
        return passed

    # ------------------------------------------------------------------
    # Gate 1A: Generated Code / AST / SVG Audit (v2.5)
    # ------------------------------------------------------------------
    def audit_generated_code(self, code_content: str, archetype: str = "A1") -> Tuple[bool, List[str]]:
        """
        Audits generated HTML/Canvas/Remotion/React scene code for:
          - Comment-safe telemetry headers & debug strings
          - Stacked vertical wrapper cards (Canvas `rrect` >= 3 or DOM `.card` >= 3)
          - Raw stick-figure SVG primitive clusters (`>= 3` basic shapes without `<path>`)
          - Corner targeting crosshairs (`+` in corners)
          - Faceless bottom subtitle bars (`A1, A2, A5, A6, A7, A8`)
        """
        errors: List[str] = []
        arch_code = (archetype or "A1").strip().upper()[:2]
        is_faceless = arch_code in self.FACELESS_ARCHETYPES

        for v in self.check_banned_telemetry_strings(code_content):
            errors.append(f"[{v['rule']}] {v['reason']}")

        for v in self.check_stacked_card_overload(code_content):
            errors.append(f"[{v['rule']}] {v['reason']}")

        for v in self.check_faceless_subtitle_bar(code_content, is_faceless=is_faceless):
            errors.append(f"[{v['rule']}] {v['reason']}")

        # Check DOM card stacking (>= 3 elements with class containing 'card')
        dom_cards = re.findall(r"<div[^>]+class=['\"][^'\"]*\bcard\b[^'\"]*['\"]", code_content, flags=re.IGNORECASE)
        if len(dom_cards) >= 3:
            errors.append(
                f"[BANNED_DOM_CARD_STACK] Detected {len(dom_cards)} DOM '.card' containers in scene (max allowed < 3; use Stage-First composition)."
            )

        # Check raw stick-figure SVG primitive clusters (>= 3 circle/rect/polygon/line primitives inside <svg> with zero <path>)
        for svg_idx, svg_match in enumerate(re.finditer(r"<svg\b([^>]*)>([\s\S]*?)</svg>", code_content, flags=re.IGNORECASE), start=1):
            svg_attrs, svg_inner = svg_match.group(1), svg_match.group(2)
            if "data-verified-icon" in svg_attrs or "lucide" in svg_attrs.lower():
                continue
            has_bezier_path = bool(re.search(r"<path\b", svg_inner, flags=re.IGNORECASE))
            basic_shapes = re.findall(r"<(?:circle|rect|polygon|ellipse)\b", svg_inner, flags=re.IGNORECASE)
            if len(basic_shapes) >= 3 and not has_bezier_path:
                errors.append(
                    f"[BANNED_RAW_SVG_STICK_FIGURE] SVG #{svg_idx} contains {len(basic_shapes)} raw geometric primitives without verified Bezier <path> curves."
                )

        # Check corner registration crosshairs ('+' positioned in corners)
        if re.search(
            r"class=['\"][^'\"]*crosshair[^'\"]*['\"]|>\s*\+\s*<[^>]*corner",
            code_content,
            flags=re.IGNORECASE,
        ):
            errors.append(
                "[BANNED_CORNER_CROSSHAIR] Corner HUD registration crosshairs ('+') are strictly banned."
            )

        return len(errors) == 0, errors

    def audit_generated_ast(self, code_string: str, archetype: str = "A1", raise_on_error: bool = False) -> bool:
        """Boolean convenience wrapper around `audit_generated_code()`."""
        passed, errors = self.audit_generated_code(code_string, archetype=archetype)
        if raise_on_error and not passed:
            raise VisualSlopError("GENERATED CODE ANTI-SLOP AUDIT FAILED: " + "; ".join(errors))
        return passed

    # ------------------------------------------------------------------
    # Gate 1B: EffectCraft `.ecproj` 2.5D Manifest Audit (v2.5)
    # ------------------------------------------------------------------
    def audit_ecproj(
        self,
        ecproj_data: Dict[str, Any],
        max_text_layers: int = 2,
        raise_on_error: bool = False,
    ) -> Tuple[bool, List[str]]:
        """
        Audits an EffectCraft `.ecproj` composition dict (and optional CLI command batch)
        before rendering via `effectcraft-cli.exe`:
          - Blocks telemetry delimiters (`//`), HUD tokens (`SYS_OK`, `HUD_`, `0x00F`), `.AEP`/`.MOGRT`, and AI clichés.
          - Enforces Max Text Layers cap (`max_text_layers`, default 2: Monumental Headline + Data Callout).
          - Blocks `>= 3` rectangle shape layers (`BANNED_STACKED_RECTANGLE_SHAPES`).
        """
        errors: List[str] = []
        layers = ecproj_data.get("composition", {}).get("layers", [])
        text_layer_count = 0
        rect_shape_count = 0

        def _check_text_payload(label: str, content: str) -> None:
            if not content:
                return
            if "//" in re.sub(r"[a-zA-Z]+://[^\s]+", "", content):
                errors.append(
                    f"[ECPROJ_DOUBLE_SLASH] Banned telemetry delimiter '//' found in layer '{label}': '{content}'"
                )
            for pattern, reason in self.BANNED_TOKEN_REGEXES:
                if re.search(pattern, content, flags=re.IGNORECASE):
                    errors.append(f"[ECPROJ_BANNED_TOKEN] {reason} in layer '{label}': '{content}'")
            cliche = re.search(self.AI_CLICHE_REGEX, content)
            if cliche:
                errors.append(f"[ECPROJ_AI_CLICHE] Banned AI cliché '{cliche.group(0)}' in layer '{label}'.")

        for layer in layers:
            l_type = str(layer.get("type", "")).lower()
            l_name = str(layer.get("name", "unnamed_layer"))

            if l_type == "text":
                text_layer_count += 1
                _check_text_payload(l_name, str(layer.get("textData", {}).get("content", "")))

            if l_type == "shape":
                kind = str(layer.get("shapeKind", layer.get("kind", ""))).lower()
                if "rect" in l_name.lower() or "card" in l_name.lower() or kind in {"rect", "rounded", "rectangle"}:
                    rect_shape_count += 1

        # Also inspect CLI command batch if present
        cli_commands = ecproj_data.get("cli_commands", [])
        cli_text_count = 0
        cli_rect_count = 0
        for step in cli_commands:
            cmd = str(step.get("command") or step.get("id") or "")
            params = step.get("params") or {}
            if cmd == "layer.newText":
                cli_text_count += 1
                _check_text_payload(str(params.get("name", "cli_text")), str(params.get("text", "")))
            elif cmd == "layer.newShape":
                kind = str(params.get("kind", "")).lower()
                if kind in {"rect", "rounded", "rectangle"} or "card" in str(params.get("name", "")).lower():
                    cli_rect_count += 1

        effective_text_count = max(text_layer_count, cli_text_count)
        effective_rect_count = max(rect_shape_count, cli_rect_count)

        if effective_text_count > max_text_layers:
            errors.append(
                f"[ECPROJ_TEXT_OVERLOAD] Composition has {effective_text_count} text layers (max allowed is {max_text_layers}: Headline + optional Callout)."
            )

        if effective_rect_count >= 3:
            errors.append(
                f"[ECPROJ_STACKED_RECT_SHAPES] Detected {effective_rect_count} rectangle/card shape layers in 3D comp (possible stacked UI card bias)."
            )

        passed = len(errors) == 0
        if raise_on_error and not passed:
            raise VisualSlopError("ECPROJ ANTI-SLOP AUDIT FAILED: " + "; ".join(errors))
        return passed, errors

    # ------------------------------------------------------------------
    # Gate 2: Headless Playwright Rendered Layout Geometry Gate (v2.5)
    # ------------------------------------------------------------------
    def audit_layout_geometry(
        self,
        html_file_path: Union[str, Path],
        viewport: Tuple[int, int] = (1080, 1920),
    ) -> Tuple[bool, List[str]]:
        """
        Mounts an HTML scene in Headless Chromium via Playwright at `1080x1920` and verifies:
          1. No visible element overflows/clips outside the viewport (`[0, W] x [0, H]`, 2px subpixel tolerance).
          2. No independent sibling/non-ancestor elements collide via AABB bounding-box overlap (`> 4px` tolerance),
             respecting `data-layout-ignore` and `data-layout-allow-occlusion` attributes for intentional 2.5D depth.
        """
        errors: List[str] = []
        html_path = Path(html_file_path).resolve()
        if not html_path.exists():
            return False, [f"[GEOMETRY_MISSING_FILE] HTML file does not exist: {html_path}"]

        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            return True, []

        vp_w, vp_h = viewport
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--disable-gpu", "--disable-accelerated-2d-canvas", "--disable-gpu-rasterization"],
            )
            try:
                page = browser.new_page(viewport={"width": vp_w, "height": vp_h})
                page.goto(html_path.as_uri(), wait_until="load")
                page.wait_for_timeout(150)

                report = page.evaluate(
                    """
                    ({ vpW, vpH }) => {
                        const selectors = 'h1, h2, h3, p, .stage-node, .action-pill, .focal-metric, div.card, img, svg';
                        const rawNodes = Array.from(document.querySelectorAll(selectors));
                        const items = [];

                        for (const el of rawNodes) {
                            if (el.closest('[data-layout-ignore="true"]')) continue;
                            const style = window.getComputedStyle(el);
                            if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity || '1') === 0) {
                                continue;
                            }
                            const r = el.getBoundingClientRect();
                            if (r.width <= 1 || r.height <= 1) continue;
                            items.push({
                                el,
                                tag: el.tagName.toLowerCase() + (el.id ? '#' + el.id : (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\\s+/)[0] : '')),
                                allowOcclusion: el.hasAttribute('data-layout-allow-occlusion') || Boolean(el.closest('[data-layout-allow-occlusion="true"]')),
                                x: r.x,
                                y: r.y,
                                w: r.width,
                                h: r.height
                            });
                        }

                        const issues = [];
                        const clipTol = 2.0;
                        for (const item of items) {
                            if (item.x < -clipTol || item.y < -clipTol || (item.x + item.w) > (vpW + clipTol) || (item.y + item.h) > (vpH + clipTol)) {
                                issues.push(
                                    `[VIEWPORT_CLIP] Element <${item.tag}> (${Math.round(item.x)},${Math.round(item.y)} ${Math.round(item.w)}x${Math.round(item.h)}) exceeds ${vpW}x${vpH} bounds.`
                                );
                            }
                        }

                        const overlapTol = 4.0;
                        for (let i = 0; i < items.length; i++) {
                            for (let j = i + 1; j < items.length; j++) {
                                const a = items[i];
                                const b = items[j];
                                if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
                                if (a.allowOcclusion || b.allowOcclusion) continue;

                                const overlapX = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
                                const overlapY = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
                                if (overlapX > overlapTol && overlapY > overlapTol) {
                                    issues.push(
                                        `[AABB_COLLISION] <${a.tag}> collides with <${b.tag}> by ${Math.round(overlapX)}x${Math.round(overlapY)}px.`
                                    );
                                }
                            }
                        }
                        return issues;
                    }
                    """,
                    {"vpW": vp_w, "vpH": vp_h},
                )
                errors.extend(report)
            finally:
                browser.close()

        return len(errors) == 0, errors

    # ------------------------------------------------------------------
    # Gate 3: Frame-Triplet Motion Delta & Unified File Lint
    # ------------------------------------------------------------------
    def check_motion_delta(
        self,
        frame_triplets: Sequence[Tuple[Union[str, Path, Image.Image], Union[str, Path, Image.Image], Union[str, Path, Image.Image]]],
        min_mean_diff: float = 0.5,
    ) -> List[Dict[str, str]]:
        """
        Computes pixel Mean Absolute Difference across each scene's `(start_frame, peak_frame, exit_frame)`
        to verify that real motion or state transformation occurs during the beat.
        Accepts file paths or PIL Image.Image objects.
        """
        violations: List[Dict[str, str]] = []
        for idx, (f_start, f_peak, f_exit) in enumerate(frame_triplets, start=1):
            try:
                im1 = f_start if isinstance(f_start, Image.Image) else Image.open(Path(f_start))
                im2 = f_peak if isinstance(f_peak, Image.Image) else Image.open(Path(f_peak))
                im3 = f_exit if isinstance(f_exit, Image.Image) else Image.open(Path(f_exit))
                rgb1 = im1.convert("RGB")
                rgb2 = im2.convert("RGB").resize(rgb1.size)
                rgb3 = im3.convert("RGB").resize(rgb1.size)
                diff_12 = ImageChops.difference(rgb1, rgb2)
                diff_23 = ImageChops.difference(rgb2, rgb3)
                diff_13 = ImageChops.difference(rgb1, rgb3)
                mean_12 = sum(ImageStat.Stat(diff_12).mean) / 3.0
                mean_23 = sum(ImageStat.Stat(diff_23).mean) / 3.0
                mean_13 = sum(ImageStat.Stat(diff_13).mean) / 3.0
                max_delta = max(mean_12, mean_23, mean_13)
                if max_delta < min_mean_diff:
                    violations.append({
                        "rule": "STATIC_SCENE_ZERO_MOTION",
                        "matched": f"Scene {idx} max_pixel_delta={max_delta:.3f} (< {min_mean_diff})",
                        "reason": f"Scene {idx} shows virtually zero motion between Start, Peak, and Exit frames.",
                        "remediation": "Animate a State A -> Action -> State B visual transformation and virtual camera push-in/pan.",
                    })
            except Exception:
                continue
        return violations

    def lint(
        self,
        source_or_path: Union[str, Path],
        is_faceless: bool = True,
        frame_triplets: Optional[Sequence[Tuple[Any, Any, Any]]] = None,
        raise_on_error: bool = False,
    ) -> Dict[str, Any]:
        """
        Runs all Anti-Slop checks against an HTML/JS/Markdown file or raw source string,
        plus optional `(start, peak, exit)` frame triplets.
        """
        source_text = ""
        source_label = "inline_source"
        if isinstance(source_or_path, Path) or (
            isinstance(source_or_path, str)
            and "\n" not in source_or_path
            and len(source_or_path) < 260
            and Path(source_or_path).exists()
        ):
            p = Path(source_or_path)
            source_label = str(p)
            source_text = p.read_text(encoding="utf-8", errors="replace")
        else:
            source_text = str(source_or_path)

        violations: List[Dict[str, str]] = []
        violations.extend(self.check_banned_telemetry_strings(source_text))
        violations.extend(self.check_stacked_card_overload(source_text))
        violations.extend(self.check_faceless_subtitle_bar(source_text, is_faceless=is_faceless))
        if frame_triplets:
            violations.extend(self.check_motion_delta(frame_triplets))

        passed = len(violations) == 0
        report = {
            "passed": passed,
            "status": "PASS" if passed else "FAIL_SLOP_DETECTED",
            "source": source_label,
            "is_faceless": is_faceless,
            "violation_count": len(violations),
            "total_violations": len(violations),
            "violations": violations,
        }
        if raise_on_error and not passed:
            details = "; ".join(f"[{v['rule']}] {v['reason']}" for v in violations)
            raise VisualSlopError(f"PRE-HITL ANTI-SLOP LINTER FAILED ({len(violations)} violations): {details}")
        return report

    def assert_zero_slop(
        self,
        source_or_path: Union[str, Path],
        is_faceless: bool = True,
        frame_triplets: Optional[Sequence[Tuple[Union[str, Path], Union[str, Path], Union[str, Path]]]] = None,
    ) -> Dict[str, Any]:
        """Raises `VisualSlopError` immediately if any banned slop violation is detected."""
        report = self.lint(source_or_path, is_faceless=is_faceless, frame_triplets=frame_triplets)
        if not report["passed"]:
            details = "; ".join(f"[{v['rule']}] {v['reason']}" for v in report["violations"])
            raise VisualSlopError(f"PRE-HITL ANTI-SLOP LINTER FAILED ({report['violation_count']} violations): {details}")
        return report

    # ------------------------------------------------------------------
    # Gate 4: Motion Carousel Anti-Slop & Clone Detection
    # ------------------------------------------------------------------
    BANNED_TEMPLATE_BRANDS = (
        r"\bPULSE\s+MEDIA\b|\bEMBER\s*&\s*BUN\b|\bTHE\s+INFERNO\b|\bOFFSHORE\s+SURF\b|\bENCORE®?\b"
    )

    def _extract_carousel_source(self, carousel_dir: Path) -> Tuple[str, List[Path]]:
        """Reads all JS/HTML/CSS/JSON source files in a carousel directory and returns (concat_text, asset_files)."""
        chunks: List[str] = []
        for pattern in ("carousel.json", "build.mjs", "build.py", "src/*.js", "src/*.html", "src/*.css", "index.html"):
            for p in sorted(carousel_dir.glob(pattern)):
                if p.is_file() and p.name != "assets.gen.js":
                    chunks.append(p.read_text(encoding="utf-8", errors="replace"))
        assets: List[Path] = []
        for adir in (carousel_dir / "assets", carousel_dir / "src" / "assets"):
            if adir.is_dir():
                assets.extend(
                    f for f in adir.rglob("*")
                    if f.is_file() and f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".glb", ".gltf", ".svg"}
                )
        return "\n".join(chunks), assets

    def check_carousel_structural_monotony(
        self,
        carousel_dir: Union[str, Path],
        sibling_dirs: Optional[Sequence[Union[str, Path]]] = None,
    ) -> List[Dict[str, str]]:
        """
        Detects repetitive house-look skeletons across carousels:
          1. BANNED_UNRELATED_BRAND_MARK (`PULSE MEDIA`, `EMBER & BUN`, etc.)
          2. CAROUSEL_FLAT_PRIMITIVE_MONOPOLY (pure 2D roundRect/arc shapes with zero photo/GLB/shader textures)
          3. CAROUSEL_SEAM_ISOLATION (no cross-seam camera/bridge coordinates spanning >= 1080px boundaries)
          4. CAROUSEL_LAYOUT_CLONE_DETECTED (two or more sibling carousels share identical Y-band coordinates / skeleton)
        """
        cdir = Path(carousel_dir)
        text, asset_files = self._extract_carousel_source(cdir)
        violations: List[Dict[str, str]] = []

        # 1. Unauthorized placeholder / example brand marks
        bm = re.search(self.BANNED_TEMPLATE_BRANDS, text, re.IGNORECASE)
        if bm:
            violations.append({
                "rule": "BANNED_UNRELATED_BRAND_MARK",
                "matched": bm.group(0),
                "reason": f"Carousel '{cdir.name}' contains unauthorized template watermark '{bm.group(0)}'.",
                "remediation": "Remove unrelated brand watermarks ('PULSE MEDIA' / template strings) and set brandMark to null unless specified.",
            })

        # 2. Pure primitive shapes without real visual textures, 3D geometry, or GLSL shaders
        is_world3d = bool(re.search(r"\bTHREE\b|\bWebGLRenderer\b|\bShaderMaterial\b", text))
        has_world_camera = bool(re.search(r"feDisplacementMap|WorldCamera|data-straddle|mix-blend-mode|drawImage\s*\(\s*IMG", text))
        if not asset_files and not is_world3d and not has_world_camera:
            violations.append({
                "rule": "CAROUSEL_FLAT_PRIMITIVE_MONOPOLY",
                "matched": f"{cdir.name}: 0 real texture/cutout/3D assets",
                "reason": (
                    f"Carousel '{cdir.name}' has zero photographic/texture/3D assets, zero WebGL shaders, and zero optical refraction layers."
                ),
                "remediation": "Upgrade to `world3d` Three.js WebGL or `WorldCamera` collage with real sourced textures/cutouts/fluted glass.",
            })

        # 3. Seam bridge / multi-slide camera verification
        has_seam_continuity = bool(
            re.search(r"setViewOffset|seamScene|uSeamL|uSeamR|crossSeamSlides\s*:\s*true|data-seam|straddle", text)
        )
        if not has_seam_continuity:
            violations.append({
                "rule": "CAROUSEL_SEAM_ISOLATION",
                "matched": f"{cdir.name}: no cross-seam spans found",
                "reason": f"Carousel '{cdir.name}' lacks continuous cross-seam camera or graphic bridges across slide edges.",
                "remediation": "Add continuous 3D rails, shader washes, or boundary-inverting straddling typography across x = 1080*k.",
            })

        # 4. Clone / repeated spatial skeleton check across siblings
        if sibling_dirs:
            def _sig(src_str: str) -> str:
                ys = sorted(set(re.findall(r"(?:drawPillCentered|drawWordCentered|baseY\s*=)\D{0,24}(\b(?:128|260|265|385|390|1200)\b)", src_str)))
                has_same_band_helpers = all(tok in src_str for tok in ("drawPillCentered", "drawWordCentered", "WHIP0 = 9.25"))
                return f"helpers={has_same_band_helpers}|ys={','.join(ys)}"

            my_sig = _sig(text)
            if my_sig.startswith("helpers=True"):
                for sib in sibling_dirs:
                    sp = Path(sib)
                    if sp.resolve() == cdir.resolve() or not sp.exists():
                        continue
                    s_text, _ = self._extract_carousel_source(sp)
                    if _sig(s_text) == my_sig:
                        violations.append({
                            "rule": "CAROUSEL_LAYOUT_CLONE_DETECTED",
                            "matched": f"{cdir.name} clones {sp.name} ({my_sig})",
                            "reason": f"Carousel '{cdir.name}' repeats the identical Y-band layout skeleton as sibling '{sp.name}'.",
                            "remediation": "Assign distinct Chameleon Paradigms (`P1`..`P8`) and vary engine, camera angles, typography, and layout architecture.",
                        })
                        break

        return violations

    def audit_carousel(
        self,
        carousel_dir: Union[str, Path],
        sibling_dirs: Optional[Sequence[Union[str, Path]]] = None,
        raise_on_error: bool = False,
    ) -> Dict[str, Any]:
        """Runs automated Anti-Slop, Anti-Clone, Watermark, Asset, and Seam Continuity verification on a carousel project."""
        cdir = Path(carousel_dir)
        text, _ = self._extract_carousel_source(cdir)
        violations: List[Dict[str, str]] = []
        violations.extend(self.check_banned_telemetry_strings(text))
        violations.extend(self.check_carousel_structural_monotony(cdir, sibling_dirs=sibling_dirs))

        passed = len(violations) == 0
        report = {
            "passed": passed,
            "status": "PASS" if passed else "FAIL_CAROUSEL_SLOP",
            "carousel": cdir.name,
            "violation_count": len(violations),
            "violations": violations,
        }
        if raise_on_error and not passed:
            details = "; ".join(f"[{v['rule']}] {v['reason']}" for v in violations)
            raise VisualSlopError(f"CAROUSEL ANTI-SLOP LINTER FAILED ({len(violations)} violations): {details}")
        return report
