"""Shared cross-platform utilities, fonts, colors, FFprobe, and contact-sheet helpers."""

from __future__ import annotations

import json
import os
import platform
import subprocess
from pathlib import Path
from typing import Iterable

from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

# SIGNATURE.md Locked Color Palette
DESK_BG = (22, 21, 19)          # #161513
PAPER_BG = (236, 229, 216)      # #ECE5D8
PAPER_ALT = (227, 218, 201)     # #E3DAC9
INK_PRIMARY = (29, 27, 24)      # #1D1B18
INK_MUTED = (90, 84, 75)        # #5A544B
INK_FADED = (154, 146, 132)     # #9A9284
HAIRLINE = (201, 191, 169)      # #C9BFA9
AMBER = (200, 138, 46)          # #C88A2E
RUST = (142, 59, 46)            # #8E3B2E (official stamps & thumbnail hook word only)
BUG_INK = (96, 89, 79)          # #60594F quiet desk corner bug

FONT_ROLES: dict[str, list[str]] = {
    "serif_bold": [
        "georgiab.ttf",
        "Georgia Bold.ttf",
        "LiberationSerif-Bold.ttf",
        "DejaVuSerif-Bold.ttf",
        "Times New Roman Bold.ttf",
        "timesbd.ttf",
    ],
    "serif_italic": [
        "georgiai.ttf",
        "Georgia Italic.ttf",
        "LiberationSerif-Italic.ttf",
        "DejaVuSerif-Italic.ttf",
        "Times New Roman Italic.ttf",
        "timesi.ttf",
    ],
    "serif_regular": [
        "georgia.ttf",
        "Georgia.ttf",
        "LiberationSerif-Regular.ttf",
        "DejaVuSerif.ttf",
        "Times New Roman.ttf",
        "times.ttf",
    ],
    "mono_bold": [
        "consolab.ttf",
        "Consolas Bold.ttf",
        "Menlo-Bold.ttf",
        "LiberationMono-Bold.ttf",
        "DejaVuSansMono-Bold.ttf",
        "courbd.ttf",
    ],
    "mono_regular": [
        "consola.ttf",
        "Consolas.ttf",
        "Menlo-Regular.ttf",
        "LiberationMono-Regular.ttf",
        "DejaVuSansMono.ttf",
        "cour.ttf",
    ],
    "stamp_bold": [
        "courbd.ttf",
        "Courier New Bold.ttf",
        "LiberationMono-Bold.ttf",
        "DejaVuSansMono-Bold.ttf",
        "consolab.ttf",
    ],
}

ALIAS_TO_ROLE: dict[str, str] = {
    "georgiab.ttf": "serif_bold",
    "georgiai.ttf": "serif_italic",
    "georgia.ttf": "serif_regular",
    "consolab.ttf": "mono_bold",
    "consola.ttf": "mono_regular",
    "courbd.ttf": "stamp_bold",
    "cour.ttf": "mono_regular",
}

_FONT_FILE_INDEX: dict[str, Path] | None = None
_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}


def _font_search_dirs() -> list[Path]:
    dirs: list[Path] = []
    sys_name = platform.system().lower()
    if sys_name == "windows":
        win_dir = Path(os.environ.get("WINDIR", r"C:\Windows"))
        dirs.append(win_dir / "Fonts")
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            dirs.append(Path(local_app) / "Microsoft" / "Windows" / "Fonts")
    elif sys_name == "darwin":
        dirs.extend([
            Path("/System/Library/Fonts/Supplemental"),
            Path("/System/Library/Fonts"),
            Path("/Library/Fonts"),
            Path.home() / "Library" / "Fonts",
        ])
    else:
        dirs.extend([
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
            Path.home() / ".local" / "share" / "fonts",
            Path.home() / ".fonts",
        ])
    return [d for d in dirs if d.exists()]


def _build_font_index() -> dict[str, Path]:
    index: dict[str, Path] = {}
    for root in _font_search_dirs():
        try:
            for p in root.rglob("*"):
                if p.is_file() and p.suffix.lower() in (".ttf", ".otf", ".ttc"):
                    key = p.name.lower()
                    index.setdefault(key, p)
        except OSError:
            continue
    return index


