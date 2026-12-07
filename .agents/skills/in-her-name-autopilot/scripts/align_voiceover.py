"""Probe VO + archival clip durations, compute exact episode timing, and run local faster-whisper word alignment."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

from _common import fmt_mmss, probe_media

AUDIO_EXTS = (".wav", ".mp3", ".m4a", ".flac", ".ogg")
VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".wav", ".mp3", ".m4a")


def find_vo_file(vo_dir: Path, seg_item: dict) -> Path:
    candidates = [seg_item.get("wav_file"), seg_item.get("alt_wav_file"), f"{seg_item.get('seg_id')}.wav"]
    for cand in candidates:
        if not cand:
            continue
        p = vo_dir / cand
        if p.exists():
            return p
        stem = Path(cand).stem
        for ext in AUDIO_EXTS:
            alt = vo_dir / f"{stem}{ext}"
            if alt.exists():
                return alt
    raise FileNotFoundError(f"Missing audio file for {seg_item.get('seg_id')} in {vo_dir}")


def index_clip_files(episode_dir: Path) -> list[Path]:
    found: dict[str, Path] = {}
    for sub in (
        episode_dir / "build" / "clips_framed",
        episode_dir / "build" / "clips_clean",
        episode_dir / "assets" / "clips",
    ):
        if sub.exists():
            for p in sorted(sub.iterdir()):
                if p.is_file() and p.suffix.lower() in VIDEO_EXTS and p.name not in found:
                    found[p.name] = p
    return list(found.values())


def match_clips_for_cue(cue_label: str, clips_map: dict | None, indexed_clips: list[Path]) -> list[Path]:
    if clips_map:
        for key, file_list in clips_map.items():
            if key in cue_label:
                resolved = []
                for fname in file_list:
                    hit = next((p for p in indexed_clips if p.name == fname), None)
                    if hit:
                        resolved.append(hit)
                if resolved:
                    return resolved

    # Auto-match prefix like A1, A2, A10 or exact filename inside cue_label
    for p in indexed_clips:
        if p.name in cue_label:
            return [p]

    m = re.findall(r"\b(A\d+[a-z]?)\b", cue_label)
    if m:
        matched: list[Path] = []
        for token in m:
            hits = [p for p in indexed_clips if p.stem.startswith(f"{token}_") or p.stem == token]
            if not hits and re.match(r"^A\d+$", token):
                hits = [p for p in indexed_clips if re.match(rf"^{re.escape(token)}[a-z]?_", p.stem)]
            matched.extend(hits)
        if matched:
            return matched
    return []


def probe_audio_summary(path: Path) -> dict:
    data = probe_media(path)
    fmt = data.get("format", {})
    astream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
    return {
        "file": path.name,
        "bytes": path.stat().st_size,
        "duration_s": round(float(fmt.get("duration", 0.0)), 3),
        "sample_rate": astream.get("sample_rate"),
        "channels": astream.get("channels"),
        "codec": astream.get("codec_name"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute exact VO/clip episode timing and Whisper word timestamps.")
    parser.add_argument("--episode-dir", required=True, help="Episode root folder (contains voiceover/)")
    parser.add_argument("--clips-map", default=None, help="Optional JSON mapping cue substring -> [clip filenames]")
    parser.add_argument("--skip-section", default="Scene 3B", help="Section substring marking skip target after trigger warning")
    parser.add_argument("--closing-hold", type=float, default=5.0, help="Trailing closing ledger hold duration (seconds)")
    parser.add_argument("--whisper-model", default="base.en")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--compute-type", default="int8")
    parser.add_argument("--nouns", default="", help="Comma-separated proper nouns to audit hit counts")
    parser.add_argument("--skip-whisper", action="store_true", help="Compute vo_probe.json only without Whisper transcription")
    args = parser.parse_args()

    ep_dir = Path(args.episode_dir).expanduser().resolve()
    vo_dir = ep_dir / "voiceover"
    segs_path = vo_dir / "vo_segments.json"

    if segs_path.exists():
        segs_doc = json.loads(segs_path.read_text(encoding="utf-8"))
        raw_timeline = segs_doc["timeline"]
    else:
        wavs = sorted(list(vo_dir.glob("seg_*.wav")) + list(vo_dir.glob("chunk_*.wav")))
        if not wavs:
            raise FileNotFoundError(f"Neither vo_segments.json nor seg_*.wav/chunk_*.wav found in {vo_dir}")
        raw_timeline = [
            {"type": "vo", "seg_id": w.stem, "wav_file": w.name, "section": w.stem, "word_count": 0, "internal_pause_s": 0.0}
            for w in wavs
        ]

    clips_map = json.loads(Path(args.clips_map).expanduser().read_text(encoding="utf-8")) if args.clips_map else None
    indexed_clips = index_clip_files(ep_dir)

    timeline_out: list[dict] = []
    cur_t = 0.0
    total_vo_s = 0.0
    total_clip_s = 0.0
    total_hold_s = 0.0
    total_words = 0
    skip_target_s: float | None = None
    saw_trigger_warning = False

    for item in raw_timeline:
        t_start = cur_t
        kind = item["type"]
        sec = item.get("section", "")

        if kind == "vo":
            wav_path = find_vo_file(vo_dir, item)
            info = probe_audio_summary(wav_path)
            dur = info["duration_s"]
            total_vo_s += dur
            wc = int(item.get("word_count", 0))
            total_words += wc
            pause_s = float(item.get("internal_pause_s", 0.0))
            total_hold_s += pause_s
            cur_t += dur + pause_s
            wpm = round((wc / dur) * 60.0, 1) if dur > 0 and wc > 0 else 0.0

            if skip_target_s is None and ((args.skip_section and args.skip_section.lower() in sec.lower()) or saw_trigger_warning):
                if args.skip_section.lower() in sec.lower() or not sec.lower().startswith("trigger"):
                    skip_target_s = t_start
                    saw_trigger_warning = False

            timeline_out.append({
                "type": "vo",
                "seg_id": item["seg_id"],
                "section": sec,
                "file": wav_path.name,
                "start_s": round(t_start, 2),
                "start_mmss": fmt_mmss(t_start),
                "end_s": round(cur_t, 2),
                "end_mmss": fmt_mmss(cur_t),
                "vo_duration_s": dur,
                "pause_s": pause_s,
                "word_count": wc,
                "wpm": wpm,
                "sample_rate": info["sample_rate"],
                "channels": info["channels"],
                "bytes": info["bytes"],
            })
        elif kind == "hold":
            dur = float(item["duration_s"])
            total_hold_s += dur
            cur_t += dur
            if "TRIGGER" in str(item.get("label", "")).upper():
                saw_trigger_warning = True
            timeline_out.append({
                "type": "hold",
                "label": item.get("label", "HOLD"),
                "section": sec,
                "start_s": round(t_start, 2),
                "start_mmss": fmt_mmss(t_start),
                "end_s": round(cur_t, 2),
                "end_mmss": fmt_mmss(cur_t),
                "duration_s": dur,
            })
        elif kind == "clip":
            matched = match_clips_for_cue(item.get("label", ""), clips_map, indexed_clips)
            dur = round(sum(probe_audio_summary(m)["duration_s"] for m in matched), 2)
            total_clip_s += dur
            cur_t += dur
            if skip_target_s is None and args.skip_section and args.skip_section.lower() in sec.lower():
                skip_target_s = t_start
            timeline_out.append({
                "type": "clip",
                "section": sec,
                "label": item.get("label", ""),
                "files": [m.name for m in matched],
                "start_s": round(t_start, 2),
                "start_mmss": fmt_mmss(t_start),
                "end_s": round(cur_t, 2),
                "end_mmss": fmt_mmss(cur_t),
                "duration_s": dur,
            })

    if args.closing_hold > 0:
        cur_t += args.closing_hold
        total_hold_s += args.closing_hold

    avg_wpm = round((total_words / total_vo_s) * 60.0, 1) if total_vo_s > 0 and total_words > 0 else 0.0
    summary = {
        "vo_segments": len([x for x in timeline_out if x["type"] == "vo"]),
        "total_vo_words": total_words,
        "total_vo_duration_s": round(total_vo_s, 2),
        "total_vo_duration_mmss": fmt_mmss(total_vo_s),
        "avg_wpm": avg_wpm,
        "total_clip_duration_s": round(total_clip_s, 2),
        "total_clip_duration_mmss": fmt_mmss(total_clip_s),
        "total_holds_pauses_s": round(total_hold_s, 2),
        "total_episode_runtime_s": round(cur_t, 2),
        "total_episode_runtime_mmss": fmt_mmss(cur_t),
        "trigger_warning_skip_s": round(skip_target_s, 2) if skip_target_s is not None else None,
        "trigger_warning_skip_mmss": fmt_mmss(skip_target_s) if skip_target_s is not None else None,
        "timeline": timeline_out,
    }
    (vo_dir / "vo_probe.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"VO: {summary['total_vo_duration_mmss']} ({total_vo_s:.1f}s) | Avg WPM: {avg_wpm}")
    print(f"Clips: {summary['total_clip_duration_mmss']} ({total_clip_s:.1f}s) | Holds: {total_hold_s:.1f}s")
    print(f"FULL RUNTIME: {summary['total_episode_runtime_mmss']} ({cur_t:.1f}s)")
    if skip_target_s is not None:
        print(f"TRIGGER WARNING SKIP TARGET: {summary['trigger_warning_skip_mmss']} ({skip_target_s:.1f}s)")

    if args.skip_whisper:
        return

    from faster_whisper import WhisperModel

    model = WhisperModel(args.whisper_model, device=args.device, compute_type=args.compute_type)
    results = []
    all_text = []
    for item in timeline_out:
        if item["type"] != "vo":
            continue
        wav = vo_dir / item["file"]
        offset = item["start_s"]
        segments, _ = model.transcribe(str(wav), word_timestamps=True, beam_size=5)
        seg_list = []
        for seg in segments:
            words = [
                {
                    "word": w.word.strip(),
                    "start_s": round(offset + w.start, 3),
                    "end_s": round(offset + w.end, 3),
                    "prob": round(w.probability, 3),
                }
                for w in (seg.words or [])
            ]
            txt = seg.text.strip()
            all_text.append(txt)
            seg_list.append({
                "text": txt,
                "local_start_s": round(seg.start, 3),
                "local_end_s": round(seg.end, 3),
                "abs_start_s": round(offset + seg.start, 3),
                "abs_end_s": round(offset + seg.end, 3),
                "words": words,
            })
        results.append({
            "seg_id": item["seg_id"],
            "file": item["file"],
            "abs_offset_s": offset,
            "segments": seg_list,
        })
        print(f"Aligned {item['seg_id']}: {len(seg_list)} sentences")

    joined = " ".join(all_text)
    nouns = [n.strip() for n in args.nouns.split(",") if n.strip()]
    noun_hits = {n: len(re.findall(re.escape(n), joined, re.I)) for n in nouns}
    (vo_dir / "whisper_timestamps.json").write_text(
        json.dumps({"noun_hits": noun_hits, "segments": results}, indent=2),
        encoding="utf-8",
    )
    print(f"SAVED: {vo_dir / 'whisper_timestamps.json'}")


if __name__ == "__main__":
    main()
