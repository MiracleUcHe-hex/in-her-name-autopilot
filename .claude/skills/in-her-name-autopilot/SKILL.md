---
name: in-her-name-autopilot
description: End-to-end faceless true-crime documentary autopilot for "In Her Name: Case Files" — case vetting, primary-record fact-checking, Pure Mystery-First scripting, automated or manual voiceover + Whisper alignment, Archival Case-File graphics, archival clip framing/captions, full cross-platform FFmpeg 1080p MP4 assembly (works from phone/mobile/web or desktop), optional CapCut desktop draft export, and YouTube packaging compliance. Use when creating, scripting, generating graphics for, assembling, or editing an "In Her Name: Case Files" episode.
compatibility: Cross-platform (Windows, macOS, Linux, cloud/mobile workspaces). Requires Python 3.10+, ffmpeg/ffprobe, Pillow, numpy, requests, python-dotenv, and faster-whisper (optional yt-dlp; optional CapCut desktop for draft export).
metadata:
  channel: "In Her Name: Case Files"
  version: "2.0.0"
---

# In Her Name: Case Files — Autopilot Production Skill

This skill runs the full, portable production pipeline for **In Her Name: Case Files** across **Antigravity (Desktop + Mobile/Web app)**, **OpenAI Codex**, **Claude Code / Claude.ai**, and **OpenCode**.

It enforces your locked [Channel Bible](references/channel_bible.md), [Visual & Editorial Signature](references/signature.md), [Winning Patterns](references/winning_patterns.md), [Script DNA](references/script_dna.md), [Edit DNA](references/edit_dna.md), [Outlier Case Queue](references/outlier_case_queue.md), and [Tool & JSON Schemas](references/tool_schemas.md).

---

## 1. Portable Workspace & Secret Hygiene Rules

1. **Workspace-Relative Execution**: Store all episode files inside the active project workspace under `videos/<episode_slug>/`. Never hardcode personal machine paths (`C:\Users\...`), and never write outside the active workspace (except optional CapCut desktop draft exports when explicitly exporting to CapCut).
2. **Skill-Relative Scripts**: Invoke every helper script relative to this skill directory (`<SKILL_DIR>/scripts/<script>.py`), whether this skill is installed in `.agents/skills/`, `.claude/skills/`, `.opencode/skills/`, or a user-global skills folder.
3. **Secret Hygiene**: Load `PIXABAY_API_KEY` (and optional `FISH_API_KEY`, `FISH_VOICE_ID`, `GEMINI_API_KEY`) strictly from `<WORKSPACE>/.env` or environment variables via `python-dotenv`. **Never** print, log, echo, commit, or embed API keys in chat messages, scripts, or video metadata.

---

## 2. Mobile / Web App Mode (Phone-First Editing Loop)

When the user interacts from a phone (Antigravity Mobile / Web app, Claude Mobile, or remote session):
1. **Scannable Checkpoints**: Keep gate summaries tight and mobile-friendly — bulleted key choices, clear `Format A` vs `Format B` recommendations, and numbered options so the user can reply in one short message.
2. **Visual Review via Contact Sheets**: Always attach or reference the generated contact sheets so the user can inspect graphics, B-roll, and assembled frames directly on a phone screen:
   - `videos/<episode_slug>/graphics/graphics_contact_sheet.png`
   - `videos/<episode_slug>/assets/broll/broll_vetting_sheet.png`
   - `videos/<episode_slug>/build/qa_contact_sheet.png`
3. **Zero-Browser Voiceover Option**: If `FISH_API_KEY` or `GEMINI_API_KEY` is configured in `.env`, offer one-command automated TTS (`generate_voiceover.py --provider fish` or `--provider gemini`) so the user never has to juggle audio files on mobile. Keep `--provider manual` (`voiceover_script.txt`) ready whenever they want to generate audio in Google AI Studio.
4. **Full Cloud/Local MP4 Render + Conversational Re-Edits**: Default to rendering the complete, loudness-mastered `1920x1080` MP4 via `assemble_episode.py` + `verify_episode.py`. When the user sends edit notes from their phone (e.g., *"swap shot 12 to the courthouse b-roll, hold the title card 4s, lower music bed"*), update `edit_timeline.json` or `graphics_spec.json` and re-run `assemble_episode.py` cleanly. Offer `export_capcut_draft.py` as an optional desktop finish step when CapCut Desktop is available.

