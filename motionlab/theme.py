"""Palette, fonts and colour helpers.

Every scene reads its look from here, so restyling a whole channel means
editing one file. No LaTeX, no webfonts, no downloads.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from PIL import ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_ROOTS = [
    os.path.join(ROOT, "assets", "fonts"),
    "/usr/share/fonts",
    "/usr/local/share/fonts",
    os.path.expanduser("~/.fonts"),
    os.path.expanduser("~/.local/share/fonts"),
]

# Ordered preference per weight. First match on filename wins.
FAMILIES = {
    "regular": (
        "inter-regular.ttf", "dejavusans.ttf", "notosans-regular.ttf",
        "liberationsans-regular.ttf", "arial.ttf", "helveticaneue.ttf",
    ),
    "bold": (
        "inter-bold.ttf", "dejavusans-bold.ttf", "notosans-bold.ttf",
        "liberationsans-bold.ttf", "arialbd.ttf", "helveticaneue-bold.ttf",
    ),
    "italic": (
        "inter-italic.ttf", "dejavusans-oblique.ttf", "notosans-italic.ttf",
        "liberationsans-italic.ttf", "ariali.ttf",
    ),
    "hand": ("caveat.ttf", "comic.ttf", "seguiemj.ttf"),
}


@lru_cache(maxsize=1)
def _font_files() -> tuple[str, ...]:
    found = []
    for root in FONT_ROOTS:
        if not os.path.isdir(root):
            continue
        for dirpath, _dirs, names in os.walk(root):
            for name in names:
                if name.lower().endswith((".ttf", ".otf")):
                    found.append(os.path.join(dirpath, name))
    return tuple(found)


@lru_cache(maxsize=4)
def _resolve(weight: str) -> str | None:
    files = _font_files()
    by_name = {os.path.basename(f).lower(): f for f in files}
    for wanted in FAMILIES.get(weight, FAMILIES["regular"]):
        if wanted in by_name:
            return by_name[wanted]
    if weight in ("italic", "hand"):
        return _resolve("regular")
    hint = "bold" if weight == "bold" else "regular"
    for f in files:
        name = os.path.basename(f).lower()
        if "sans" in name and hint in name:
            return f
    for f in files:
        if "sans" in os.path.basename(f).lower():
            return f
    return files[0] if files else None


@lru_cache(maxsize=512)
def get_font(size: float, weight: str = "regular") -> ImageFont.FreeTypeFont:
    size = max(8, int(round(size)))
    path = _resolve(weight)
    if path:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


@lru_cache(maxsize=2048)
def rgb(color) -> tuple[int, int, int]:
    if isinstance(color, tuple):
        return tuple(int(c) for c in color[:3])
    value = color.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t: float) -> tuple[int, int, int]:
    """Blend two colours. t=0 is a, t=1 is b. Works in RGB, no gamma fuss."""
    t = max(0.0, min(1.0, t))
    ca, cb = rgb(a), rgb(b)
    return tuple(int(round(ca[i] + (cb[i] - ca[i]) * t)) for i in range(3))


@dataclass(frozen=True)
class Theme:
    name: str
    bg: str
    panel: str
    ink: str
    muted: str
    rule: str
    shadow: str
    accents: tuple[str, ...]

    def accent(self, i: int = 0) -> str:
        return self.accents[i % len(self.accents)]

    @property
    def accent_rgb(self) -> tuple[int, int, int]:
        return rgb(self.accents[0])


THEMES: dict[str, Theme] = {
    "paper": Theme(
        name="paper",
        bg="#F8F5ED",
        panel="#FFFDF8",
        ink="#202022",
        muted="#6E6C68",
        rule="#E0DBD0",
        shadow="#E5E0D5",
        accents=("#29527A", "#C0392B", "#2E7D5B", "#C08A2E", "#4C5FA8"),
    ),
    "ink": Theme(
        name="ink",
        bg="#14161A",
        panel="#1C1F25",
        ink="#F2F3F5",
        muted="#9AA0A6",
        rule="#2A2E36",
        shadow="#0E1013",
        accents=("#5B9BD5", "#E8705F", "#57C08A", "#E0B252", "#8E9BE8"),
    ),
    "b1": Theme(
        name="b1",
        bg="#FDFDFC",
        panel="#FDFDFC",
        ink="#101216",
        muted="#4C5560",
        rule="#DDE1E5",
        shadow="#E8EAEC",
        accents=("#2B4C7E", "#C04732", "#2E8B57", "#D9A327", "#4C5560"),
    ),
}


def get_theme(name: str | None) -> Theme:
    return THEMES.get((name or "paper").lower(), THEMES["paper"])
