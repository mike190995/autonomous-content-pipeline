# 06 — Voice DNA & Speech Calibration Log (Living Learning Loop)

**Speaker:** Michael Gordon (Cirrus Cloud Lab)  
**Baseline:** Trinidadian Standard English (TSE) — Warm, Grounded CTO Delivery  
**Calibration Ratio:** `75%` Authentic Spoken Phrasing / `25%` Social Retention Nudge  
**Learned Swaps Logged:** `2` | **Transcript Diffs Analyzed:** `0`

---

## 1. The Retention vs. Authenticity Calibration Rule

> Never clone rambling casual speech 1:1. Always nudge toward scroll-stopping 0:00-0:05 hooks, 2.5s-4.0s visual beat switches, and clear international comprehension — while phrasing every beat in the exact words Michael says effortlessly on Take 1 so motion plates and Whisper captions lock cleanly.

* **What we adapt to Michael's natural speech:** Openers (`Aight, so...`), crisp verbs (`lock in`, `wire up`), light TSE imperatives (`Doh let...`), and familiar nouns (`Antigravity`, `web development`, `platform`) so beats map cleanly to motion plates and Whisper needs fewer manual caption fixes.
* **What we ALWAYS nudge toward social attention:** Zero slow warm-ups or filler throat-clearing in `0:00–0:05`, tight `7–14` word breath clauses, one clear visual proof per `3s–5s` beat, and a single crisp closing question/CTA.

---

## 2. Learned Phrasing Swaps (`Scripted -> Spoken`)

| ID | Asset | Category | Stiff / Written Draft | Calibrated Spoken Delivery (Use This Style) | Retention Guardrail |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `cal-001` | `W1-RL-01` | `HOOK_OPENER` | Before I write a single Gemini prompt on a new app, I lock down three infrastructure habits I learned from a decade of hosting. | **Aight, so before I even write a single prompt in Antigravity, I lock in three infrastructure habits I learned from a decade of web development.** | Keep the tight 0:00-0:06 curiosity tension ('before I even write a single prompt... 3 habits') with zero throat-clearing or slow intro. |
| `cal-002` | `W1-RL-01` | `BEAT_DELIVERY` | Habit one: never let heavy media slow down your first screen. | **Habit one: doh let heavy media slow down your platform.** | Pair 'platform' or 'heavy media' directly with a visual page-load cut (-80ms lead-in) so international viewers immediately get the point. |

---

## 3. Cadence & Phrasing Signatures

* **Target Clause Length:** `7–14` words per breath line.
* **Natural Openers:** `Aight, so before I even...`, `Aight, look at...`, `Here is how I handle...`
* **Preferred Verbs & Connectors:** `so before I even`, `lock in`, `wire up`, `Simple as that.`
* **Light TSE Markers (Natural, Globally Clear):** `Aight`, `Doh let`, `real strong`
* **Avoid Stiff Formulations:** `Never let heavy media slow down your first screen`, `lock down three infrastructure habits`, `a decade of hosting`

---

## 4. Whisper ASR Bias Lexicon & Caption Auto-Corrections

Synced automatically into `DialectWhisperProcessor` (`src/production/dialect_whisper_processor.py`) so Caribbean cadence and Cirrus technical terms transcribe cleanly on Take 1:

* **Priority Terms:** `Aight`, `doh`, `Antigravity`, `CompetitorLens`, `Cirrus Cloud Lab`, `Cloud Run`, `Firestore`, `Meridian`, `QuickBooks`, `jsPDF`, `responseSchema`, `urlContext`, `googleSearch`, `Lenscape`, `The Nook`, `Trinidad`
* **Auto-Corrections:** `anti-gravity` → `Antigravity`, `anti gravity` → `Antigravity`, `competitor lens` → `CompetitorLens`, `fire store` → `Firestore`, `cloud run` → `Cloud Run`, `dough let` → `Doh let`, `doe let` → `Doh let`, `aight` → `Aight`
