"""Assemble 1920x1080 30fps episode MP4 with -21 LUFS two-pass mastering, ducked music bed, and Ken Burns motion."""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

from _common import probe_duration, resolve_path
from build_music_bed import KEY_PROGRESSIONS, low_cello_pad, soft_felt_piano_note
from render_case_graphics import render_corner_bug

FPS = 30
SR = 44100


def load_audio_stereo(path: Path) -> np.ndarray:
    """Decode any audio/video file to 44.1kHz stereo float64 array in [-1, 1]."""
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", str(SR), "-f", "s16le", "-"],
        capture_output=True,
        check=True,
    )
    arr = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float64) / 32768.0
    if len(arr) % 2 != 0:
        arr = arr[:-1]
    return arr.reshape(-1, 2)


def write_wav(path: Path, data: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(data * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def generate_fallback_bed(out_wav: Path, key: str = "Dm", dur_s: float = 64.0) -> Path:
    prog = KEY_PROGRESSIONS[key]
    stereo = low_cello_pad(dur_s, prog["chords"])
    for onset_frac, freq, pan in prog["notes"]:
        sig = soft_felt_piano_note(freq, 5.5, amp=0.14)
        i0 = int(onset_frac * dur_s * SR)
        length = min(len(sig), stereo.shape[0] - i0)
        if length > 0:
            gl = np.sqrt(0.5 * (1.0 - pan))
            gr = np.sqrt(0.5 * (1.0 + pan))
            stereo[i0 : i0 + length, 0] += sig[:length] * gl
            stereo[i0 : i0 + length, 1] += sig[:length] * gr
    xf = int(1.5 * SR)
    w_in = np.linspace(0.0, 1.0, xf)[:, None]
    stereo[:xf] *= w_in
    stereo[-xf:] *= (1.0 - w_in)
    peak = float(np.max(np.abs(stereo)))
    if peak > 0:
        stereo = stereo / peak * 0.45
    write_wav(out_wav, stereo)
    return out_wav


def find_clip_audio_source(fname: str, ep_dir: Path) -> Path:
    for d in (
        ep_dir / "build" / "clips_framed",
        ep_dir / "build" / "clips_clean",
        ep_dir / "assets" / "clips",
    ):
        cand = d / fname
        if cand.exists():
            return cand
    raise FileNotFoundError(f"Missing archival clip '{fname}' under build/ or assets/clips/")


def mix_audio_master(
    ep_dir: Path,
    vo_probe: dict,
    timeline_data: dict,
    total_dur_s: float,
    music_file: Path | None,
    target_lufs: float,
    music_db: float,
) -> Path:
    vo_dir = ep_dir / "voiceover"
    build_dir = ep_dir / "build"
    output_dir = ep_dir / "output"
    music_dir = ep_dir / "assets" / "music"
    build_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    total_samples = max(1, int(round(total_dur_s * SR)))
    master_voice = np.zeros((total_samples, 2), dtype=np.float64)
    clip_intervals: list[tuple[float, float]] = []

    for item in vo_probe.get("timeline", []):
        kind = item.get("type")
        if kind == "vo":
            arr = load_audio_stereo(vo_dir / item["file"])
            st = int(round(float(item["start_s"]) * SR))
            ln = min(len(arr), total_samples - st)
            if ln > 0 and st >= 0:
                master_voice[st : st + ln] += arr[:ln]
        elif kind == "clip":
            cursor = float(item["start_s"])
            for fname in item.get("files", []):
                cpath = find_clip_audio_source(fname, ep_dir)
                arr = load_audio_stereo(cpath)
                st = int(round(cursor * SR))
                ln = min(len(arr), total_samples - st)
                if ln > 0 and st >= 0:
                    master_voice[st : st + ln] += arr[:ln]
                dur_c = len(arr) / SR
                clip_intervals.append((cursor, cursor + dur_c))
                cursor += dur_c
        elif kind == "hold" and "TRIGGER" in str(item.get("label", "")).upper():
            clip_intervals.append((float(item["start_s"]), float(item["end_s"])))

    write_wav(output_dir / "audio_vo_clips_only.wav", master_voice)

    # Locate or synthesize music bed
    if music_file and music_file.exists():
        music_src = music_file
    else:
        user_tracks = []
        if music_dir.exists():
            user_tracks = [
                p for p in sorted(music_dir.iterdir())
                if p.is_file()
                and p.suffix.lower() in (".mp3", ".wav", ".m4a", ".flac", ".ogg")
                and p.name != "case_file_bed_ambient.wav"
            ]
        if user_tracks:
            music_src = user_tracks[0]
        else:
            fallback = music_dir / "case_file_bed_ambient.wav"
            music_src = fallback if fallback.exists() else generate_fallback_bed(fallback)

    bed = load_audio_stereo(music_src)
    bed_rms = float(np.sqrt(np.mean(bed ** 2))) + 1e-9
    bed *= (10.0 ** (music_db / 20.0)) / bed_rms

    reps = int(math.ceil(total_samples / max(1, len(bed))))
    music_full = np.tile(bed, (reps, 1))[:total_samples].copy()

    env = np.ones(total_samples, dtype=np.float64)
    mute_ranges = list(clip_intervals)
    for pair in timeline_data.get("music_mute_ranges", []):
        if isinstance(pair, (list, tuple)) and len(pair) == 2:
            mute_ranges.append((float(pair[0]), float(pair[1])))
    for sh in timeline_data.get("shots", []):
        if str(sh.get("section", "")).lower().startswith("trigger"):
            mute_ranges.append((float(sh["start_s"]), float(sh["end_s"])))

    fn = int(0.8 * SR)
    for m0, m1 in mute_ranges:
        i0 = max(0, int(round(m0 * SR)))
        i1 = min(total_samples, int(round(m1 * SR)))
        if i1 > i0:
            env[i0:i1] = 0.0
            f0 = max(0, i0 - fn)
            if i0 > f0:
                env[f0:i0] = np.minimum(env[f0:i0], np.linspace(1.0, 0.0, i0 - f0))
            f1 = min(total_samples, i1 + fn)
            if f1 > i1:
                env[i1:f1] = np.minimum(env[i1:f1], np.linspace(0.0, 1.0, f1 - i1))

    fi = min(total_samples, int(0.8 * SR))
    if fi > 0:
        env[:fi] *= np.linspace(0.0, 1.0, fi)
    fo = min(total_samples, int(4.5 * SR))
    if fo > 0:
        env[-fo:] *= np.linspace(1.0, 0.0, fo)

    music_full *= env[:, None]
    write_wav(output_dir / "audio_music_ducked.wav", music_full)

    pre_norm = build_dir / "audio_pre_norm.wav"
    write_wav(pre_norm, master_voice + music_full)

    pass1 = subprocess.run(
        ["ffmpeg", "-y", "-i", str(pre_norm), "-af", f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=9:print_format=json", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", pass1.stderr, re.DOTALL)
    audio_master = output_dir / "audio_master.wav"
    if m:
        stats = json.loads(m.group(0))
        input_i = str(stats.get("input_i", "-inf"))
        if "-inf" not in input_i.lower() and "nan" not in input_i.lower():
            af_p2 = (
                f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=9:linear=true:"
                f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
                f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
                f"offset={stats['target_offset']}"
            )
        else:
            af_p2 = f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=9"
    else:
        af_p2 = f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=9"

    subprocess.run(
        ["ffmpeg", "-y", "-i", str(pre_norm), "-af", af_p2, "-ar", str(SR), "-ac", "2", str(audio_master)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    print(f"MASTERED AUDIO ({target_lufs:.1f} LUFS) -> {audio_master}")
    return audio_master


def render_segment(shot: dict, bug_png: Path, seg_dir: Path, base_dirs: list[Path]) -> Path:
    idx = shot["index"]
    out_seg = seg_dir / f"seg_{idx:04d}.mp4"
    frames = shot["frames"]
    dur = frames / float(FPS)
    kind = shot["kind"]
    src = resolve_path(shot["source"], base_dirs)
    if not src.exists():
        raise FileNotFoundError(f"Shot {idx} missing source file: {src}")

    if kind == "archival_clip":
        cmd = [
            "ffmpeg", "-y", "-i", str(src),
            "-vf", "fps=30,scale=1920:1080,setsar=1,format=yuv420p",
            "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", "30", "-g", "30", str(out_seg),
        ]
    elif kind == "personal_video":
        ss = float(shot.get("ss", 0.0))
        cmd = [
            "ffmpeg", "-y", "-stream_loop", "-1", "-ss", f"{ss:.3f}", "-i", str(src),
            "-vf", "fps=30,scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1,format=yuv420p",
            "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", "30", "-g", "30", str(out_seg),
        ]
    elif kind == "broll":
        ss = float(shot.get("ss", 0.0))
        bdur = probe_duration(src)
        if bdur > 2.0 and ss >= bdur - 0.5:
            ss = ss % max(1.0, bdur - 1.5)
        fc = (
            "[0:v]fps=30,scale=1920:1080:force_original_aspect_ratio=increase,"
            "crop=1920:1080,setsar=1,eq=brightness=-0.03:contrast=1.04:saturation=0.82[bg];"
            "[bg][1:v]overlay=0:0,format=yuv420p[vout]"
        )
        cmd = [
            "ffmpeg", "-y", "-stream_loop", "-1", "-ss", f"{ss:.3f}", "-i", str(src), "-i", str(bug_png),
            "-filter_complex", fc, "-map", "[vout]", "-frames:v", str(frames),
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30", "-g", "30", str(out_seg),
        ]
    elif kind == "photo_kb":
        z_expr = f"1+0.045*on/max(1,{frames - 1})"
        fc = (
            "[0:v]scale=3840:2160:force_original_aspect_ratio=increase,crop=3840:2160,setsar=1,"
            "eq=brightness=-0.03:contrast=1.04:saturation=0.82,"
            f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1920x1080:fps=30[bg];"
            "[bg][1:v]overlay=0:0,format=yuv420p[vout]"
        )
        cmd = [
            "ffmpeg", "-y", "-i", str(src), "-i", str(bug_png),
            "-filter_complex", fc, "-map", "[vout]", "-frames:v", str(frames),
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30", "-g", "30", str(out_seg),
        ]
    elif kind in ("portrait_kb", "portrait_kb_out"):
        z_expr = f"1+0.045*on/max(1,{frames - 1})" if kind == "portrait_kb" else f"1.045-0.045*on/max(1,{frames - 1})"
        vf = (
            f"scale=3840:2160:flags=lanczos,"
            f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1920x1080:fps=30,"
            f"setsar=1,format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y", "-i", str(src), "-vf", vf, "-frames:v", str(frames),
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30", "-g", "30", str(out_seg),
        ]
    else:
        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-t", f"{dur:.4f}", "-i", str(src),
            "-vf", "scale=1920:1080,setsar=1,format=yuv420p", "-frames:v", str(frames),
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30", "-g", "30", str(out_seg),
        ]

    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return out_seg


def normalize_shots(raw_shots: list[dict]) -> tuple[list[dict], int, float]:
    shots = []
    for idx, sh in enumerate(raw_shots):
        s = dict(sh)
        s["index"] = idx
        sf = int(round(float(s["start_s"]) * FPS))
        ef = int(round(float(s["end_s"]) * FPS))
        if ef <= sf:
            ef = sf + 1
        s["start_frame"] = sf
        s["end_frame"] = ef
        s["frames"] = ef - sf
        s["exact_dur_s"] = round((ef - sf) / FPS, 4)
        shots.append(s)
    total_frames = sum(s["frames"] for s in shots)
    total_dur_s = round(total_frames / FPS, 3)
    return shots, total_frames, total_dur_s


def compute_pacing_audit(shots: list[dict]) -> dict:
    cold_shots = [s for s in shots if "cold open" in str(s.get("section", "")).lower() and s["kind"] != "archival_clip"]
    cold_dur = sum(s["exact_dur_s"] for s in cold_shots)
    closing_shots = [s for s in shots if "closing" in str(s.get("section", "")).lower()]
    closing_dur = sum(s["exact_dur_s"] for s in closing_shots)
    body_vo_shots = [
        s for s in shots
        if not any(k in str(s.get("section", "")).lower() for k in ("cold open", "title card", "trigger", "closing"))
        and s["kind"] != "archival_clip"
    ]
    body_vo_dur = sum(s["exact_dur_s"] for s in body_vo_shots)
    return {
        "cold_open_vo_cuts_per_min": round(len(cold_shots) / (cold_dur / 60.0), 2) if cold_dur > 0 else 0.0,
        "body_vo_cuts_per_min": round(len(body_vo_shots) / (body_vo_dur / 60.0), 2) if body_vo_dur > 0 else 0.0,
        "closing_cuts_per_min": round(len(closing_shots) / (closing_dur / 60.0), 2) if closing_dur > 0 else 0.0,
        "narrator_vo_captions": "NONE (strictly enforced)",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Master audio and assemble 1920x1080 30fps episode MP4.")
    parser.add_argument("--episode-dir", required=True, help="Episode root directory")
    parser.add_argument("--timeline", default=None, help="Path to edit_timeline.json (defaults to <episode>/edit_timeline.json)")
    parser.add_argument("--vo-probe", default=None, help="Path to vo_probe.json (defaults to <episode>/voiceover/vo_probe.json)")
    parser.add_argument("--out", default=None, help="Output MP4 path (defaults to <episode>/output/episode_master.mp4)")
    parser.add_argument("--bug-png", default=None, help="Optional corner bug PNG path")
    parser.add_argument("--music-file", default=None, help="Optional explicit music bed path")
    parser.add_argument("--target-lufs", type=float, default=-21.0)
    parser.add_argument("--music-db", type=float, default=-32.0)
    parser.add_argument("--segments-only", action="store_true", help="Render audio stems and shot segments without muxing final MP4")
    parser.add_argument("--audio-only", action="store_true", help="Master audio stems only")
    args = parser.parse_args()

    ep_dir = Path(args.episode_dir).expanduser().resolve()
    tl_path = Path(args.timeline).expanduser().resolve() if args.timeline else (ep_dir / "edit_timeline.json")
    vp_path = Path(args.vo_probe).expanduser().resolve() if args.vo_probe else (ep_dir / "voiceover" / "vo_probe.json")
    out_mp4 = Path(args.out).expanduser().resolve() if args.out else (ep_dir / "output" / "episode_master.mp4")

    timeline_data = json.loads(tl_path.read_text(encoding="utf-8"))
    vo_probe = json.loads(vp_path.read_text(encoding="utf-8"))
    file_code = timeline_data.get("file_code", "FILE // 001")
    base_dirs = [ep_dir, tl_path.parent, Path.cwd()]

    shots, total_frames, total_dur_s = normalize_shots(timeline_data.get("shots", []))
    if not shots and not args.audio_only:
        raise RuntimeError(f"No shots found in {tl_path}")
    if args.audio_only and total_dur_s == 0:
        total_dur_s = float(vo_probe.get("total_episode_runtime_s", 0.0))

    pacing_audit = compute_pacing_audit(shots)
    timeline_data.update({
        "file_code": file_code,
        "total_shots": len(shots),
        "total_frames": total_frames,
        "total_duration_s": total_dur_s,
        "trigger_warning_skip_mmss": vo_probe.get("trigger_warning_skip_mmss"),
        "pacing_audit": pacing_audit,
        "shots": shots,
    })
    tl_path.write_text(json.dumps(timeline_data, indent=2), encoding="utf-8")
    print(f"UPDATED TIMELINE: {len(shots)} shots, {total_dur_s:.2f}s | Pacing: {pacing_audit}")

    music_path = Path(args.music_file).expanduser().resolve() if args.music_file else None
    audio_master = mix_audio_master(ep_dir, vo_probe, timeline_data, total_dur_s, music_path, args.target_lufs, args.music_db)
    if args.audio_only:
        return

    bug_png = Path(args.bug_png).expanduser().resolve() if args.bug_png else (ep_dir / "graphics" / "overlay_corner_bug.png")
    if not bug_png.exists():
        render_corner_bug({"file_code": file_code}, bug_png, file_code, base_dirs)

    seg_dir = ep_dir / "build" / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    for old_seg in seg_dir.glob("seg_*.mp4"):
        old_seg.unlink()

    concat_lines = []
    for s in shots:
        if s["index"] % 15 == 0:
            print(f"Rendering shot {s['index'] + 1}/{len(shots)} ({s.get('section', '')})...")
        seg_mp4 = render_segment(s, bug_png, seg_dir, base_dirs)
        concat_lines.append(f"file '{seg_mp4.as_posix()}'")

    if args.segments_only:
        print(f"SEGMENTS READY ({len(shots)} clips) in {seg_dir}")
        return

    concat_txt = ep_dir / "build" / "concat_video.txt"
    concat_txt.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
    silent_mp4 = ep_dir / "build" / "video_silent.mp4"

    print("Concatenating 1080p video track...")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c:v", "copy", str(silent_mp4)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    print(f"Muxing final MP4 -> {out_mp4}")
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(silent_mp4), "-i", str(audio_master),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
            "-movflags", "+faststart", "-shortest", str(out_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    print(f"COMPLETED: {out_mp4}")


if __name__ == "__main__":
    main()