---

## 3. Reference Map (Read Before Acting)

| Topic | Reference File |
| --- | --- |
| Strategy, case filters, titles, thumbnails, cadence & ethics | [references/channel_bible.md](references/channel_bible.md) |
| Palette (`#161513`, `#ECE5D8`, `#C88A2E`, `#8E3B2E`), cross-platform fonts & Anti-Competitor rules | [references/signature.md](references/signature.md) |
| Competitor baselines, outlier signals & flop hard-skips | [references/winning_patterns.md](references/winning_patterns.md) |
| Mystery-first structure, WPM, contradiction loops & legal attribution | [references/script_dna.md](references/script_dna.md) |
| Cut rates, caption discipline, audio levels, CapCut & Mobile rules | [references/edit_dna.md](references/edit_dna.md) |
| Verified Black true-crime outlier queue & packaging checklist | [references/outlier_case_queue.md](references/outlier_case_queue.md) |
| JSON input/output schemas & CLI parameters for all scripts | [references/tool_schemas.md](references/tool_schemas.md) |

---

## 4. Turnkey Script Toolkit (`scripts/`)

All scripts accept `--help` and use cross-platform `pathlib.Path` + automatic OS font resolution (`_common.py`).

| Step | Script | Purpose |
| --- | --- | --- |
| Graphics | `scripts/render_case_graphics.py` | Renders all 12 `1920x1080` Archival Case-File plate types + `graphics_contact_sheet.png` |
| Maps | `scripts/fetch_osm_map.py` | Downloads real street/regional basemap tiles & outputs normalized `(x, y)` pin coordinates |
| B-Roll | `scripts/fetch_pixabay_broll.py` | Fetches clean horizontal HD videos/photos via Pixabay API + generates `broll_vetting_sheet.png` |
| Voiceover | `scripts/generate_voiceover.py` | Parses `script.md` into `voiceover_script.txt` / `vo_segments.json` and synthesizes via `manual`, `fish`, or `gemini` |
| Timing | `scripts/align_voiceover.py` | Probes VO + clip durations (`vo_probe.json`), computes trigger-warning skip `MM:SS`, runs `faster-whisper` word alignment |
| Music | `scripts/build_music_bed.py` | Synthesizes a restrained felt-piano + low-cello loopable ambient bed (`Dm`/`Am`/`Cm`) if no user music exists |
| Clips | `scripts/build_archival_clips.py` | Whisper-captions archival clips, zooms/crops TV logos, inserts 45–90s relief cutaways, exports `clips_framed/`, `clips_clean/`, and `.srt` tracks |
| Assembly | `scripts/assemble_episode.py` | Builds timeline shots, ducks music, 2-pass `-21 LUFS` `loudnorm` mastering, renders `1920x1080` 30fps `episode_master.mp4` |
| CapCut | `scripts/export_capcut_draft.py` | Optional desktop export: native CapCut `photo` materials for stills + clean video segments + separate archival `.srt` track |
| QA | `scripts/verify_episode.py` | Runs `ffprobe` + `ebur128` loudness audit, builds 12-frame `qa_contact_sheet.png` + `qa_report.json` |

---

## 5. Production Pipeline & 6 Mandatory Hard Checkpoints

**Hard Rule:** Never auto-approve or skip any checkpoint below. Pause at each gate, present the concise deliverable/audit (plus contact sheets where applicable), and wait for explicit user confirmation before advancing.

### Checkpoint 1 — Case Vetting & Format Lock
1. Propose 3 candidate cases matching [references/channel_bible.md](references/channel_bible.md) and [references/outlier_case_queue.md](references/outlier_case_queue.md):
   - **Priority window:** 2021–2026 under-covered cases involving women or families, institutional accountability angles, or digital-trail contradictions.
   - **Primary-source requirement:** Confirm at least one verifiable primary record exists (arrest warrant, probable-cause affidavit, 911 audio, bodycam, press conference, or court hearing).
   - **Hard-skip audit:** Reject any graphic child-harm confession (`<0.1x` outlier) and any over-covered >20-year-old cold case (`54` views in 8h).
