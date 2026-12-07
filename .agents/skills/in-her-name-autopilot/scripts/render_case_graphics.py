"""Render 1920x1080 Archival Case-File graphics for In Her Name: Case Files."""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from _common import (
    AMBER,
    BUG_INK,
    DESK_BG,
    HAIRLINE,
    INK_FADED,
    INK_MUTED,
    INK_PRIMARY,
    PAPER_ALT,
    PAPER_BG,
    RUST,
    build_contact_sheet,
    load_font,
    resolve_path,
)

# 2x supersampled canvas -> 1920x1080 final
W, H = 3840, 2160
FINAL_W, FINAL_H = 1920, 1080


def add_grain(img: Image.Image, amplitude: int = 4, seed: int = 42) -> Image.Image:
    rng = random.Random(seed)
    tw, th = 480, 270
    speck = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    spx = speck.load()
    for y in range(th):
        for x in range(tw):
            v = rng.randint(-amplitude * 3, amplitude * 3)
            if v > 0:
                spx[x, y] = (255, 248, 232, min(22, v))
            elif v < 0:
                spx[x, y] = (15, 12, 10, min(22, -v))
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for y in range(0, H, th):
        for x in range(0, W, tw):
            overlay.paste(speck, (x, y))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def wrap_text(text: str, font: ImageFont.ImageFont, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        bb = font.getbbox(test)
        if bb[2] - bb[0] <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def make_dark_desk(file_code: str = "FILE // 001") -> Image.Image:
    canvas = Image.new("RGBA", (W, H), DESK_BG + (255,))
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse([W * 0.08, H * 0.04, W * 0.92, H * 0.96], fill=28)
    vig = vig.filter(ImageFilter.GaussianBlur(260))
    desk = Image.composite(Image.new("RGBA", (W, H), (44, 39, 32, 255)), canvas, vig)

    d = ImageDraw.Draw(desk)
    bug_font = load_font("mono_regular", 32)
    bb = bug_font.getbbox(file_code)
    d.text((W - 280 - (bb[2] - bb[0]), 94), file_code, font=bug_font, fill=BUG_INK + (210,))
    return desk


def base_desk_and_sheet(tab_label: str, file_code: str = "FILE // 001") -> tuple[Image.Image, dict]:
    desk = make_dark_desk(file_code)

    sx1, sy1, sx2, sy2 = 280, 250, W - 280, H - 170
    tab_h = 84
    tab_font = load_font("mono_bold", 34)
    tb = tab_font.getbbox(tab_label)
    tab_w = (tb[2] - tb[0]) + 140
    tx1, ty1 = sx1, sy1 - tab_h
    tx2 = tx1 + tab_w

    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.polygon([(tx1, sy1 + 10), (tx1 + 18, ty1), (tx2 - 36, ty1), (tx2, sy1 + 10)], fill=(0, 0, 0, 145))
    sd.rounded_rectangle([sx1 + 6, sy1 + 18, sx2 + 12, sy2 + 28], radius=12, fill=(0, 0, 0, 160))
    shadow = shadow.filter(ImageFilter.GaussianBlur(36))
    desk = Image.alpha_composite(desk, shadow)

    sheet = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(sheet)
    d.polygon([(tx1, sy1 + 8), (tx1 + 18, ty1), (tx2 - 36, ty1), (tx2, sy1 + 8)], fill=PAPER_BG + (255,))
    d.rounded_rectangle([sx1, sy1, sx2, sy2], radius=10, fill=PAPER_BG + (255,))
    d.line([(tx1 + 18, ty1), (tx2 - 36, ty1), (tx2, sy1)], fill=HAIRLINE + (255,), width=3)
    d.rounded_rectangle([sx1 + 42, sy1 + 42, sx2 - 42, sy2 - 42], radius=4, outline=HAIRLINE + (255,), width=2)
    d.text((tx1 + 56, ty1 + 24), tab_label, font=tab_font, fill=INK_MUTED + (255,))
    d.rectangle([tx1 + 26, ty1 + 6, tx2 - 44, ty1 + 12], fill=AMBER + (220,))

    return Image.alpha_composite(desk, sheet), {"x1": sx1 + 96, "y1": sy1 + 96, "x2": sx2 - 96, "y2": sy2 - 96}


def finalize(img: Image.Image, out_path: Path, seed: int) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    grained = add_grain(img.convert("RGB"), amplitude=4, seed=seed)
    final = grained.resize((FINAL_W, FINAL_H), Image.Resampling.LANCZOS)
    final.save(out_path, format="PNG")


def draw_rust_stamp(base: Image.Image, center: tuple[int, int], text: str, angle: float = -5.0, seed: int = 303) -> Image.Image:
    sw, sh = 780, 210
    stamp = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp)
    sd.rounded_rectangle([8, 8, sw - 8, sh - 8], radius=14, outline=RUST + (235,), width=10)
    sd.rounded_rectangle([24, 24, sw - 24, sh - 24], radius=8, outline=RUST + (235,), width=4)
    f_stamp = load_font("stamp_bold", 78)
    tb = f_stamp.getbbox(text)
    sd.text(((sw - (tb[2] - tb[0])) // 2, (sh - (tb[3] - tb[1])) // 2 - 10), text, font=f_stamp, fill=RUST + (240,))

    rng = random.Random(seed)
    px = stamp.load()
    for y in range(sh):
        for x in range(sw):
            r, g, b, a = px[x, y]
            if a > 0 and rng.random() < 0.16:
                px[x, y] = (r, g, b, int(a * rng.uniform(0.35, 0.75)))

    rot = stamp.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    overlay.paste(rot, (center[0] - rot.width // 2, center[1] - rot.height // 2), rot)
    return Image.alpha_composite(base, overlay)


def render_title_card(spec: dict, out_path: Path, file_code: str, base_dirs: list[Path]) -> None:
    img, box = base_desk_and_sheet(spec.get("tab", "FILE NO. 001 // CASE DOSSIER"), file_code)
    d = ImageDraw.Draw(img)
    x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]

    f_meta = load_font("mono_bold", 34)
    f_kicker = load_font("mono_regular", 34)
    f_title = load_font("serif_bold", 148)
    f_deck = load_font("serif_italic", 60)
    f_foot = load_font("mono_regular", 30)

    d.text((x1, y1 + 12), spec.get("meta_left", ""), font=f_meta, fill=INK_MUTED + (255,))
    mr = spec.get("meta_right", "")
    rb = f_meta.getbbox(mr)
    d.text((x2 - (rb[2] - rb[0]), y1 + 12), mr, font=f_meta, fill=AMBER + (255,))
    d.line([(x1, y1 + 80), (x2, y1 + 80)], fill=HAIRLINE + (255,), width=3)

    for ly in range(y1 + 180, y2 - 140, 110):
        d.line([(x1, ly), (x2, ly)], fill=(224, 216, 200, 140), width=2)

    d.text((x1, y1 + 210), spec.get("kicker", ""), font=f_kicker, fill=INK_MUTED + (255,))
    title_lines = spec.get("title_lines") or wrap_text(spec.get("title", ""), f_title, x2 - x1 - 40)
    ty = y1 + 290
    for ln in title_lines:
        d.text((x1, ty), ln, font=f_title, fill=INK_PRIMARY + (255,))
        ty += 176

    d.rectangle([x1, ty + 32, x1 + 380, ty + 42], fill=AMBER + (255,))
    dy = ty + 96
    for ln in wrap_text(spec.get("deck", ""), f_deck, x2 - x1 - 120):
        d.text((x1, dy), ln, font=f_deck, fill=INK_MUTED + (255,))
        dy += 84

    d.line([(x1, y2 - 105), (x2, y2 - 105)], fill=HAIRLINE + (255,), width=3)
    d.text((x1, y2 - 64), spec.get("footer_left", "PUBLIC COURT RECORDS  ·  911 DISPATCH  ·  OFFICIAL ARCHIVES"), font=f_foot, fill=INK_MUTED + (255,))
    fr = spec.get("footer_right", "")
    rtb = f_meta.getbbox(fr)
    d.text((x2 - (rtb[2] - rtb[0]), y2 - 68), fr, font=f_meta, fill=INK_PRIMARY + (255,))
    finalize(img, out_path, seed=int(spec.get("seed", 101)))


def render_quote_card(spec: dict, out_path: Path, file_code: str, base_dirs: list[Path]) -> None:
    img, box = base_desk_and_sheet(spec.get("tab", "EXHIBIT B // COURT TRANSCRIPT"), file_code)
    d = ImageDraw.Draw(img)
    x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]

    f_meta = load_font("mono_bold", 34)
    f_mark = load_font("serif_bold", 240)
    f_ctx = load_font("mono_regular", 36)
    f_quote = load_font("serif_italic", 90)
    f_attr = load_font("mono_bold", 36)
    f_sub = load_font("mono_regular", 32)

    d.text((x1, y1 + 12), spec.get("header_left", ""), font=f_meta, fill=INK_MUTED + (255,))
    hr = spec.get("header_right", "")
    rtb = f_meta.getbbox(hr)
    d.text((x2 - (rtb[2] - rtb[0]), y1 + 12), hr, font=f_meta, fill=AMBER + (255,))
    d.line([(x1, y1 + 80), (x2, y1 + 80)], fill=HAIRLINE + (255,), width=3)

    for ly in range(y1 + 190, y2 - 220, 120):
        d.line([(x1, ly), (x2, ly)], fill=(224, 216, 200, 170), width=2)

    qx = x1 + 140
    qy = y1 + 160
    for ctx_ln in spec.get("context_before", []):
        d.text((qx, qy), ctx_ln, font=f_ctx, fill=INK_FADED + (255,))
        qy += 58
    if spec.get("context_before"):
        qy += 28

    d.text((x1 - 12, qy - 110), "\u201c", font=f_mark, fill=AMBER + (180,))
    quote_lines = spec.get("quote_lines") or wrap_text(spec.get("quote", ""), f_quote, x2 - qx - 40)
    highlight_idxs = set(spec.get("highlight_lines", []))

    hl_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl_layer)
    line_step = 126
    for idx, ln in enumerate(quote_lines):
        if idx in highlight_idxs:
            bb = f_quote.getbbox(ln)
            ly = qy + idx * line_step
            hd.rectangle([qx - 14, ly + 8, qx + (bb[2] - bb[0]) + 20, ly + 112], fill=AMBER + (78,))
    img = Image.alpha_composite(img, hl_layer)
    d = ImageDraw.Draw(img)

    for idx, ln in enumerate(quote_lines):
        d.text((qx, qy + idx * line_step), ln, font=f_quote, fill=INK_PRIMARY + (255,))

    block_end = qy + len(quote_lines) * line_step
    d.rectangle([x1 + 92, qy + 8, x1 + 102, max(qy + 60, block_end - 18)], fill=AMBER + (255,))

    ay = block_end + 36
    for ctx_ln in spec.get("context_after", []):
        d.text((qx, ay), ctx_ln, font=f_ctx, fill=INK_FADED + (255,))
        ay += 58

    d.line([(x1, y2 - 210), (x2, y2 - 210)], fill=HAIRLINE + (255,), width=3)
    d.text((x1, y2 - 160), spec.get("attribution", ""), font=f_attr, fill=INK_PRIMARY + (255,))
    d.text((x1, y2 - 102), spec.get("citation", ""), font=f_sub, fill=INK_MUTED + (255,))
    finalize(img, out_path, seed=int(spec.get("seed", 202)))


def render_charged_with_card(spec: dict, out_path: Path, file_code: str, base_dirs: list[Path]) -> None:
    img, box = base_desk_and_sheet(spec.get("tab", "DOCKET // CRIMINAL CHARGES"), file_code)
    d = ImageDraw.Draw(img)
    x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]

    f_meta = load_font("mono_bold", 34)
    f_sub = load_font("mono_regular", 32)
    f_name = load_font("serif_bold", 76)
    f_num = load_font("mono_bold", 48)
    f_charge = load_font("serif_bold", 60)

    d.text((x1, y1 + 10), spec.get("court", ""), font=f_meta, fill=INK_MUTED + (255,))
    d.text((x1, y1 + 78), spec.get("defendant", ""), font=f_name, fill=INK_PRIMARY + (255,))
    d.text((x1, y1 + 178), spec.get("docket_line", ""), font=f_sub, fill=INK_MUTED + (255,))
    d.line([(x1, y1 + 246), (x2, y1 + 246)], fill=HAIRLINE + (255,), width=4)

    img = draw_rust_stamp(img, (x2 - 420, y1 + 126), spec.get("stamp", "CHARGED WITH"), angle=-5.0, seed=int(spec.get("seed", 303)))
    d = ImageDraw.Draw(img)

    charges = spec.get("charges", [])
    cy = y1 + 310
    for idx, ch in enumerate(charges):
        d.rectangle([x1, cy + 8, x1 + 10, cy + 166], fill=AMBER + (255,))
        d.text((x1 + 42, cy + 4), ch.get("count", f"COUNT {idx + 1:02d}"), font=f_num, fill=RUST + (255,))
        d.text((x1 + 360, cy), ch.get("title", ""), font=f_charge, fill=INK_PRIMARY + (255,))
        d.text((x1 + 360, cy + 92), ch.get("statute", ""), font=f_sub, fill=INK_MUTED + (255,))
        if idx < len(charges) - 1:
            d.line([(x1, cy + 206), (x2, cy + 206)], fill=HAIRLINE + (255,), width=2)
        cy += 248

    d.line([(x1, y2 - 110), (x2, y2 - 110)], fill=HAIRLINE + (255,), width=3)
    d.text((x1, y2 - 64), spec.get("footer", "ALL DEFENDANTS ARE PRESUMED INNOCENT UNTIL PROVEN GUILTY IN A COURT OF LAW"), font=f_sub, fill=INK_MUTED + (255,))
    finalize(img, out_path, seed=int(spec.get("seed", 303)))


