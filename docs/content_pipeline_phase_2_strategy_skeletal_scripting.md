# Content Pipeline Phase 2: Strategy & Skeletal Scripting Specification

## 1. Executive Summary & Purpose
Phase 2 transforms the raw trend reports generated in Phase 1 into structured, actionable filming briefs. Rather than producing generic, fully written scripts, Phase 2 focuses on a data-backed **Triple-Hook Matrix** and outputs a **Skeletal Script & Shot List** directly into Google Docs for human review and raw footage recording.

---

## 2. The Triple-Hook & Angle Matrix Engine

The `Triple_Hook_Angle_Matrix` skill analyzes high-performing content patterns from Phase 1 data and generates three distinct, synchronized hook layers for every content angle.

```
┌────────────────────────────────────────────────────────────────────────┐
│                        TRIPLE-HOOK MATRIX                              │
├───────────────────┬────────────────────────────────────────────────────┤
│ 1. Verbal Hook    │ Spoken opening line (0–3s) targeting curiosity     │
│ 2. Written Hook   │ On-screen text overlay complementing spoken text   │
│ 3. Visual Hook    │ Pattern interrupt, prop, gesture, or alpha overlay │
└───────────────────┴────────────────────────────────────────────────────┘
```

### Hook Layer Specifications:
1. **Verbal Hook (Audio):**
   * *Target Duration:* $0.0\text{s} - 3.5\text{s}$
   * *Objective:* Deliver a counter-intuitive statement, curiosity gap, or high-stakes question.
2. **Written / On-Screen Hook (Visual Text):**
   * *Target Duration:* $0.0\text{s} - 5.0\text{s}$
   * *Objective:* Provide text overlay styling that complements—rather than repeats word-for-word—the verbal hook to increase viewer retention.
3. **Visual Hook / Interrupt (Video/Graphics):**
   * *Target Duration:* $0.0\text{s} - 2.0\text{s}$
   * *Objective:* Immediate visual disruption (e.g., tight camera crop, movement, prop setup, background color shift, or WebM alpha overlay).

### Angle Selection Engine:
The agent evaluates the topic against historical performance data to select the optimal narrative format:
* **Talking Head / "Yap" Style:** Ideal for opinionated breakdowns, direct advice, and raw authority building.
* **Visual Essay:** B-roll heavy, fast cuts, overlay graphics, and voiceover-driven narration.
* **Step-by-Step Tutorial:** Screen recordings, kinetic text popups, and structured numbered lists.
* **Case Study / Counter-Example:** Story-driven, contrasting failure vs. success scenarios.

---

## 3. Google Docs Skeletal Script Schema

The `Brand_Voice_Scriptwriter` skill uses the Google Docs API to instantiate a pre-formatted document in your Google Drive workspace.

### Skeletal Document Template Structure:

```markdown
# [SKELETAL SCRIPT] Title: {Topic_Name}
**Niche:** {Target_Niche} | **Angle:** {Selected_Angle} | **Estimated Length:** {Target_Duration}s
**Google Drive Input Folder:** {Drive_Raw_Footage_URL}
**Document Status:** [ DRAFT / APPROVED / READY_FOR_ASSEMBLY ]

---

## Section 1: The Triple-Hook (0:00 - 0:05)
* **Verbal Line:** "{Spoken_Hook_Text}"
* **On-Screen Text:** "{Overlay_Text_Style_Instructions}"
* **Visual Action / framing:** {Camera_Angle_Crop_Prop_or_Alpha_Overlay_Instructions}

---

## Section 2: Core Body Points & Shot List (0:05 - 0:45)
*(Talking Points & Bulleted Structure for Natural Delivery)*

| Timestamp | Talking Point / Core Concept | Visual Cue / B-Roll / Graphic |
| :--- | :--- | :--- |
| **0:05 - 0:15** | Point 1: {Core_Concept_1} | {Broll_Stock_or_Screen_Recording_Note} |
| **0:15 - 0:30** | Point 2: {Core_Concept_2} | {Motion_Graphic_or_Popup_Note} |
| **0:30 - 0:45** | Point 3: {Core_Concept_3} | {Green_Screen_or_Visual_Overlay_Note} |

---

## Section 3: Call To Action & Outro (0:45 - 0:60)
* **Verbal Line:** "{CTA_Spoken_Line}"
* **Visual Cue:** {On_Screen_Card_or_End_Screen_Graphic}

---

## Director's Filming Cues
* **Energy / Pitch:** {Vocal_Tone_Instructions}
* **Pacing:** {Target_Words_Per_Minute}
* **Lighting & Framing:** {Framing_Instruction}
```

---

## 4. Human-in-the-Loop (HITL) Checkpoint Workflow

```
[ Agent Generates Doc ] ──> [ User Reviews & Edits ] ──> [ Status Set to APPROVED ]
                                                                  │
[ Pipeline Pauses ] <── [ User Records & Uploads Raw ] <──────────┘
        │
        ▼
[ Status Set to READY_FOR_ASSEMBLY ] ──> [ Triggers Phase 3 Engine ]
```

1. **Review & Editing:** The creator opens the generated Google Doc, makes direct line edits, adjusts shot list ideas, and selects preferred talking points.
2. **Approval Trigger:** The creator updates the `Document Status` field in the doc header to `APPROVED`.
3. **Filming & Upload:** The creator records raw video/audio takes (if doing talking head/yap style) and drops the files into the linked Google Drive folder.
4. **Assembly Trigger:** Changing `Document Status` to `READY_FOR_ASSEMBLY` fires a Google Drive Webhook/Cloud Event that passes the script metadata and raw file paths directly to **Phase 3 (Media Assembly)**.