def load_font(name_or_role: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Resolve a font role or filename across Windows, macOS, and Linux with safe fallback."""
    cache_key = (name_or_role, size)
    if cache_key in _FONT_CACHE:
        return _FONT_CACHE[cache_key]

    global _FONT_FILE_INDEX
    if _FONT_FILE_INDEX is None:
        _FONT_FILE_INDEX = _build_font_index()

    role = ALIAS_TO_ROLE.get(name_or_role.lower(), name_or_role)
    candidates: list[str] = []
    if role in FONT_ROLES:
        candidates.extend(FONT_ROLES[role])
    if name_or_role not in candidates:
        candidates.append(name_or_role)

    for cand in candidates:
        # 1. Exact path if directly given
        direct = Path(cand)
        if direct.is_file():
            try:
                f = ImageFont.truetype(str(direct), size)
                _FONT_CACHE[cache_key] = f
                return f
            except OSError:
                pass
        # 2. Indexed OS font filename match
        hit = _FONT_FILE_INDEX.get(cand.lower())
        if hit and hit.is_file():
            try:
                f = ImageFont.truetype(str(hit), size)
                _FONT_CACHE[cache_key] = f
                return f
            except OSError:
                pass
        # 3. Direct Pillow lookup by name (handles fontconfig on Linux/macOS)
        try:
            f = ImageFont.truetype(cand, size)
            _FONT_CACHE[cache_key] = f
            return f
        except OSError:
            continue

    # Final fallback: Pillow default font
    try:
        f = ImageFont.load_default(size=size)
    except TypeError:
        f = ImageFont.load_default()
    _FONT_CACHE[cache_key] = f
    return f


def load_workspace_env(env_path: str | Path | None = None, start_dir: str | Path | None = None) -> Path | None:
    """Load .env from an explicit path or by walking upward from start_dir/cwd without logging secrets."""
    if env_path:
        p = Path(env_path).expanduser().resolve()
        if p.is_file():
            load_dotenv(p, override=False)
            return p
        return None

    anchor = Path(start_dir).expanduser().resolve() if start_dir else Path.cwd().resolve()
    if anchor.is_file():
        anchor = anchor.parent
    for parent in [anchor, *anchor.parents]:
        candidate = parent / ".env"
        if candidate.is_file():
            load_dotenv(candidate, override=False)
            return candidate
    return None


def resolve_path(raw: str | Path, base_dirs: Iterable[Path]) -> Path:
    """Resolve a potentially relative path against candidate base directories."""
    p = Path(raw)
    if p.is_absolute():
        return p
    for base in base_dirs:
        cand = (base / p).resolve()
        if cand.exists():
            return cand
    bases = list(base_dirs)
    return (bases[0] / p).resolve() if bases else p.resolve()


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def probe_media(path: Path) -> dict:
    raw = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        text=True,
    )
    return json.loads(raw)


def fmt_mmss(sec: float) -> str:
    s = max(0, int(round(sec)))
    m, r = divmod(s, 60)
    return f"{m:02d}:{r:02d}"


def fmt_srt_time(sec: float) -> str:
    ms_total = max(0, int(round(sec * 1000)))
    h, rem = divmod(ms_total, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_contact_sheet(
    items: list[tuple[Path, str]],
    out_path: Path,
    cols: int = 4,
    thumb_size: tuple[int, int] = (640, 360),
) -> Path | None:
    """Create a labeled Charcoal-Espresso contact sheet PNG for visual QA."""
    if not items:
        return None
    tw, th = thumb_size
    cols = max(1, min(cols, len(items)))
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th), DESK_BG)
    font = load_font("mono_bold", max(14, th // 20))

    for idx, (img_path, label) in enumerate(items):
        if not img_path.exists():
            continue
        im = Image.open(img_path).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        d = ImageDraw.Draw(im)
        bar_h = max(28, th // 11)
        d.rectangle([0, 0, tw, bar_h], fill=DESK_BG)
        d.rectangle([0, 0, 6, bar_h], fill=AMBER)
        d.text((14, max(4, (bar_h - 18) // 2)), label[:62], font=font, fill=PAPER_BG)
        col = idx % cols
        row = idx // cols
        sheet.paste(im, (col * tw, row * th))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="PNG")
    return out_path
