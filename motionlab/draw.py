"""Small drawing toolkit: easing, wrapping, typewriter text, panels, figures.

Everything takes a Pillow ImageDraw and plain integers so it stays fast on a
weak CPU. No numpy, no browser, no GPU.
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw

from .theme import get_font, mix, rgb


# ---------------------------------------------------------------- easing

def clamp01(v: float) -> float:
    return 0.0 if v < 0 else (1.0 if v > 1 else v)


def smooth(v: float) -> float:
    v = clamp01(v)
    return v * v * (3 - 2 * v)


def ease_out(v: float) -> float:
    v = clamp01(v)
    return 1 - (1 - v) ** 3


def ease_in_out(v: float) -> float:
    v = clamp01(v)
    return 4 * v ** 3 if v < 0.5 else 1 - (-2 * v + 2) ** 3 / 2


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


# ----------------------------------------------------------------- text

def text_w(d: ImageDraw.ImageDraw, text: str, font) -> float:
    return d.textlength(text, font=font)


def wrap_text(d: ImageDraw.ImageDraw, text: str, font, max_width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if current and d.textlength(trial, font=font) > max_width:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def typewriter(text: str, progress: float) -> str:
    if progress >= 1:
        return text
    return text[: int(round(len(text) * clamp01(progress)))]


def truncate(d: ImageDraw.ImageDraw, text: str, font, max_width: float) -> str:
    if d.textlength(text, font=font) <= max_width:
        return text
    out = text
    while out and d.textlength(out + "…", font=font) > max_width:
        out = out[:-1]
    return out + "…"


def tracked_width(d: ImageDraw.ImageDraw, text: str, font, tracking: float) -> float:
    return sum(d.textlength(ch, font=font) for ch in text) + tracking * max(0, len(text) - 1)


def tracked(
    d: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    font,
    fill,
    tracking: float,
    center: bool = False,
) -> float:
    """Draw text with letter spacing. Returns the total width used."""
    widths = [d.textlength(ch, font=font) for ch in text]
    total = sum(widths) + tracking * max(0, len(text) - 1)
    x, y = xy
    if center:
        x -= total / 2
    for ch, w in zip(text, widths):
        d.text((x, y), ch, font=font, fill=fill)
        x += w + tracking
    return total


# ------------------------------------------------------------- surfaces

def panel(
    img: Image.Image,
    box: tuple[float, float, float, float],
    fill,
    outline,
    radius: float = 18,
    shadow=None,
    shadow_offset: tuple[float, float] = (7, 9),
) -> None:
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    if shadow is not None:
        sx, sy = (int(round(v)) for v in shadow_offset)
        d.rounded_rectangle(
            [x0 + sx, y0 + sy, x1 + sx, y1 + sy],
            radius=int(radius), fill=rgb(shadow),
        )
    d.rounded_rectangle([x0, y0, x1, y1], radius=int(radius),
                        fill=rgb(fill), outline=rgb(outline), width=2)


def dot_grid(d: ImageDraw.ImageDraw, w: int, h: int, spacing: int, color, radius: int = 1) -> None:
    radius = max(1, int(radius))
    for y in range(spacing, h, spacing):
        for x in range(spacing, w, spacing):
            d.ellipse([x - radius, y - radius, x + radius, y + radius], fill=color)


def rule(d: ImageDraw.ImageDraw, x0, y0, x1, y1, color, width: int = 2) -> None:
    d.line([(x0, y0), (x1, y1)], fill=color, width=max(1, int(width)))


def ring(d: ImageDraw.ImageDraw, box, width: int, color, progress: float) -> None:
    x0, y0, x1, y1 = box
    start = -90
    end = -90 + 360 * clamp01(progress)
    d.arc([x0, y0, x1, y1], start=start, end=end,
          fill=color, width=max(1, int(width)))


# --------------------------------------------------------------- figure

def stick_figure(
    d: ImageDraw.ImageDraw,
    theme,
    x: float,
    ground: float,
    scale: float,
    t: float,
    point: tuple[float, float] | None = None,
    head_only: bool = False,
) -> None:
    """Minimal stick figure that breathes and optionally points at a target."""
    ink = rgb(theme.ink)
    u = 1.22 * scale
    breathe = math.sin(t * 1.9) * 2.0 * scale
    hip = (x, ground - 150 * u + breathe * 0.3)
    neck = (x, hip[1] - 128 * u)
    head_r = 35 * u
    head = (x, neck[1] - head_r - 7 * u + breathe)

    width = max(2, round(7 * u))
    shoulder_l = (x - 18 * u, neck[1] + 4 * u)
    shoulder_r = (x + 18 * u, neck[1] + 4 * u)
    hip_l = (x - 12 * u, hip[1])
    hip_r = (x + 12 * u, hip[1])

    def limb(points):
        d.line(points, fill=ink, width=width, joint="curve")
        for p in points:
            d.ellipse([p[0] - width / 2, p[1] - width / 2,
                       p[0] + width / 2, p[1] + width / 2], fill=ink)

    def arm(shoulder, rest_deg, side, target=None):
        angle = rest_deg
        if target is not None:
            wanted = math.degrees(math.atan2(target[0] - shoulder[0],
                                             target[1] - shoulder[1]))
            # ease between rest and point so the gesture does not snap
            blend = 0.75
            angle = rest_deg + (wanted - rest_deg) * blend
        elbow = (shoulder[0] + 62 * u * math.sin(math.radians(angle)),
                 shoulder[1] + 62 * u * math.cos(math.radians(angle)))
        fore = angle + (8 if side == "R" else -8)
        wrist = (elbow[0] + 58 * u * math.sin(math.radians(fore)),
                 elbow[1] + 58 * u * math.cos(math.radians(fore)))
        limb([shoulder, elbow, wrist])

    arm(shoulder_l, -14, "L")
    arm(shoulder_r, 14, "R", target=point)
    limb([hip_l, (hip_l[0] - 5 * u, hip[1] + 76 * u), (hip_l[0] - 8 * u, ground)])
    limb([hip_r, (hip_r[0] + 5 * u, hip[1] + 76 * u), (hip_r[0] + 8 * u, ground)])
    limb([neck, hip])

    d.ellipse([head[0] - head_r, head[1] - head_r,
               head[0] + head_r, head[1] + head_r], outline=ink, width=width)
    if head_only:
        return
    er = 3.6 * u
    for dx in (-12 * u, 12 * u):
        d.ellipse([head[0] + dx - er, head[1] - er,
                   head[0] + dx + er, head[1] + er], fill=ink)
    d.arc([head[0] - 11 * u, head[1] + 4 * u,
           head[0] + 11 * u, head[1] + 18 * u],
          start=12, end=168, fill=ink, width=max(1, round(2 * scale)))


def arrow(d: ImageDraw.ImageDraw, x0, y0, x1, y1, color, width: int = 4, head: int = 14) -> None:
    d.line([(x0, y0), (x1, y1)], fill=color, width=width)
    ang = math.atan2(y1 - y0, x1 - x0)
    for sign in (0.45, -0.45):
        d.line([(x1, y1), (x1 - head * math.cos(ang + sign),
                          y1 - head * math.sin(ang + sign))],
               fill=color, width=width)
