"""Transcribe archival clips, crop TV bugs/tickers, add desk framing + relief cutaways, and export framed/clean MP4s + SRTs."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from _common import (
    AMBER,
    DESK_BG,
    HAIRLINE,
    PAPER_BG,
    fmt_srt_time,
    load_font,
    probe_duration,
    resolve_path,
)

BUG_INK = (165, 156, 140)


def fix_casing(text: str, replacements: dict[str, str]) -> str:
    if not replacements:
        return text
    lower_map = {k.lower(): v for k, v in replacements.items()}
    words = text.split()
    out = []
    for w in words:
        stripped = w.strip(".,!?;:\"'")
        low = stripped.lower()
        if low in lower_map:
            w = w.replace(stripped, lower_map[low], 1)
        out.append(w)
    res = " ".join(out)
    for k, v in lower_map.items():
        if " " in k:
            res = res.replace(k.title(), v).replace(k, v)
    return res


def wrap_two_lines(text: str, max_chars: int = 48) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    words = text.split()
    best_split = len(words) // 2
    best_diff = 999
    for i in range(1, len(words)):
        l1 = " ".join(words[:i])
        l2 = " ".join(words[i:])
        if len(l1) <= max_chars and len(l2) <= max_chars:
            diff = abs(len(l1) - len(l2))
            if diff < best_diff:
                best_diff = diff
                best_split = i
    l1 = " ".join(words[:best_split])
    l2 = " ".join(words[best_split:])
    if len(l2) > max_chars + 10:
        l2 = l2[: max_chars + 7].rstrip() + "..."
    return [l1, l2]


def group_words_to_captions(words: list[dict], clip_dur: float, replacements: dict[str, str]) -> list[dict]:
    if not words:
        return []
    chunks = []
    cur = []
    for w in words:
        cur.append(w)
        txt = " ".join(x["word"] for x in cur).strip()
        dur = cur[-1]["end"] - cur[0]["start"]
        ends_sent = w["word"].rstrip().endswith((".", "?", "!"))
        if (len(txt) >= 72) or (ends_sent and len(txt) >= 24) or (dur >= 3.6 and len(txt) >= 32):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)

    result = []
    for ch in chunks:
        start = max(0.0, round(ch[0]["start"], 3))
        end = min(clip_dur, round(ch[-1]["end"] + 0.15, 3))
        if result and start < result[-1]["end"]:
            start = result[-1]["end"]
        if end <= start + 0.15:
            end = min(clip_dur, start + 0.5)
        raw_text = fix_casing(" ".join(x["word"] for x in ch).strip(), replacements)
        lines = wrap_two_lines(raw_text, max_chars=48)
        result.append({"start": start, "end": end, "lines": lines, "text": raw_text})
    return result


def write_srt(captions: list[dict], out_srt: Path) -> None:
    lines = []
    for idx, cap in enumerate(captions, start=1):
        lines.append(str(idx))
        lines.append(f"{fmt_srt_time(cap['start'])} --> {fmt_srt_time(cap['end'])}")
        lines.append("\n".join(cap.get("lines") or [cap.get("text", "")]))
        lines.append("")
    out_srt.parent.mkdir(parents=True, exist_ok=True)
    out_srt.write_text("\n".join(lines), encoding="utf-8")


def make_frame_overlay(inner_size: tuple[int, int], source_label: str, file_code: str, caption_lines: list[str] | None) -> Image.Image:
    w, h = 1920, 1080
    iw, ih = inner_size
    ix1 = (w - iw) // 2
    iy1 = (h - ih) // 2
    ix2 = ix1 + iw
    iy2 = iy1 + ih

    ov = Image.new("RGBA", (w, h), DESK_BG + (255,))
    d = ImageDraw.Draw(ov)
    d.rectangle([ix1, iy1, ix2 - 1, iy2 - 1], fill=(0, 0, 0, 0))
    d.rectangle([ix1 - 2, iy1 - 2, ix2 + 1, iy2 + 1], outline=HAIRLINE + (210,), width=2)

    if source_label:
        f_src = load_font("mono_bold", 18)
        sb = f_src.getbbox(source_label)
        sw = sb[2] - sb[0]
        sh = sb[3] - sb[1]
        px, py = 64, 34
        d.rounded_rectangle([px - 14, py - 8, px + sw + 18, py + sh + 12], radius=4, fill=DESK_BG + (235,), outline=AMBER + (220,), width=2)
        d.rectangle([px - 14, py - 8, px - 9, py + sh + 12], fill=AMBER + (255,))
        d.text((px, py), source_label, font=f_src, fill=PAPER_BG + (255,))

    f_bug = load_font("mono_bold", 18)
    bb = f_bug.getbbox(file_code)
    bw = bb[2] - bb[0]
    d.rounded_rectangle([w - 140 - bw - 12, 41, w - 140 + 12, 47 + (bb[3] - bb[1]) + 10], radius=4, fill=DESK_BG + (180,))
    d.text((w - 140 - bw, 47), file_code, font=f_bug, fill=BUG_INK + (220,))

    if caption_lines:
        f_cap = load_font("mono_bold", 28)
        line_h = 38
        widths = [(f_cap.getbbox(ln)[2] - f_cap.getbbox(ln)[0]) for ln in caption_lines]
        box_w = max(widths) + 64
        box_h = len(caption_lines) * line_h + 26
        bx1 = (w - box_w) // 2
        by2 = h - 56
        by1 = by2 - box_h
        d.rounded_rectangle([bx1, by1, bx1 + box_w, by2], radius=6, fill=(18, 17, 15, 228), outline=(90, 84, 75, 190), width=2)
        d.rectangle([bx1, by1 + 6, bx1 + 5, by2 - 6], fill=AMBER + (255,))
        ty = by1 + 12
        for ln, w_ln in zip(caption_lines, widths):
            d.text(((w - w_ln) // 2, ty), ln, font=f_cap, fill=PAPER_BG + (255,))
            ty += line_h

    return ov


def render_clip(
    src_path: Path,
    out_mp4: Path,
    overlay_input: list[str],
    overlay_is_concat: bool,
    inner_size: tuple[int, int],
    zoom_crop: float,
    cutaway: dict | None,
    base_dirs: list[Path],
    dur: float,
) -> None:
    iw, ih = inner_size
    ix = (1920 - iw) // 2
    iy = (1080 - ih) // 2

    # Crop outer edges (e.g. zoom_crop=1.08) to remove station watermarks & news tickers cleanly
    if zoom_crop > 1.01:
        zw = int(round(iw * zoom_crop))
        zh = int(round(ih * zoom_crop))
        fg_chain = f"[0:v]fps=30,scale={zw}:{zh}:force_original_aspect_ratio=increase:flags=lanczos,crop={iw}:{ih},setsar=1[fg]"
    else:
        fg_chain = f"[0:v]fps=30,scale={iw}:{ih}:flags=lanczos,setsar=1[fg]"

    ov_in_args = (["-f", "concat", "-safe", "0", "-i", overlay_input[0]] if overlay_is_concat else ["-loop", "1", "-t", f"{dur:.3f}", "-i", overlay_input[0]])

    if cutaway is None:
        fc = (
            f"{fg_chain};"
            f"color=c=#161513:s=1920x1080:r=30:d={dur:.3f}[bg];"
            f"[bg][fg]overlay={ix}:{iy}:shortest=1[base];"
            f"[1:v]fps=30,format=rgba[ov];"
            f"[base][ov]overlay=0:0:shortest=1,format=yuv420p[vout];"
            f"[0:a]aformat=sample_rates=44100:channel_layouts=stereo,loudnorm=I=-20.5:TP=-1.5:LRA=9[aout]"
        )
        cmd = [
            "ffmpeg", "-y", "-i", str(src_path), *ov_in_args,
            "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]",
            "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", str(out_mp4),
        ]
    elif cutaway["kind"] == "video":
        cs, ce = float(cutaway["start"]), float(cutaway["end"])
        cdur = ce - cs
        cut_path = resolve_path(cutaway["path"], base_dirs)
        fc = (
            f"{fg_chain};"
            f"color=c=#161513:s=1920x1080:r=30:d={dur:.3f}[bg];"
            f"[bg][fg]overlay={ix}:{iy}:shortest=1[base0];"
            f"[2:v]fps=30,trim=0:{cdur:.3f},setpts=PTS-STARTPTS+{cs:.3f}/TB,scale=1664:936:force_original_aspect_ratio=increase,crop=1664:936,setsar=1[cutv];"
            f"[base0][cutv]overlay=128:72:enable='between(t,{cs:.3f},{ce:.3f})'[base];"
            f"[1:v]fps=30,format=rgba[ov];"
            f"[base][ov]overlay=0:0:shortest=1,format=yuv420p[vout];"
            f"[0:a]aformat=sample_rates=44100:channel_layouts=stereo,loudnorm=I=-20.5:TP=-1.5:LRA=9[aout]"
        )
        cmd = [
            "ffmpeg", "-y", "-i", str(src_path), *ov_in_args, "-stream_loop", "-1", "-i", str(cut_path),
            "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]",
            "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", str(out_mp4),
        ]
    else:
        cs, ce = float(cutaway["start"]), float(cutaway["end"])
        cut_path = resolve_path(cutaway["path"], base_dirs)
        fc = (
            f"{fg_chain};"
            f"color=c=#161513:s=1920x1080:r=30:d={dur:.3f}[bg];"
            f"[bg][fg]overlay={ix}:{iy}:shortest=1[base0];"
            f"[2:v]scale=1920:1080,format=yuva420p[cutimg];"
            f"[base0][cutimg]overlay=0:0:enable='between(t,{cs:.3f},{ce:.3f})'[base];"
            f"[1:v]fps=30,format=rgba[ov];"
            f"[base][ov]overlay=0:0:shortest=1,format=yuv420p[vout];"
            f"[0:a]aformat=sample_rates=44100:channel_layouts=stereo,loudnorm=I=-20.5:TP=-1.5:LRA=9[aout]"
        )
        cmd = [
            "ffmpeg", "-y", "-i", str(src_path), *ov_in_args, "-loop", "1", "-t", f"{dur:.3f}", "-i", str(cut_path),
            "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]",
            "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", str(out_mp4),
        ]

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def main() -> None:
    parser = argparse.ArgumentParser(description="Frame archival clips with logo crop, SOURCE badge, relief cutaways, captions, and SRTs.")
    parser.add_argument("--spec", required=True, help="Path to archival_clips.json")
    parser.add_argument("--out", required=True, help="Build output directory")
    parser.add_argument("--file-code", default=None, help="Override FILE // XXX bug label")
    parser.add_argument("--caption-mode", choices=["both", "burn", "srt"], default="both")
    parser.add_argument("--whisper-model", default="base.en")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--compute-type", default="int8")
    parser.add_argument("--skip-transcribe", action="store_true", help="Reuse existing clip_captions.json instead of running Whisper")
    args = parser.parse_args()

    spec_path = Path(args.spec).expanduser().resolve()
    spec_data = json.loads(spec_path.read_text(encoding="utf-8"))
    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    file_code = args.file_code or spec_data.get("file_code", "FILE // 001")
    base_dirs = [spec_path.parent, spec_path.parent.parent, Path.cwd()]

    caps_png_dir = out_dir / "clip_overlays"
    framed_dir = out_dir / "clips_framed"
    clean_dir = out_dir / "clips_clean"
    srt_dir = out_dir / "clip_subtitles"
    captions_json_path = out_dir / "clip_captions.json"

    existing_manifest = json.loads(captions_json_path.read_text(encoding="utf-8")) if (args.skip_transcribe and captions_json_path.exists()) else {}
    model = None
    if not args.skip_transcribe:
        from faster_whisper import WhisperModel
        print(f"Loading faster-whisper {args.whisper_model}...")
        model = WhisperModel(args.whisper_model, device=args.device, compute_type=args.compute_type)

    manifest = {}
    for item in spec_data.get("clips", []):
        src_path = resolve_path(item["file"], base_dirs)
        fname = src_path.name
        stem = src_path.stem
        dur = probe_duration(src_path)
        inner_size = tuple(item.get("inner_size", [1664, 936]))
        zoom_crop = float(item.get("zoom_crop", 1.08))
        source_label = item.get("source", "")
        replacements = item.get("replacements", {})
        cutaway = item.get("cutaway")

        if args.skip_transcribe and fname in existing_manifest:
            captions = existing_manifest[fname].get("captions", [])
        elif model is not None:
            segments, _ = model.transcribe(str(src_path), word_timestamps=True, beam_size=5)
            words = [
                {"word": w.word.strip(), "start": float(w.start), "end": float(w.end)}
                for seg in segments
                for w in (seg.words or [])
            ]
            captions = group_words_to_captions(words, dur, replacements)
        else:
            captions = []

        manifest[fname] = {"duration_s": round(dur, 3), "captions": captions}
        write_srt(captions, srt_dir / f"{stem}.srt")

        clip_ov_dir = caps_png_dir / stem
        clip_ov_dir.mkdir(parents=True, exist_ok=True)
        blank_png = clip_ov_dir / "blank.png"
        make_frame_overlay(inner_size, source_label, file_code, None).save(blank_png, format="PNG")

        if args.caption_mode in ("burn", "both"):
            cap_pngs = []
            for idx, cap in enumerate(captions):
                p = clip_ov_dir / f"cap_{idx:03d}.png"
                make_frame_overlay(inner_size, source_label, file_code, cap["lines"]).save(p, format="PNG")
                cap_pngs.append((cap["start"], cap["end"], p))

            ffconcat_lines = ["ffconcat version 1.0"]
            cur_t = 0.0
            last_img = blank_png
            for st, en, cpng in cap_pngs:
                if st - cur_t > 0.04:
                    ffconcat_lines.append(f"file '{blank_png.as_posix()}'")
                    ffconcat_lines.append(f"duration {st - cur_t:.3f}")
                    cur_t = st
                cdur = max(0.05, en - cur_t)
                ffconcat_lines.append(f"file '{cpng.as_posix()}'")
                ffconcat_lines.append(f"duration {cdur:.3f}")
                cur_t += cdur
                last_img = cpng
            if dur - cur_t > 0.04:
                ffconcat_lines.append(f"file '{blank_png.as_posix()}'")
                ffconcat_lines.append(f"duration {dur - cur_t:.3f}")
                last_img = blank_png
            ffconcat_lines.append(f"file '{last_img.as_posix()}'")

            concat_txt = clip_ov_dir / "overlay.ffconcat"
            concat_txt.write_text("\n".join(ffconcat_lines) + "\n", encoding="utf-8")
            render_clip(src_path, framed_dir / fname, [str(concat_txt)], True, inner_size, zoom_crop, cutaway, base_dirs, dur)
            print(f"FRAMED (burnt captions): {framed_dir / fname}")

        if args.caption_mode in ("srt", "both"):
            render_clip(src_path, clean_dir / fname, [str(blank_png)], False, inner_size, zoom_crop, cutaway, base_dirs, dur)
            print(f"CLEAN (separate SRT): {clean_dir / fname}")

    captions_json_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"SAVED CAPTIONS MANIFEST: {captions_json_path}")


if __name__ == "__main__":
    main()
