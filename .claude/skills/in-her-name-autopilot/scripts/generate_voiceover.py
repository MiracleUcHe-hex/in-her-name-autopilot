"""Parse script.md into voiceover_script.txt / vo_segments.json and synthesize VO via manual, Fish Audio, or Gemini TTS."""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

import requests

from _common import load_workspace_env

FISH_TTS_URL = "https://api.fish.audio/v1/tts"
GEMINI_TTS_URL_TMPL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def clean_spoken_line(line: str) -> str:
    txt = re.sub(r"\*+([^*]+)\*+", r"\1", line)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def parse_script_markdown(script_path: Path, max_words: int = 420) -> tuple[list[dict], int]:
    """Parse script.md into ordered VO, hold, and archival clip timeline items."""
    text = script_path.read_text(encoding="utf-8")
    body = re.split(r"^##\s+APPENDIX\b", text, maxsplit=1, flags=re.MULTILINE)[0]

    items: list[dict] = []
    cur_section = "COLD OPEN"
    cur_paras: list[str] = []
    in_narr = False
    para_buf: list[str] = []

    def flush_para() -> None:
        nonlocal para_buf
        if para_buf:
            cleaned = clean_spoken_line(" ".join(para_buf))
            if cleaned:
                cur_paras.append(cleaned)
            para_buf = []

    def flush_narr() -> None:
        nonlocal cur_paras
        flush_para()
        if cur_paras:
            items.append({"type": "vo", "section": cur_section, "paragraphs": cur_paras})
            cur_paras = []

    for raw in body.splitlines():
        s = raw.strip()
        if s.startswith("## ") or s.startswith("### "):
            flush_narr()
            in_narr = False
            cur_section = s.lstrip("#").strip()
            if cur_section.upper().startswith("TITLE CARD"):
                items.append({"type": "hold", "label": "TITLE_CARD", "section": cur_section, "duration_s": 3.0})
            continue
        if s.startswith("**NARRATOR:**"):
            flush_para()
            in_narr = True
            trailing = s[len("**NARRATOR:**"):].strip()
            if trailing:
                para_buf.append(trailing)
            continue
        if s.startswith("`[") and "ARCHIVAL AUDIO" in s:
            flush_narr()
            in_narr = False
            items.append({"type": "clip", "label": s, "section": cur_section})
            continue
        if s.startswith("`[") and ("Trigger Warning Card" in s or "TRIGGER WARNING" in s.upper()):
            flush_narr()
            in_narr = False
            m_d = re.search(r"(\d+(?:\.\d+)?)\s*-?\s*second", s, re.I)
            dur_s = float(m_d.group(1)) if m_d else 4.0
            items.append({"type": "hold", "label": "TRIGGER_WARNING_CARD", "section": cur_section, "duration_s": dur_s})
            continue
        if s.startswith("`[") and "PAUSE:" in s:
            m_p = re.search(r"PAUSE:\s*(\d+(?:\.\d+)?)s", s)
            if m_p:
                flush_para()
                cur_paras.append(f"[__PAUSE_{m_p.group(1)}__]")
            continue
        if (
            re.match(r"^\*\*[^*]+\(Archival", s)
            or "(Archival Clip" in s
            or "(Archival Clips" in s
            or "(Archival Public" in s
            or s.startswith("`[")
            or s.startswith("---")
            or s.startswith(">")
            or s.startswith("*(")
        ):
            flush_para()
            if "(Archival" in s:
                in_narr = False
            continue
        if not s:
            flush_para()
            continue
        if in_narr:
            para_buf.append(s)

    flush_narr()

    timeline: list[dict] = []
    seg_idx = 0
    total_words = 0
    for it in items:
        if it["type"] != "vo":
            timeline.append(it)
            continue

        clean_paras: list[str] = []
        pauses_in_block = 0.0
        for p in it["paragraphs"]:
            if p.startswith("[__PAUSE_") and p.endswith("__]"):
                pauses_in_block += float(p[9:-3])
            else:
                clean_paras.append(p)
        if not clean_paras:
            continue

        sub_groups: list[list[str]] = []
        cur_grp: list[str] = []
        cur_wc = 0
        for p in clean_paras:
            pw = len(p.split())
            if cur_grp and cur_wc + pw > max_words:
                sub_groups.append(cur_grp)
                cur_grp = [p]
                cur_wc = pw
            else:
                cur_grp.append(p)
                cur_wc += pw
        if cur_grp:
            sub_groups.append(cur_grp)

        for gi, grp in enumerate(sub_groups):
            seg_idx += 1
            seg_text = "\n\n".join(grp)
            wc = len(seg_text.split())
            total_words += wc
            timeline.append({
                "type": "vo",
                "seg_id": f"seg_{seg_idx:02d}",
                "wav_file": f"seg_{seg_idx:02d}.wav",
                "alt_wav_file": f"chunk_{seg_idx:02d}.wav",
                "section": it["section"],
                "word_count": wc,
                "internal_pause_s": round(pauses_in_block, 2) if gi == 0 else 0.0,
                "text": seg_text,
            })
    return timeline, total_words


