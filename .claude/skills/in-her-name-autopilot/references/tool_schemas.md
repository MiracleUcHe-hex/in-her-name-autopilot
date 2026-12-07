# Tool & JSON Schemas Reference

Concise schemas for every JSON configuration file consumed by `<SKILL_DIR>/scripts/`.

---

## 1. `graphics_spec.json` (`render_case_graphics.py`)

```json
{
  "file_code": "FILE // 001",
  "cards": [
    {
      "type": "title_card",
      "filename": "G01_title_card.png",
      "tab": "FILE NO. 001 // CASE DOSSIER",
      "meta_left": "CITY, STATE · PUBLIC CASE RECORD",
      "meta_right": "STATUS: OPEN",
      "kicker": "IN HER NAME: CASE FILES // EPISODE 001",
      "title_lines": ["VICTIM", "FULL NAME"],
      "deck": "City, State · Date — Core factual hook.",
      "footer_left": "BUILT FROM PUBLIC RECORDS & VERIFIED REPORTING",
      "footer_right": "FILE // 001"
    },
    {
      "type": "quote_card",
      "filename": "G02_quote_card.png",
      "tab": "EXHIBIT A // COURT TRANSCRIPT",
      "header_left": "COURT RECORD · DATE",
      "header_right": "PAGE 12",
      "context_before": ["PRECEDING CONTEXT LINE..."],
      "quote_lines": ["First line of quote,", "second decisive line."],
      "highlight_lines": [1],
      "context_after": ["FOLLOWING CONTEXT LINE..."],
      "attribution": "SPEAKER // TITLE OR COURT",
      "citation": "SOURCE: COURT TRANSCRIPT / OUTLET"
    },
    {
      "type": "charged_with_card",
      "filename": "G03_charged_with.png",
      "tab": "DOCKET // CRIMINAL CHARGES",
      "court": "COUNTY SUPERIOR COURT · CASE NO.",
      "defendant": "DEFENDANT FULL NAME",
      "docket_line": "INDICTED DATE · COURT STATUS",
      "stamp": "CHARGED WITH",
      "charges": [
        { "count": "COUNT 01", "title": "First-Degree Murder", "statute": "State Code § ..." }
      ],
      "footer": "ALL DEFENDANTS ARE PRESUMED INNOCENT UNTIL PROVEN GUILTY IN A COURT OF LAW"
    },
    {
      "type": "transcript_sheet",
      "filename": "G04_911_transcript.png",
      "tab": "EXHIBIT B // 911 DISPATCH LOG",
      "header_left": "VERBATIM AUDIO TRANSCRIPT",
      "header_right": "02:14 AM",
      "entries": [
        { "time": "02:14:05", "speaker": "CALLER", "text": "Spoken line...", "active": false },
        { "time": "02:14:18", "speaker": "DISPATCH", "text": "Highlighted active line...", "active": true }
      ],
      "footer": "AUDIO RECORD: PUBLIC DISPATCH ARCHIVE"
    },
    {
      "type": "location_map",
      "filename": "G05_location_map.png",
      "tab": "EXHIBIT C // LOCATION MAP",
      "header_left": "CITY, STATE · TIMELINE ROUTE",
      "header_right": "A -> B",
      "basemap_path": "assets/maps/case_map.png",
      "pins": [
        { "code": "A", "x": 0.42, "y": 0.35, "box_x": 0.46, "box_y": 0.28, "title": "Location A", "subtitle": "Time / Event" }
      ],
      "scale_label": "2.0 MI",
      "footer": "BASEMAP: (C) OPENSTREETMAP CONTRIBUTORS · PUBLIC RECORD TIMELINE"
    },
    {
      "type": "status_ledger",
      "filename": "G12_closing_ledger.png",
      "tab": "STATUS // CASE LEDGER",
      "victim_name": "Victim Full Name",
      "remembrance": "Age, family role, and dignified community remembrance.",
      "legal_status": "Current court/investigation status.",
      "tip_line": "Official law-enforcement or Crime Stoppers tip line.",
      "disclosure": "Built from public records. Narration uses disclosed AI voice synthesis."
    },
    {
      "type": "framed_photo",
      "filename": "P01_portrait.png",
      "image_path": "assets/portraits/victim_01.png",
      "caption": "VICTIM NAME // FAMILY PHOTO",
      "max_w": 2300,
      "max_h": 1320
    },
    {
      "type": "photo_pair",
      "filename": "P02_family_pair.png",
      "left_image": "assets/portraits/photo_left.png",
      "right_image": "assets/portraits/photo_right.png",
      "left_label": "LEFT LABEL",
      "right_label": "RIGHT LABEL",
      "caption": "FAMILY ARCHIVE PHOTOS // NO GRAPHIC IMAGERY",
      "target_h": 1180
    },
    {
      "type": "split_comparison",
      "filename": "G06_split_comparison.png",
      "tab": "EXHIBIT D // RECORD COMPARISON",
      "header_left": "INITIAL CLAIM VS. OFFICIAL FINDING",
      "header_right": "TIMELINE CONTRAST",
      "left": {
        "kicker": "INITIAL LOG // DATE",
        "headline_lines": ["\"CLAIMED", "STATEMENT\""],
        "body": "Supporting detail and source citation."
      },
      "right": {
        "kicker": "FORENSIC RECORD // DATE",
        "headline_lines": ["VERIFIED FINDING"],
        "body": "Contradictory proof and attribution.",
        "amber_highlight": true
      },
      "footer": "SOURCES: NAMED RECORD & OUTLETS"
    },
    {
      "type": "flash_stamp",
      "filename": "CO_01_stamp.png",
      "tag": "COURT RECORD // COUNTY, STATE",
      "headline": "DATE // KEY EVENT",
      "subline": "CONCISE CONTEXT SUBTITLE",
      "amber_accent": true
    },
    {
      "type": "trigger_warning",
      "filename": "G07b_trigger_warning.png",
      "tab": "CONTENT NOTICE // VIEWER DISCRETION",
      "header_left": "UPCOMING ARCHIVAL MATERIAL",
      "header_right": "SKIP TO 17:30",
      "headline": "SENSITIVE MATERIAL AHEAD",
      "notice": "Upcoming archival audio includes distressing 911/court details.",
      "skip_timestamp": "17:30",
      "skip_instruction": "To skip this segment, fast-forward to 17:30.",
      "footer": "IN HER NAME: CASE FILES · VIEWER DISCRETION ADVISED"
    },
    {
      "type": "corner_bug",
      "filename": "overlay_corner_bug.png"
    }
  ]
}
```

