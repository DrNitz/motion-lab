"""Charts driven by CSV. One function per chart type, no plotting library."""

from __future__ import annotations

import csv
import math
from pathlib import Path

from .draw import clamp01, ease_in_out, ease_out, lerp, smooth, text_w
from .theme import mix, rgb


def _resolve(fr, rel: str) -> Path:
    rel = (rel or "").strip()
    if not rel:
        raise ValueError("chart scene needs a 'data' path")
    candidates = [Path(rel), Path(fr.film_base) / rel, Path(fr.film_base).parent / rel]
    for cand in candidates:
        if cand.exists():
            return cand
    raise FileNotFoundError(f"data file not found: {rel} (looked from {fr.film_base})")


def _rows(fr, rel: str) -> list[list[str]]:
    with open(_resolve(fr, rel), newline="", encoding="utf-8") as fh:
        return [r for r in csv.reader(fh) if r and any(c.strip() for c in r)]


def fmt_num(v: float, dec: int = 0) -> str:
    if dec <= 0:
        return f"{v:,.0f}"
    return f"{v:,.{dec}f}"


def _to_float(raw: str) -> float:
    raw = (raw or "").strip().replace(",", "").replace("%", "")
    try:
        return float(raw)
    except ValueError:
        return 0.0


def _box(fr, top=330, bottom=850, side=150):
    return (fr.px(side), fr.px(top), fr.W - fr.px(side), fr.px(bottom))


def draw(fr, kind: str) -> None:
    fn = {"bar": bar, "line": line, "race": race}.get(kind)
    if fn is None:
        raise ValueError(f"unknown chart type '{kind}' (use bar, line or race)")
    fn(fr)


# ------------------------------------------------------------------ bar

def bar(fr) -> None:
    spec = fr.scene
    rows = _rows(fr, spec["data"])[1:]
    pairs = [(r[0], _to_float(r[1]) if len(r) > 1 else 0.0) for r in rows]
    pairs.sort(key=lambda p: p[1], reverse=True)
    pairs = pairs[: int(spec.get("limit", 7))]

    dec = int(spec.get("decimals", 0))
    unit = spec.get("unit", "")
    highlight = spec.get("highlight", "")
    accent = rgb(fr.theme.accent(0))
    hot = rgb(fr.theme.accent(1))
    muted = rgb(fr.theme.muted)
    rule = rgb(fr.theme.rule)
    ink = rgb(fr.theme.ink)

    x0, y0, x1, y1 = _box(fr)
    label_font = fr.font(34)
    max_label = max(text_w(fr.d, p[0], label_font) for p in pairs)
    labels_w = min(max_label + fr.px(26), (x1 - x0) * 0.34)
    bars_x = x0 + labels_w
    span = x1 - bars_x - fr.px(130)
    top = max(p[1] for p in pairs) or 1.0

    p_all = ease_in_out(clamp01(fr.tt / 0.85))
    slot = (y1 - y0) / max(1, len(pairs))
    bar_h = slot * 0.56

    # value gridlines
    for step in (0.25, 0.5, 0.75, 1.0):
        gx = bars_x + span * step
        fr.d.line([(gx, y0 - fr.px(8)), (gx, y1 + fr.px(6))], fill=rule, width=1)

    for i, (label, value) in enumerate(pairs):
        local = ease_out(clamp01((p_all - i * 0.07) / 0.62))
        cy = y0 + slot * i + slot / 2
        width = span * (value / top) * local
        color = hot if label == highlight else accent
        fr.d.rounded_rectangle(
            [bars_x, cy - bar_h / 2, bars_x + span, cy + bar_h / 2],
            radius=int(bar_h * 0.18), fill=mix(color, fr.theme.bg, 0.88),
        )
        fr.d.rounded_rectangle(
            [bars_x, cy - bar_h / 2, max(bars_x + 2, bars_x + width), cy + bar_h / 2],
            radius=int(bar_h * 0.18), fill=color,
        )
        fr.d.text((bars_x - fr.px(18), cy), label, font=label_font,
                  fill=ink, anchor="rm")

        shown = f"{fmt_num(value * local, dec)}{unit}"
        vfont = fr.font(34, "bold")
        vw = text_w(fr.d, shown, vfont)
        if bars_x + width + fr.px(14) + vw < x1:
            fr.d.text((bars_x + width + fr.px(14), cy), shown,
                      font=vfont, fill=mix(color, fr.theme.ink, 0.25), anchor="lm")
        elif width > vw + fr.px(24):
            fr.d.text((bars_x + width - fr.px(12), cy), shown,
                      font=vfont, fill=rgb(fr.theme.bg), anchor="rm")

    fr.d.line([(bars_x, y0 - fr.px(10)), (bars_x, y1 + fr.px(8))],
              fill=mix(fr.theme.ink, fr.theme.bg, 0.35), width=2)


