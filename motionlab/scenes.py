"""Scene renderers. Each one paints a single frame for a given time t."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from . import charts
from .character import draw_character as draw_character_v1
from .figure_v2 import draw_character as draw_character_v2


def _draw_figure(fr, x, ground, scale, t, pose="idle", point=None, poses=None, zoom=1.0):
    """A/B switch: film or scene with "figure": "v2" uses the uploaded module."""
    use_v2 = fr.scene.get("figure") == "v2" or fr.film.get("figure") == "v2"
    fn = draw_character_v2 if use_v2 else draw_character_v1
    fn(fr.d, fr.theme, x, ground, scale, t, pose=pose, point=point,
       poses=poses, zoom=zoom)
from .draw import (
    clamp01,
    dot_grid,
    ease_in_out,
    ease_out,
    panel,
    ring,
    rule,
    smooth,
    stick_figure,
    text_w,
    tracked,
    tracked_width,
    truncate,
    typewriter,
    wrap_text,
)
from .theme import get_font, mix, rgb

REGISTRY: dict[str, callable] = {}


def scene(kind: str):
    def wrap(fn):
        REGISTRY[kind] = fn
        return fn
    return wrap


@dataclass
class Frame:
    img: Image.Image
    d: ImageDraw.ImageDraw
    theme: object
    scene: dict
    film: dict
    t: float
    duration: float
    W: int
    H: int
    film_base: Path

    @property
    def S(self) -> float:
        return self.H / 1080.0

    @property
    def tt(self) -> float:
        return clamp01(self.t / max(1e-6, self.duration))

    def px(self, v: float) -> float:
        return v * self.S

    def font(self, size: float, weight: str = "regular"):
        return get_font(size * self.S, weight)

    def text(self, xy, text: str, size: float, fill=None, weight="regular", anchor="la"):
        font = self.font(size, weight)
        self.d.text(xy, text, font=font, fill=fill if fill is not None else rgb(self.theme.ink),
                    anchor=anchor)
        return font

    def wrap(self, text: str, size: float, width: float, weight="regular") -> list[str]:
        """width is in output pixels, not design units."""
        return wrap_text(self.d, text, self.font(size, weight), width)


def background_for(theme, W: int, H: int) -> Image.Image:
    img = Image.new("RGB", (W, H), rgb(theme.bg))
    d = ImageDraw.Draw(img)
    if theme.name == "b1":
        # extremely faint broad square grid, like the B1 paper reference
        step = max(12, int(64 * H / 1080))
        bottom = int(H * 0.86)
        faint = mix(theme.bg, theme.ink, 0.036)
        gx = step
        while gx < W:
            d.line([(gx, 0), (gx, bottom)], fill=faint, width=1)
            gx += step
        gy = step
        while gy < bottom:
            d.line([(0, gy), (W, gy)], fill=faint, width=1)
            gy += step
    else:
        spacing = max(14, int(H / 30))
        dot_grid(d, W, H, spacing, mix(theme.bg, theme.ink, 0.07),
                 radius=max(1, H // 900))
    return img


# ------------------------------------------------------------------ header

def header(fr: Frame, eyebrow: str = "", title: str = "", source: str = "") -> None:
    th = fr.theme
    if eyebrow:
        tracked(fr.d, (fr.px(150), fr.px(92)), eyebrow.upper(), fr.font(24, "bold"),
                rgb(th.accent(0)), tracking=fr.px(4))
    if title:
        ty = fr.px(140) if eyebrow else fr.px(110)
        size = 54
        lines = fr.wrap(title, size, fr.W - fr.px(300), "bold")
        lines = lines[:2]
        while lines and text_w(fr.d, lines[-1], fr.font(size, "bold")) > fr.W - fr.px(300):
            lines[-1] = truncate(fr.d, lines[-1], fr.font(size, "bold"), fr.W - fr.px(300))
        for i, ln in enumerate(lines):
            fr.d.text((fr.px(150), ty + i * fr.px(66)), ln, font=fr.font(size, "bold"),
                      fill=rgb(th.ink), anchor="la")
        rule(fr.d, fr.px(150), ty + len(lines) * fr.px(66) + fr.px(6),
             fr.px(150) + fr.px(90), ty + len(lines) * fr.px(66) + fr.px(6),
             rgb(th.accent(0)), width=max(2, int(fr.px(4))))
    if source:
        fr.d.text((fr.W - fr.px(150), fr.H - fr.px(60)), source,
                  font=fr.font(24), fill=rgb(th.muted), anchor="rm")


# ------------------------------------------------------------------ scenes

@scene("title")
def render_title(fr: Frame) -> None:
    th = fr.theme
    spec = fr.scene
    kicker = spec.get("kicker", "")
    title = spec.get("title", "")
    sub = spec.get("subtitle", "")

    p = ease_out(clamp01(fr.t / 0.8))
    rise = (1 - p) * fr.px(24)
    px = fr.px

    max_w = fr.W * 0.78
    size = int(spec.get("size", 96))
    lines = fr.wrap(title, size, max_w, "bold")
    while size > 44 and (len(lines) > 3 or max(text_w(fr.d, ln, fr.font(size, "bold")) for ln in lines) > max_w):
        size -= 4
        lines = fr.wrap(title, size, max_w, "bold")
    lines = lines[:3]

    line_h = px(size * 1.14)
    block = len(lines) * line_h
    kick_h = px(44) if kicker else 0
    kick_gap = px(34) if kicker else 0
    rule_gap = px(30) + px(4)
    sub_h = px(44) + px(40) if sub else 0
    total_h = kick_h + kick_gap + block + rule_gap + sub_h

    y = fr.H * 0.5 - total_h / 2 + rise

    if kicker:
        font = fr.font(25, "bold")
        track = px(5)
        text = kicker.upper()
        width = tracked_width(fr.d, text, font, track)
        bx0 = fr.W / 2 - width / 2 - px(20)
        bx1 = fr.W / 2 + width / 2 + px(20)
        fr.d.rounded_rectangle([bx0, y, bx1, y + kick_h], radius=int(px(6)),
                               outline=rgb(th.accent(0)), width=max(2, int(px(2))))
        tracked(fr.d, (fr.W / 2 - width / 2, y + kick_h / 2 - px(14)), text,
                font, rgb(th.accent(0)), track)
        y += kick_h + kick_gap

    for i, ln in enumerate(lines):
        fr.d.text((fr.W / 2, y + i * line_h), ln, font=fr.font(size, "bold"),
                  fill=rgb(th.ink), anchor="mt")

    y += block + px(30)
    grow = ease_out(clamp01((fr.t - 0.25) / 0.6))
    rule(fr.d, fr.W / 2 - px(60) * grow, y, fr.W / 2 + px(60) * grow, y,
         rgb(th.accent(0)), width=max(2, int(px(4))))
    y += px(4) + px(44)

    if sub:
        for i, ln in enumerate(fr.wrap(sub, 38, fr.W * 0.7)[:2]):
            fr.d.text((fr.W / 2, y + i * px(48)), ln, font=fr.font(38),
                      fill=rgb(th.muted), anchor="mt")


@scene("bullets")
def render_bullets(fr: Frame) -> None:
    th = fr.theme
    spec = fr.scene
    title = spec.get("title", "")
    bullets = spec.get("bullets", [])
    show_figure = spec.get("figure", True)
    accent_i = int(spec.get("accent", 0))
    px = fr.px

    if show_figure:
        box = (fr.W * 0.36, fr.H * 0.12, fr.W - px(120), fr.H * 0.86)
        fig_x, ground, scale = fr.W * 0.185, fr.H * 0.88, 1.12 * fr.S
    else:
        box = (fr.W * 0.10, fr.H * 0.12, fr.W * 0.90, fr.H * 0.86)
        fig_x = ground = None
        scale = 0.0

    panel(fr.img, box, th.panel, mix(th.rule, th.ink, 0.18), radius=px(18), shadow=th.shadow)
    x0, y0, x1, y1 = box
    fr.d.rounded_rectangle([x0, y0, x0 + px(9), y1], radius=int(px(4)),
                           fill=rgb(th.accent(accent_i)))

    pad = px(46)
    ty = y0 + px(34)

    tsize = 50
    avail_t = (x1 - x0) - pad * 2
    tlines = wrap_text(fr.d, title, fr.font(tsize, "bold"), avail_t) if title else []
    while tsize > 34 and len(tlines) > 2:
        tsize -= 4
        tlines = wrap_text(fr.d, title, fr.font(tsize, "bold"), avail_t)
    for i, ln in enumerate(tlines):
        fr.d.text((x0 + pad, ty + i * px(tsize * 1.22)), ln,
                  font=fr.font(tsize, "bold"), fill=rgb(th.ink), anchor="la")

    ty += len(tlines) * px(tsize * 1.22) + px(12)
    rule(fr.d, x0 + pad, ty, x1 - pad, ty, rgb(th.rule), width=max(1, int(px(2))))
    ty += px(36)

    body_size = int(spec.get("body_size", 32))
    avail = (x1 - x0) - pad * 2 - px(46)
    avail_h = y1 - px(26) - ty

    def layout(size):
        wrapped = [wrap_text(fr.d, b, fr.font(size), avail) for b in bullets]
        line_h = px(size * 1.55)
        gap = px(max(18, size * 0.7))
        need = sum(len(w) * line_h for w in wrapped) + gap * max(0, len(wrapped) - 1)
        return wrapped, line_h, gap, need

    wrapped, line_h, gap, need = layout(body_size)
    while need > avail_h and body_size > 20:
        body_size -= 2
        wrapped, line_h, gap, need = layout(body_size)

    n = max(1, len(bullets))
    type_dur = min(1.1, max(0.55, fr.duration * 0.12))
    if n > 1:
        per = (fr.duration - 0.35 - type_dur - 0.6) / (n - 1)
        per = max(type_dur * 0.6, min(2.8, per))
    else:
        per = 0.0

    y = ty + max(0.0, (avail_h - need) / 2)
    focus = None
    for i, lines in enumerate(wrapped):
        start = 0.6 + i * per
        p = clamp01((fr.t - start) / type_dur)
        color = rgb(th.accent(i + accent_i))
        dot_y = y + line_h * 0.42
        if p > 0:
            r = px(7)
            fr.d.ellipse([x0 + pad, dot_y - r, x0 + pad + 2 * r, dot_y + r],
                         fill=mix(color, th.bg, 0.15))
            if len(lines) and p > 0.2:
                focus = (x0 + pad + r * 2, dot_y)
            shown = typewriter("".join(lines), ease_out(p))
            left = len(shown)
            for ln in lines:
                if left <= 0:
                    break
                fr.d.text((x0 + pad + px(40), y), ln[:left], font=fr.font(body_size),
                          fill=color, anchor="la")
                left -= len(ln)
                y += line_h
        else:
            y += len(lines) * line_h
        y += gap

    if show_figure and fig_x is not None:
        pose = spec.get("pose", "point")
        fig_scale = (1.7 if th.name == "b1" else 1.05) * fr.S
        _draw_figure(fr, fig_x, ground, fig_scale, fr.t,
                     pose=pose, point=focus if pose == "point" else None,
                     poses=spec.get("poses"))


@scene("character")
def render_character(fr: Frame) -> None:
    th = fr.theme
    spec = fr.scene
    px = fr.px
    title = spec.get("title", "")
    caption = spec.get("caption", "")
    eyebrow = spec.get("eyebrow", "")

    if title or eyebrow:
        header(fr, eyebrow, title)
    elif caption:
        header(fr, "", "")

    side = spec.get("side", "left").lower()
    cx = {"left": fr.W * 0.27, "right": fr.W * 0.73, "center": fr.W * 0.5}.get(side, fr.W * 0.27)
    ground = fr.H * 0.88

    default_size = 1.8 if th.name == "b1" else 1.14
    z0 = float(spec.get("zoom", 1.0))
    z1 = float(spec.get("zoom_to", z0))
    zoom = z0 + (z1 - z0) * smooth(fr.tt)

    slide = 0.0
    if spec.get("enter") == "slide":
        slide = (1 - ease_out(clamp01(fr.t / 0.7))) * fr.W * 0.22
        if side == "right":
            slide = -slide

    target = None
    if spec.get("pose", "idle") == "point" or any(
        p.get("pose") == "point" for p in (spec.get("poses") or [])
    ):
        raw = spec.get("point", [0.72, 0.32])
        target = (float(raw[0]) * fr.W, float(raw[1]) * fr.H)

    _draw_figure(fr, cx + slide, ground,
                 px(float(spec.get("size", default_size))), fr.t,
                 pose=spec.get("pose", "idle"), point=target,
                 poses=spec.get("poses"), zoom=zoom)

    if caption:
        cap_font = fr.font(30)
        tw = text_w(fr.d, caption, cap_font)
        bw = min(fr.W - px(180), tw + px(64))
        bx = (fr.W - bw) / 2
        by = fr.H - px(92)
        fr.d.rounded_rectangle([bx, by, bx + bw, by + px(56)],
                               radius=int(px(16)), fill=rgb(th.panel),
                               outline=mix(th.rule, th.ink, 0.12), width=max(1, int(px(2))))
        fr.d.text((fr.W / 2, by + px(28)), caption, font=cap_font,
                  fill=rgb(th.ink), anchor="mm")


@scene("b1")
def render_b1(fr: Frame) -> None:
    th = fr.theme
    spec = fr.scene
    px = fr.px

    text = spec.get("text", "")
    if text:
        size = int(spec.get("text_size", 82))
        max_w = fr.W * 0.78
        lines = wrap_text(fr.d, text, fr.font(size, "hand"), max_w)[:3]
        while size > 44 and (len(lines) > 3 or
                             max(text_w(fr.d, ln, fr.font(size, "hand")) for ln in lines) > max_w):
            size -= 4
            lines = wrap_text(fr.d, text, fr.font(size, "hand"), max_w)[:3]
        align = spec.get("align", "left")
        x_anchor = fr.W / 2 if align == "center" else fr.W * 0.12
        anchor = "mt" if align == "center" else "la"
        y = fr.H * 0.10
        for i, ln in enumerate(lines):
            fr.d.text((x_anchor, y + i * px(size * 1.2)), ln,
                      font=fr.font(size, "hand"), fill=rgb(th.ink), anchor=anchor)
        ul = lines[-1]
        uw = min(text_w(fr.d, ul, fr.font(size, "hand")), fr.W * 0.5)
        ux = x_anchor - uw / 2 if align == "center" else x_anchor
        uy = y + len(lines) * px(size * 1.2) + px(6)
        rule(fr.d, ux, uy, ux + uw * 0.72, uy,
             rgb(th.accent(int(spec.get("accent", 0)))), width=max(2, int(px(3))))

    side = spec.get("side", "left").lower()
    cx = {"left": fr.W * 0.26, "right": fr.W * 0.74, "center": fr.W * 0.5}.get(side, fr.W * 0.26)
    target = None
    if spec.get("pose", "idle") == "point" or any(
        p.get("pose") == "point" for p in (spec.get("poses") or [])
    ):
        raw = spec.get("point", [0.72, 0.34])
        target = (float(raw[0]) * fr.W, float(raw[1]) * fr.H)
    _draw_figure(fr, cx, fr.H * 0.84,
                 px(float(spec.get("size", 1.8))), fr.t,
                 pose=spec.get("pose", "idle"), point=target,
                 poses=spec.get("poses"))

    caption = spec.get("caption", "")
    band_top = fr.H * 0.88
    fr.d.rectangle([0, band_top, fr.W, fr.H], fill=rgb(th.bg))
    if caption:
        fr.d.text((fr.W / 2, fr.H * 0.945), caption, font=fr.font(34),
                  fill=rgb(th.muted), anchor="mm")


@scene("chart")
def render_chart(fr: Frame) -> None:
    spec = fr.scene
    header(fr, spec.get("eyebrow", "data"), spec.get("title", ""), spec.get("source", ""))
    charts.draw(fr, spec.get("chart", "bar"))


@scene("counter")
def render_counter(fr: Frame) -> None:
    th = fr.theme
    spec = fr.scene
    label = spec.get("label", "")
    sub = spec.get("sub", "")
    value = float(spec.get("value", 0))
    start = float(spec.get("from", 0.0))
    dec = int(spec.get("decimals", 0))
    unit = spec.get("unit", "")
    accent = rgb(th.accent(int(spec.get("accent", 1))))

    p = ease_out(clamp01((fr.t - 0.15) / max(0.4, fr.duration * 0.55)))
    shown = start + (value - start) * p

    cy = fr.H * 0.50
    ring_r = fr.px(215)
    if label:
        tracked(fr.d, (fr.W / 2, cy - ring_r - fr.px(64)), label.upper(),
                fr.font(28, "bold"), rgb(th.muted), tracking=fr.px(5), center=True)

    num_font = fr.font(225, "bold")
    txt = charts.fmt_num(shown, dec)
    nw = text_w(fr.d, txt, num_font)
    uw = text_w(fr.d, unit, fr.font(88, "bold")) if unit else 0
    total = nw + (uw + fr.px(10) if unit else 0)
    left = fr.W / 2 - total / 2
    fr.d.text((left, cy), txt, font=num_font, fill=accent, anchor="lm")
    if unit:
        fr.d.text((left + nw + fr.px(10), cy), unit, font=fr.font(88, "bold"),
                  fill=mix(accent, th.bg, 0.35), anchor="lm")

    ring(fr.d, [fr.W / 2 - ring_r, cy - ring_r, fr.W / 2 + ring_r, cy + ring_r],
         max(2, int(fr.px(3))), mix(th.rule, th.ink, 0.1), p)

    if sub:
        lines = fr.wrap(sub, 36, fr.W * 0.62)
        for i, ln in enumerate(lines[:2]):
            fr.d.text((fr.W / 2, cy + ring_r + fr.px(46) + i * fr.px(48)), ln,
                      font=fr.font(36), fill=rgb(th.muted), anchor="mt")


@scene("quote")
def render_quote(fr: Frame) -> None:
    th = fr.theme
    spec = fr.scene
    text = spec.get("text", "")
    who = spec.get("attribution", "")
    accent = rgb(th.accent(int(spec.get("accent", 0))))

    p = ease_out(clamp01(fr.t / 0.8))
    size = int(spec.get("size", 72))
    lines = fr.wrap(text, size, fr.W * 0.66, "italic")
    while len(lines) > 5 and size > 40:
        size -= 4
        lines = fr.wrap(text, size, fr.W * 0.66, "italic")

    line_h = fr.px(size * 1.34)
    block = len(lines) * line_h
    top = fr.H * 0.5 - block / 2

    rule(fr.d, fr.W * 0.16, top - fr.px(18), fr.W * 0.16, top + block,
         accent, width=max(2, int(fr.px(8))))

    for i, ln in enumerate(lines):
        fr.d.text((fr.W * 0.20, top + i * line_h + (1 - p) * fr.px(14)), ln,
                  font=fr.font(size, "italic"), fill=rgb(th.ink), anchor="la")

    if who:
        fr.d.text((fr.W * 0.20, top + block + fr.px(26)), f"— {who}",
                  font=fr.font(34), fill=rgb(th.muted), anchor="la")


def render_frame(fr: Frame) -> None:
    fn = REGISTRY.get(fr.scene.get("type", "title"))
    if fn is None:
        raise ValueError(
            f"unknown scene type '{fr.scene.get('type')}' "
            f"(known: {', '.join(sorted(REGISTRY))})"
        )
    fn(fr)
