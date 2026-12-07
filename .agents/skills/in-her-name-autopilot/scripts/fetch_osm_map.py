"""Fetch and stitch real CartoDB / OpenStreetMap tiles into a 1920x1080 basemap with normalized pin coordinates."""

from __future__ import annotations

import argparse
import json
import math
import time
import urllib.request
from pathlib import Path

from PIL import Image

PROVIDERS = [
    "https://a.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png",
    "https://b.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png",
    "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
]
HEADERS = {"User-Agent": "InHerNameCaseFiles/2.0 (Documentary Map Fetcher)"}


def deg2tile(lat_deg: float, lon_deg: float, zoom: int) -> tuple[float, float]:
    lat_rad = math.radians(lat_deg)
    n = 2.0 ** zoom
    xtile = (lon_deg + 180.0) / 360.0 * n
    ytile = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return xtile, ytile


def parse_pins(args: argparse.Namespace) -> list[dict]:
    pins: list[dict] = []
    if args.pins_json:
        raw = json.loads(Path(args.pins_json).expanduser().read_text(encoding="utf-8"))
        for p in raw:
            pins.append({"label": str(p.get("label") or p.get("title") or p.get("code") or "Pin"), "lat": float(p["lat"]), "lon": float(p["lon"])})
    for spec in args.pins or []:
        if ":" not in spec or "," not in spec:
            raise ValueError(f"Invalid --pins entry '{spec}'. Expected 'Label:lat,lon'.")
        label, coords = spec.rsplit(":", 1)
        lat_s, lon_s = coords.split(",", 1)
        pins.append({"label": label.strip(), "lat": float(lat_s), "lon": float(lon_s)})
    if not pins:
        raise ValueError("Provide at least one pin via --pins or --pins-json.")
    return pins


def choose_zoom(pins: list[dict], padding_tiles: int) -> int:
    for z in range(14, 7, -1):
        pts = [deg2tile(p["lat"], p["lon"], z) for p in pins]
        xs = [pt[0] for pt in pts]
        ys = [pt[1] for pt in pts]
        tx_span = math.floor(max(xs)) - math.floor(min(xs)) + 1 + 2 * padding_tiles
        ty_span = math.floor(max(ys)) - math.floor(min(ys)) + 1 + 2 * padding_tiles
        if tx_span <= 8 and ty_span <= 5:
            return z
    return 10


def main() -> None:
    parser = argparse.ArgumentParser(description="Download 1920x1080 OSM/CartoDB basemap and compute normalized pin coords.")
    parser.add_argument("--pins", nargs="*", help="Pin specs formatted as 'Label:lat,lon'")
    parser.add_argument("--pins-json", default=None, help="Optional JSON list of {label, lat, lon}")
    parser.add_argument("--out", required=True, help="Output PNG path")
    parser.add_argument("--zoom", default="auto", help="Tile zoom level (e.g. 11) or 'auto'")
    parser.add_argument("--padding-tiles", type=int, default=1, help="Tile margin around pin bounding box")
    parser.add_argument("--cache-dir", default=None, help="Tile cache directory (defaults to <out_dir>/tiles)")
    parser.add_argument("--coords-out", default=None, help="Optional JSON output path for normalized (x, y) coords")
    args = parser.parse_args()

    pins = parse_pins(args)
    zoom = choose_zoom(pins, args.padding_tiles) if str(args.zoom).lower() == "auto" else int(args.zoom)

    tile_pts = [deg2tile(p["lat"], p["lon"], zoom) for p in pins]
    txs = [pt[0] for pt in tile_pts]
    tys = [pt[1] for pt in tile_pts]

    min_col = int(math.floor(min(txs))) - args.padding_tiles
    max_col = int(math.floor(max(txs))) + args.padding_tiles
    min_row = int(math.floor(min(tys))) - args.padding_tiles
    max_row = int(math.floor(max(tys))) + args.padding_tiles

    # Guarantee enough width for 16:9 crop around height
    cols = list(range(min_col, max_col + 1))
    rows = list(range(min_row, max_row + 1))
    while len(cols) * 9 < len(rows) * 16:
        cols = [cols[0] - 1, *cols, cols[-1] + 1]

    out_path = Path(args.out).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tile_dir = Path(args.cache_dir).expanduser().resolve() if args.cache_dir else (out_path.parent / "tiles")
    tile_dir.mkdir(parents=True, exist_ok=True)

    n_tiles = 1 << zoom
    canvas = Image.new("RGB", (len(cols) * 256, len(rows) * 256))
    for ix, x in enumerate(cols):
        wx = x % n_tiles
        for iy, y in enumerate(rows):
            wy = max(0, min(n_tiles - 1, y))
            tpath = tile_dir / f"{zoom}_{wx}_{wy}.png"
            if not tpath.exists():
                last_err = None
                for tmpl in PROVIDERS:
                    url = tmpl.format(z=zoom, x=wx, y=wy)
                    try:
                        req = urllib.request.Request(url, headers=HEADERS)
                        with urllib.request.urlopen(req, timeout=15) as resp:
                            tpath.write_bytes(resp.read())
                        last_err = None
                        break
                    except Exception as exc:
                        last_err = exc
                if last_err is not None:
                    raise last_err
                time.sleep(0.05)
            tile_img = Image.open(tpath).convert("RGB")
            canvas.paste(tile_img, (ix * 256, iy * 256))

    mid_x = (sum(txs) / len(txs) - cols[0]) * 256.0
    mid_y = (sum(tys) / len(tys) - rows[0]) * 256.0

    crop_w = min(canvas.width, int(canvas.height * 16 / 9))
    crop_h = int(crop_w * 9 / 16)
    left = max(0, min(canvas.width - crop_w, int(round(mid_x - crop_w / 2.0))))
    top = max(0, min(canvas.height - crop_h, int(round(mid_y - crop_h / 2.0))))

    cropped = canvas.crop((left, top, left + crop_w, top + crop_h)).resize((1920, 1080), Image.Resampling.LANCZOS)
    cropped.save(out_path, format="PNG")

    normalized_pins = []
    for pin, (tx, ty) in zip(pins, tile_pts):
        px = (tx - cols[0]) * 256.0 - left
        py = (ty - rows[0]) * 256.0 - top
        nx = round(max(0.02, min(0.98, px / crop_w)), 4)
        ny = round(max(0.02, min(0.98, py / crop_h)), 4)
        normalized_pins.append({**pin, "x": nx, "y": ny})
        print(f"PIN '{pin['label']}': x={nx}, y={ny}")

    if args.coords_out:
        coords_path = Path(args.coords_out).expanduser().resolve()
        coords_path.parent.mkdir(parents=True, exist_ok=True)
        coords_path.write_text(json.dumps({"zoom": zoom, "basemap": str(out_path), "pins": normalized_pins}, indent=2), encoding="utf-8")

    print(f"SAVED BASEMAP (zoom={zoom}): {out_path}")


if __name__ == "__main__":
    main()