def parse_chunks_txt(chunks_path: Path) -> tuple[list[dict], int]:
    text = chunks_path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"={10,}\s*\nCHUNK\s+(\d+)\s+[—-]\s+(.*?)\|\s+Save as:\s+([^\s|]+)\s+\|\s+Words:\s+\d+\s*\n={10,}\s*\n+(.*?)(?=\n={10,}|\Z)",
        re.S,
    )
    timeline: list[dict] = []
    total_words = 0
    for m in pattern.finditer(text):
        idx = int(m.group(1))
        sec = m.group(2).strip()
        rel = Path(m.group(3).strip()).name
        body = m.group(4).strip()
        wc = len(body.split())
        total_words += wc
        timeline.append({
            "type": "vo",
            "seg_id": f"seg_{idx:02d}",
            "wav_file": rel,
            "alt_wav_file": f"seg_{idx:02d}.wav",
            "section": sec,
            "word_count": wc,
            "internal_pause_s": 0.0,
            "text": body,
        })
    return timeline, total_words


def write_voiceover_script_txt(out_dir: Path, vo_segs: list[dict]) -> Path:
    lines = [
        "GOOGLE AI STUDIO / TTS VOICEOVER SCRIPT",
        "======================================",
        "Voice Persona: Calm, grounded investigative journalist (In Her Name: Case Files).",
        "Delivery Rate: Measured pace around 140-148 words per minute.",
        "Tone: Empathetic toward the victim and her family; objective, clinical, and unhurried on legal facts.",
        f"Instructions: Save each generated WAV into {out_dir.name}/ using the listed filename.",
        "",
    ]
    for i, seg in enumerate(vo_segs, start=1):
        sec_clean = re.sub(r"\s*\([^)]*\)", "", seg["section"]).strip()
        lines.extend([
            "=" * 68,
            f"CHUNK {i:02d} — {sec_clean} | Save as: voiceover/{seg['wav_file']} | Words: {seg['word_count']}",
            "=" * 68,
            "",
            seg["text"],
            "",
        ])
    txt_path = out_dir / "voiceover_script.txt"
    txt_path.write_text("\n".join(lines), encoding="utf-8")
    return txt_path


def synthesize_fish(vo_segs: list[dict], out_dir: Path, voice_id: str, model_header: str, speed: float) -> None:
    api_key = os.environ.get("FISH_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("FISH_API_KEY missing from environment or .env")
    if not voice_id:
        raise RuntimeError("Provide --voice-id or set FISH_VOICE_ID in .env for Fish Audio TTS.")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "model": model_header,
        "User-Agent": "InHerNameCaseFiles/2.0",
    }
    for seg in vo_segs:
        dest = out_dir / seg["wav_file"]
        if dest.exists() and dest.stat().st_size > 10_000:
            print(f"SKIP {seg['wav_file']} (already exists)")
            continue
        payload = {
            "text": seg["text"],
            "reference_id": voice_id,
            "format": "wav",
            "normalize": True,
            "prosody": {"speed": speed},
        }
        last_err = None
        for attempt in range(1, 5):
            try:
                resp = requests.post(FISH_TTS_URL, headers=headers, json=payload, timeout=180)
                if resp.status_code in (401, 402, 403, 404, 422):
                    raise RuntimeError(f"Fish API HTTP {resp.status_code} on {seg['seg_id']}: {resp.text[:300]}")
                if resp.status_code == 429:
                    time.sleep(5 * attempt)
                    last_err = "HTTP 429 rate-limited"
                    continue
                resp.raise_for_status()
                dest.write_bytes(resp.content)
                print(f"OK [fish] {seg['wav_file']} ({seg['word_count']} words)")
                last_err = None
                break
            except RuntimeError:
                raise
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                if attempt < 4:
                    time.sleep(2 ** attempt)
        if last_err is not None:
            raise RuntimeError(f"Failed {seg['seg_id']} via Fish TTS: {last_err}")
        time.sleep(1.0)


