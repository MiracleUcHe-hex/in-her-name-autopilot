"""Verify assembled 1080p MP4: ffprobe specs, ebur128 loudness, runtime drift, and 12-frame QA contact sheet."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

from _common import build_contact_sheet, fmt_mmss, probe_media


def pick_samples(dur_s: float, timeline: dict | None, vo_probe: dict | None, num_samples: int) -> list[tuple[float, str]]:
    anchors: list[tuple[float, str]] = []
    if timeline and timeline.get("shots"):
        seen_sec: set[str] = set()
        for sh in timeline["shots"]:
            sec = str(sh.get("section", "Shot"))
            if sec not in seen_sec:
                seen_sec.add(sec)
                st = min(max(0.2, float(sh["start_s"]) + 0.5), max(0.2, dur_s - 0.5))
                anchors.append((st, f"{fmt_mmss(st)} — {sec[:28]}"))

    if vo_probe and vo_probe.get("trigger_warning_skip_s"):
        skip_s = float(vo_probe["trigger_warning_skip_s"])
        if skip_s < dur_s:
            anchors.append((skip_s + 0.4, f"{fmt_mmss(skip_s)} — Skip Target"))

    if len(anchors) >= num_samples:
        step = len(anchors) / num_samples
        chosen = [anchors[int(i * step)] for i in range(num_samples)]
        return sorted(chosen, key=lambda x: x[0])

    # Fill evenly across duration
    existing_ts = {round(t, 1) for t, _ in anchors}
    for i in range(num_samples):
        ts = round(max(0.2, min(dur_s - 0.4, (dur_s * (i + 0.5)) / num_samples)), 2)
        if all(abs(ts - et) > max(0.5, dur_s / (num_samples * 2)) for et in existing_ts):
            anchors.append((ts, f"{fmt_mmss(ts)} — Sample {i + 1:02d}"))
            existing_ts.add(ts)

    return sorted(anchors, key=lambda x: x[0])[:num_samples]


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit final episode MP4 and render QA contact sheet.")
    parser.add_argument("--video", required=True, help="Path to final episode MP4")
    parser.add_argument("--out-dir", required=True, help="Directory for qa_report.json, qa_frames/, and qa_contact_sheet.png")
    parser.add_argument("--vo-probe", default=None, help="Optional vo_probe.json for drift & skip checks")
    parser.add_argument("--timeline", default=None, help="Optional edit_timeline.json for section labels")
    parser.add_argument("--samples-json", default=None, help="Optional JSON list of [seconds, label] pairs")
    parser.add_argument("--num-samples", type=int, default=12)
    args = parser.parse_args()

    video_path = Path(args.video).expanduser().resolve()
    if not video_path.exists():
        raise FileNotFoundError(f"Missing video file: {video_path}")

    out_dir = Path(args.out_dir).expanduser().resolve()
    frames_dir = out_dir / "qa_frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    probe = probe_media(video_path)
    v_stream = next(s for s in probe["streams"] if s["codec_type"] == "video")
    a_stream = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    dur_s = float(probe["format"]["duration"])
    size_mb = round(int(probe["format"]["size"]) / (1024 * 1024), 2)

    print(
        f"FFprobe: {v_stream['width']}x{v_stream['height']} {v_stream['r_frame_rate']} "
        f"{v_stream['codec_name']}/{v_stream['pix_fmt']} | "
        f"{a_stream['codec_name']} {a_stream['sample_rate']}Hz {a_stream['channels']}ch | "
        f"dur={dur_s:.2f}s ({size_mb} MB)"
    )

    eb = subprocess.run(
        ["ffmpeg", "-i", str(video_path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    summary_idx = eb.stderr.rfind("Summary:")
    summary_txt = eb.stderr[summary_idx:] if summary_idx != -1 else eb.stderr[-1500:]
    m_i = re.search(r"I:\s*([-\d.]+)\s*LUFS", summary_txt)
    m_tp = re.search(r"Peak:\s*([-\d.]+)\s*dBFS", summary_txt)
    m_lra = re.search(r"LRA:\s*([-\d.]+)\s*LU", summary_txt)
    lufs = float(m_i.group(1)) if m_i else None
    peak = float(m_tp.group(1)) if m_tp else None
    lra = float(m_lra.group(1)) if m_lra else None
    print(f"Loudness: Integrated={lufs} LUFS | True Peak={peak} dBFS | LRA={lra} LU")

    timeline = json.loads(Path(args.timeline).expanduser().read_text(encoding="utf-8")) if args.timeline else None
    vo_probe = json.loads(Path(args.vo_probe).expanduser().read_text(encoding="utf-8")) if args.vo_probe else None

    if args.samples_json:
        raw_samples = json.loads(Path(args.samples_json).expanduser().read_text(encoding="utf-8"))
        samples = [(float(s[0]), str(s[1])) for s in raw_samples]
    else:
        samples = pick_samples(dur_s, timeline, vo_probe, args.num_samples)

    frame_items: list[tuple[Path, str]] = []
    for idx, (ts, label) in enumerate(samples):
        fp = frames_dir / f"qa_{idx:02d}.png"
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{min(max(0.0, ts), max(0.0, dur_s - 0.1)):.2f}", "-i", str(video_path), "-frames:v", "1", str(fp), "-loglevel", "error"],
            check=True,
        )
        if fp.exists():
            frame_items.append((fp, label))

    qa_sheet = build_contact_sheet(frame_items, out_dir / "qa_contact_sheet.png", cols=4)

    target_dur = float(vo_probe["total_episode_runtime_s"]) if vo_probe and "total_episode_runtime_s" in vo_probe else None
    drift_s = round(dur_s - target_dur, 3) if target_dur is not None else None

    checks = {
        "resolution_1080p": int(v_stream["width"]) == 1920 and int(v_stream["height"]) == 1080,
        "loudness_in_range": (lufs is not None and -23.5 <= lufs <= -18.5),
        "true_peak_safe": (peak is not None and peak <= 0.0),
        "runtime_drift_ok": (drift_s is None or abs(drift_s) <= 1.0),
    }

    report = {
        "final_mp4": str(video_path),
        "size_mb": size_mb,
        "duration_s": round(dur_s, 3),
        "target_vo_probe_s": target_dur,
        "drift_s": drift_s,
        "video": {
            "width": v_stream["width"],
            "height": v_stream["height"],
            "fps": v_stream["r_frame_rate"],
            "codec": v_stream["codec_name"],
            "pix_fmt": v_stream["pix_fmt"],
        },
        "audio": {
            "codec": a_stream["codec_name"],
            "sample_rate": a_stream["sample_rate"],
            "channels": a_stream["channels"],
            "integrated_lufs": lufs,
            "true_peak_dbfs": peak,
            "lra_lu": lra,
        },
        "checks": checks,
        "pacing_audit": timeline.get("pacing_audit") if timeline else None,
        "qa_contact_sheet": str(qa_sheet) if qa_sheet else None,
    }
    report_path = out_dir / "qa_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"SAVED QA REPORT: {report_path}")
    print(f"SAVED QA SHEET: {qa_sheet}")


if __name__ == "__main__":
    main()
