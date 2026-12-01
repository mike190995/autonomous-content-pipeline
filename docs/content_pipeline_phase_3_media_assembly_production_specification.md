# Content Pipeline Phase 3: Media Assembly & Production Specification

## 1. Executive Summary & Architecture
Phase 3 ingests approved skeletal scripts, metadata, and raw footage files from Phase 2 to produce polished, export-ready vertical ($9:16$) or horizontal ($16:9$) video assets. 

The pipeline includes a **Voiceover Generation Failover System**, an **Envato Elements / Market MCP Ingestion Skill**, a **Multi-Modal Visual Asset Matcher**, and a composite editing engine driven by the **`video-use`** and **`remotion`** skill tools.

---

## 2. Voiceover Generator & Failover Architecture

When raw creator voiceover is not provided, the `Voiceover_Synthesizer` skill generates automated speech using an explicit fallback model.

```
                  ┌───────────────────────────────┐
                  │ Voiceover Generation Requested│
                  └───────────────┬───────────────┘
                                  │
                                  ▼
                     [ Attempt ElevenLabs API ]
                                  │
                ┌─────────────────┴─────────────────┐
                │                                   │
          (Success 200)                      (Error 429/500)
                │                                   │
                ▼                                   ▼
      [ Use ElevenLabs MP3 ]             [ Trigger GCP TTS Fallback ]
                                                    │
                                                    ▼
                                         [ Generate GCP Chirp 3 HD ]
```

### Voiceover Skill Logic:
* **Primary Provider:** ElevenLabs API (Custom Voice Clone / Multilingual v2).
* **Failover Conditions:** Token limit reached (Quota 429), API timeout ($>10\text{s}$), or HTTP error 5xx.
* **Secondary Provider:** Google Cloud Text-to-Speech API (`Chirp 3 HD` or `Neural2` voices with custom SSML rate/pitch controls).
* **Audio Normalization:** All voice outputs are passed through `ffmpeg` filters to enforce $-14\text{ LUFS}$ loudness standards and normalize peak volume to $-1.0\text{ dB}$.

---

## 3. Multi-Modal Visual Asset Matcher & Envato Integration

The `Visual_Asset_Matcher` skill identifies, evaluates, and approves complementary visual and audio elements before timeline rendering.

### Envato Elements & Market Integration (API / MCP Server)
Asset discovery and download automation rely on the **`envato-mcp`** server and the **Envato Personal Token API** (`ENVATO_TOKEN`).

```
 ┌───────────────────────────┐
 │ Script Keyword / Shot List│
 └─────────────┬─────────────┘
               │
               ▼
  [ Envato MCP / API Search ]  <── Authentication via ENVATO_TOKEN
               │
   ┌───────────┴───────────┐
   ▼                       ▼
[ Stock B-Roll ]     [ Audio / SFX ]
   │                       │
   └───────────┬───────────┘
               │
               ▼
  [ Download & License Check ]
               │
               ▼
 [ Multimodal Quality Pass ]
```

* **Authentication:** Authenticates using an `ENVATO_TOKEN` configured as an environment variable in the MCP server runtime environment.
* **Catalog Coverage:**
  * **Stock Footage & B-Roll:** Searches high-definition background clips based on visual context tags.
  * **Audio & SFX:** Pulls transitions (whooshes, pops, risers) and background music tracks matching mood parameters.
  * **Motion Graphics & Overlays:** Retrieves WebM transparent overlays, lower-third templates, and transition graphics.
* **Automation Workflow:**
  1. `Visual_Asset_Matcher` sends search parameters (e.g., keyword query, media category) to the `envato-mcp` tool.
  2. The server queries the catalog endpoint and returns candidate asset metadata, download links, and licensing records.
  3. Previews or keyframes are downloaded to Cloud Run temporary storage for visual verification.