2. Recommend format per case:
   - **Format A — Tight Case File (`20–25 min`, ~2,800–3,500 spoken words)** when warrants/affidavits/news archives anchor the story.
   - **Format B — Primary-Source Anchor (`30–42 min`, ~4,700–6,500 spoken words)** when uncut 911, press conference, or court hearing footage anchors the story.
3. **STOP & ASK USER** to pick the case and lock Format A vs. Format B.

### Checkpoint 2 — Fact-Check Dossier & Legal Audit
1. Save primary sources inside `videos/<episode_slug>/sources/` and build `videos/<episode_slug>/fact_dossier.md` mapping **every factual claim, timestamp, quote, charge, and date** to an explicit verified source.
2. Verify:
   - Zero invented dialogue, unverified rumors, or composite timelines.
   - All pre-trial claims use strict attribution (`"prosecutors allege"`, `"according to arrest warrants"`, `"investigators testified"`).
   - Victim biography (*In Her Name*) verified with respectful family/community details and official tip-line phone number (if open).
3. **STOP & ASK USER** to approve the fact-checked dossier before drafting.

### Checkpoint 3 — Pure Mystery-First Script & Voiceover Handoff
Draft `videos/<episode_slug>/script.md` following [references/script_dna.md](references/script_dna.md):
1. **Cold Open (`0:00–1:15`)**: Fast-cut real audio/visual anomaly or contradiction — **never** reveal suspect identity/motive or greet the viewer (`0` "welcome back" intros).
2. **Title Card (`1:15–1:18`)**: 3-second quiet `FILE NO. XXX // CASE DOSSIER` hold.
3. **Act 1 (*In Her Name*)**: Dignified victim portrait ending on a sharp investigative pivot line.
4. **Act 2 & 3 (Order of Discovery)**: Withhold suspect identity/motive until Act 2/3; structure every `45–60s` around a contradiction between claims and physical/digital/court proof.
5. **Voice & Retention Audit**:
   - Narrator rate `140–148 WPM` (`10–14` words/sentence), calm empathetic investigative journalist tone.
   - Skip-ahead trigger warning with exact target timestamp (`MM:SS`) before distressing 911/court segments.
   - **Zero** mid-video subscribe begs; **zero** sensational gore.
6. **STOP & ASK USER** to approve the final script and archival cue sheet (and choose voiceover mode: **Manual Google AI Studio**, **Fish Audio API**, or **Gemini TTS API**).
7. **Voiceover Generation & Whisper Alignment**:
   - Export / generate VO:
     ```bash
     python "<SKILL_DIR>/scripts/generate_voiceover.py" --script "videos/<episode_slug>/script.md" --out "videos/<episode_slug>/voiceover" --provider manual
     ```
     *(Switch `--provider` to `fish` or `gemini` when automated TTS is chosen and keys are in `.env`.)*
   - If `manual`, wait for the user to place audio files into `videos/<episode_slug>/voiceover/`.
   - Align timing and extract word timestamps:
     ```bash
     python "<SKILL_DIR>/scripts/align_voiceover.py" --episode-dir "videos/<episode_slug>" --skip-section "Scene 3B"
     ```

### Checkpoint 4 — Asset Sourcing, Copyright & Fair-Use Manifest
Create `videos/<episode_slug>/asset_manifest.md` and collect media strictly inside `videos/<episode_slug>/assets/`:
1. **OSM Basemaps**:
   ```bash
   python "<SKILL_DIR>/scripts/fetch_osm_map.py" --pins "A Label:lat,lon" "B Label:lat,lon" --out "videos/<episode_slug>/assets/maps/case_map.png" --coords-out "videos/<episode_slug>/assets/maps/case_map_coords.json"
   ```
2. **Stock & B-Roll**:
   ```bash
   python "<SKILL_DIR>/scripts/fetch_pixabay_broll.py" --queries-json "videos/<episode_slug>/assets/broll_queries.json" --out "videos/<episode_slug>/assets/broll" --contact-sheet
   ```
3. **Primary & News Clips (Fair Use)**: Keep clips concise and transformative; crop/zoom out TV watermarks/tickers (`zoom_crop: 1.08`), tag `SOURCE: [OUTLET]` top-left, and use `build_archival_clips.py` for clean framing, captions, and 45–90s relief cutaways:
   ```bash
   python "<SKILL_DIR>/scripts/build_archival_clips.py" --spec "videos/<episode_slug>/archival_clips.json" --out "videos/<episode_slug>/build" --file-code "FILE // XXX" --caption-mode both
   ```
