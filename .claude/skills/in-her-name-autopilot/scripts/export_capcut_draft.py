"""Optional CapCut desktop exporter honoring Standing Rules: native photo materials, clean clips, and separate archival SRT."""

from __future__ import annotations

import argparse
import copy
import json
import os
import platform
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from PIL import Image

from _common import fmt_srt_time, probe_duration, resolve_path

US = 1_000_000
STILL_KINDS = {"plate", "portrait_kb", "portrait_kb_out", "photo_kb"}


def new_uid() -> str:
    return str(uuid.uuid4()).upper()


def detect_capcut_root(explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit).expanduser().resolve()
        return p if p.exists() else None
    sys_name = platform.system().lower()
    candidates = []
    if sys_name == "windows":
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            candidates.append(Path(local_app) / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft")
    elif sys_name == "darwin":
        candidates.append(Path.home() / "Movies" / "CapCut" / "User Data" / "Projects" / "com.lveditor.draft")
    for c in candidates:
        if c.exists():
            return c
    return None


def find_template_drafts(capcut_root: Path, explicit_tmpl: str | None) -> tuple[Path | None, Path | None]:
    """Return (empty_shell_draft, populated_media_template_draft) from existing CapCut projects."""
    if explicit_tmpl:
        p = Path(explicit_tmpl).expanduser().resolve()
        return p, p

    shell_draft = None
    media_draft = None
    for d in sorted(capcut_root.iterdir()):
        if not d.is_dir():
            continue
        dc_file = d / "draft_content.json"
        dm_file = d / "draft_meta_info.json"
        if not dc_file.exists() or not dm_file.exists():
            continue
        try:
            dc = json.loads(dc_file.read_text(encoding="utf-8"))
        except Exception:
            continue
        if shell_draft is None:
            shell_draft = d
        mats = dc.get("materials", {})
        tracks = dc.get("tracks", [])
        has_v = any(t.get("type") == "video" and t.get("segments") for t in tracks) and bool(mats.get("videos"))
        has_a = any(t.get("type") == "audio" and t.get("segments") for t in tracks) and bool(mats.get("audios"))
        if has_v and has_a:
            media_draft = d
            if shell_draft is not None:
                break
    return shell_draft, media_draft


def build_episode_archival_srt(
    vo_probe: dict,
    captions_manifest: dict,
    out_srt: Path,
) -> int:
    """Shift clip-local Whisper captions onto the full episode timeline into one editable SRT file."""
    entries = []
    for item in vo_probe.get("timeline", []):
        if item.get("type") != "clip":
            continue
        cursor = float(item["start_s"])
        for fname in item.get("files", []):
            info = captions_manifest.get(fname, {})
            clip_dur = float(info.get("duration_s", 0.0))
            for cap in info.get("captions", []):
                abs_st = cursor + float(cap["start"])
                abs_en = cursor + float(cap["end"])
                if abs_en > abs_st:
                    text = "\n".join(cap.get("lines") or [cap.get("text", "")])
                    entries.append((abs_st, abs_en, text))
            cursor += clip_dur

    lines = []
    for idx, (st, en, text) in enumerate(entries, start=1):
        lines.extend([str(idx), f"{fmt_srt_time(st)} --> {fmt_srt_time(en)}", text, ""])
    out_srt.write_text("\n".join(lines), encoding="utf-8")
    return len(entries)


def extract_clip_wav(src_media: Path, wav_out: Path) -> Path:
    wav_out.parent.mkdir(parents=True, exist_ok=True)
    if not wav_out.exists():
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(src_media), "-vn", "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2", str(wav_out)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
    return wav_out


def main() -> None:
    parser = argparse.ArgumentParser(description="Export an editable CapCut multi-track draft respecting Standing CapCut Rules.")
    parser.add_argument("--episode-dir", required=True, help="Episode root directory")
    parser.add_argument("--draft-name", required=True, help="CapCut project name")
    parser.add_argument("--timeline", default=None)
    parser.add_argument("--vo-probe", default=None)
    parser.add_argument("--captions-json", default=None)
    parser.add_argument("--capcut-root", default=None, help="Explicit CapCut Projects directory")
    parser.add_argument("--template-draft", default=None, help="Explicit CapCut draft folder to clone schema from")
    parser.add_argument("--pre-rendered-video", action="store_true", help="Import pre-rendered seg_*.mp4 for stills instead of native photo materials")
    args = parser.parse_args()

    capcut_root = detect_capcut_root(args.capcut_root)
    if capcut_root is None:
        print("CAPCUT SKIPPED: CapCut Desktop project folder was not found on this machine.")
        print("Use output/episode_master.mp4 directly, or copy the episode folder to a desktop with CapCut and pass --capcut-root.")
        return

    shell_tmpl, media_tmpl = find_template_drafts(capcut_root, args.template_draft)
    if shell_tmpl is None or media_tmpl is None:
        print(f"CAPCUT SKIPPED: Could not find a populated CapCut template draft in {capcut_root}.")
        print("Open CapCut once and create a quick dummy draft with 1 video + 1 audio clip, then re-run.")
        return

    ep_dir = Path(args.episode_dir).expanduser().resolve()
    tl_path = Path(args.timeline).expanduser().resolve() if args.timeline else (ep_dir / "edit_timeline.json")
    vp_path = Path(args.vo_probe).expanduser().resolve() if args.vo_probe else (ep_dir / "voiceover" / "vo_probe.json")
    cap_path = Path(args.captions_json).expanduser().resolve() if args.captions_json else (ep_dir / "build" / "clip_captions.json")

    timeline = json.loads(tl_path.read_text(encoding="utf-8"))
    vo_probe = json.loads(vp_path.read_text(encoding="utf-8"))
    captions_manifest = json.loads(cap_path.read_text(encoding="utf-8")) if cap_path.exists() else {}
    base_dirs = [ep_dir, tl_path.parent, Path.cwd()]

    target_draft = capcut_root / args.draft_name
    if target_draft.exists():
        shutil.rmtree(target_draft)
    target_draft.mkdir(parents=True, exist_ok=True)

    for item in shell_tmpl.iterdir():
        dst = target_draft / item.name
        if item.name == "Timelines":
            continue
        if item.is_dir():
            shutil.copytree(item, dst, dirs_exist_ok=True)
        elif item.name not in ("draft_content.json", "draft_content.json.bak", "draft_meta_info.json", "draft_cover.jpg", "template-2.tmp"):
            shutil.copy2(item, dst)

    # Cover image: prefer title_card or first image shot
    cover_src = next(
        (resolve_path(s["source"], base_dirs) for s in timeline.get("shots", []) if s.get("kind") in STILL_KINDS and resolve_path(s["source"], base_dirs).exists()),
        None,
    )
    cover_path = target_draft / "draft_cover.jpg"
    if cover_src:
        Image.open(cover_src).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS).save(cover_path, format="JPEG", quality=92)
    else:
        Image.new("RGB", (1280, 720), (22, 21, 19)).save(cover_path, format="JPEG", quality=90)
    cover_bytes = cover_path.read_bytes()

    dc = json.loads((shell_tmpl / "draft_content.json").read_text(encoding="utf-8"))
    dm = json.loads((shell_tmpl / "draft_meta_info.json").read_text(encoding="utf-8"))
    dc_media = json.loads((media_tmpl / "draft_content.json").read_text(encoding="utf-8"))

    mats_tmpl = dc_media["materials"]
    video_mat_tmpl = next((v for v in mats_tmpl["videos"] if v.get("type") == "video"), mats_tmpl["videos"][0])
    audio_mat_tmpl = mats_tmpl["audios"][0]
    v_track_tmpl = next(t for t in dc_media["tracks"] if t["type"] == "video" and t.get("segments"))
    a_track_tmpl = next(t for t in dc_media["tracks"] if t["type"] == "audio" and t.get("segments"))
    video_seg_tmpl = v_track_tmpl["segments"][0]
    audio_seg_tmpl = a_track_tmpl["segments"][0]

    extra_tmpls = {
        k: mats_tmpl[k][0]
        for k in ("speeds", "placeholder_infos", "canvases", "sound_channel_mappings", "material_animations", "material_colors", "vocal_separations")
        if mats_tmpl.get(k)
    }

    timeline_uuid = new_uid()
    draft_id = new_uid()
    now_sec = int(time.time())
    now_us = int(time.time() * US)
    total_dur_us = int(round(float(timeline["total_duration_s"]) * US))

    dc["id"] = timeline_uuid
    dc["name"] = ""
    dc["duration"] = total_dur_us
    dc["create_time"] = now_sec
    dc["update_time"] = now_sec
    dc["fps"] = 30.0
    dc["canvas_config"] = {"ratio": "16:9", "width": 1920, "height": 1080, "background": None}

    mats = dc["materials"]
    for k in list(mats.keys()):
        if isinstance(mats[k], list):
            mats[k] = []

    def alloc_extra_refs() -> list[str]:
        refs = []
        for k, tmpl in extra_tmpls.items():
            item = copy.deepcopy(tmpl)
            eid = new_uid()
            item["id"] = eid
            mats[k].append(item)
            refs.append(eid)
        return refs

    meta_media_entries = []

    def add_meta_entry(path: Path, dur_us: int, width: int, height: int, metetype: str) -> str:
        lid = str(uuid.uuid4())
        meta_media_entries.append({
            "ai_group_type": "",
            "create_time": now_sec,
            "duration": dur_us,
            "enter_from": 0,
            "extra_info": path.name,
            "file_Path": path.as_posix(),
            "height": height,
            "id": lid,
            "import_time": now_sec,
            "import_time_ms": now_us,
            "item_source": 1,
            "material_color_tag": "",
            "md5": "",
            "metetype": metetype,
            "roughcut_time_range": {"duration": dur_us, "start": 0},
            "sub_time_range": {"duration": -1, "start": -1},
            "type": 0,
            "width": width,
        })
        return lid

    # Track 1: Video / Native Photo materials
    seg_dir = ep_dir / "build" / "segments"
    clean_clips_dir = ep_dir / "build" / "clips_clean"
    video_segments = []

    for sh in timeline["shots"]:
        kind = sh["kind"]
        st_us = int(round(float(sh["start_s"]) * US))
        dur_us = int(round(float(sh["exact_dur_s"]) * US))
        src_orig = resolve_path(sh["source"], base_dirs)

        if not args.pre_rendered_video and kind in STILL_KINDS and src_orig.exists():
            media_path = src_orig
            mat_type = "photo"
            metetype = "photo"
            with Image.open(media_path) as im:
                mw, mh = im.size
        elif kind == "archival_clip":
            clean_spec = sh.get("clean_source")
            clean_cand = resolve_path(clean_spec, base_dirs) if clean_spec else (clean_clips_dir / src_orig.name)
            media_path = clean_cand if clean_cand.exists() else src_orig
            mat_type = "video"
            metetype = "video"
            mw, mh = 1920, 1080
        else:
            seg_cand = seg_dir / f"seg_{sh['index']:04d}.mp4"
            media_path = seg_cand if seg_cand.exists() else src_orig
            mat_type = "video"
            metetype = "video"
            mw, mh = 1920, 1080

        mat_id = new_uid()
        lid = add_meta_entry(media_path, dur_us, mw, mh, metetype)
        vmat = copy.deepcopy(video_mat_tmpl)
        vmat.update({
            "id": mat_id,
            "unique_id": uuid.uuid4().hex,
            "local_material_id": lid,
            "type": mat_type,
            "path": media_path.as_posix(),
            "media_path": "",
            "material_name": media_path.name,
            "duration": dur_us,
            "width": mw,
            "height": mh,
            "has_audio": False,
            "category_name": "local",
        })
        mats["videos"].append(vmat)

        vseg = copy.deepcopy(video_seg_tmpl)
        vseg.update({
            "id": new_uid(),
            "material_id": mat_id,
            "source_timerange": {"start": 0, "duration": dur_us},
            "target_timerange": {"start": st_us, "duration": dur_us},
            "render_timerange": {"start": 0, "duration": 0},
            "volume": 0.0,
            "last_nonzero_volume": 1.0,
            "extra_material_refs": alloc_extra_refs(),
        })
        if isinstance(vseg.get("clip"), dict):
            vseg["clip"]["scale"] = {"x": 1.0, "y": 1.0}
            vseg["clip"]["transform"] = {"x": 0.0, "y": 0.0}
            vseg["clip"]["rotation"] = 0.0
            vseg["clip"]["alpha"] = 1.0
        video_segments.append(vseg)

    def add_audio_seg(track_list: list, wav_path: Path, target_start_us: int, dur_us: int) -> None:
        mat_id = new_uid()
        lid = add_meta_entry(wav_path, dur_us, 0, 0, "music")
        amat = copy.deepcopy(audio_mat_tmpl)
        amat.update({
            "id": mat_id,
            "unique_id": uuid.uuid4().hex,
            "local_material_id": lid,
            "music_id": str(uuid.uuid4()),
            "name": wav_path.name,
            "path": wav_path.as_posix(),
            "duration": dur_us,
            "category_name": "local",
            "wave_points": [],
        })
        mats["audios"].append(amat)
        aseg = copy.deepcopy(audio_seg_tmpl)
        aseg.update({
            "id": new_uid(),
            "material_id": mat_id,
            "source_timerange": {"start": 0, "duration": dur_us},
            "target_timerange": {"start": target_start_us, "duration": dur_us},
            "render_timerange": {"start": 0, "duration": 0},
            "volume": 1.0,
            "last_nonzero_volume": 1.0,
            "extra_material_refs": alloc_extra_refs(),
        })
        track_list.append(aseg)

    # Track 2: Narrator VO + Archival clip WAVs
    vo_dir = ep_dir / "voiceover"
    clip_audio_dir = ep_dir / "build" / "clip_audio"
    voice_segments = []
    for item in vo_probe.get("timeline", []):
        if item["type"] == "vo":
            wav = vo_dir / item["file"]
            dur_us = int(round(probe_duration(wav) * US))
            add_audio_seg(voice_segments, wav, int(round(item["start_s"] * US)), dur_us)
        elif item["type"] == "clip":
            cursor_s = float(item["start_s"])
            for fname in item.get("files", []):
                clip_src = next(
                    (p for p in (ep_dir / "build" / "clips_clean" / fname, ep_dir / "build" / "clips_framed" / fname, ep_dir / "assets" / "clips" / fname) if p.exists()),
                    None,
                )
                if clip_src:
                    wav = extract_clip_wav(clip_src, clip_audio_dir / f"{Path(fname).stem}.wav")
                    dur_us = int(round(probe_duration(wav) * US))
                    add_audio_seg(voice_segments, wav, int(round(cursor_s * US)), dur_us)
                    cursor_s += dur_us / US

    # Track 3: Separate ducked music stem
    music_segments = []
    music_wav = ep_dir / "output" / "audio_music_ducked.wav"
    if music_wav.exists():
        add_audio_seg(music_segments, music_wav, 0, total_dur_us)

    t1 = copy.deepcopy(v_track_tmpl)
    t1["id"] = new_uid()
    t1["segments"] = video_segments

    t2 = copy.deepcopy(a_track_tmpl)
    t2["id"] = new_uid()
    t2["segments"] = voice_segments

    tracks = [t1, t2]
    if music_segments:
        t3 = copy.deepcopy(a_track_tmpl)
        t3["id"] = new_uid()
        t3["segments"] = music_segments
        tracks.append(t3)
    dc["tracks"] = tracks

    dc_bytes = json.dumps(dc, separators=(",", ":")).encode("utf-8")
    (target_draft / "draft_content.json").write_bytes(dc_bytes)
    (target_draft / "draft_content.json.bak").write_bytes(dc_bytes)

    tl_root = target_draft / "Timelines"
    tl_sub = tl_root / timeline_uuid
    shutil.copytree(shell_tmpl / "Timelines" / next((p.name for p in (shell_tmpl / "Timelines").iterdir() if p.is_dir()), ""), tl_sub, dirs_exist_ok=True) if (shell_tmpl / "Timelines").exists() else tl_sub.mkdir(parents=True, exist_ok=True)
    (tl_sub / "draft_content.json").write_bytes(dc_bytes)
    (tl_sub / "draft_content.json.bak").write_bytes(dc_bytes)
    (tl_sub / "draft_cover.jpg").write_bytes(cover_bytes)

    proj_json = {
        "config": {"color_space": -1, "hdr_vivid": False, "mixed_track_mode_on": False, "render_index_track_mode_on": False, "use_float_render": False},
        "create_time": now_us,
        "id": new_uid(),
        "main_timeline_id": timeline_uuid,
        "timelines": [{"create_time": now_us, "id": timeline_uuid, "is_marked_delete": False, "name": "Timeline 01", "update_time": now_us}],
        "update_time": now_us,
        "version": 0,
    }
    proj_bytes = json.dumps(proj_json, separators=(",", ":")).encode("utf-8")
    (tl_root / "project.json").write_bytes(proj_bytes)
    (tl_root / "project.json.bak").write_bytes(proj_bytes)

    dm["draft_id"] = draft_id
    dm["draft_name"] = args.draft_name
    dm["draft_fold_path"] = target_draft.as_posix()
    dm["draft_root_path"] = capcut_root.as_posix()
    dm["draft_cover"] = "draft_cover.jpg"
    dm["tm_duration"] = total_dur_us
    dm["tm_draft_create"] = now_us
    dm["tm_draft_modified"] = now_us
    dm["draft_timeline_materials_size_"] = len(dc_bytes)
    if dm.get("draft_materials"):
        dm["draft_materials"][0]["value"] = meta_media_entries
    (target_draft / "draft_meta_info.json").write_text(json.dumps(dm, separators=(",", ":")), encoding="utf-8")

    # Export aligned SRT inside draft folder for editable CapCut subtitle track
    srt_out = target_draft / "archival_captions.srt"
    n_caps = build_episode_archival_srt(vo_probe, captions_manifest, srt_out)

    rmi_path = capcut_root / "root_meta_info.json"
    if rmi_path.exists():
        bak_path = capcut_root / "root_meta_info.json.bak_autopilot"
        if not bak_path.exists():
            shutil.copy2(rmi_path, bak_path)
        rmi = json.loads(rmi_path.read_text(encoding="utf-8"))
        store = [e for e in rmi.get("all_draft_store", []) if e.get("draft_name") != args.draft_name]
        entry = dict(store[0]) if store else {}
        entry.update({
            "cloud_draft_cover": False,
            "cloud_draft_sync": False,
            "draft_cover": str(cover_path),
            "draft_fold_path": target_draft.as_posix(),
            "draft_id": draft_id,
            "draft_json_file": str(target_draft / "draft_content.json"),
            "draft_name": args.draft_name,
            "draft_root_path": capcut_root.as_posix(),
            "draft_timeline_materials_size": len(dc_bytes),
            "tm_draft_create": now_us,
            "tm_draft_modified": now_us,
            "tm_duration": total_dur_us,
        })
        store.insert(0, entry)
        rmi["all_draft_store"] = store
        rmi["draft_ids"] = len(store)
        rmi_path.write_text(json.dumps(rmi, separators=(",", ":")), encoding="utf-8")

    print(f"EXPORTED CAPCUT DRAFT: {target_draft}")
    print(f"Video/Photo segs: {len(video_segments)} | Voice/clip audio segs: {len(voice_segments)} | Music segs: {len(music_segments)}")
    print(f"EDITABLE ARCHIVAL SRT ({n_caps} captions): {srt_out} -> Import via CapCut Text > Local Captions")


if __name__ == "__main__":
    main()