### Quality & Style Verification Pass (Vision Evaluation):
Before an asset is committed to the edit timeline, a keyframe is passed to a multimodal model (Gemini 2.5 Flash) with the brand style guidelines.

```
              ┌──────────────────────────────────────────┐
              │ Candidate Asset Keyframe + Script Context │
              └────────────────────┬─────────────────────┘
                                   │
                                   ▼
                   [ Multimodal Assessment Pass ]
                                   │
         ┌─────────────────────────┼─────────────────────────┐
         ▼                         ▼                         ▼
 [ Semantic Fit Score ]  [ Aesthetic Match Score ]  [ Pacing Match Score ]
     (Min: 0.80)               (Min: 0.75)               (Min: 0.80)
         │                         │                         │
         └─────────────────────────┼─────────────────────────┘
                                   │
                         [ Combined Score >= 0.78 ]
                                   │
                         ┌─────────┴─────────┐
                         ▼                   ▼
                     (APPROVED)          (REJECTED)
                         │                   │
                         ▼                   ▼
                  [ Insert Timeline ]   [ Fetch Next ]
```

---

## 4. Composite Video Editing Engine (`video-use` + `remotion`)

Editing is split between complementary skills coordinated by the `Master_Video_Orchestrator` agent.

### Tool Division of Labor:

| Processing Task | Responsible Skill / Service | Execution Detail |
| :--- | :--- | :--- |
| **Asset Sourcing & Licensing** | `envato-mcp` / Envato API | Searches, fetches, and verifies licenses for B-roll, SFX, and video overlays. |
| **Silence Removal / Jump Cuts** | `video-use` | Detects audio pauses $<0.3\text{s}$ in raw talking-head footage and cuts dead space. |
| **Multi-Track Layering** | `video-use` | Stitches Base Footage $\rightarrow$ B-Roll Overlays $\rightarrow$ Alpha Overlays $\rightarrow$ Audio/SFX. |
| **Chroma Keying** | `video-use` | Removes green screen backgrounds and composites subjects over custom B-roll/graphics. |
| **Kinetic Captions** | `remotion` | Renders animated word-by-word captions synced to speech timestamps. |
| **Lower Thirds & Popups** | `remotion` | Renders dynamic lower thirds, bullet point cards, and progress bars as transparent video tracks. |
| **Motion UI Graphics** | `remotion` | Renders programmatic React charts, code blocks, and UI mockups. |

---

## 5. End-to-End Execution Flow: Talking Head ("Yap") Example

Below is the execution pipeline when processing raw user footage for a talking-head video:

1. **Ingestion:** Creator drops 2 raw `.MOV` files into the linked Google Drive folder.
2. **Transcription & Assembly (`video-use`):**
   * Downloads raw files to Cloud Run temporary storage.
   * Transcribes audio track to generate word-level timestamp JSON.
   * Executes silence removal and joins takes into a single dialogue track.
3. **Graphic Generation (`remotion`):**
   * Passes word-level timestamps to `remotion` to generate animated vertical captions (brand fonts and colors).
   * Generates a dynamic lower third for the first 5 seconds.
4. **Envato Asset Retrieval & SFX Integration (`envato-mcp` + `Visual_Asset_Matcher` + `video-use`):**
   * Identifies key concepts in the transcript requiring B-roll.
   * Calls `envato-mcp` using `ENVATO_TOKEN` to query and download 2 matching B-roll clips and 3 SFX elements (whoosh on caption transition, pop on text card).
   * Verifies clips using Gemini 2.5 Flash multimodal pass ($\text{Combined Score} \ge 0.78$).
   * Overlays Remotion graphics and Envato B-roll clips onto the base dialogue track using `video-use`.
5. **Final Render & Export:**
   * Renders the final video as a $9:16$ $1080 \times 1920$ MP4 file at 30fps.
   * Exports the file to the Google Drive `Approved_Exports` folder using the naming convention:
     `[YYYY-MM-DD]_[Niche]_[HookType]_[Status].mp4`