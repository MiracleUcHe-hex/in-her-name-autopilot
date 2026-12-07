# Channel Bible: In Her Name: Case Files

Locked creative and editorial decisions. Visual rules live in [signature.md](signature.md); research benchmarks live in [winning_patterns.md](winning_patterns.md).

---

## 1. Name & Sub-Niche
- **Channel Name:** In Her Name: Case Files
- **Niche:** Under-covered women and family tragedies. Every case must have verifiable primary sources (court records, 911 audio, hearings), a dignified biography of the victim, and an examination of whether institutions failed her.

## 2. Target Viewer & Promise
- **Viewer:** Empathetic justice seekers, aged 25–54, who want overlooked women's stories told with dignity and real evidence, not gossip.
- **Promise (every episode):** "Real court records, real voices, and her full story, told without sensationalism."

## 3. Episode Length & Format
Two formats, alternating:
| Format | Runtime | Use when |
| --- | --- | --- |
| **Primary-source episode** | 30–42 min | Strong 911, hearing, or press-conference audio exists |
| **Tight case file** | 20–25 min | The case relies mostly on warrants, affidavits, and news archives |

## 4. Case Selection & Hard Rules
- **Prioritize:** Under-covered cases from **2021–2026** with verifiable arrest warrants, 911 audio, hearings, or other primary court records.
- **Hard skip:**
  - Graphic child-harm confessions (under `0.1x` outlier in research)
  - Over-covered cold cases older than 20 years (`54` views in 8h in research)
- Every case needs **at least one verifiable primary source** before it gets scripted.

## 5. Script & Pacing: Pure Mystery First
- **Structure:** Do **not** reveal who the suspect is or why until Act 2 or Act 3. Build every `45–60s` segment around a clash between what witnesses claimed and what physical or digital proof shows.
- **Running order:**
  1. `0:00–1:15` cold open: fast-cut real audio with a contradiction or anomaly, never the answer
  2. `3s` aged-bone case-title card
  3. Her life (the "In Her Name" section)
  4. The investigation unfolds in the order it was discovered, using verbatim transcript sheets
  5. The breaking point (the evidence that collapses the cover story)
  6. Charges and court status
  7. Closing Status Ledger card
- **Voice:** Calm investigative journalist, `140–148 WPM`.
- **Voiceover Workflows (3 Supported Modes):**
  1. **Manual Google AI Studio (`--provider manual`):** Export clean chunked `voiceover_script.txt` for copy-paste generation in Google AI Studio; user places audio files into `videos/<episode_slug>/voiceover/`.
  2. **Automated Fish Audio TTS (`--provider fish`):** Synthesize segments directly from `script.md` when `FISH_API_KEY` (and optional `FISH_VOICE_ID`) is set in `.env` — ideal for phone/mobile production.
  3. **Automated Gemini TTS (`--provider gemini`):** Synthesize segments via Gemini REST TTS when `GEMINI_API_KEY` is set in `.env` — ideal for phone/mobile production.
  - All three modes feed into `align_voiceover.py` (`faster-whisper`) for exact sentence/word timing alignment.
- **Retention:**
  - Skip-ahead timestamps on sensitive 911 and court clips
  - Zero mid-video subscribe requests
  - Captions only on archival audio, never on narration
- **Pre-trial wording:** `"prosecutors allege"`, `"according to the warrant"`, `"investigators say"` for every pre-trial claim. Mystery framing must never imply guilt beyond what the record supports.

## 6. Thumbnails & Titles: Evidence-Detail Close-Up
- **Thumbnail:** One striking piece of evidence shown big on aged-bone paper (a phone screen, a key, a 911 transcript line). Add her small framed photo in a corner and **one stamp word** (e.g. `UNANSWERED`).
- **Title format:** `She [did X]. Then [Y happened] | [Her Name]`
- **Rules:**
  - Thumbnail never repeats the title.
  - Never show the suspect's face or name on the thumbnail (would spoil the mystery).
  - Censor `K*lled` / `Unalived` in titles and thumbnails.
- **Thumbnail-only rust exception:** Dried-rust (`#8E3B2E`) is reserved strictly for official court stamps inside episodes; on thumbnails only, the single stamp word may also use dried-rust as the main click hook.

## 7. Posting Schedule, Ethics & Disclosure
- **Cadence:** **3–4 episodes a week** during the launch phase, leaning on 20–25 min tight case files alongside primary-source anchors.
- **Transparency:**
  - On-screen and description note: `"Built from public records."`
  - Disclose AI voice clearly whenever used (on-screen disclaimer + description + YouTube Studio AI label).
- **Respect:**
  - Use her name and chosen respectful photos.
  - **No graphic crime-scene images, ever.**
- **Tip lines:** Show the official law-enforcement / Crime Stoppers tip line on the Closing Status Ledger whenever the case is open.
- **Legal wording:** `"alleged"` / `"prosecutors say"` for every pre-trial claim; include `"presumed innocent until proven guilty"` on charge cards.