---

## 2. `archival_clips.json` (`build_archival_clips.py`)

```json
{
  "file_code": "FILE // 001",
  "clips": [
    {
      "file": "assets/clips/A1_clip.mp4",
      "source": "SOURCE: FOX 32 CHICAGO",
      "inner_size": [1664, 936],
      "zoom_crop": 1.08,
      "replacements": { "victim": "Victim", "fox 32": "FOX 32" },
      "cutaway": {
        "kind": "image",
        "path": "graphics/G05_plate.png",
        "start": 45.0,
        "end": 55.0
      }
    }
  ]
}
```
- `zoom_crop`: `1.08` zooms/crops ~8% off news clip edges to exclude TV station bugs/tickers per Standing CapCut Rule #1. Set `1.0` for raw courtroom/bodycam clips without corner watermarks.

---

## 3. `edit_timeline.json` (`assemble_episode.py` & `export_capcut_draft.py`)

```json
{
  "file_code": "FILE // 001",
  "version": "v1",
  "music_mute_ranges": [[55.7, 69.75], [850.55, 854.55]],
  "shots": [
    {
      "section": "Cold Open",
      "kind": "plate",
      "source": "graphics/CO_01_stamp.png",
      "start_s": 0.0,
      "end_s": 2.0
    },
    {
      "section": "Cold Open",
      "kind": "broll",
      "source": "assets/broll/courthouse_v_123.mp4",
      "start_s": 2.0,
      "end_s": 4.2,
      "ss": 1.0
    },
    {
      "section": "Cold Open",
      "kind": "archival_clip",
      "source": "build/clips_framed/A1_clip.mp4",
      "clean_source": "build/clips_clean/A1_clip.mp4",
      "start_s": 55.7,
      "end_s": 69.75
    }
  ]
}
```
Supported `kind` values:
- `plate` — static `1920x1080` PNG card (imported as native CapCut `photo` when exporting to CapCut)
- `portrait_kb` / `portrait_kb_out` — 4.5% Ken Burns zoom in/out on framed portrait PNG (`photo` in CapCut)
- `photo_kb` — dimmed Ken Burns + corner bug overlay on stock/archival photo (`photo` in CapCut)
- `broll` — dimmed/desaturated looped video + corner bug overlay (`ss` optional start offset in seconds)
- `personal_video` — full-frame 1080p video without extra color dim (`ss` optional start offset)
- `archival_clip` — pre-framed archival clip (uses `clips_framed/` in MP4 assembly; prefers `clips_clean/` + separate `.srt` track in CapCut export)

---

## 4. `broll_queries.json` (`fetch_pixabay_broll.py`)

```json
{
  "banned_ids": [11722, 64759, 27199, 232538],
  "banned_terms": ["crash", "accident", "wreck", "palm", "desert"],
  "categories": {
    "courthouse": {
      "video_queries": ["courthouse building", "courtroom gavel"],
      "photo_queries": ["courthouse building"]
    },
    "neighborhood": {
      "video_queries": ["suburban street houses", "residential house dusk"],
      "photo_queries": ["suburban street houses"]
    }
  }
}
```

---

## 5. `clips_map.json` (`align_voiceover.py`, optional)

Maps cue keywords or clip labels in `script.md` to actual files under `assets/clips/` or `build/clips_framed/`:
```json
{
  "A1": ["A1_clip.mp4"],
  "S4BlPoYI4BI, 02:09.4": ["A1_clip.mp4"],
  "A6": ["A6a_clip.mp4", "A6b_clip.mp4"]
}
```
If omitted, `align_voiceover.py` automatically matches clip prefixes (`A1`, `A2`, etc.) or filenames mentioned in the cue line against `build/clips_framed/` and `assets/clips/`.
