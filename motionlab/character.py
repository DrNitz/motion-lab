"""B1 minimal line-art presenter.

Slender, pen-drawn figure: modest round head, long single-line torso and
limbs, small oval hands and feet, exaggerated but varied expressions. Strokes
use a fixed per-stroke wobble seed so they look hand-drawn without shimmering
between frames. No sprites, no image files.
"""

from __future__ import annotations

import math

from PIL import ImageDraw

from .theme import rgb


def _pick_pose(pose: str, poses: list[dict] | None, t: float) -> str:
    current = pose or "idle"
    for entry in poses or []:
        if float(entry.get("at", 0)) <= t:
            current = entry.get("pose", current)
    return current


def draw_character(
    d: ImageDraw.ImageDraw,
    theme,
    x: float,
    ground: float,
    scale: float,
    t: float,
    pose: str = "idle",
    point: tuple[float, float] | None = None,
    poses: list[dict] | None = None,
    zoom: float = 1.0,
) -> None:
    pose = _pick_pose(pose, poses, t)
    s = scale * float(zoom or 1.0)
    ink = rgb(theme.ink)

    if pose == "dance":
        bob = 4 * math.sin(t * 7)
    elif pose == "celebrate":
        bob = 9 * abs(math.sin(t * 4.2))
    elif pose == "walk":
        bob = 3 * abs(math.sin(t * 6))
    else:
        bob = 1.2 * math.sin(t * 1.9)

    def P(px: float, py: float) -> tuple[float, float]:
        return (x + px * s, ground + (py + bob) * s)

    def w(v: float) -> int:
        return max(1, int(round(v * s)))

    def pen(points, seed=0.0, width=1.05, color=None, closed=False):
        pts = []
        for i, (px, py) in enumerate(points):
            jx = 0.7 * math.sin(i * 2.3 + seed)
            jy = 0.55 * math.cos(i * 1.7 + seed * 0.8)
            pts.append(P(px + jx, py + jy))
        if closed:
            pts.append(pts[0])
        d.line(pts, fill=color or ink, width=w(width), joint="curve")

    def oval(cx, cy, rx, ry, fill=None, width=1.1, seed=0.0):
        pts = []
        for i in range(17):
            a = 2 * math.pi * i / 16
            j = 0.5 * math.sin(i * 1.9 + seed)
            pts.append((cx + (rx + j) * math.cos(a), cy + (ry + j) * math.sin(a)))
        if fill is not None:
            d.polygon([P(px, py) for px, py in pts], fill=fill)
        pen(pts, seed=seed, width=width, closed=True)

    # whole-body lean, pose dependent
    lean = 0.0
    if pose == "point":
        lean = 7.0
    elif pose == "dance":
        lean = 6 * math.sin(t * 7)
    elif pose == "think":
        lean = -5.0
    elif pose == "react":
        lean = -4.0
    elif pose == "wave":
        lean = 3 * math.sin(t * 3)

    tilt = 2.5 * math.sin(t * 2.1) if pose in ("idle", "talk", "dance") else 0.0
    hx = lean + tilt
    head_y = -332

    expression = {
        "idle": "smile", "point": "focus", "wave": "grin", "dance": "grin",
        "think": "think", "walk": "smile", "talk": "talk", "celebrate": "grin",
        "react": "surprise",
    }.get(pose, "smile")

    # --------------------------------------------------------------- legs
    walk = math.sin(t * 6) if pose == "walk" else 0.0
    dance = math.sin(t * 7) if pose == "dance" else 0.0
    hips = [(-17, -148), (17, -148)]
    knees = [(-21 + walk * 15 + dance * 7, -76),
             (21 - walk * 15 - dance * 7, -76)]
    ankles = [(-24 + walk * 25 + dance * 10, -9),
              (24 - walk * 25 - dance * 10, -9)]

    for i in range(2):
        pen([hips[i], knees[i], ankles[i]], seed=10 + i, width=1.15)
        ax, ay = ankles[i]
        oval(ax, ay + 2, 14, 6, width=1.1, seed=30 + i)

    # -------------------------------------------------------------- torso
    shoulders = [(-26 + lean, -278), (26 + lean, -278)]
    hips_top = [(-18 + lean * 0.3, -148), (18 + lean * 0.3, -148)]
    pen([shoulders[0], (shoulders[0][0] - 3, -215), hips_top[0]], seed=40, width=1.15)
    pen([shoulders[1], (shoulders[1][0] + 3, -215), hips_top[1]], seed=41, width=1.15)
    pen([(-32 + lean, -281), (0 + lean, -286), (32 + lean, -281)], seed=42, width=1.0)
    pen([(-10 + lean, -270), (0 + lean, -255)], seed=43, width=0.9)

    # --------------------------------------------------------------- arms
    def hand_for(side: int) -> tuple[float, float]:
        base = lean
        if pose == "wave" and side == 1:
            return (base + 78 + 20 * math.sin(t * 9), -352)
        if pose == "dance":
            return (base + (78 if side == 1 else -78),
                    -350 + 48 * math.sin(t * 7 + (0 if side == 1 else math.pi)))
        if pose == "celebrate":
            return (base + (72 if side == 1 else -72), -405)
        if pose == "think" and side == 1:
            return (base + 36, -300)
        if pose in ("walk", "talk"):
            swing = math.sin(t * 6 + (0 if side == 1 else math.pi)) * 32
            return (base + (52 if side == 1 else -52) + swing, -190)
        if pose == "point" and side == 1:
            if point is not None:
                tx = max(-210, min(210, (point[0] - x) / s - lean))
                ty = max(-410, min(-180, (point[1] - ground) / s))
                return (tx, ty)
            return (base + 92, -250)
        if pose == "react":
            return (base + (68 if side == 1 else -68), -300 + 18 * math.sin(t * 8))
        return (base + (54 if side == 1 else -54) + 4 * math.sin(t * 1.9 + side), -188)

    def arm(side: int):
        sh = shoulders[side]
        hx2, hy = hand_for(side)
        vx, vy = hx2 - sh[0], hy - sh[1]
        length = math.hypot(vx, vy) or 1
        bend = 11 if side == 1 else -11
        if pose == "think" and side == 1:
            bend = 30
        mx, my = (sh[0] + hx2) / 2, (sh[1] + hy) / 2
        ex = mx + (-vy / length) * bend
        ey = my + (vx / length) * bend
        pen([sh, (ex, ey), (hx2, hy)], seed=50 + side, width=1.15)
        oval(hx2, hy, 7, 9, width=1.0, seed=60 + side)

    arm(0)

    # --------------------------------------------------------------- head
    # neck, two short pen lines
    pen([(hx - 10, -294), (hx - 10, -278)], seed=70, width=1.0)
    pen([(hx + 10, -294), (hx + 10, -278)], seed=71, width=1.0)

    oval(hx, head_y, 41, 43, width=1.2, seed=80)
    oval(hx - 43, head_y + 2, 6, 10, width=1.0, seed=81)
    oval(hx + 43, head_y + 2, 6, 10, width=1.0, seed=82)

    # a few sketchy hair strokes
    pen([(hx - 34, head_y - 32), (hx - 26, head_y - 48), (hx - 12, head_y - 36)],
        seed=90, width=1.6)
    pen([(hx - 10, head_y - 38), (hx + 2, head_y - 52), (hx + 16, head_y - 36)],
        seed=91, width=1.6)
    pen([(hx + 14, head_y - 36), (hx + 28, head_y - 46), (hx + 36, head_y - 28)],
        seed=92, width=1.5)

    # eyes and brows — black ovals, asymmetric pinched brows
    for side, ex in enumerate((-16, 16)):
        oval(hx + ex, head_y - 6, 4.5, 6, fill=ink, width=0.6, seed=100 + side)
    if expression in ("focus", "think"):
        pen([(hx - 25, head_y - 20), (hx - 8, head_y - 25)], seed=110, width=1.2)
        pen([(hx + 7, head_y - 18), (hx + 26, head_y - 14)], seed=111, width=1.2)
    elif expression == "surprise":
        pen([(hx - 25, head_y - 22), (hx - 8, head_y - 27)], seed=112, width=1.2)
        pen([(hx + 8, head_y - 27), (hx + 25, head_y - 22)], seed=113, width=1.2)
    else:
        pen([(hx - 24, head_y - 21), (hx - 9, head_y - 23)], seed=114, width=1.2)
        pen([(hx + 9, head_y - 23), (hx + 24, head_y - 20)], seed=115, width=1.2)

    # nose
    pen([(hx + 1, head_y - 2), (hx + 3, head_y + 7)], seed=120, width=0.9)

    # mouth shapes
    my = head_y + 19
    if expression == "surprise":
        oval(hx, my + 2, 7, 9, width=1.2, seed=130)
    elif expression == "grin":
        pen([(hx - 17, my - 2), (hx, my + 10), (hx + 17, my - 2)], seed=131, width=1.4)
        pen([(hx - 10, my + 2), (hx + 10, my + 2)], seed=132, width=0.9)
    elif expression == "think":
        pen([(hx - 12, my + 2), (hx + 6, my)], seed=133, width=1.1)
    elif expression == "talk":
        oval(hx, my + 2, 9, 5 + 3 * math.sin(t * 6) ** 2, width=1.1, seed=134)
    elif expression == "focus":
        pen([(hx - 12, my + 3), (hx + 12, my + 1)], seed=135, width=1.1)
    else:
        pen([(hx - 14, my), (hx, my + 8), (hx + 14, my)], seed=136, width=1.2)

    if expression == "focus" or expression == "surprise":
        pen([(hx + 36, head_y + 6), (hx + 40, head_y + 14), (hx + 36, head_y + 18)],
            seed=140, width=1.0)

    arm(1)