def _nice_step(raw: float) -> float:
    import math
    if raw <= 0:
        return 1.0
    mag = 10 ** math.floor(math.log10(raw))
    for mult in (1, 2, 2.5, 5, 10):
        if raw <= mult * mag:
            return mult * mag
    return 10 * mag


# ----------------------------------------------------------------- line

def line(fr) -> None:
    spec = fr.scene
    rows = _rows(fr, spec["data"])
    header, body = rows[0][1:], rows[1:]
    xs = [r[0] for r in body]
    series = [[_to_float(r[i + 1]) if len(r) > i + 1 else 0.0 for r in body]
              for i in range(len(header))]
    dec = int(spec.get("decimals", 0))
    unit = spec.get("unit", "")

    x0, y0, x1, y1 = _box(fr, top=360, bottom=800, side=170)
    rule = rgb(fr.theme.rule)
    muted = rgb(fr.theme.muted)
    ink = rgb(fr.theme.ink)

    lo = min(min(s) for s in series)
    hi = max(max(s) for s in series)
    if hi <= lo:
        hi = lo + 1
    step_v = _nice_step((hi - lo) / 4)
    lo = math.floor(lo / step_v) * step_v
    hi = math.ceil(hi / step_v) * step_v
    ticks = max(2, int(round((hi - lo) / step_v)))

    def ypos(v):
        return y1 - (v - lo) / (hi - lo) * (y1 - y0)

    grid_font = fr.font(26)
    for k in range(ticks + 1):
        gy = y0 + (y1 - y0) * k / ticks
        fr.d.line([(x0, gy), (x1, gy)], fill=rule, width=1)
        val = hi - (hi - lo) * k / ticks
        fr.d.text((x0 - fr.px(12), gy), fmt_num(val, dec), font=grid_font,
                  fill=muted, anchor="rm")

    step = max(1, len(xs) // 8)
    lf = fr.font(28)
    for i, label in enumerate(xs):
        if i % step and i != len(xs) - 1:
            continue
        gx = x0 + (x1 - x0) * (i / max(1, len(xs) - 1))
        fr.d.text((gx, y1 + fr.px(18)), label, font=lf, fill=muted, anchor="mt")

    reveal = ease_in_out(clamp01(fr.tt / 0.9))
    for si, values in enumerate(series):
        color = rgb(fr.theme.accent(si))
        last = reveal * (len(xs) - 1)
        pts = []
        for i, v in enumerate(values):
            if i > last:
                break
            pts.append((x0 + (x1 - x0) * (i / max(1, len(xs) - 1)), ypos(v)))
        if last < len(xs) - 1:
            frac = last - int(last)
            i = int(last)
            if i + 1 < len(xs):
                pts.append((
                    x0 + (x1 - x0) * (last / max(1, len(xs) - 1)),
                    lerp(ypos(values[i]), ypos(values[i + 1]), frac),
                ))
        if len(pts) >= 2:
            fr.d.line(pts, fill=color, width=max(3, int(fr.px(5))), joint="curve")
        if pts:
            hx, hy = pts[-1]
            r = fr.px(8)
            fr.d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=color)
            fr.d.ellipse([hx - r / 2.4, hy - r / 2.4, hx + r / 2.4, hy + r / 2.4],
                         fill=rgb(fr.theme.bg))

    # legend
    lx = x0
    ly = y0 - fr.px(52)
    for si, name in enumerate(header):
        color = rgb(fr.theme.accent(si))
        fr.d.rounded_rectangle([lx, ly, lx + fr.px(16), ly + fr.px(16)],
                               radius=int(fr.px(4)), fill=color)
        tw = text_w(fr.d, name, fr.font(28))
        fr.d.text((lx + fr.px(26), ly + fr.px(8)), name,
                  font=fr.font(28), fill=mix(fr.theme.ink, fr.theme.bg, 0.15), anchor="lm")
        lx += fr.px(26) + tw + fr.px(38)


