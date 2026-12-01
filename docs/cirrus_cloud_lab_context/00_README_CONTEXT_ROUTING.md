# Antigravity Workspace Context — Pipeline Routing & Usage Rules

This folder contains the canonical knowledge base for **Michael Gordon** and **Cirrus Cloud Lab**. Whenever an agent in Antigravity dissects this workspace to run keyword research, generate content calendars, draft social posts, write video scripts, or compose Upwork proposals, follow the routing rules below.

## 1. Document Map & Priority Order

1. **`02_voice_and_guardrails.md` (MANDATORY — Read First on Every Run)**
   * Enforces Trinidadian Standard English (TSE) cadence, short-beat sentence structure, ownership-first framing, and strict red-line exclusions (no hourly rates, no fabricated metrics, no mentioning Senmizu/Sanmizu, and no bashing other AI demos).
2. **`06_voice_calibration_log.md` + `voice_profile.json` (MANDATORY — Read Right After `02` on Every Script Run)**
   * Living Speech & Delivery Learning Log compiled from Michael's real rehearsal notes and post-shoot Whisper transcripts (`src/scripting/voice_calibrator.py`). Enforces the **75% Natural Spoken Phrasing / 25% Social Retention Nudge** rule so beats match Michael's natural cadence while still pulling strong attention and minimizing caption edits.
3. **`01_founder_profile.md` (Identity, Career Arc & Links)**
   * Provides Michael Gordon's verified background (10+ years from WordPress & hosting into cloud architecture & AI, CTO at The Lenscape Company Ltd. since 2022), handles, and geographical/timezone positioning.
3. **`03_products_and_proof.md` (Technical Catalog & Live Portfolio)**
   * Source of truth for all live web platforms, AI showcase tools, and **Meridian**. Agents must only cite features, stacks, and statuses explicitly documented here.
4. **`04_icp_and_business_goals.md` (80/20 Strategic Split & Offers)**
   * Governs topic weighting (**80% custom full-stack web & AI engineering** / **20% Meridian visibility**) and defines which client engagements to attract vs. avoid.
5. **`05_channel_formats_and_hooks.md` (Output Templates)** *(Pending upload — drop into this folder when ready)*
   * Provides exact structural templates for LinkedIn posts, carousels, X posts, short-beat video scripts, Upwork proposals, and lead follow-up emails.

## 2. Task-Specific Context Routing

* **When generating a Content Plan or 30-Day Calendar:**
  * Enforce the **80/20 split** from `04_icp_and_business_goals.md` (80% custom full-stack GCP/AI engineering + live demo tear-downs + everyday builder value; 20% *Meridian* build-in-public updates).
  * Map keywords from the research agent directly to the real tech stacks in `03_products_and_proof.md` (`Google Cloud Run`, `Gemini`, `Claude`, `TypeScript`, `Firebase/Firestore`, `PostgreSQL`, `JSON Schemas`, `Search Grounding`).
* **When writing Video Scripts (YouTube, LinkedIn, X):**
  * Apply the **short-beat teleprompter formatting** and **Trinidadian Standard English** cadence defined in `02_voice_and_guardrails.md`.
  * Ground every visual cue in real UI components documented in `03_products_and_proof.md`.
* **When writing Upwork Proposals or Outbound Follow-Ups:**
  * Lead with the client's technical problem and Offer #1 or Offer #2 from `04_icp_and_business_goals.md`.
  * Reference live proof (`competitorlens.ai.studio`, `lenscapecompany.com`, `thenook.shop`) without quoting hourly rates or dollar figures.

## 3. Pre-Output Verification Checklist

Before finalizing any generated asset, verify:
- [ ] Zero mentions of `Senmizu`, `Sanmizu`, or `senmizu.com`.
- [ ] Zero comparisons to "fragile chat wrappers" or competing freelancers/AI demos.
- [ ] Zero hourly rates, service fees, or invented percentage statistics.
- [ ] Sentences are concise, natural in Trinidadian Standard English, and free of robotic AI buzzwords.
