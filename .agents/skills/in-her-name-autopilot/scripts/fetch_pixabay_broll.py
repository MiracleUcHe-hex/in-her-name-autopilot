"""Fetch story-accurate horizontal HD videos and photos from the Pixabay API."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

from _common import build_contact_sheet, load_workspace_env

DEFAULT_BANNED_IDS = {11722, 64759, 27199, 232538}
DEFAULT_BANNED_TERMS = ("crash", "accident", "wreck", "smashed", "collision", "cartoon", "3d", "neon")

DEFAULT_CATEGORIES = {
    "courthouse": {
        "video_queries": ["courthouse building", "courtroom gavel"],
        "photo_queries": ["courthouse building"],
    },
    "neighborhood": {
        "video_queries": ["suburban street houses", "residential house dusk"],
        "photo_queries": ["suburban street houses"],
    },
    "police_clean": {
        "video_queries": ["police lights night", "police patrol car"],
        "photo_queries": ["police patrol car"],
    },
    "legal_files": {
        "video_queries": ["legal document signing", "case files folder"],
        "photo_queries": ["law books desk"],
    },
}


def api_get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "InHerNamePipeline/2.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_file(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 10_000:
        return
    req = urllib.request.Request(url, headers={"User-Agent": "InHerNamePipeline/2.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        dest.write_bytes(resp.read())


def is_clean_hit(hit: dict, banned_ids: set[int], banned_terms: tuple[str, ...]) -> bool:
    hid = int(hit.get("id", 0))
    if hid in banned_ids:
        return False
    tags = str(hit.get("tags", "")).lower()
    return not any(term in tags for term in banned_terms)


def load_query_config(args: argparse.Namespace) -> tuple[dict, set[int], tuple[str, ...]]:
    banned_ids = set(DEFAULT_BANNED_IDS) | {int(x) for x in (args.ban_id or [])}
    banned_terms = set(DEFAULT_BANNED_TERMS) | {t.lower() for t in (args.ban_term or [])}

    if args.queries_json:
        cfg_data = json.loads(Path(args.queries_json).expanduser().read_text(encoding="utf-8"))
        banned_ids |= {int(x) for x in cfg_data.get("banned_ids", [])}
        banned_terms |= {str(t).lower() for t in cfg_data.get("banned_terms", [])}
        categories = cfg_data.get("categories", {})
        if categories:
            return categories, banned_ids, tuple(banned_terms)

    if args.category:
        categories = {}
        for item in args.category:
            if ":" not in item:
                raise ValueError(f"Invalid --category '{item}'. Expected 'name:query1|query2'.")
            cat, qstr = item.split(":", 1)
            queries = [q.strip() for q in qstr.split("|") if q.strip()]
            categories[cat.strip()] = {"video_queries": queries, "photo_queries": queries}
        return categories, banned_ids, tuple(banned_terms)

    return DEFAULT_CATEGORIES, banned_ids, tuple(banned_terms)


def make_vetting_sheet(out_dir: Path, manifest: dict) -> Path | None:
    tmp_dir = out_dir / "_thumbs"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    items: list[tuple[Path, str]] = []

    for v in manifest.get("videos", []):
        vpath = out_dir / v["file"]
        tpath = tmp_dir / f"{vpath.stem}.png"
        if vpath.exists():
            dur = float(v.get("duration") or 4.0)
            ss = min(max(0.5, dur * 0.35), max(0.5, dur - 0.5))
            subprocess.run(
                ["ffmpeg", "-y", "-ss", f"{ss:.2f}", "-i", str(vpath), "-frames:v", "1", str(tpath), "-loglevel", "error"],
                check=False,
            )
            if tpath.exists():
                items.append((tpath, f"[V] {v['file']}"))

    for p in manifest.get("photos", []):
        ppath = out_dir / p["file"]
        if ppath.exists():
            items.append((ppath, f"[P] {p['file']}"))

    return build_contact_sheet(items, out_dir / "broll_vetting_sheet.png", cols=4)


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch clean horizontal HD B-roll from Pixabay.")
    parser.add_argument("--queries-json", default=None, help="JSON config with categories, banned_ids, banned_terms")
    parser.add_argument("--category", action="append", help="Repeatable 'name:query1|query2'")
    parser.add_argument("--out", required=True, help="Output directory for downloaded assets")
    parser.add_argument("--videos-per-cat", type=int, default=2)
    parser.add_argument("--photos-per-cat", type=int, default=1)
    parser.add_argument("--ban-id", action="append", type=int, help="Repeatable Pixabay asset ID to skip")
    parser.add_argument("--ban-term", action="append", help="Repeatable tag keyword to skip")
    parser.add_argument("--env", default=None, help="Optional path to .env file")
    parser.add_argument("--contact-sheet", action="store_true", help="Generate broll_vetting_sheet.png")
    args = parser.parse_args()

    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    load_workspace_env(args.env, out_dir)
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("PIXABAY_API_KEY missing from environment or .env")

    categories, banned_ids, banned_terms = load_query_config(args)
    manifest: dict[str, list[dict]] = {"videos": [], "photos": []}
    seen_video_ids: set[int] = set()
    seen_photo_ids: set[int] = set()

    for cat, cfg in categories.items():
        v_count = 0
        for q in cfg.get("video_queries", []):
            if v_count >= args.videos_per_cat:
                break
            url = (
                "https://pixabay.com/api/videos/?"
                + urllib.parse.urlencode({"key": api_key, "q": q, "per_page": 10, "orientation": "horizontal"})
            )
            data = api_get(url)
            for hit in data.get("hits", []):
                if v_count >= args.videos_per_cat:
                    break
                hid = int(hit["id"])
                if hid in seen_video_ids or not is_clean_hit(hit, banned_ids, banned_terms):
                    continue
                vids = hit.get("videos", {})
                chosen = vids.get("medium") or vids.get("large") or vids.get("small")
                if not chosen or not chosen.get("url"):
                    continue
                w, h = int(chosen.get("width", 0)), int(chosen.get("height", 0))
                if w < 1280 or w <= h:
                    continue
                fname = f"{cat}_v_{hid}.mp4"
                download_file(chosen["url"], out_dir / fname)
                seen_video_ids.add(hid)
                v_count += 1
                manifest["videos"].append({
                    "category": cat,
                    "query": q,
                    "id": hid,
                    "file": fname,
                    "width": w,
                    "height": h,
                    "duration": hit.get("duration"),
                    "tags": hit.get("tags", ""),
                })
                print(f"[VIDEO] {cat}: {fname} ({w}x{h})")
            time.sleep(0.2)

        p_count = 0
        for q in cfg.get("photo_queries", []):
            if p_count >= args.photos_per_cat:
                break
            url = (
                "https://pixabay.com/api/?"
                + urllib.parse.urlencode({
                    "key": api_key,
                    "q": q,
                    "image_type": "photo",
                    "orientation": "horizontal",
                    "min_width": 1920,
                    "per_page": 10,
                })
            )
            data = api_get(url)
            for hit in data.get("hits", []):
                if p_count >= args.photos_per_cat:
                    break
                hid = int(hit["id"])
                if hid in seen_photo_ids or not is_clean_hit(hit, banned_ids, banned_terms):
                    continue
                iw, ih = int(hit.get("imageWidth", 0)), int(hit.get("imageHeight", 0))
                if iw < 1600 or iw <= ih:
                    continue
                img_url = hit.get("largeImageURL") or hit.get("fullHDURL")
                if not img_url:
                    continue
                fname = f"{cat}_p_{hid}.jpg"
                download_file(img_url, out_dir / fname)
                seen_photo_ids.add(hid)
                p_count += 1
                manifest["photos"].append({
                    "category": cat,
                    "query": q,
                    "id": hid,
                    "file": fname,
                    "width": iw,
                    "height": ih,
                    "tags": hit.get("tags", ""),
                })
                print(f"[PHOTO] {cat}: {fname} ({iw}x{ih})")
            time.sleep(0.2)

    (out_dir / "pixabay_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Downloaded {len(manifest['videos'])} videos, {len(manifest['photos'])} photos -> {out_dir}")

    if args.contact_sheet:
        cs = make_vetting_sheet(out_dir, manifest)
        if cs:
            print(f"VETTING SHEET: {cs}")


if __name__ == "__main__":
    main()
