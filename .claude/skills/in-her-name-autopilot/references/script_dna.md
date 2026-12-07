# Script DNA — Pure Mystery-First & In-Her-Name Architecture

Synthesized from the 10 reference transcripts and locked to [channel_bible.md](channel_bible.md) and [signature.md](signature.md).

---

## 1. Two Production Formats

| Parameter | Format A: Tight Case File (`rZ4HSdp7FZ8` model) | Format B: Primary-Source Anchor (`JnopY8ix-OI` model) |
| --- | --- | --- |
| **Target Runtime** | **20–25 minutes** | **30–42 minutes** |
| **Total Spoken Words (VO + Clips)** | **2,800–3,500 words** | **4,700–6,500 words** |
| **Narrator VO Words** | ~1,600–2,100 words | ~1,400–2,400 words |
| **Primary-Source Audio Share** | 25–35% (news clips, social/Ring clips, short court/police audio) | 55–75% (full 911 call, press conference, probable-cause hearing) |
| **Use When** | Warrants, affidavits, social/Ring evidence & news archives dominate | Uncut 911, bodycam, press-conference, or hearing footage exists |

---

## 2. Mandatory Running Order (Pure Mystery-First)

1. **`0:00–1:15` — Cold Open (Contradiction Montage, Zero Spoiler)**
   - Open **immediately** *in media res* on raw 911 dispatch, bodycam puzzlement, family protest, or news anomaly.
   - **Hard Rule:** Never say *"Hi, welcome to..."*, never reveal who the suspect is, and never explain the motive yet. End the cold open on an unresolved contradiction.
2. **`1:15–1:18` — Quiet 3-Second Case-Title Card**
   - Aged-bone `FILE NO. XXX // CASE DOSSIER` card held cleanly for 3 seconds with restrained piano/cello swell.
3. **`1:18–4:00` — Act 1: *In Her Name* (Dignified Victim Portrait)**
   - Ground who she was: age, family ties, work ethic, dreams, and why her sudden silence or disappearance immediately alarmed those who loved her.
   - End Act 1 with a sharp **pivot line** introducing the first anomaly (e.g., *"Her phone was pinging 14 miles away—at a complex nobody in her family recognized."*).
4. **`4:00–20:00+` — Act 2 & 3: Investigation Unfolds in Order of Discovery**
   - Unspool clues chronologically **as detectives uncovered them**, holding back the suspect's identity and true motive until Act 2/3.
   - **45–60 Second Contradiction Loops**: Never write >60 seconds of pure narrator monologue without introducing a clash between a witness/alibi claim and physical, GPS, camera, text, or warrant proof (shown on aged-bone `quote_card` or `transcript_sheet`).
   - **Trigger Warning Gate**: Before any intense 911 call or graphic hearing testimony, insert a clean narrator/card warning giving the **exact skip timestamp** (`"To skip this portion, fast-forward to [MM:SS]"`).
5. **The Breaking Point**
   - Present the exact piece of digital, forensic, or testimonial proof that collapses the cover story (cell extraction, FaceTime overheard, Ring footage, warrant affidavit).
6. **Charges, Institutional Check & Court Status**
   - Show the `CHARGED WITH` docket card (`"presumed innocent until proven guilty"`) only if charges were filed; otherwise show a clean non-indictment status card. Note any prior missed red flags or institutional failures, and summarize current court posture.
7. **Closing Status Ledger (Last 45–90s)**
   - Dignified victim remembrance + current legal status + official tip line (if open) + `"Built from public records"` and AI-voice disclosure. **Zero** loud `"LIKE AND SUBSCRIBE"` banners or mid-video subscribe begs.

---

## 3. Voice, Diction & Legal Guardrails
- **Delivery Rate**: **140–148 WPM**, average **10–14 words per sentence** (conversational, clear for passive listening).
- **Tone**: Calm investigative journalist — empathetic toward the victim and her family, zero tabloid adjectives, zero yelling.
- **Pre-Trial Legal Attribution (Mandatory)**: Every unproven allegation must carry explicit attribution:
  - *"According to the probable cause affidavit..."*
  - *"Prosecutors allege..."*
  - *"Investigators testified..."*
  - *"Court records state..."*
- **Platform-Safe Vocabulary**: Avoid graphic gore; describe forensic findings clinically; censor `K*lled` / `Unalived` in on-screen titles/thumbnails.
- **Zero Mid-Video Subscribe Requests**: Never break immersion with *"before we continue, hit subscribe."*

---

## 4. Script Cue Formatting (For Automated Parsing)
When writing `script.md`, follow these clean markers so `generate_voiceover.py` and `align_voiceover.py` parse timelines deterministically:
- Section headings: `## COLD OPEN`, `## TITLE CARD`, `## ACT 1 — ...`, `### Scene ...`, `## CLOSING STATUS LEDGER`
- Narrator paragraphs preceded by `**NARRATOR:**` on its own line
- Pause cues: `` `[MM:SS | PAUSE: 1.2s]` ``
- Trigger warning cards: `` `[MM:SS | VISUAL: 4-second Aged-Bone Trigger Warning Card ...]` ``
- Archival audio cues: `` `[MM:SS | ARCHIVAL AUDIO — BURNT-IN CAPTIONS | SOURCE: OUTLET (CLIP_ID, ...)]` ``
- Appendix sections (`## APPENDIX A ...`) placed after a divider so the VO parser stops cleanly before appendices.
