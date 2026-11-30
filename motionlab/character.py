"""Procedural cartoon presenter, drawn entirely with Pillow shapes.

Local coordinate space: origin at the character's feet, x right, y up-negative.
The whole figure is ~640 units tall. Nothing is loaded from disk, so it works
identically in Colab, on a laptop, and in GitHub Actions.
"""

from __future__ import annotations

import math

from PIL import ImageDraw

from .theme import rgb

# fixed character palette (deliberately independent of the film theme)
SKIN = (218, 163, 112)
SKIN_SHADE = (193, 137, 88)
HAIR = (24, 27, 52)
NAVY = (38, 44, 82)
CLOTH = (253, 251, 246)
CLOTH_SHADE = (231, 227, 216)
GOLD = (206, 166, 92)
SHOE = (250, 250, 249)
BLUSH = (225, 143, 130)
MOUTH = (98, 45, 42)
TONGUE = (214, 106, 106)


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

    # breathing / motion bounce in local units
    if pose == "dance":
        bob = 5 * math.sin(t * 7)
    elif pose == "celebrate":
        bob = 10 * abs(math.sin(t * 4.2))
    elif pose == "walk":
        bob = 4 * abs(math.sin(t * 6))
    elif pose == "wave":
        bob = 2 * math.sin(t * 3)
    else:
        bob = 1.8 * math.sin(t * 1.9)

    def P(px: float, py: float) -> tuple[float, float]:
        return (x + px * s, ground + (py + bob) * s)

    def box(px0, py0, px1, py1):
        a, b = P(px0, py0), P(px1, py1)
        return [a[0], a[1], b[0], b[1]]

    def polygon(points, fill, outline=None, width=1):
        pts = [P(px, py) for px, py in points]
        d.polygon(pts, fill=fill)
        if outline is not None:
            d.line(pts + [pts[0]], fill=outline, width=max(1, int(width * s)), joint="curve")

    def ellipse(px0, py0, px1, py1, fill=None, outline=None, width=1):
        d.ellipse(box(px0, py0, px1, py1), fill=fill,
                  outline=outline, width=max(1, int(width * s)))

    def line(points, color=None, width=5):
        pts = [P(px, py) for px, py in points]
        d.line(pts, fill=color or ink, width=max(2, int(width * s)), joint="curve")
        for px, py in points:
            ellipse(px - width / 2, py - width / 2,
                    px + width / 2, py + width / 2, fill=color or ink)

    # ------------------------------------------------------------ legs
    walk = math.sin(t * 6) if pose == "walk" else 0.0
    dance = math.sin(t * 7) if pose == "dance" else 0.0
    hips = [(-34, -210), (34, -210)]
    knees = [(-46 + walk * 26 + dance * 12, -108), (46 - walk * 26 - dance * 12, -108)]
    ankles = [(-50 + walk * 40 + dance * 16, -28), (50 - walk * 40 - dance * 16, -28)]

    for i in range(2):
        line([hips[i], knees[i], ankles[i]], width=7)
        ax, ay = ankles[i]
        # sneaker: rounded sole + upper + laces
        ellipse(ax - 40, ay - 10, ax + 42, ay + 18, fill=SHOE, outline=ink, width=3)
        d.line([P(ax - 38, ay + 10), P(ax + 40, ay + 10)], fill=ink, width=max(2, int(3 * s)))
        for k in range(3):
            d.line([P(ax - 12 + k * 9, ay - 4), P(ax - 6 + k * 9, ay + 7)],
                   fill=CLOTH_SHADE, width=max(1, int(2 * s)))

    # ------------------------------------------------------------ dhoti
    polygon([(-72, -272), (72, -272), (92, -118), (30, -104),
             (0, -132), (-30, -104), (-92, -118)], fill=CLOTH, outline=ink, width=3)
    # gold hem
    d.line([P(-91, -125), P(-31, -111), P(0, -139), P(31, -111), P(91, -125)],
           fill=GOLD, width=max(2, int(6 * s)))
    # folds
    for fx in (-58, -34, 34, 58):
        d.line([P(fx, -258), P(fx * 1.15, -190), P(fx * 1.25, -140)],
               fill=CLOTH_SHADE, width=max(1, int(3 * s)))
    # knot
    ellipse(-20, -160, 20, -128, fill=CLOTH, outline=ink, width=2)
    polygon([(-18, -148), (-38, -128), (-8, -136)], fill=CLOTH, outline=ink, width=2)
    polygon([(18, -148), (38, -128), (8, -136)], fill=CLOTH, outline=ink, width=2)

    # ------------------------------------------------------- back arm
    shoulders = [(-72, -405), (72, -405)]

    def hand_for(side: int) -> tuple[float, float]:
        if pose == "wave" and side == 1:
            return (148 + 34 * math.sin(t * 9), -518)
        if pose == "dance":
            return ((150 if side == 1 else -150),
                    -560 + 70 * math.sin(t * 7 + (0 if side == 1 else math.pi)))
        if pose == "celebrate":
            return ((140 if side == 1 else -140), -660)
        if pose == "think" and side == 1:
            return (58, -466)
        if pose in ("walk", "talk"):
            swing = math.sin(t * 6 + (0 if side == 1 else math.pi)) * 45
            return ((105 if side == 1 else -105) + swing, -300)
        if pose == "point" and side == 1:
            if point is not None:
                tx = max(-250, min(250, (point[0] - x) / s))
                ty = max(-640, min(-210, (point[1] - ground) / s))
                return (tx, ty)
            return (170, -430)
        return ((112 if side == 1 else -112) + 8 * math.sin(t * 1.9 + side), -300)

    def arm(side: int):
        shoulder = shoulders[side]
        hx, hy = hand_for(side)
        vx, vy = hx - shoulder[0], hy - shoulder[1]
        length = math.hypot(vx, vy) or 1
        bend = (34 if side == 1 else -34)
        if pose == "think" and side == 1:
            bend = 78
        mx, my = (shoulder[0] + hx) / 2, (shoulder[1] + hy) / 2
        ex = mx + (-vy / length) * bend
        ey = my + (vx / length) * bend
        line([shoulder, (ex, ey), (hx, hy)], width=7)
        # hand + fingers
        ellipse(hx - 15, hy - 15, hx + 15, hy + 15, fill=SKIN, outline=ink, width=2)
        finger = -1 if hy < -450 else 1
        for k in (-7, 0, 7):
            d.line([P(hx + k, hy), P(hx + k * 1.1, hy + finger * 13)],
                   fill=ink, width=max(1, int(2 * s)))
        # wrist band
        wx, wy = ex + (hx - ex) * 0.78, ey + (hy - ey) * 0.78
        d.line([P(wx - 9, wy - 5), P(wx + 9, wy + 5)], fill=NAVY, width=max(2, int(6 * s)))

    arm(0)

    # ------------------------------------------------------------ torso
    polygon([(-72, -420), (72, -420), (62, -262), (-62, -262)], fill=SKIN, outline=ink, width=3)
    d.line([P(-52, -345), P(52, -345)], fill=SKIN_SHADE, width=max(1, int(2 * s)))
    ellipse(-3, -300, 3, -294, fill=SKIN_SHADE)

    # towel over right shoulder
    polygon([(52, -418), (92, -424), (116, -242), (74, -262)],
            fill=CLOTH, outline=ink, width=2)
    d.line([P(99, -405), P(110, -258)], fill=GOLD, width=max(2, int(4 * s)))

    # headphones resting on the neck
    ellipse(-96, -420, -54, -350, fill=NAVY, outline=ink, width=2)
    ellipse(54, -420, 96, -350, fill=NAVY, outline=ink, width=2)
    ellipse(-86, -410, -64, -360, fill=HAIR)
    ellipse(64, -410, 86, -360, fill=HAIR)
    d.arc(box(-92, -460, 92, -370), start=195, end=345, fill=ink, width=max(2, int(6 * s)))

    # -------------------------------------------------------------- head
    tilt = 3 * math.sin(t * 2.4) if pose in ("dance", "talk", "idle") else 0
    hx = tilt
    ellipse(hx - 92, -618, hx + 92, -442, fill=SKIN, outline=ink, width=3)
    ellipse(hx - 108, -536, hx - 82, -500, fill=SKIN, outline=ink, width=2)
    ellipse(hx + 82, -536, hx + 108, -500, fill=SKIN, outline=ink, width=2)

    # hair: spiky fringe
    spikes = [
        (-98, -555), (-116, -612), (-76, -592), (-58, -642), (-20, -600),
        (12, -648), (44, -598), (82, -628), (98, -568),
    ]
    hair = [(hx + px, py) for px, py in spikes]
    hair += [(hx + 92, -500), (hx - 92, -500)]
    polygon(hair, fill=HAIR, outline=ink, width=2)
    polygon([(hx - 96, -560), (hx - 60, -580), (hx - 78, -540)], fill=HAIR)
    polygon([(hx + 50, -580), (hx + 94, -558), (hx + 76, -536)], fill=HAIR)

    # eyes: happy closed arcs most of the time, blink to a line
    blinking = math.sin(t * 1.7) > 0.995
    for ex in (-38, 38):
        if blinking:
            d.line([P(hx + ex - 14, -538), P(hx + ex + 14, -538)],
                   fill=ink, width=max(2, int(4 * s)))
        else:
            d.arc(box(hx + ex - 19, -554, hx + ex + 19, -522),
                  start=15, end=165, fill=ink, width=max(2, int(5 * s)))
        d.arc(box(hx + ex - 22, -566, hx + ex + 22, -540),
              start=200, end=340, fill=ink, width=max(1, int(3 * s)))

    # nose + cheeks
    d.arc(box(hx - 8, -524, hx + 8, -506), start=20, end=150,
          fill=SKIN_SHADE, width=max(1, int(3 * s)))
    ellipse(hx - 66, -512, hx - 50, -502, fill=BLUSH)
    ellipse(hx + 50, -512, hx + 66, -502, fill=BLUSH)

    # mouth: open grin with teeth and tongue; small smile when thinking
    if pose == "think":
        d.arc(box(hx - 28, -494, hx + 28, -470), start=15, end=165,
              fill=MOUTH, width=max(2, int(5 * s)))
    else:
        open_y = 3 * math.sin(t * 6) if pose == "talk" else 0
        ellipse(hx - 36, -498, hx + 36, -462 + open_y, fill=MOUTH, outline=ink, width=2)
        ellipse(hx - 28, -497, hx + 28, -482, fill=CLOTH)
        ellipse(hx - 16, -474 + open_y, hx + 16, -458 + open_y, fill=TONGUE)

    # ------------------------------------------------------- front arm
    arm(1)
