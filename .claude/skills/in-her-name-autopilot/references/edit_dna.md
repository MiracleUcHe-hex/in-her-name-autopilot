# Edit DNA — Pacing, Visual Grammar, Mobile Assembly & CapCut Rules

Synthesized from the full-timeline breakdowns of `rZ4HSdp7FZ8` (21:27) and `JnopY8ix-OI` (47:32) and locked to [signature.md](signature.md).

---

## 1. Pacing Curve (Verified Benchmarks)

| Section | Cut Rate | Avg Shot Length | Visual Density |
| --- | --- | --- | --- |
| **Cold Open (`0:00–1:15`)** | **30–35 cuts/min** | **~1.7s / shot** | Hyper-cut montage: local news, night police lights, town/apt aerials, 1–2s primary audio bites, bold location/date stamps |
| **Title Card (`1:15–1:18`)** | Static `3s` hold | `3.0s` | Aged-bone `FILE NO. XXX // CASE DOSSIER` card + soft piano/cello chord |
| **Narrated Story & Evidence** | **2.5–6.5 cuts/min** | **9–20s / shot** | White-framed victim portraits on `#161513` desk, tinted OSM maps, quote cards, warrant scans, 2–3 recycled establishing aerials |
| **911 / Hearing / Presser Blocks** | **0.86–1.89 cuts/min** | **30–66s / shot** | Verbatim `transcript_sheet` with amber highlighting (911/audio) or multi-angle courtroom/presser with **visual relief cutaways every 45–90s** |
| **Closing Ledger (`Last ~60s`)** | **1–2 cuts/min** | `20–30s / card` | Quiet `STATUS // CASE LEDGER` card + tip line + public-records/AI disclosure |

---

## 2. Visual Asset Toolkit (Archival Case-File Edition)

1. **Title Card (`title_card`)**: Aged-bone `#ECE5D8` folder sheet on `#161513` charcoal desk, `FILE NO. XXX // CASE DOSSIER` tab, serif bold headline, serif italic deck, bottom primary-record strip.
2. **Quote / Testimony Card (`quote_card`)**: Aged-bone `EXHIBIT // COURT TRANSCRIPT` sheet with muted surrounding transcript lines (`#9A9284`) above/below the decisive serif italic quote, translucent Evidence Amber (`#C88A2E`) highlight band, and monospace witness/timecode footer.
3. **"Charged With" Docket (`charged_with_card`)**: `DOCKET // CRIMINAL CHARGES` sheet with rotated (`-5°`) distressed Dried-Rust (`#8E3B2E`) `CHARGED WITH` stamp, numbered statutory counts, and `"ALL DEFENDANTS ARE PRESUMED INNOCENT UNTIL PROVEN GUILTY"` footer.
4. **Location Map (`location_map`)**: `EXHIBIT // LOCATION MAP` sheet using a real desaturated/warm-tinted OpenStreetMap/CartoDB basemap (`#E3DAC9` / `#1D1B18`) with Evidence Amber dashed route, `A -> B -> C` circular pins, compass rose, and scale bar.
5. **911 / Audio-Only Visual (`transcript_sheet`)**: **Never** use bouncing white equalizer bars over blurred photos. Present 911/jail audio on an aged-bone `EXHIBIT // 911 DISPATCH LOG` transcript sheet with active-line Evidence Amber highlighting tracking the spoken dialogue.
6. **Victim Portraits & Archival Photos (`framed_photo`, `photo_pair`)**: Centered with subtle warm white/bone border on `#161513` desk (or paired side-by-side over dark desk vignette) with `100% -> 105%` slow Ken Burns zoom and quiet monospace caption.
7. **Split Comparison / Flash Stamps / Trigger Warning (`split_comparison`, `flash_stamp`, `trigger_warning`)**: High-clarity archival comparison plates, rapid cold-open stamp flashes, and 4-second aged-bone skip-ahead discretion notices.
8. **Corner Bug (`corner_bug`)**: Top-right `FILE // XXX` in monospace (`#4A453E` / muted bone pill) on the dark desk margin — zero circular or cartoon logos.

