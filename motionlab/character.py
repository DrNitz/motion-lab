"""Procedural cartoon presenter, drawn entirely with Pillow shapes.

Local coordinate space: origin at the character's feet, x right, y negative up.
The figure is ~620 units tall. No sprites, no image files, no GPU.
"""

from __future__ import annotations

import math

from PIL import ImageDraw

from .theme import mix, rgb

# character palette, fixed so it looks the same on paper and ink themes
SKIN = (224, 172, 122)
SKIN_LIGHT = (238, 195, 149)
SKIN_SHADE = (198, 143, 95)
HAIR = (24, 27, 49)
HAIR_HI = (47, 53, 88)
NAVY = (37, 42, 75)
NAVY_HI = (64, 72, 113)
CLOTH = (254, 252, 247)
CLOTH_SHADE = (231, 226, 214)
GOLD = (209, 169, 96)
SHOE = (250, 250, 248)
BLUSH = (226, 150, 137)
MOUTH = (105, 48, 46)
TONGUE = (216, 111, 112)
WHITE = (255, 255, 255)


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
    bg = theme.bg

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

    def box(a: float, b: float, c: float, e: float):
        p0, p1 = P(a, b), P(c, e)
        return [p0[0], p0[1], p1[0], p1[1]]

    def w(v: float) -> int:
        return max(1, int(round(v * s)))

    def ell(a, b, c, e, fill=None, outline=None, width=1):
        d.ellipse(box(a, b, c, e), fill=fill, outline=outline, width=w(width))

    def poly(points, fill, outline=None, width=1):
        pts = [P(a, b) for a, b in points]
        d.polygon(pts, fill=fill)
        if outline is not None:
            d.line(pts + [pts[0]], fill=outline, width=w(width), joint="curve")

    def ln(points, color=None, width=4):
        d.line([P(a, b) for a, b in points], fill=color or ink,
               width=w(width), joint="curve")

    def arc(a, b, c, e, start, end, color=None, width=2):
        d.arc(box(a, b, c, e), start=start, end=end,
              fill=color or ink, width=w(width))

    def capsule(a, b, c, e, fill, outline=None, radius=8, width=2):
        d.rounded_rectangle(box(a, b, c, e), radius=w(radius), fill=fill,
                            outline=outline, width=w(width))

    # soft contact shadow
    ell(-86, -5, 86, 9, fill=mix(bg, ink, 0.09))

    # ------------------------------------------------------------- legs
    walk = math.sin(t * 6) if pose == "walk" else 0.0
    dance = math.sin(t * 7) if pose == "dance" else 0.0
    hips = [(-30, -215), (30, -215)]
    knees = [(-39 + walk * 25 + dance * 11, -110),
             (39 - walk * 25 - dance * 11, -110)]
    ankles = [(-43 + walk * 39 + dance * 15, -26),
              (43 - walk * 39 - dance * 15, -26)]

    for ax, ay in ankles:
        # sneaker: sole strip, upper, tongue, toe cap, laces
        capsule(ax - 36, ay - 6, ax + 44, ay + 12, mix(CLOTH, ink, 0.14),
                ink, radius=9, width=2)
        capsule(ax - 34, ay - 16, ax + 40, ay + 4, SHOE, ink, radius=12, width=2)
        capsule(ax - 14, ay - 24, ax + 8, ay - 8, SHOE, ink, radius=5, width=2)
        arc(ax + 4, ay - 14, ax + 39, ay + 2, 270, 90, color=CLOTH_SHADE, width=2)
        for k in range(3):
            ln([(ax - 8 + k * 9, ay - 10), (ax - 2 + k * 9, ay - 3)],
               color=mix(CLOTH, ink, 0.35), width=2)
        ln([(ax - 33, ay + 4), (ax + 42, ay + 4)], color=WHITE, width=2)

    for i in range(2):
        ln([hips[i], knees[i], ankles[i]], width=6)

    # ------------------------------------------------------------ dhoti
    poly([(-62, -272), (62, -272), (80, -126), (38, -112),
          (0, -136), (-38, -112), (-80, -126)], CLOTH, ink, 3)
    d.line([P(-79, -131), P(-38, -117), P(0, -141), P(38, -117), P(79, -131)],
           fill=GOLD, width=w(5))
    for fx in (-50, -28, 28, 50):
        ln([(fx, -256), (fx * 1.12, -190), (fx * 1.22, -148)],
           color=CLOTH_SHADE, width=2)
    # knot at the waist and two soft folds
    ell(-12, -250, 12, -228, fill=CLOTH, outline=ink, width=2)
    ln([(-8, -242), (-26, -226)], color=CLOTH_SHADE, width=2)
    ln([(8, -242), (22, -230)], color=CLOTH_SHADE, width=2)

    # ----------------------------------------------------------- shoulders
    shoulders = [(-58, -392), (58, -392)]

    def hand_for(side: int) -> tuple[float, float]:
        if pose == "wave" and side == 1:
            return (146 + 34 * math.sin(t * 9), -525)
        if pose == "dance":
            return ((146 if side == 1 else -146),
                    -552 + 62 * math.sin(t * 7 + (0 if side == 1 else math.pi)))
        if pose == "celebrate":
            return ((138 if side == 1 else -138), -645)
        if pose == "think" and side == 1:
            return (56, -452)
        if pose in ("walk", "talk"):
            swing = math.sin(t * 6 + (0 if side == 1 else math.pi)) * 42
            return ((102 if side == 1 else -102) + swing, -285)
        if pose == "point" and side == 1:
            if point is not None:
                tx = max(-240, min(240, (point[0] - x) / s))
                ty = max(-620, min(-230, (point[1] - ground) / s))
                return (tx, ty)
            return (162, -420)
        return ((106 if side == 1 else -106) + 7 * math.sin(t * 1.9 + side), -288)

    def draw_hand(hx: float, hy: float, side: int):
        raised = hy < -440
        ell(hx - 11, hy - 10, hx + 11, hy + 10, fill=SKIN, outline=ink, width=2)
        if pose == "point" and side == 1:
            ln([(hx + 4, hy - 6), (hx + 19, hy - 17)], color=SKIN, width=6)
            ln([(hx + 9, hy - 11), (hx + 19, hy - 17)], color=ink, width=1)
            for k in (-6, 0, 6):
                ell(hx + k - 3, hy + 4, hx + k + 3, hy + 11, fill=SKIN, outline=ink, width=1)
            return
        direction = -1 if raised else 1
        for k in (-7, 0, 7):
            ell(hx + k - 3.5, hy + direction * 5 - 3.5,
                hx + k + 3.5, hy + direction * 5 + 3.5,
                fill=SKIN, outline=ink, width=1)
        ell(hx - 17, hy + 2, hx - 10, hy + 10, fill=SKIN, outline=ink, width=1)

    def arm(side: int):
        shoulder = shoulders[side]
        hx, hy = hand_for(side)
        vx, vy = hx - shoulder[0], hy - shoulder[1]
        length = math.hypot(vx, vy) or 1
        bend = 30 if side == 1 else -30
        if pose == "think" and side == 1:
            bend = 68
        mx, my = (shoulder[0] + hx) / 2, (shoulder[1] + hy) / 2
        ex = mx + (-vy / length) * bend
        ey = my + (vx / length) * bend
        ln([shoulder, (ex, ey), (hx, hy)], width=6)
        ell(ex - 5, ey - 5, ex + 5, ey + 5, fill=SKIN)
        wx, wy = ex + (hx - ex) * 0.8, ey + (hy - ey) * 0.8
        ln([(wx - 8, wy - 5), (wx + 8, wy + 5)], color=NAVY, width=6)
        draw_hand(hx, hy, side)

    # back arm goes behind the body
    arm(0)

    # -------------------------------------------------------------- torso
    poly([(-59, -404), (-47, -392), (47, -392), (59, -404),
          (54, -264), (-54, -264)], SKIN, ink, 3)
    poly([(22, -390), (47, -392), (54, -264), (24, -264)], SKIN_SHADE)
    arc(-48, -398, -12, -376, 195, 345, color=SKIN_LIGHT, width=3)
    arc(12, -398, 48, -376, 195, 345, color=SKIN_LIGHT, width=3)
    ln([(-30, -350), (30, -350)], color=mix(SKIN, SKIN_SHADE, 0.45), width=1)
    ell(-2, -298, 4, -292, fill=SKIN_SHADE)
    ell(60, -400, 76, -376, fill=SKIN, outline=ink, width=2)

    # towel over the right shoulder
    poly([(50, -398), (86, -406), (110, -252), (76, -264)], CLOTH, ink, 2)
    poly([(88, -403), (100, -401), (110, -256), (99, -258)], GOLD)
    ln([(66, -390), (88, -266)], color=CLOTH_SHADE, width=2)

    # headphones resting around the neck
    arc(-74, -430, 74, -382, 15, 165, color=NAVY, width=6)
    capsule(-98, -410, -58, -352, NAVY, ink, radius=16, width=2)
    capsule(58, -410, 98, -352, NAVY, ink, radius=16, width=2)
    ell(-88, -400, -68, -362, fill=NAVY_HI)
    ell(68, -400, 88, -362, fill=NAVY_HI)
    ln([(-92, -396), (-92, -374)], color=mix(NAVY_HI, WHITE, 0.4), width=2)
    ln([(92, -396), (92, -374)], color=mix(NAVY_HI, WHITE, 0.4), width=2)

    # --------------------------------------------------------------- head
    ell(-15, -434, 15, -404, fill=SKIN, outline=ink, width=2)  # neck
    ell(-92, -516, -68, -478, fill=SKIN, outline=ink, width=2)
    ell(68, -516, 92, -478, fill=SKIN, outline=ink, width=2)
    ell(-80, -578, 80, -422, fill=SKIN, outline=ink, width=3)
    # soft jaw highlight
    arc(-62, -508, 62, -428, 25, 155, color=SKIN_LIGHT, width=3)

    tilt = 2.5 * math.sin(t * 2.4) if pose in ("dance", "talk", "idle") else 0
    hx = tilt

    # hair cap with soft spikes, forehead left visible
    hair = [
        (-82, -528), (-80, -568), (-58, -586), (-38, -572), (-16, -594),
        (10, -574), (34, -590), (60, -566), (81, -536), (79, -520),
        (58, -542), (28, -550), (-8, -548), (-44, -540), (-70, -522),
    ]
    poly([(hx + a, b) for a, b in hair], HAIR, ink, 2)
    arc(hx - 70, -566, hx - 26, -542, 200, 330, color=HAIR_HI, width=2)
    poly([(hx - 86, -534), (hx - 68, -550), (hx - 78, -518)], HAIR)
    poly([(hx + 66, -546), (hx + 86, -528), (hx + 76, -516)], HAIR)

    # eyebrows
    arc(hx - 50, -532, hx - 16, -510, 200, 340, color=ink, width=3)
    arc(hx + 16, -532, hx + 50, -510, 200, 340, color=ink, width=3)

    blinking = math.sin(t * 1.7) > 0.993
    for ex in (-33, 33):
        if blinking or pose in ("dance", "celebrate", "idle"):
            arc(hx + ex - 18, -514, hx + ex + 18, -482, 200, 340,
                color=ink, width=4)
            ln([(hx + ex - 17, -500), (hx + ex - 23, -506)], color=ink, width=2)
            ln([(hx + ex + 17, -500), (hx + ex + 23, -506)], color=ink, width=2)
        else:
            ell(hx + ex - 13, -511, hx + ex + 13, -485, fill=WHITE, outline=ink, width=2)
            ell(hx + ex - 5, -506, hx + ex + 5, -487, fill=HAIR)
            ell(hx + ex - 2, -504, hx + ex + 2, -499, fill=WHITE)

    # nose
    arc(hx - 9, -493, hx + 9, -477, 20, 150, color=SKIN_SHADE, width=2)
    # cheeks
    ell(hx - 60, -480, hx - 42, -466, fill=mix(BLUSH, SKIN, 0.45))
    ell(hx + 42, -480, hx + 60, -466, fill=mix(BLUSH, SKIN, 0.45))

    # mouth
    if pose == "think":
        arc(hx - 24, -463, hx + 24, -442, 15, 165, color=MOUTH, width=4)
    else:
        opening = 4 * math.sin(t * 6) if pose == "talk" else 0
        ell(hx - 31, -465, hx + 31, -438 + opening, fill=MOUTH, outline=ink, width=2)
        ell(hx - 25, -464, hx + 25, -452, fill=WHITE)
        ell(hx - 14, -449 + opening, hx + 14, -437 + opening, fill=TONGUE)

    # front arm on top of everything
    arm(1)
