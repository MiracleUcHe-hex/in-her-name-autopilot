# Channel Visual & Editorial Signature (`SIGNATURE.md`)

Locked creative identity for **In Her Name: Case Files** — built to stand apart from Leah Gordone (purple badges + blurred photo frames), JustThoughtLounge (black + crimson serif + `[● REC]`), and Truly Criminal (black + blood-red sans + yellow crime tape).

---

## 1. Visual World
- **Core Concept**: **Archival Case-File / Evidence Binder**.
- Every on-screen graphic feels like opening a real detective's physical case dossier on a dark investigative desk — tactile aged-bone document sheets, top-left manila folder tabs, subtle paper grain, hairline ruled dividers, amber highlighter bands, and restrained dried-rust court stamps.

---

## 2. Exact Color Palette

| Token | Role | Hex | Usage Rules |
| --- | --- | --- | --- |
| `DESK_BG` | Charcoal-Espresso Desk | `#161513` | Full-bleed canvas backdrop behind all document sheets & plates |
| `PAPER_BG` | Aged-Bone Paper | `#ECE5D8` | Primary surface for title cards, quotes, charge dockets, transcripts & maps |
| `PAPER_ALT` | Map / Inset Field | `#E3DAC9` | Subtle recessed tone for map terrain, secondary tables, or tab contrast |
| `INK_PRIMARY` | Primary Typewriter Ink | `#1D1B18` | Headlines, body quotes, charge names, pins |
| `INK_MUTED` | Secondary / Metadata Ink | `#5A544B` | Dates, court citations, labels, axis ticks |
| `INK_FADED` | Context Transcript Ink | `#9A9284` | Faded preceding/following transcript context lines |
| `HAIRLINE` | Ruled Line / Border | `#C9BFA9` | 1px–2px inset borders, ledger rules, coordinate grids |
| `AMBER` | Evidence-Tag Amber | `#C88A2E` | Accent rules, translucent line highlights (`30–35%` alpha), route paths, active transcript lines |
| `RUST` | Dried-Rust Stamp | `#8E3B2E` | **Reserved strictly** for official court/charge stamps (`CHARGED WITH`, `INDICTED`, `CONVICTED`) inside episodes; also permitted on thumbnails for the single hook stamp word |
| `BUG_INK` | Quiet Corner Bug | `#4A453E` / `#60594F` | Low-opacity top-right `FILE // XXX` stamp directly on `#161513` desk |

---

## 3. Cross-Platform Typography Pairing (Handled Automatically by `_common.py`)
- **Headlines & Verbatim Quotes**: **Classic Editorial Serif**
  - **Windows**: `Georgia Bold` (`georgiab.ttf`), `Georgia Italic` (`georgiai.ttf`), `Georgia Regular` (`georgia.ttf`)
  - **macOS**: `Georgia Bold` / `Georgia Italic` / `Georgia` (`/System/Library/Fonts/Supplemental`)
  - **Linux / Cloud Containers**: `Liberation Serif` or `DejaVu Serif` (metrically matched serif fallbacks)
- **Dates, Case IDs, Coordinates & Stamps**: **Typewriter Monospace**
  - **Windows**: `Consolas Bold` (`consolab.ttf`), `Consolas Regular` (`consola.ttf`), `Courier New Bold` (`courbd.ttf`)
  - **macOS**: `Menlo` / `Courier New Bold`
  - **Linux / Cloud Containers**: `Liberation Mono` or `DejaVu Sans Mono`

---

## 4. Graphic Motif, Layout Grammar & Production Polish
- **Indexed Case-Folder Sheets**: Aged-bone `#ECE5D8` sheets centered on the `#161513` desk with multi-layer drop shadow and subtle paper grain (rendered at 2x `3840x2160` -> downsampled with `LANCZOS` to `1920x1080`).
- **Top-Left Folder Index Tab**: Seamless trapezoid tab rising from the top-left of the sheet bearing monospace classification (`FILE NO. 001 // CASE DOSSIER`, `EXHIBIT B // COURT TRANSCRIPT`, `DOCKET // CRIMINAL CHARGES`, `EXHIBIT D // LOCATION MAP`, `EXHIBIT A // 911 TRANSCRIPT`, `STATUS // CASE LEDGER`).
- **Title Card Balance**: Pair the headline/deck with compact vertical cadence and metadata strip so the bottom third never feels empty or slide-like.
- **Quote Card Context**: Support faded/muted (`#9A9284`) surrounding transcript lines above and below the main serif italic quote so it reads like a real courtroom exhibit rather than a bare slide, with translucent Evidence Amber (`#C88A2E`) highlight strips on the decisive words.
- **Location Map Cartography**: Supply a real desaturated OpenStreetMap / CartoDB basemap image via `fetch_osm_map.py`, tinted to `#E3DAC9`/`#1D1B18` via `render_case_graphics.py`, overlaid with Evidence Amber dashed routes, `A`/`B`/`C` circular pins, compass rose, and scale bar.
- **Distressed Official Stamps**: Rotated (`-4°` to `-6°`) double-bordered Dried-Rust (`#8E3B2E`) rectangular stamp boxes with subtle ink speckle.
- **Quiet Corner Bug**: Top-right `FILE // 001` in monospace directly on the desk margin — **never** a circular icon or cartoon badge.

---

## 5. Voice, Audio & 911/Court Audio Visuals
- **Narrator Tone & Pace**: Calm investigative journalist at **~140–148 WPM** — empathetic toward victims, factual, zero sensational yelling.
- **Music Beds**: Restrained acoustic piano, low strings/cello, or minimal analog pulses underneath transitions (no cheap horror stingers, no sirens, no sung outro jingle).
- **911 / Courtroom / Jail Audio Presentation**: Displayed on an **aged-bone verbatim transcript sheet** with **amber line highlighting** tracking the active spoken phrase — **never** bouncy white equalizer bars over blurred photos.

---

## 6. Brand Mark & Outro Signature
- **Opening Card**: After the hyper-cut cold open (`0:00–1:15`), hold a **quiet 3-second Aged-Bone Case-Title Card** (`FILE NO. XXX // CASE DOSSIER`) before Act 1 begins.
- **Closing Card**: End on a **restrained Closing Status Ledger Card** (`CASE STATUS`, court/memorial note, `"Built from public records"` + AI-voice disclosure, and official tip line if active) — **never** a loud `"THANKS FOR WATCHING! LIKE, COMMENT, AND SUBSCRIBE!"` banner.

---

## 7. Never Do (Anti-Competitor Rules)
- Never use bright neon/blood-red (`#FF0000`) or purple (`#7B3FE4`) brand accents.
- Never use yellow crime-scene tape overlays, `[● REC]` camera badges, or thick Impact/condensed YouTube meme fonts.
- Never put circular channel logos or cartoon badges in the corner.
- Never show bouncy audio waveform spectrums on black/blurred backdrops.
- Never interrupt the story with mid-video "subscribe" begs.
- Never display graphic crime-scene images.