---

## 3. Caption & Audio Mastering Rules
- **Caption Rule (Strict)**:
  - **Narrator voiceover**: **NO** burnt-in captions on screen.
  - **Archival audio** (911 calls, bodycam, press conferences, court hearings, Ring/social clips): **ALWAYS** display clean lower-center captions (either on a separate editable `.srt`/text track for CapCut or cleanly rendered in `clips_framed/` for turnkey MP4 output).
- **Audio Levels**:
  - Target **`-19 LUFS` to `-23 LUFS`** integrated loudness (`-21.0 LUFS` default, `<= -1.5 dBFS` true-peak ceiling).
  - Leave **`1.2s–1.6s`** intentional breathing pauses before major revelations or act transitions.
  - Bed music: Subtle acoustic piano / low cello at `-28 dB` to `-32 dB` under narration; cut music completely during raw 911, distressing broadcast/courtroom cross-examination, and trigger-warning holds.
- **Skip-Ahead Trigger Warnings**: Before any distressing 911 call or graphic testimony, hold a 4-second aged-bone warning card giving the **exact skip timestamp** (`MM:SS`) computed by `align_voiceover.py`.

---

## 4. Asset Reuse Economy (Built for 3–4 Uploads/Week)
- **2–3 establishing location aerials / Pixabay night-drive clips**: Reuse cleanly across chapter transitions (benchmark `rZ4HSdp7FZ8` reused 3 drone shots 10+ times).
- **3–5 respectful victim photos**: Reuse with varied framing (single centered portrait, 2-up family context, muted corner portrait).
- **1–2 visual relief cutaways during long pressers/hearings**: Every 45–90s during a press conference or hearing, cut to a location shot, map plate, or framed exhibit for 8–12s while primary audio continues unbroken (`build_archival_clips.py` automates this).
- **Reusable `render_case_graphics.py` pipeline**: Generate all cards in one JSON pass at `1920x1080`.

---

## 5. Standing CapCut & Editing Rules (For CapCut Desktop Export)
1. **News Clips — Crop/Zoom Out TV Logos**: Slightly zoom/crop news broadcast clips (`zoom_crop: 1.08` default in `build_archival_clips.py`) so station/network logos, watermarks, and tickers do not appear in the frame.
2. **Archival Captions — Separate Editable Track**: When exporting to CapCut (`export_capcut_draft.py`), use clean logo-cropped clips from `build/clips_clean/` and attach the synchronized `archival_captions.srt` track separately instead of burning text into video pixels.
3. **Images — Keep as Native Photo Materials**: Import still images and graphic plates (`PNG`/`JPG`) directly as native CapCut `photo` materials (not pre-rendered `.mp4` clips) so durations can be dragged/extended freely on the CapCut timeline.

---

## 6. Mobile / Web App Auto-MP4 & Contact-Sheet Workflow
When the user produces or edits an episode from a phone (Antigravity Mobile / Web app or remote workspace):
1. **Turnkey Master Render**: Use `build_archival_clips.py --caption-mode both` + `assemble_episode.py` to produce a publish-ready `1920x1080` 30fps H.264/AAC MP4 (`episode_master.mp4`) with `-21 LUFS` mastered audio, logo-cropped archival clips, lower-center archival captions, and Ken Burns motion on portraits.
2. **Visual QA Without Desktop Video Player**: Generate `graphics/graphics_contact_sheet.png`, `assets/broll/broll_vetting_sheet.png`, and `build/qa_contact_sheet.png` so the user can inspect every plate, B-roll clip, and final sample frame in chat.
3. **Chat-Driven Revision Loop**: Apply user edit notes directly to `graphics_spec.json`, `archival_clips.json`, or `edit_timeline.json`, re-run `assemble_episode.py` + `verify_episode.py`, and return the updated `qa_contact_sheet.png` and `qa_report.json`.