def render_transcript_sheet(spec: dict, out_path: Path, file_code: str, base_dirs: list[Path]) -> None:
    """911 / courtroom audio transcript page replacing equalizer bars."""
    img, box = base_desk_and_sheet(spec.get("tab", "EXHIBIT A // 911 DISPATCH LOG"), file_code)
    d = ImageDraw.Draw(img)
    x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]

    f_meta = load_font("mono_bold", 34)
    f_time = load_font("mono_bold", 38)
    f_spk = load_font("mono_bold", 36)
    f_line = load_font("serif_regular", 50)
    f_sub = load_font("mono_regular", 30)

    d.text((x1, y1 + 12), spec.get("header_left", "VERBATIM AUDIO TRANSCRIPT"), font=f_meta, fill=INK_MUTED + (255,))
    hr = spec.get("header_right", "")
    rtb = f_meta.getbbox(hr)
    d.text((x2 - (rtb[2] - rtb[0]), y1 + 12), hr, font=f_meta, fill=AMBER + (255,))
    d.line([(x1, y1 + 80), (x2, y1 + 80)], fill=HAIRLINE + (255,), width=3)

    rows = spec.get("entries", [])
    ry = y1 + 140
    hl_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl_layer)

    row_positions = []
    for entry in rows:
        wrapped = wrap_text(entry.get("text", ""), f_line, x2 - (x1 + 520))
        row_h = max(84, len(wrapped) * 66 + 24)
        if entry.get("active"):
            hd.rectangle([x1 - 16, ry - 12, x2 + 16, ry + row_h - 6], fill=AMBER + (64,))
            hd.rectangle([x1 - 16, ry - 12, x1 - 4, ry + row_h - 6], fill=AMBER + (255,))
        row_positions.append((entry, wrapped, ry, row_h))
        ry += row_h + 36

    img = Image.alpha_composite(img, hl_layer)
    d = ImageDraw.Draw(img)

    for entry, wrapped, pos_y, row_h in row_positions:
        active = bool(entry.get("active"))
        t_col = INK_PRIMARY if active else INK_FADED
        s_col = AMBER if active else INK_FADED
        d.text((x1 + 16, pos_y + 8), entry.get("time", ""), font=f_time, fill=t_col + (255,))
        d.text((x1 + 210, pos_y + 10), entry.get("speaker", ""), font=f_spk, fill=s_col + (255,))
        ty = pos_y
        for wln in wrapped:
            d.text((x1 + 500, ty), wln, font=f_line, fill=t_col + (255,))
            ty += 66
        d.line([(x1, pos_y + row_h + 12), (x2, pos_y + row_h + 12)], fill=(224, 216, 200, 170), width=2)

    d.line([(x1, y2 - 105), (x2, y2 - 105)], fill=HAIRLINE + (255,), width=3)
    d.text((x1, y2 - 64), spec.get("footer", "AUDIO RECORD: PUBLIC DISPATCH ARCHIVE"), font=f_sub, fill=INK_MUTED + (255,))
    finalize(img, out_path, seed=int(spec.get("seed", 505)))