def _save_pcm_as_wav(raw_bytes: bytes, mime_type: str, dest: Path) -> None:
    if mime_type.lower().startswith("audio/wav") or raw_bytes[:4] == b"RIFF":
        tmp = dest.with_suffix(".raw.wav")
        tmp.write_bytes(raw_bytes)
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(tmp), "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(dest)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        tmp.unlink(missing_ok=True)
        return

    rate_m = re.search(r"rate=(\d+)", mime_type)
    in_rate = int(rate_m.group(1)) if rate_m else 24000
    tmp_pcm = dest.with_suffix(".tmp.wav")
    with wave.open(str(tmp_pcm), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(in_rate)
        wf.writeframes(raw_bytes)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(tmp_pcm), "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(dest)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    tmp_pcm.unlink(missing_ok=True)


def synthesize_gemini(vo_segs: list[dict], out_dir: Path, model: str, voice_name: str, style_dir: str) -> None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY missing from environment or .env")

    url = GEMINI_TTS_URL_TMPL.format(model=model) + f"?key={urllib.request.quote(api_key)}"
    for seg in vo_segs:
        dest = out_dir / seg["wav_file"]
        if dest.exists() and dest.stat().st_size > 10_000:
            print(f"SKIP {seg['wav_file']} (already exists)")
            continue
        prompt_text = f"{style_dir}\n\nRead verbatim:\n{seg['text']}" if style_dir else seg["text"]
        body = {
            "contents": [{"parts": [{"text": prompt_text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}
                },
            },
        }
        last_err = None
        for attempt in range(1, 5):
            try:
                resp = requests.post(url, json=body, timeout=180)
                if resp.status_code in (400, 401, 403, 404):
                    raise RuntimeError(f"Gemini TTS HTTP {resp.status_code} on {seg['seg_id']}: {resp.text[:300]}")
                if resp.status_code == 429:
                    time.sleep(5 * attempt)
                    last_err = "HTTP 429 rate-limited"
                    continue
                resp.raise_for_status()
                data = resp.json()
                parts = data["candidates"][0]["content"]["parts"]
                audio_part = next(p["inlineData"] for p in parts if "inlineData" in p)
                raw_audio = base64.b64decode(audio_part["data"])
                mime = audio_part.get("mimeType", "audio/L16;rate=24000")
                _save_pcm_as_wav(raw_audio, mime, dest)
                print(f"OK [gemini] {seg['wav_file']} ({seg['word_count']} words)")
                last_err = None
                break
            except RuntimeError:
                raise
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                if attempt < 4:
                    time.sleep(2 ** attempt)
        if last_err is not None:
            raise RuntimeError(f"Failed {seg['seg_id']} via Gemini TTS: {last_err}")
        time.sleep(0.8)


def main() -> None:
    parser = argparse.ArgumentParser(description="Export clean VO chunks and optionally synthesize TTS audio.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--script", help="Path to episode script.md")
    group.add_argument("--chunks-txt", help="Path to existing voiceover_script.txt")
    parser.add_argument("--out", required=True, help="Output voiceover directory")
    parser.add_argument("--provider", choices=["manual", "fish", "gemini"], default="manual")
    parser.add_argument("--max-words", type=int, default=420)
    parser.add_argument("--voice-id", default=None, help="Fish Audio reference_id (or FISH_VOICE_ID env)")
    parser.add_argument("--fish-model", default="s2.1-pro-free")
    parser.add_argument("--speed", type=float, default=0.95)
    parser.add_argument("--gemini-model", default="gemini-2.5-flash-preview-tts")
    parser.add_argument("--gemini-voice", default="Charon")
    parser.add_argument(
        "--gemini-style",
        default="Speak as a calm, empathetic investigative documentary narrator at 142 WPM with brief natural pauses.",
    )
    parser.add_argument("--only", default=None, help="Optional single seg_id (e.g. seg_01) to synthesize")
    parser.add_argument("--env", default=None, help="Optional path to .env file")
    args = parser.parse_args()

    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    load_workspace_env(args.env, out_dir)

    if args.script:
        script_path = Path(args.script).expanduser().resolve()
        timeline, total_words = parse_script_markdown(script_path, max_words=args.max_words)
    else:
        chunks_path = Path(args.chunks_txt).expanduser().resolve()
        timeline, total_words = parse_chunks_txt(chunks_path)

    vo_segs = [t for t in timeline if t["type"] == "vo"]
    if not vo_segs:
        raise RuntimeError("No narrator voiceover segments were parsed.")

    (out_dir / "vo_segments.json").write_text(
        json.dumps({"total_words": total_words, "timeline": timeline}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    txt_path = write_voiceover_script_txt(out_dir, vo_segs)
    print(f"PARSED {len(vo_segs)} VO segments ({total_words} words) -> {out_dir / 'vo_segments.json'}")
    print(f"EXPORTED CLEAN SCRIPT -> {txt_path}")

    target_segs = [s for s in vo_segs if (args.only is None or s["seg_id"] == args.only)]
    if args.provider == "manual":
        print("MANUAL MODE: Hand voiceover_script.txt to the user; place audio files into voiceover/ before running align_voiceover.py.")
    elif args.provider == "fish":
        voice_id = (args.voice_id or os.environ.get("FISH_VOICE_ID", "")).strip()
        synthesize_fish(target_segs, out_dir, voice_id, args.fish_model, args.speed)
    elif args.provider == "gemini":
        synthesize_gemini(target_segs, out_dir, args.gemini_model, args.gemini_voice, args.gemini_style)


if __name__ == "__main__":
    main()