4. **Music**: Place licensed/user track in `videos/<episode_slug>/assets/music/` or generate a restrained piano/cello loop:
   ```bash
   python "<SKILL_DIR>/scripts/build_music_bed.py" --out "videos/<episode_slug>/assets/music/case_file_bed_ambient.wav" --music-dir "videos/<episode_slug>/assets/music"
   ```
5. **Victim Respect Check**: Respectful chosen portraits only; **ZERO graphic crime-scene or body imagery**.
6. **STOP & ASK USER** to review `assets/broll/broll_vetting_sheet.png` + `asset_manifest.md` and approve rights/fair-use notes.

### Checkpoint 5 — Signature Graphics, Full Assembly & QA Review
1. Build `videos/<episode_slug>/graphics_spec.json` (see [references/tool_schemas.md](references/tool_schemas.md)) and render all `1920x1080` plates + contact sheet:
   ```bash
   python "<SKILL_DIR>/scripts/render_case_graphics.py" --spec "videos/<episode_slug>/graphics_spec.json" --out "videos/<episode_slug>/graphics" --emit-bug
   ```
2. Build `videos/<episode_slug>/edit_timeline.json` aligned to `voiceover/vo_probe.json` and `voiceover/whisper_timestamps.json`, verifying [references/edit_dna.md](references/edit_dna.md):
   - Hook (`0:00–1:15`) at `30–35 cuts/min`; body at `2.5–6.5 cuts/min` (or `0.86–1.89 cuts/min` during long hearings with 45–90s relief cutaways).
   - **Captions ONLY on archival audio**, never on narrator VO.
   - Integrated loudness `-19` to `-23 LUFS`, `1.2s–1.6s` dramatic pauses, quiet top-right `FILE // XXX` bug only.
3. Assemble master MP4 and run FFmpeg QA + 12-frame contact sheet:
   ```bash
   python "<SKILL_DIR>/scripts/assemble_episode.py" --episode-dir "videos/<episode_slug>" --out "videos/<episode_slug>/output/<episode_slug>_master.mp4"
   python "<SKILL_DIR>/scripts/verify_episode.py" --video "videos/<episode_slug>/output/<episode_slug>_master.mp4" --out-dir "videos/<episode_slug>/build" --vo-probe "videos/<episode_slug>/voiceover/vo_probe.json" --timeline "videos/<episode_slug>/edit_timeline.json"
   ```
4. *(Optional Desktop CapCut Export — Standing Rules Applied)*:
   ```bash
   python "<SKILL_DIR>/scripts/export_capcut_draft.py" --episode-dir "videos/<episode_slug>" --draft-name "IN HER NAME - FILE XXX Case Name"
   ```
5. **STOP & ASK USER** to inspect `graphics/graphics_contact_sheet.png` and `build/qa_contact_sheet.png` (plus loudness stats from `build/qa_report.json`) and request any timeline/graphic edits before packaging.

### Checkpoint 6 — Packaging, AI-Label & Pre-Publish Compliance
Prepare `videos/<episode_slug>/publish_package.md`:
1. **Title**: `She [did X]. Then [Y happened] | [Her Name]` (censor `K*lled` / `Unalived`; zero spoilers).
2. **Thumbnail (`1280x720`)**: Evidence-Detail Close-Up — one striking evidence detail big on aged-bone paper + small corner portrait of the victim + **one stamp word** (e.g., `UNANSWERED`; rust `#8E3B2E` permitted on thumbnail). **Never** repeat the title verbatim; **never** show the suspect's face or name.
3. **Description & Disclosures (Mandatory)**:
   - Explicit `"Built from public records"` statement + cited primary sources.
   - Explicit AI-voice disclosure (matching the Closing Status Ledger card).
   - Official law-enforcement / Crime Stoppers tip line (if case is open).
   - Timestamped YouTube chapters (matching actual `episode_master.mp4` runtime).
4. **YouTube Studio AI-Label Checklist (Mandatory)**: Confirm whether synthetic/altered voice or visuals require toggling YouTube's **"Altered or synthetic content"** disclosure flag in Studio before upload.
5. **STOP & ASK USER** for final sign-off before any upload/publish action.