def tint_basemap(basemap_path: Path, map_w: int, map_h: int) -> Image.Image:
    raw = Image.open(basemap_path).convert("L")
    fitted = ImageOps.fit(raw, (map_w, map_h), method=Image.Resampling.LANCZOS)
    tinted = ImageOps.colorize(fitted, black="#3A352E", mid="#C8BEA9", white="#ECE5D8")
    return tinted.convert("RGBA")


def draw_dashed_line(d: ImageDraw.ImageDraw, pts: list[tuple[int, int]], color: tuple, width: int = 10, dash: int = 34, gap: int = 22) -> None:
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        if dist == 0:
            continue
        ux, uy = dx / dist, dy / dist
        pos = 0.0
        while pos < dist:
            end = min(pos + dash, dist)
            d.line([(x0 + ux * pos, y0 + uy * pos), (x0 + ux * end, y0 + uy * end)], fill=color, width=width)
            pos += dash + gap


def render_location_map(spec: dict, out_path: Path, file_code: str, base_dirs: list[Path]) -> None:
    img, box = base_desk_and_sheet(spec.get("tab", "EXHIBIT D // LOCATION MAP"), file_code)
    d = ImageDraw.Draw(img)
    x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]

    f_meta = load_font("mono_bold", 34)
    f_lbl = load_font("mono_bold", 28)
    f_road = load_font("mono_regular", 26)
    f_pin_title = load_font("serif_bold", 38)
    f_pin_sub = load_font("mono_regular", 28)

    d.text((x1, y1 + 10), spec.get("header_left", ""), font=f_meta, fill=INK_PRIMARY + (255,))
    hr = spec.get("header_right", "")
    rtb = f_meta.getbbox(hr)
    d.text((x2 - (rtb[2] - rtb[0]), y1 + 10), hr, font=f_meta, fill=INK_MUTED + (255,))

    mx1, my1, mx2, my2 = x1, y1 + 78, x2, y2 - 80
    map_w, map_h = mx2 - mx1, my2 - my1
    d.rectangle([mx1, my1, mx2, my2], fill=PAPER_ALT + (255,), outline=HAIRLINE + (255,), width=4)

    basemap_str = spec.get("basemap_path")
    basemap_file = resolve_path(basemap_str, base_dirs) if basemap_str else None
    if basemap_file and basemap_file.exists():
        mimg = tint_basemap(basemap_file, map_w, map_h)
        md = ImageDraw.Draw(mimg)
    else:
        mimg = Image.new("RGBA", (map_w, map_h), PAPER_ALT + (255,))
        md = ImageDraw.Draw(mimg)
        for r in range(240, 2600, 190):
            md.arc([-300 + r // 3, -400, 900 + r, 500 + r], start=10, end=155, fill=(211, 200, 179, 255), width=3)
        for gx in range(260, map_w, 420):
            md.line([(gx, 0), (gx, map_h)], fill=(214, 204, 185, 190), width=2)
        for gy in range(220, map_h, 320):
            md.line([(0, gy), (map_w, gy)], fill=(214, 204, 185, 190), width=2)

    pins = spec.get("pins", [])
    pts = [(int(p["x"] * map_w), int(p["y"] * map_h)) for p in pins]
    if len(pts) >= 2:
        draw_dashed_line(md, pts, AMBER + (245,), width=12, dash=36, gap=22)

    for p, (px, py) in zip(pins, pts):
        md.ellipse([px - 42, py - 42, px + 42, py + 42], fill=AMBER + (70,))
        md.ellipse([px - 28, py - 28, px + 28, py + 28], fill=INK_PRIMARY + (255,), outline=PAPER_BG + (255,), width=5)
        code = p.get("code", "A")
        cb = f_lbl.getbbox(code)
        md.text((px - (cb[2] - cb[0]) // 2, py - (cb[3] - cb[1]) // 2 - 4), code, font=f_lbl, fill=PAPER_BG + (255,))

        cx = int(p.get("box_x", min(0.68, p["x"] + 0.03)) * map_w)
        cy = int(p.get("box_y", max(0.05, p["y"] - 0.05)) * map_h)
        cw, ch = 760, 128
        md.rounded_rectangle([cx + 4, cy + 6, cx + cw + 4, cy + ch + 6], radius=8, fill=(22, 21, 19, 45))
        md.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=8, fill=PAPER_BG + (248,), outline=INK_MUTED + (255,), width=3)
        md.rectangle([cx, cy, cx + 12, cy + ch], fill=AMBER + (255,))
        md.text((cx + 34, cy + 20), p.get("title", ""), font=f_pin_title, fill=INK_PRIMARY + (255,))
        md.text((cx + 34, cy + 74), p.get("subtitle", ""), font=f_pin_sub, fill=INK_MUTED + (255,))

    crx, cry = map_w - 130, 130
    md.ellipse([crx - 62, cry - 62, crx + 62, cry + 62], fill=PAPER_BG + (235,), outline=INK_MUTED + (255,), width=3)
    md.polygon([(crx, cry - 44), (crx - 14, cry + 6), (crx, cry - 6), (crx + 14, cry + 6)], fill=RUST + (255,))
    nb = f_lbl.getbbox("N")
    md.text((crx - (nb[2] - nb[0]) // 2, cry + 12), "N", font=f_lbl, fill=INK_PRIMARY + (255,))

    sbx, sby = 64, map_h - 86
    md.rounded_rectangle([sbx - 20, sby - 20, sbx + 380, sby + 58], radius=6, fill=PAPER_BG + (230,), outline=HAIRLINE + (255,), width=2)
    md.line([(sbx, sby + 24), (sbx + 320, sby + 24)], fill=INK_PRIMARY + (255,), width=4)
    for tx in (sbx, sbx + 160, sbx + 320):
        md.line([(tx, sby + 12), (tx, sby + 36)], fill=INK_PRIMARY + (255,), width=4)
    md.text((sbx, sby - 12), "0", font=f_road, fill=INK_MUTED + (255,))
    md.text((sbx + 250, sby - 12), spec.get("scale_label", "2.0 MI"), font=f_road, fill=INK_MUTED + (255,))

    img.paste(mimg, (mx1, my1), mimg)
    d = ImageDraw.Draw(img)
    d.text((x1, y2 - 54), spec.get("footer", "SOURCE: PUBLIC RECORD & TIMELINE RECONSTRUCTION"), font=f_pin_sub, fill=INK_MUTED + (255,))
    finalize(img, out_path, seed=int(spec.get("seed", 404)))


def render_status_ledger(spec: dict, out_path: Path, file_code: str, base_dirs: list[Path]) -> None:
    """Restrained Closing Status Ledger card (replaces loud end screens)."""
    img, box = base_desk_and_sheet(spec.get("tab", "STATUS // CASE LEDGER"), file_code)
    d = ImageDraw.Draw(img)
    x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]

    f_meta = load_font("mono_bold", 34)
    f_title = load_font("serif_bold", 92)
    f_body = load_font("serif_italic", 48)
    f_lbl = load_font("mono_bold", 34)
    f_val = load_font("serif_regular", 44)
    f_sub = load_font("mono_regular", 28)

    d.text((x1, y1 + 12), spec.get("header", "IN HER NAME: CASE FILES  |  CLOSING RECORD"), font=f_meta, fill=INK_MUTED + (255,))
    d.line([(x1, y1 + 80), (x2, y1 + 80)], fill=HAIRLINE + (255,), width=3)

    d.text((x1, y1 + 140), spec.get("victim_name", ""), font=f_title, fill=INK_PRIMARY + (255,))
    d.rectangle([x1, y1 + 266, x1 + 320, y1 + 276], fill=AMBER + (255,))

    ry = y1 + 320
    for ln in wrap_text(spec.get("remembrance", ""), f_body, x2 - x1 - 80):
        d.text((x1, ry), ln, font=f_body, fill=INK_MUTED + (255,))
        ry += 66

    d.line([(x1, y1 + 560), (x2, y1 + 560)], fill=HAIRLINE + (255,), width=3)
    items = [
        ("LEGAL STATUS", spec.get("legal_status", "")),
        ("OFFICIAL TIP LINE", spec.get("tip_line", "Not applicable — case adjudicated.")),
        ("PUBLIC RECORDS & VOICE", spec.get("disclosure", "Built from public court records, 911 audio, and verified reporting. Narration uses disclosed AI voice synthesis.")),
    ]
    iy = y1 + 610
    for lbl, val in items:
        d.text((x1, iy), lbl, font=f_lbl, fill=AMBER + (255,))
        for vln in wrap_text(val, f_val, x2 - (x1 + 520)):
            d.text((x1 + 500, iy - 4), vln, font=f_val, fill=INK_PRIMARY + (255,))
            iy += 56
        iy += 36

    d.line([(x1, y2 - 105), (x2, y2 - 105)], fill=HAIRLINE + (255,), width=3)
    d.text((x1, y2 - 64), spec.get("footer", "ALL DEFENDANTS ARE PRESUMED INNOCENT UNTIL PROVEN GUILTY  ·  NO GRAPHIC IMAGERY USED"), font=f_sub, fill=INK_MUTED + (255,))
    finalize(img, out_path, seed=int(spec.get("seed", 606)))


def render_framed_photo(spec: dict, out_path: Path, file_code: str, base_dirs: list[Path]) -> None:
    desk = make_dark_desk(file_code)
    img_path = resolve_path(spec["image_path"], base_dirs)
    photo = Image.open(img_path).convert("RGBA")
    pw, ph = photo.size
    max_w = int(spec.get("max_w", 2300))
    max_h = int(spec.get("max_h", 1320))
    scale = min(max_w / pw, max_h / ph)
    nw, nh = max(1, int(round(pw * scale))), max(1, int(round(ph * scale)))
    photo = photo.resize((nw, nh), Image.Resampling.LANCZOS)

    mat = 24
    fw, fh = nw + mat * 2, nh + mat * 2
    fx = (W - fw) // 2
    fy = (H - fh) // 2 - 48

    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([fx + 10, fy + 20, fx + fw + 18, fy + fh + 30], radius=10, fill=(0, 0, 0, 175))
    shadow = shadow.filter(ImageFilter.GaussianBlur(38))
    desk = Image.alpha_composite(desk, shadow)

    d = ImageDraw.Draw(desk)
    d.rounded_rectangle([fx, fy, fx + fw, fy + fh], radius=6, fill=PAPER_BG + (255,), outline=HAIRLINE + (255,), width=3)
    desk.paste(photo, (fx + mat, fy + mat), photo)

    caption = spec.get("caption", "")
    if caption:
        f_cap = load_font("mono_regular", 32)
        cb = f_cap.getbbox(caption)
        d.text(((W - (cb[2] - cb[0])) // 2, fy + fh + 56), caption, font=f_cap, fill=INK_FADED + (235,))

    finalize(desk, out_path, seed=int(spec.get("seed", 701)))


def render_photo_pair(spec: dict, out_path: Path, file_code: str, base_dirs: list[Path]) -> None:
    desk = make_dark_desk(file_code)
    p1 = Image.open(resolve_path(spec["left_image"], base_dirs)).convert("RGBA")
    p2 = Image.open(resolve_path(spec["right_image"], base_dirs)).convert("RGBA")

    target_h = int(spec.get("target_h", 1180))
    p1s = p1.resize((max(1, int(round(p1.width * (target_h / p1.height)))), target_h), Image.Resampling.LANCZOS)
    p2s = p2.resize((max(1, int(round(p2.width * (target_h / p2.height)))), target_h), Image.Resampling.LANCZOS)

    mat, gap = 22, 120
    # Clamp widths so wide pairs stay within canvas margins
    max_total = W - 360
    raw_total = p1s.width + p2s.width + mat * 4 + gap
    if raw_total > max_total:
        shrink = (max_total - mat * 4 - gap) / max(1, (p1s.width + p2s.width))
        nh = max(200, int(round(target_h * shrink)))
        p1s = p1.resize((max(1, int(round(p1.width * (nh / p1.height)))), nh), Image.Resampling.LANCZOS)
        p2s = p2.resize((max(1, int(round(p2.width * (nh / p2.height)))), nh), Image.Resampling.LANCZOS)
        target_h = nh

    f1w, f2w = p1s.width + mat * 2, p2s.width + mat * 2
    fh = target_h + mat * 2
    total_w = f1w + gap + f2w
    start_x = (W - total_w) // 2
    fy = (H - fh) // 2 - 54
    rx = start_x + f1w + gap

    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([start_x + 10, fy + 20, start_x + f1w + 16, fy + fh + 28], radius=8, fill=(0, 0, 0, 175))
    sd.rounded_rectangle([rx + 10, fy + 20, rx + f2w + 16, fy + fh + 28], radius=8, fill=(0, 0, 0, 175))
    shadow = shadow.filter(ImageFilter.GaussianBlur(36))
    desk = Image.alpha_composite(desk, shadow)

    d = ImageDraw.Draw(desk)
    d.rounded_rectangle([start_x, fy, start_x + f1w, fy + fh], radius=6, fill=PAPER_BG + (255,))
    desk.paste(p1s, (start_x + mat, fy + mat), p1s)
    d.rounded_rectangle([rx, fy, rx + f2w, fy + fh], radius=6, fill=PAPER_BG + (255,))
    desk.paste(p2s, (rx + mat, fy + mat), p2s)

    f_lbl = load_font("mono_bold", 30)
    f_cap = load_font("mono_regular", 30)
    if spec.get("left_label"):
        d.text((start_x, fy + fh + 38), spec["left_label"], font=f_lbl, fill=PAPER_BG + (240,))
    if spec.get("right_label"):
        d.text((rx, fy + fh + 38), spec["right_label"], font=f_lbl, fill=PAPER_BG + (240,))

    cap = spec.get("caption", "")
    if cap:
        cb = f_cap.getbbox(cap)
        d.text(((W - (cb[2] - cb[0])) // 2, fy + fh + 106), cap, font=f_cap, fill=INK_FADED + (225,))

    finalize(desk, out_path, seed=int(spec.get("seed", 708)))


def render_split_comparison(spec: dict, out_path: Path, file_code: str, base_dirs: list[Path]) -> None:
    img, box = base_desk_and_sheet(spec.get("tab", "EXHIBIT // RECORD COMPARISON"), file_code)
    d = ImageDraw.Draw(img)
    x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]

    f_meta = load_font("mono_bold", 34)
    f_kicker = load_font("mono_bold", 36)
    f_big = load_font("serif_bold", 88)
    f_body = load_font("serif_regular", 46)
    f_sub = load_font("mono_regular", 30)

    d.text((x1, y1 + 12), spec.get("header_left", ""), font=f_meta, fill=INK_MUTED + (255,))
    hr = spec.get("header_right", "")
    rb = f_meta.getbbox(hr)
    d.text((x2 - (rb[2] - rb[0]), y1 + 12), hr, font=f_meta, fill=AMBER + (255,))
    d.line([(x1, y1 + 80), (x2, y1 + 80)], fill=HAIRLINE + (255,), width=3)

    mid_x = (x1 + x2) // 2
    d.line([(mid_x, y1 + 120), (mid_x, y2 - 140)], fill=HAIRLINE + (255,), width=4)

    left = spec.get("left", {})
    right = spec.get("right", {})

    for side, col_x, col_w, is_right in (
        (left, x1 + 20, mid_x - (x1 + 20) - 60, False),
        (right, mid_x + 70, x2 - (mid_x + 70) - 20, True),
    ):
        amber_hi = bool(side.get("amber_highlight", is_right))
        d.text((col_x, y1 + 160), side.get("kicker", ""), font=f_kicker, fill=(AMBER if amber_hi else INK_MUTED) + (255,))
        h_lines = side.get("headline_lines") or wrap_text(side.get("headline", ""), f_big, col_w - 60)
        box_h = max(140, len(h_lines) * 120 + 48)
        if amber_hi:
            hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(hl).rectangle([col_x - 12, y1 + 230, col_x + col_w, y1 + 230 + box_h], fill=AMBER + (76,))
            img = Image.alpha_composite(img, hl)
            d = ImageDraw.Draw(img)
            d.rectangle([col_x - 12, y1 + 230, col_x, y1 + 230 + box_h], fill=AMBER + (255,))
        else:
            d.rectangle([col_x, y1 + 230, col_x + col_w, y1 + 230 + box_h], fill=PAPER_ALT + (255,), outline=HAIRLINE + (255,), width=3)

        hy = y1 + 252
        for hl_txt in h_lines:
            d.text((col_x + 28, hy), hl_txt, font=f_big, fill=INK_PRIMARY + (255,))
            hy += 118

        bar_y = y1 + 230 + box_h + 44
        d.rectangle([col_x, bar_y, col_x + 240, bar_y + 8], fill=(AMBER if amber_hi else INK_MUTED) + (255,))
        by = bar_y + 48
        for ln in wrap_text(side.get("body", ""), f_body, col_w):
            d.text((col_x, by), ln, font=f_body, fill=(INK_PRIMARY if amber_hi else INK_MUTED) + (255,))
            by += 66

    d.line([(x1, y2 - 105), (x2, y2 - 105)], fill=HAIRLINE + (255,), width=3)
    d.text((x1, y2 - 64), spec.get("footer", ""), font=f_sub, fill=INK_MUTED + (255,))
    finalize(img, out_path, seed=int(spec.get("seed", 709)))


def render_flash_stamp(spec: dict, out_path: Path, file_code: str, base_dirs: list[Path]) -> None:
    desk = make_dark_desk(file_code)
    bw, bh = 2560, 620
    bx1 = (W - bw) // 2
    by1 = (H - bh) // 2

    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([bx1 + 12, by1 + 20, bx1 + bw + 18, by1 + bh + 30], radius=12, fill=(0, 0, 0, 185))
    shadow = shadow.filter(ImageFilter.GaussianBlur(40))
    desk = Image.alpha_composite(desk, shadow)

    amber_accent = bool(spec.get("amber_accent", True))
    d = ImageDraw.Draw(desk)
    d.rounded_rectangle([bx1, by1, bx1 + bw, by1 + bh], radius=10, fill=PAPER_BG + (255,), outline=HAIRLINE + (255,), width=4)
    d.rectangle([bx1, by1, bx1 + 24, by1 + bh], fill=(AMBER if amber_accent else INK_MUTED) + (255,))

    f_tag = load_font("mono_bold", 40)
    f_head = load_font("serif_bold", 120)
    f_sub = load_font("mono_regular", 36)

    d.text((bx1 + 96, by1 + 78), spec.get("tag", ""), font=f_tag, fill=(AMBER if amber_accent else INK_MUTED) + (255,))
    d.line([(bx1 + 96, by1 + 148), (bx1 + bw - 96, by1 + 148)], fill=HAIRLINE + (255,), width=3)
    d.text((bx1 + 96, by1 + 208), spec.get("headline", ""), font=f_head, fill=INK_PRIMARY + (255,))
    d.text((bx1 + 96, by1 + 448), spec.get("subline", ""), font=f_sub, fill=INK_MUTED + (255,))

    finalize(desk, out_path, seed=int(spec.get("seed", 801)))


def render_trigger_warning(spec: dict, out_path: Path, file_code: str, base_dirs: list[Path]) -> None:
    img, box = base_desk_and_sheet(spec.get("tab", "CONTENT ADVISORY // VIEWER DISCRETION"), file_code)
    d = ImageDraw.Draw(img)
    x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]

    f_meta = load_font("mono_bold", 34)
    f_head = load_font("serif_bold", 96)
    f_body = load_font("serif_italic", 58)
    f_skip = load_font("mono_bold", 56)
    f_sub = load_font("mono_regular", 32)

    d.text((x1, y1 + 12), spec.get("header_left", "VIEWER DISCRETION ADVISED"), font=f_meta, fill=INK_MUTED + (255,))
    skip_ts = spec.get("skip_timestamp", "")
    hr = spec.get("header_right", f"SKIP TO {skip_ts}" if skip_ts else "CONTENT NOTICE")
    rb = f_meta.getbbox(hr)
    d.text((x2 - (rb[2] - rb[0]), y1 + 12), hr, font=f_meta, fill=AMBER + (255,))
    d.line([(x1, y1 + 80), (x2, y1 + 80)], fill=HAIRLINE + (255,), width=3)

    d.text((x1, y1 + 165), spec.get("headline", "SENSITIVE ARCHIVAL MATERIAL AHEAD"), font=f_head, fill=INK_PRIMARY + (255,))
    d.rectangle([x1, y1 + 300, x1 + 360, y1 + 310], fill=AMBER + (255,))

    ny = y1 + 370
    for ln in wrap_text(spec.get("notice", ""), f_body, x2 - x1 - 60):
        d.text((x1, ny), ln, font=f_body, fill=INK_MUTED + (255,))
        ny += 80

    # Highlighted skip box
    box_y = max(ny + 50, y1 + 660)
    hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle([x1, box_y, x2, box_y + 210], radius=8, fill=AMBER + (64,))
    img = Image.alpha_composite(img, hl)
    d = ImageDraw.Draw(img)
    d.rectangle([x1, box_y, x1 + 18, box_y + 210], fill=AMBER + (255,))

    skip_line = spec.get("skip_instruction", f"To skip ahead past this section, jump to {skip_ts}." if skip_ts else "")
    d.text((x1 + 64, box_y + 42), f"SKIP TIMESTAMP  //  {skip_ts}" if skip_ts else "SKIP NOTICE", font=f_skip, fill=INK_PRIMARY + (255,))
    d.text((x1 + 64, box_y + 128), skip_line, font=f_sub, fill=INK_MUTED + (255,))

    d.line([(x1, y2 - 105), (x2, y2 - 105)], fill=HAIRLINE + (255,), width=3)
    d.text((x1, y2 - 64), spec.get("footer", "IN HER NAME: CASE FILES  ·  RESPECTFUL PUBLIC-RECORD REPORTING"), font=f_sub, fill=INK_MUTED + (255,))
    finalize(img, out_path, seed=int(spec.get("seed", 850)))


def render_corner_bug(spec: dict, out_path: Path, file_code: str, base_dirs: list[Path]) -> None:
    ov = Image.new("RGBA", (FINAL_W, FINAL_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    font = load_font("mono_bold", 18)
    label = spec.get("file_code", file_code)
    bb = font.getbbox(label)
    bw = bb[2] - bb[0]
    bh = bb[3] - bb[1]
    x = FINAL_W - 140 - bw
    y = 47
    d.rounded_rectangle([x - 12, y - 6, x + bw + 12, y + bh + 10], radius=4, fill=(22, 21, 19, 150))
    d.text((x, y), label, font=font, fill=(185, 177, 162, 225))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ov.save(out_path, format="PNG")


RENDERERS = {
    "title_card": render_title_card,
    "quote_card": render_quote_card,
    "charged_with_card": render_charged_with_card,
    "transcript_sheet": render_transcript_sheet,
    "location_map": render_location_map,
    "status_ledger": render_status_ledger,
    "framed_photo": render_framed_photo,
    "photo_pair": render_photo_pair,
    "split_comparison": render_split_comparison,
    "flash_stamp": render_flash_stamp,
    "trigger_warning": render_trigger_warning,
    "corner_bug": render_corner_bug,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Render 1920x1080 Archival Case-File graphics.")
    parser.add_argument("--spec", required=True, help="Path to episode graphics_spec.json")
    parser.add_argument("--out", required=True, help="Output directory for PNGs")
    parser.add_argument("--contact-sheet", default=None, help="Optional contact sheet PNG path (defaults to <out>/graphics_contact_sheet.png)")
    parser.add_argument("--no-contact-sheet", action="store_true", help="Skip generating graphics_contact_sheet.png")
    parser.add_argument("--emit-bug", action="store_true", help="Also emit overlay_corner_bug.png if not listed in cards")
    args = parser.parse_args()

    spec_path = Path(args.spec).expanduser().resolve()
    spec_data = json.loads(spec_path.read_text(encoding="utf-8"))
    out_dir = Path(args.out).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    file_code = spec_data.get("file_code", "FILE // 001")
    base_dirs = [spec_path.parent, spec_path.parent.parent, Path.cwd()]

    sheet_items: list[tuple[Path, str]] = []
    has_bug = False
    for item in spec_data.get("cards", []):
        kind = item["type"]
        renderer = RENDERERS.get(kind)
        if not renderer:
            raise ValueError(f"Unknown card type: {kind}")
        out_file = out_dir / item["filename"]
        renderer(item, out_file, file_code, base_dirs)
        print(f"RENDERED: {out_file}")
        if kind == "corner_bug":
            has_bug = True
        else:
            sheet_items.append((out_file, f"{item['filename']} ({kind})"))

    if args.emit_bug and not has_bug:
        bug_path = out_dir / "overlay_corner_bug.png"
        render_corner_bug({"file_code": file_code}, bug_path, file_code, base_dirs)
        print(f"RENDERED: {bug_path}")

    if not args.no_contact_sheet and sheet_items:
        cs_path = Path(args.contact_sheet).expanduser().resolve() if args.contact_sheet else (out_dir / "graphics_contact_sheet.png")
        build_contact_sheet(sheet_items, cs_path, cols=4)
        print(f"CONTACT SHEET: {cs_path}")


if __name__ == "__main__":
    main()