# ----------------------------------------------------------------- race

def race(fr) -> None:
    spec = fr.scene
    rows = _rows(fr, spec["data"])
    header, body = rows[0][1:], rows[1:]
    years = [r[0] for r in body]
    values = [[_to_float(r[i + 1]) if len(r) > i + 1 else 0.0 for r in body]
              for i in range(len(header))]
    dec = int(spec.get("decimals", 0))
    unit = spec.get("unit", "")
    n = max(1, len(header))

    x0, y0, x1, y1 = _box(fr, top=300, bottom=830, side=170)
    bar_left = x0 + fr.px(200)
    span = x1 - bar_left - fr.px(150)
    peak = max(max(v) for v in values) or 1.0
    slot = (y1 - y0) / n
    bar_h = slot * 0.52

    segments = max(1, len(years) - 1)
    p = clamp01(fr.tt / 0.95) * segments
    k = min(int(p), segments - 1)
    lp = smooth(p - k)

    def rank_at(col, value):
        ordered = sorted(range(n), key=lambda j: values[j][col], reverse=True)
        return ordered.index(value)

    ink = rgb(fr.theme.ink)
    muted = rgb(fr.theme.muted)
    rule = rgb(fr.theme.rule)
    arm_font = fr.font(32, "bold")
    val_font = fr.font(32, "bold")

    for step in (0.0, 0.25, 0.5, 0.75, 1.0):
        gx = bar_left + span * step
        fr.d.line([(gx, y0), (gx, y1)], fill=rule, width=1)

    for j, name in enumerate(header):
        v = lerp(values[j][k], values[j][min(k + 1, segments)], lp)
        r0 = rank_at(k, j)
        r1 = rank_at(min(k + 1, segments), j)
        y = y0 + slot * lerp(r0, r1, lp) + slot / 2
        width = span * (v / peak)
        color = rgb(fr.theme.accent(j))

        fr.d.rounded_rectangle(
            [bar_left, y - bar_h / 2, max(bar_left + 2, bar_left + width), y + bar_h / 2],
            radius=int(bar_h * 0.18), fill=color,
        )
        fr.d.text((bar_left - fr.px(16), y), name, font=arm_font, fill=ink, anchor="rm")

        shown = f"{fmt_num(v, dec)}{unit}"
        vw = text_w(fr.d, shown, val_font)
        if bar_left + width + fr.px(12) + vw < x1:
            fr.d.text((bar_left + width + fr.px(12), y), shown,
                      font=val_font, fill=mix(color, fr.theme.ink, 0.2), anchor="lm")
        elif width > vw + fr.px(22):
            fr.d.text((bar_left + width - fr.px(10), y), shown,
                      font=val_font, fill=rgb(fr.theme.bg), anchor="rm")

    year = years[k] if lp < 0.5 else years[min(k + 1, segments)]
    fr.d.text((x1, y0 - fr.px(14)), year, font=fr.font(96, "bold"),
              fill=mix(muted, fr.theme.bg, 0.35), anchor="rs")
