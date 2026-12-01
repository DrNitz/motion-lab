"""Smooth stick-figure character renderer for motionlab (v4).

Drop-in replacement for ``figure_v3``: same ``draw_character`` signature and
the same nine poses, plus ``run``, ``cross`` and ``hips``.

What changed versus v3
----------------------
* Style now matches the reference sheet: round glasses, a tuft of hair, a big
  round head, a jointed mannequin torso (chest + pelvis), hollow "tube" limbs,
  mitten hands and bean-shaped shoes, with a sketchy grey ground shadow.
* Lines are anti-aliased.  Everything is drawn 3-4x oversized on a transparent
  layer and box-filtered down, so Pillow's aliased ``ImageDraw`` no longer
  leaves stair-steps.  Strokes are true round-capped/round-joined paths, so
  elbows, knees and outlines never kink.
* No random wobble: curves are clean Catmull-Rom / Bezier splines.
* Feet stay planted while the hips bob (v3 lifted the whole body, feet
  included), so walking and dancing no longer float.
* Elbow/knee bend is chosen by an explicit "prefer this direction" vector
  rather than an x-position heuristic, so limbs never flip.

Usage is unchanged::

    draw_character(d, theme, x, ground, scale, t, pose="walk")

Extra optional keyword arguments: ``variant`` ("boy" | "girl") and
``quality`` (supersampling factor, 1-6; 1 draws straight onto ``d``).
Run this file directly to write a preview sheet of every pose.
"""

import math
from types import SimpleNamespace

from PIL import Image, ImageDraw

try:  # inside the motionlab package
    from .theme import rgb, mix
except ImportError:  # standalone use / preview
    def rgb(c):
        if isinstance(c, str):
            c = c.lstrip("#")
            if len(c) == 3:
                c = "".join(ch * 2 for ch in c)
            return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
        return tuple(int(round(v)) for v in c[:3])

    def mix(a, b, t):
        ra, rb = rgb(a), rgb(b)
        return "#%02x%02x%02x" % tuple(
            int(round(ra[i] + (rb[i] - ra[i]) * t)) for i in range(3))

POSES = (
    "idle",
    "point",
    "wave",
    "dance",
    "think",
    "walk",
    "talk",
    "celebrate",
    "react",
    "run",
    "cross",
    "hips",
)

VARIANTS = ("boy", "girl")

PALETTE = {
    "mouth_dark": "#7A2E2A",
    "tongue": "#E0786B",
    "blush": "#E8928A",
    "sweat": "#5B9BD5",
    "warm_red": "#D94E41",
    "warm_green": "#2E8B57",
    "warm_yellow": "#E6A82E",
}

# ----------------------------------------------------------------------
# Proportions (local units, y = 0 on the ground, negative is up; the
# finished figure is ~375 units tall, the same as v3)
# ----------------------------------------------------------------------
LINE = 3.0            # main outline weight
LINE_FINE = 2.6       # hands, face details
LIMB_OUT = 9.6        # hollow limb tube, outer width
LIMB_IN = LIMB_OUT - 2.0 * LINE

L_THIGH = 64.0
L_SHIN = 62.0
L_UPPER_ARM = 56.0
L_FOREARM = 52.0
ANKLE_H = 13.5        # ankle height above the ground
HIP_HALF = 13.0
SH_HALF = 18.0        # shoulder attach point, half width
HIP_H_STAND = 124.4   # hip height above the ankle line when standing

HEAD_RX = 52.0
HEAD_RY = 46.0
HEAD_UP = 74.0        # head centre above the shoulder line

# Shape control points: (along, across) for hands, (forward, down) for shoes.
HAND_SCALE = 1.5
_MITTEN = [(-1, -4.2), (4, -6.6), (11, -7.4), (18, -5.8), (23.5, -1.6),
           (22.5, 3.2), (16, 6.4), (8, 7.0), (1, 5.0)]
_FIST = [(-1, -4.8), (5, -7.4), (11, -7.2), (15.5, -3.2), (15.5, 3.2),
         (10.5, 7.2), (4, 7.4), (-1, 5.2)]
_SHOE = [(-8.5, -1.5), (-2, -5.0), (7, -3.2), (15, 2.5), (21.5, 8.0),
         (21.5, 12.6), (14, 13.5), (-4, 13.5), (-10.5, 9.5)]

# ----------------------------------------------------------------------
# Geometry helpers
# ----------------------------------------------------------------------


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _quad(p0, p1, p2, n=10):
    out = []
    for i in range(n + 1):
        u = i / n
        iu = 1.0 - u
        out.append((iu * iu * p0[0] + 2 * iu * u * p1[0] + u * u * p2[0],
                    iu * iu * p0[1] + 2 * iu * u * p1[1] + u * u * p2[1]))
    return out


def _cubic(p0, p1, p2, p3, n=14):
    out = []
    for i in range(n + 1):
        u = i / n
        iu = 1.0 - u
        b0, b1, b2, b3 = iu ** 3, 3 * iu * iu * u, 3 * iu * u * u, u ** 3
        out.append((b0 * p0[0] + b1 * p1[0] + b2 * p2[0] + b3 * p3[0],
                    b0 * p0[1] + b1 * p1[1] + b2 * p2[1] + b3 * p3[1]))
    return out


def _catmull(pts, steps=8, closed=False):
    n = len(pts)
    if n < 3:
        return list(pts)
    out = []
    count = n if closed else n - 1
    for i in range(count):
        if closed:
            p0, p1 = pts[(i - 1) % n], pts[i]
            p2, p3 = pts[(i + 1) % n], pts[(i + 2) % n]
        else:
            p0, p1 = pts[max(0, i - 1)], pts[i]
            p2, p3 = pts[i + 1], pts[min(n - 1, i + 2)]
        for k in range(steps):
            u = k / steps
            u2, u3 = u * u, u * u * u
            out.append(tuple(
                0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * u
                       + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * u2
                       + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * u3)
                for j in (0, 1)))
    if not closed:
        out.append(tuple(pts[-1]))
    return out


def _ellipse(cx, cy, rx, ry, n=64, rot=0.0):
    ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    out = []
    for i in range(n):
        th = i / n * math.tau
        lx, ly = rx * math.cos(th), ry * math.sin(th)
        out.append((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca))
    return out


def _rot(p, c, deg):
    ca, sa = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    dx, dy = p[0] - c[0], p[1] - c[1]
    return (c[0] + dx * ca - dy * sa, c[1] + dx * sa + dy * ca)


def _round_corner(p0, p1, p2, soft=0.24, n=9):
    """Polyline p0 -> p1 -> p2 with the corner at p1 rounded off."""
    v1 = (p0[0] - p1[0], p0[1] - p1[1])
    v2 = (p2[0] - p1[0], p2[1] - p1[1])
    d1, d2 = math.hypot(*v1), math.hypot(*v2)
    if d1 < 1e-4 or d2 < 1e-4:
        return [p0, p1, p2]
    trim = min(d1, d2) * soft
    qa = (p1[0] + v1[0] / d1 * trim, p1[1] + v1[1] / d1 * trim)
    qb = (p1[0] + v2[0] / d2 * trim, p1[1] + v2[1] / d2 * trim)
    return [p0] + _quad(qa, p1, qb, n) + [p2]


def _tapered_capsule(c0, r0, c1, r1, n=16):
    """Outline of the hull of two circles (rounded, slightly tapered bar)."""
    dx, dy = c1[0] - c0[0], c1[1] - c0[1]
    d = math.hypot(dx, dy)
    base = math.atan2(dy, dx)
    beta = math.acos(_clamp((r0 - r1) / max(d, 1e-6), -1.0, 1.0))
    pts = []
    for i in range(n + 1):  # far end
        a = base - beta + (2 * beta) * i / n
        pts.append((c1[0] + r1 * math.cos(a), c1[1] + r1 * math.sin(a)))
    span = math.tau - 2 * beta
    for i in range(n + 1):  # near end
        a = base + beta + span * i / n
        pts.append((c0[0] + r0 * math.cos(a), c0[1] + r0 * math.sin(a)))
    return pts


def _ik(a, b, l1, l2, prefer):
    """Two-bone IK. ``prefer`` picks which way the middle joint bends."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    raw = math.hypot(dx, dy)
    lo, hi = abs(l1 - l2) + 3.0, l1 + l2 - 0.3
    dist = _clamp(raw, lo, hi)
    ux, uy = (dx / raw, dy / raw) if raw > 1e-6 else (0.0, 1.0)
    end = (a[0] + ux * dist, a[1] + uy * dist)
    cos_a = _clamp((l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist), -1, 1)
    alpha = math.acos(cos_a)
    base = math.atan2(uy, ux)
    mid = ((a[0] + end[0]) * 0.5, (a[1] + end[1]) * 0.5)
    best, best_score = None, -1e18
    for sgn in (1.0, -1.0):
        th = base + sgn * alpha
        j = (a[0] + l1 * math.cos(th), a[1] + l1 * math.sin(th))
        score = (j[0] - mid[0]) * prefer[0] + (j[1] - mid[1]) * prefer[1]
        if score > best_score:
            best, best_score = j, score
    return best, end


def _fk(sh, a1, a2):
    """Forward kinematics; angles in degrees, 0 = +x, 90 = down."""
    r1, r2 = math.radians(a1), math.radians(a2)
    el = (sh[0] + L_UPPER_ARM * math.cos(r1), sh[1] + L_UPPER_ARM * math.sin(r1))
    hd = (el[0] + L_FOREARM * math.cos(r2), el[1] + L_FOREARM * math.sin(r2))
    return el, hd


def _unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dy)
    return (dx / d, dy / d) if d > 1e-6 else (0.0, 1.0)


# ----------------------------------------------------------------------
# Anti-aliased pen: draws on a supersampled transparent layer
# ----------------------------------------------------------------------
_MAX_LAYER_PIXELS = 9_000_000
try:
    _BOX = Image.Resampling.BOX
except AttributeError:  # very old Pillow
    _BOX = Image.BOX


class _Pen:
    """Strokes and fills in *image* pixel coordinates."""

    def __init__(self, g, ox, oy, ss):
        self.g, self.ox, self.oy, self.ss = g, ox, oy, ss

    def _px(self, p):
        return ((p[0] - self.ox) * self.ss, (p[1] - self.oy) * self.ss)

    def poly(self, pts, color):
        if len(pts) >= 3:
            self.g.polygon([self._px(p) for p in pts], fill=color)

    def disc(self, p, r, color):
        cx, cy = self._px(p)
        r = max(0.55, r * self.ss)
        self.g.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)

    def stroke(self, pts, width, color, closed=False):
        """Round-capped, round-joined stroke made of overlapping discs."""
        if len(pts) < 2:
            return
        pts = list(pts) + ([pts[0]] if closed else [])
        r = max(0.55, width * self.ss * 0.5)
        step = max(0.7, r * 0.5)
        g = self.g
        prev = self._px(pts[0])
        g.ellipse([prev[0] - r, prev[1] - r, prev[0] + r, prev[1] + r], fill=color)
        for p in pts[1:]:
            cur = self._px(p)
            dx, dy = cur[0] - prev[0], cur[1] - prev[1]
            n = max(1, int(math.ceil(math.hypot(dx, dy) / step)))
            for k in range(1, n + 1):
                cx = prev[0] + dx * k / n
                cy = prev[1] + dy * k / n
                g.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
            prev = cur


def _with_pen(d, box, quality, fn):
    """Run ``fn(pen)`` on a supersampled layer covering ``box`` and composite."""
    base = getattr(d, "_image", None)
    if base is None or quality <= 1:
        fn(_Pen(d, 0.0, 0.0, 1))
        return
    W, H = base.size
    x0, y0 = max(0, int(math.floor(box[0]))), max(0, int(math.floor(box[1])))
    x1, y1 = min(W, int(math.ceil(box[2]))), min(H, int(math.ceil(box[3])))
    if x1 <= x0 or y1 <= y0:
        return
    w, h = x1 - x0, y1 - y0
    ss = int(_clamp(quality, 1, 6))
    while ss > 1 and w * h * ss * ss > _MAX_LAYER_PIXELS:
        ss -= 1
    layer = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    fn(_Pen(ImageDraw.Draw(layer), x0, y0, ss))
    small = layer.resize((w, h), _BOX) if ss > 1 else layer
    if base.mode == "RGBA":
        base.alpha_composite(small, (x0, y0))
    else:
        base.paste(small, (x0, y0), small)


# ----------------------------------------------------------------------
# Pose solving (pure math, no drawing)
# ----------------------------------------------------------------------


class _Pose:
    def __init__(self):
        self.hip_x = 0.0
        self.hip_h = HIP_H_STAND
        self.bob = 0.0               # +down, hips only (feet stay planted)
        self.lean = 0.0              # degrees, + leans toward +x
        self.pelvis_tilt = 0.0
        self.hip_half = HIP_HALF
        self.sh_tilt = 0.0
        self.head_tilt = 0.0
        self.expr = "smile"
        self.talk_open = 0.0
        self.glance = (0.4, 0.0)
        self.blush = False
        self.sweat = False
        self.blink = False
        self.air = 0.0               # jump height, shrinks the shadow
        self.foot_l = (-19.0, 0.0)   # (x, lift above ground)
        self.foot_r = (19.0, 0.0)
        self.face_l = -1.0
        self.face_r = 1.0
        self.toe_l = 0.0             # degrees the toe is raised
        self.toe_r = 0.0
        self.knee_l = (-1.0, 0.1)
        self.knee_r = (1.0, 0.1)


def _resolve_pose(pose, poses, t):
    active, start = pose, 0.0
    if poses:
        chosen = None
        for entry in poses:
            if entry.get("at", 0.0) <= t:
                chosen = entry
        if chosen is not None:
            active = chosen.get("pose", pose)
            start = float(chosen.get("at", 0.0))
    if active not in POSES:
        active = "idle"
    return active, max(0.0, float(t) - start)


def _solve(name, t, lt, pt_local, timed):
    p = _Pose()
    blink_cycle = (t * 0.97 + 0.4) % 3.6
    p.blink = blink_cycle < 0.14
    OUT_L, OUT_R = (-0.6, 0.8), (0.6, 0.8)
    pref_l, pref_r = OUT_L, OUT_R
    style_l = style_r = "mitten"
    aim_l = aim_r = None
    dir_sign = 1.0
    scene = {}

    # ---- body (everything the arms need to know about) ---------------
    if name == "idle":
        breath = 0.5 + 0.5 * math.sin(t * 2.3)
        p.bob = -1.0 * breath
        p.hip_x = math.sin(t * 1.15)
        p.lean = -0.5 + math.sin(t * 1.15) * 0.6
        p.head_tilt = -2.0 + math.sin(t * 1.4) * 1.1

    elif name == "point":
        dir_sign = -1.0 if (pt_local is not None and pt_local[0] < -4.0) else 1.0
        p.bob = -0.8 * (0.5 + 0.5 * math.sin(t * 2.5))
        p.hip_x = 3.5 * dir_sign
        p.pelvis_tilt = 2.0 * dir_sign
        p.lean = 6.0 * dir_sign
        p.head_tilt = 3.5 * dir_sign
        p.expr = "focus"
        p.glance = (1.8 * dir_sign, -0.4)

    elif name == "wave":
        p.bob = -1.8 * abs(math.sin(t * 3.8))
        p.hip_x = 2.0
        p.lean = -2.2
        p.head_tilt = 5.0 + math.sin(t * 3.8) * 1.8
        p.expr = "happy"
        p.blush = True

    elif name == "dance":
        beat = t * 5.2
        sway = math.sin(beat)
        p.bob = 10.0 * (1.0 - abs(math.sin(beat)))
        p.hip_x = sway * 6.0
        p.pelvis_tilt = sway * 4.5
        p.lean = -sway * 5.5
        p.head_tilt = sway * 7.0
        p.expr = "happy"
        p.blush = True
        p.foot_l = (-23.0 + sway * 4.0, max(0.0, sway) * 9.0)
        p.foot_r = (23.0 + sway * 4.0, max(0.0, -sway) * 9.0)
        p.toe_l = p.toe_r = abs(sway) * 6.0
        p.air = 9.0

    elif name == "think":
        p.bob = -0.8 * (0.5 + 0.5 * math.sin(t * 2.0))
        p.hip_x = -2.0
        p.pelvis_tilt = -2.0
        p.lean = -2.5
        p.head_tilt = -6.5 + math.sin(t * 1.8)
        p.expr = "think"
        p.glance = (1.8, -2.0)

    elif name == "walk":
        phase = t * 5.8
        sw = math.sin(phase)
        stride = 29.0
        p.hip_half = 4.5
        p.hip_h = 113.0 + 8.0 * (1.0 - abs(sw))
        p.pelvis_tilt = sw * 3.0
        p.lean = 6.0
        p.head_tilt = 1.5 + math.cos(phase * 2.0)
        p.glance = (1.6, 0.0)
        lift_r = max(0.0, math.cos(phase)) * 15.0
        lift_l = max(0.0, -math.cos(phase)) * 15.0
        p.foot_l = (-sw * stride, lift_l)
        p.foot_r = (sw * stride, lift_r)
        p.face_l = p.face_r = 1.0
        p.toe_l = lift_l * 1.1
        p.toe_r = lift_r * 1.1
        p.knee_l = p.knee_r = (1.0, 0.0)
        scene["sw"] = sw

    elif name == "run":
        phase = t * 9.6
        sw = math.sin(phase)
        stride = 54.0
        lift_r = max(0.0, math.cos(phase + 0.6)) * 46.0
        lift_l = max(0.0, -math.cos(phase + 0.6)) * 46.0
        p.hip_h = 104.0 + 9.0 * abs(math.cos(phase + 0.6))
        p.pelvis_tilt = sw * 4.0
        p.lean = 15.0
        p.head_tilt = 4.0
        p.expr = "grin"
        p.glance = (1.8, 0.0)
        p.foot_l = (-sw * stride, lift_l)
        p.foot_r = (sw * stride, lift_r)
        p.face_l = p.face_r = 1.0
        p.toe_l = -lift_l * 0.5
        p.toe_r = -lift_r * 0.5
        p.knee_l = p.knee_r = (1.0, 0.1)
        p.air = 6.0 * abs(math.cos(phase))
        scene["sw"] = sw

    elif name == "talk":
        p.bob = -1.2 * (0.5 + 0.5 * math.sin(t * 3.2))
        p.hip_x = 1.5 + math.sin(t * 1.7) * 2.0
        p.lean = 1.2 + math.sin(t * 1.7) * 1.2
        p.head_tilt = math.sin(t * 2.9) * 3.0
        p.expr = "talk"
        p.talk_open = min(1.0, abs(math.sin(t * 9.2) * 0.65 + math.sin(t * 14.5) * 0.35))
        p.glance = (0.6, 0.0)

    elif name == "celebrate":
        bounce = abs(math.sin(t * 5.8))
        jump = 11.0 * bounce
        p.bob = -jump * 0.55
        p.hip_x = math.sin(t * 2.9) * 2.5
        p.lean = -1.2
        p.head_tilt = math.sin(t * 5.8) * 3.8
        p.expr = "happy"
        p.blush = True
        p.blink = False
        p.foot_l = (-23.0, jump)
        p.foot_r = (23.0, jump)
        p.toe_l = p.toe_r = 10.0 * bounce
        p.air = jump

    elif name == "react":
        recoil = math.exp(-lt * 4.0) if timed else (0.5 + 0.5 * math.sin(t * 4.0))
        p.bob = 4.0 * recoil + 1.0 * math.sin(t * 9.0)
        p.hip_x = -5.0 - 2.5 * recoil
        p.pelvis_tilt = -2.0
        p.lean = -7.0 - 2.5 * recoil
        p.head_tilt = 4.5 + 2.0 * recoil
        p.expr = "surprise"
        p.blink = False
        p.glance = (1.0, 0.4)
        p.sweat = True
        p.foot_l = (-26.0, 0.0)
        p.foot_r = (21.0, 0.0)

    elif name == "cross":
        p.bob = -0.8 * (0.5 + 0.5 * math.sin(t * 2.0))
        p.hip_x = -1.0
        p.lean = -1.0
        p.head_tilt = 3.0 + math.sin(t * 1.3)
        p.glance = (1.2, 0.0)
        p.foot_l = (-18.0, 0.0)
        p.foot_r = (22.0, 0.0)

    elif name == "hips":
        p.bob = -0.8 * (0.5 + 0.5 * math.sin(t * 2.2))
        p.hip_x = 1.0
        p.pelvis_tilt = 3.0
        p.lean = -1.0
        p.head_tilt = -3.0 + math.sin(t * 1.4) * 1.2
        p.glance = (0.6, -0.3)
        p.foot_l = (-22.0, 0.0)
        p.foot_r = (22.0, 0.0)

    # ---- torso anchors ----------------------------------------------
    lean = math.radians(p.lean)
    hip_y = -(ANKLE_H + p.hip_h) + p.bob
    hip = (p.hip_x, hip_y)
    u = (math.sin(lean), -math.cos(lean))
    n = (math.cos(lean), math.sin(lean))
    st = math.radians(p.pelvis_tilt * -0.6 + p.sh_tilt)
    ns = (n[0] * math.cos(st) - n[1] * math.sin(st),
          n[0] * math.sin(st) + n[1] * math.cos(st))
    pt_ = math.radians(p.pelvis_tilt)
    npv = (math.cos(pt_), math.sin(pt_))

    def along(k):
        return (hip[0] + u[0] * k, hip[1] + u[1] * k)

    sh_c = along(100.0)
    sh_l = (sh_c[0] - ns[0] * SH_HALF, sh_c[1] - ns[1] * SH_HALF)
    sh_r = (sh_c[0] + ns[0] * SH_HALF, sh_c[1] + ns[1] * SH_HALF)
    hip_l = (hip[0] - npv[0] * p.hip_half, hip[1] - npv[1] * p.hip_half)
    hip_r = (hip[0] + npv[0] * p.hip_half, hip[1] + npv[1] * p.hip_half)
    hr = math.radians(p.lean * 0.6 + p.head_tilt * 0.4)
    head_c = (sh_c[0] + math.sin(hr) * HEAD_UP, sh_c[1] - math.cos(hr) * HEAD_UP)

    # ---- arms --------------------------------------------------------
    arm_l = arm_r = None
    wave_dir = None

    if name == "idle":
        sway = math.sin(t * 2.3) * 1.2
        arm_l = _ik(sh_l, (sh_l[0] - 15 - sway, sh_l[1] + 99), L_UPPER_ARM, L_FOREARM, pref_l)
        arm_r = _ik(sh_r, (sh_r[0] + 15 + sway, sh_r[1] + 99), L_UPPER_ARM, L_FOREARM, pref_r)

    elif name == "point":
        pulse = math.sin(t * 5.0) * 1.5 * dir_sign
        if pt_local is not None:
            tx, ty = pt_local[0], pt_local[1] - p.bob
        else:
            tx, ty = 112.0 * dir_sign, -246.0
        sh = sh_r if dir_sign > 0 else sh_l
        ux, uy = _unit(sh, (tx + pulse, ty))
        d_t = math.hypot(tx + pulse - sh[0], ty - sh[1])
        reach = _clamp(d_t - 22.0, 36.0, L_UPPER_ARM + L_FOREARM - 3.0)
        tgt = (sh[0] + ux * reach, sh[1] + uy * reach)
        pointing = _ik(sh, tgt, L_UPPER_ARM, L_FOREARM, (0.0, 1.0))
        if dir_sign > 0:
            arm_r, style_r, aim_r = pointing, "point", (ux, uy)
            arm_l = _ik(sh_l, (hip_l[0] - 12, hip_l[1] - 10), L_UPPER_ARM, L_FOREARM, pref_l)
            style_l = "fist"
        else:
            arm_l, style_l, aim_l = pointing, "point", (ux, uy)
            arm_r = _ik(sh_r, (hip_r[0] + 12, hip_r[1] - 10), L_UPPER_ARM, L_FOREARM, pref_r)
            style_r = "fist"

    elif name == "wave":
        a2 = -84.0 + math.sin(t * 7.5) * 24.0
        arm_r = _fk(sh_r, -22.0, a2 + 8.0)
        wave_dir = (math.cos(math.radians(a2)), math.sin(math.radians(a2)))
        aim_r = wave_dir
        arm_l = _ik(sh_l, (sh_l[0] - 15, sh_l[1] + 99), L_UPPER_ARM, L_FOREARM, pref_l)

    elif name == "dance":
        beat = t * 5.2
        sb, cb = math.sin(beat), math.cos(beat)
        arm_l = _ik(sh_l, (sh_l[0] - 50 + sb * 9, sh_l[1] - 48 - cb * 9), L_UPPER_ARM, L_FOREARM, pref_l)
        arm_r = _ik(sh_r, (sh_r[0] + 50 + sb * 9, sh_r[1] - 48 + cb * 9), L_UPPER_ARM, L_FOREARM, pref_r)
        style_l = style_r = "point"
        aim_l = aim_r = (0.0, -1.0)

    elif name == "think":
        chin = (head_c[0] + 24.0 + math.sin(math.radians(p.head_tilt)) * 20,
                head_c[1] + 40.0 + math.sin(t * 3.0) * 1.0)
        arm_r = _ik(sh_r, chin, L_UPPER_ARM, L_FOREARM, (0.35, 1.0))
        style_r = "fist"
        el = arm_r[0]
        arm_l = _ik(sh_l, (el[0] - 8.0, el[1] + 4.0), L_UPPER_ARM, L_FOREARM, (-0.3, 1.0))

    elif name == "walk":
        sw = scene["sw"]
        def swing_arm(sh, side, fwd):
            # biased outward and kept small so the arms never cross the chest
            a1 = 90.0 - side * 14.0 - fwd * 14.0
            return _fk(sh, a1, a1 - 8.0 - 22.0 * max(0.0, fwd))
        arm_l = swing_arm(sh_l, -1.0, sw)
        arm_r = swing_arm(sh_r, 1.0, -sw)

    elif name == "run":
        sw = scene["sw"]
        arm_l = _fk(sh_l, 90.0 - sw * 55.0, 5.0 - sw * 55.0)
        arm_r = _fk(sh_r, 90.0 + sw * 55.0, 5.0 + sw * 55.0)
        style_l = style_r = "fist"

    elif name == "talk":
        g1, g2 = math.sin(t * 4.2), math.cos(t * 3.4)
        arm_l = _ik(sh_l, (sh_l[0] - 60 + g1 * 8, sh_l[1] + 38 + g2 * 9), L_UPPER_ARM, L_FOREARM, pref_l)
        arm_r = _ik(sh_r, (sh_r[0] + 60 - g2 * 9, sh_r[1] + 34 + g1 * 10), L_UPPER_ARM, L_FOREARM, pref_r)

    elif name == "celebrate":
        pump = math.sin(t * 5.8) * 5.0
        arm_l = _ik(sh_l, (sh_l[0] - 52, sh_l[1] - 60 + pump), L_UPPER_ARM, L_FOREARM, pref_l)
        arm_r = _ik(sh_r, (sh_r[0] + 52, sh_r[1] - 60 + pump), L_UPPER_ARM, L_FOREARM, pref_r)
        style_l = style_r = "point"
        aim_l = aim_r = (0.0, -1.0)

    elif name == "react":
        arm_l = _ik(sh_l, (sh_l[0] - 50, sh_l[1] - 20), L_UPPER_ARM, L_FOREARM, pref_l)
        arm_r = _ik(sh_r, (sh_r[0] + 50, sh_r[1] - 26), L_UPPER_ARM, L_FOREARM, pref_r)

    elif name == "cross":
        arm_l = _ik(sh_l, (sh_c[0] + 24, sh_c[1] + 46), L_UPPER_ARM, L_FOREARM, (-0.5, 1.0))
        arm_r = _ik(sh_r, (sh_c[0] - 26, sh_c[1] + 60), L_UPPER_ARM, L_FOREARM, (0.5, 1.0))
        style_l = style_r = "fist"

    elif name == "hips":
        arm_l = _ik(sh_l, (hip_l[0] - 17.0, hip_l[1] - 28), L_UPPER_ARM, L_FOREARM, (-1.0, -0.1))
        arm_r = _ik(sh_r, (hip_r[0] + 17.0, hip_r[1] - 28), L_UPPER_ARM, L_FOREARM, (1.0, -0.1))
        style_l = style_r = "fist"

    # ---- legs --------------------------------------------------------
    ank_l = (p.foot_l[0], -(ANKLE_H + p.foot_l[1]))
    ank_r = (p.foot_r[0], -(ANKLE_H + p.foot_r[1]))
    knee_l, ank_l = _ik(hip_l, ank_l, L_THIGH, L_SHIN, p.knee_l)
    knee_r, ank_r = _ik(hip_r, ank_r, L_THIGH, L_SHIN, p.knee_r)

    return SimpleNamespace(
        p=p, name=name, hip=hip, u=u, n=n, ns=ns, npv=npv, along=along,
        sh_c=sh_c, sh_l=sh_l, sh_r=sh_r, hip_l=hip_l, hip_r=hip_r,
        head_c=head_c, head_tilt=p.head_tilt,
        elbow_l=arm_l[0], hand_l=arm_l[1], elbow_r=arm_r[0], hand_r=arm_r[1],
        style_l=style_l, style_r=style_r, aim_l=aim_l, aim_r=aim_r,
        knee_l=knee_l, ank_l=ank_l, knee_r=knee_r, ank_r=ank_r,
        wave_dir=wave_dir, dir_sign=dir_sign, pt_local=pt_local,
    )


# ----------------------------------------------------------------------
# Painter: draws a solved rig through a pen
# ----------------------------------------------------------------------


class _Painter:
    def __init__(self, pen, x, ground, s, cols, variant, t):
        self.pen, self.x, self.ground, self.s = pen, x, ground, s
        self.c, self.variant, self.t = cols, variant, t

    # -- primitives (local units in, image pixels out) ------------------
    def P(self, p):
        return (self.x + p[0] * self.s, self.ground + p[1] * self.s)

    def stroke(self, pts, w, color=None, closed=False):
        self.pen.stroke([self.P(q) for q in pts], w * self.s,
                        color or self.c.ink, closed)

    def fill(self, pts, color):
        self.pen.poly([self.P(q) for q in pts], color)

    def shape(self, pts, fill="paper", w=LINE, color=None):
        if fill is not None:
            self.fill(pts, self.c.paper if fill == "paper" else fill)
        if w:
            self.stroke(pts, w, color, closed=True)

    def disc(self, p, r, color):
        self.pen.disc(self.P(p), r * self.s, color)

    def tube(self, pts, outer=LIMB_OUT, inner=LIMB_IN):
        self.stroke(pts, outer, self.c.ink)
        self.stroke(pts, inner, self.c.paper)

    # -- body parts ------------------------------------------------------
    def shadow(self, rig):
        p, c = rig.p, self.c
        k = _clamp(1.0 - p.air / 130.0, 0.6, 1.0)
        cx = rig.hip[0] * 0.5
        w = 44.0 * k
        self.fill(_ellipse(cx, 2.5, w, 5.5 * k, 36), c.shadow_fill)
        for dx, dy, ln in ((-0.18, 1.5, 0.95), (0.22, 5.0, 0.7), (-0.35, 8.0, 0.42)):
            a = cx + dx * w - ln * w
            b = cx + dx * w + ln * w
            self.stroke(_quad((a, dy), ((a + b) * 0.5, dy + 0.8), (b, dy), 8),
                        2.4, c.shadow_line)

    def leg(self, hip, knee, ank):
        self.tube(_round_corner(hip, knee, ank, 0.22))

    def shoe(self, ank, face, toe):
        rot = -toe * face
        pts = [_rot((ank[0] + lx * face, ank[1] + ly), ank, rot) for lx, ly in _SHOE]
        self.shape(_catmull(pts, 8, closed=True), "paper", LINE)

    def torso(self, rig):
        a = rig.along
        girl = self.variant == "girl"
        # spine joint and neck first so the capsules cover their ends
        self.tube([a(30.0), a(42.0)], LIMB_OUT, LIMB_IN)
        self.tube([a(118.0), a(131.0)], LIMB_OUT, LIMB_IN)
        pelvis = _tapered_capsule(a(0.0), 15.0, a(20.0), 13.0)
        self.shape(pelvis, "paper", LINE)
        top_r = 17.0 if girl else 19.0
        chest = _tapered_capsule(a(53.0), 15.0, a(103.0), top_r)
        self.shape(chest, "paper", LINE)

    # -- head ------------------------------------------------------------
    def head(self, rig):
        c = self.c
        hc, tilt = rig.head_c, rig.head_tilt

        def H(lx, ly):
            return _rot((hc[0] + lx, hc[1] + ly), hc, tilt)

        def Hs(pts):
            return [H(*q) for q in pts]

        girl = self.variant == "girl"
        p = rig.p

        if girl:
            back = [(-60, 46), (-68, 12), (-62, -26), (-38, -54), (0, -63),
                    (38, -54), (62, -26), (68, 12), (60, 46), (49, 54),
                    (43, 40), (30, 22), (0, 14), (-30, 22), (-43, 40), (-49, 54)]
            self.shape(_catmull(Hs(back), 8, True), "paper", LINE)

        head = _ellipse(hc[0], hc[1], HEAD_RX, HEAD_RY, 72, tilt)
        self.shape(head, "paper", LINE)

        # hair
        if girl:
            fringe = [(-54, -2), (-52, -30), (-32, -52), (0, -60), (32, -52),
                      (52, -30), (55, 0), (46, -12), (30, -26), (6, -30),
                      (-20, -26), (-40, -14)]
            self.shape(_catmull(Hs(fringe), 8, True), "paper", LINE)
            for a, b, m in (((-30, -50), (-44, -14), (-42, -34)),
                            ((-10, -54), (-30, -22), (-24, -40)),
                            ((14, -54), (2, -30), (12, -42))):
                self.stroke(_quad(H(*a), H(*m), H(*b), 8), LINE_FINE * 0.7)
        else:
            for bx, ang, ln, wd in ((-17, -38, 17, 5.2), (-6, -13, 24, 5.6),
                                    (6, 11, 22, 5.6), (17, 36, 16, 5.0)):
                by = -math.sqrt(max(0.0, 1 - (bx / HEAD_RX) ** 2)) * HEAD_RY + 3.5
                ra = math.radians(ang)
                tip = (bx + math.sin(ra) * ln, by - math.cos(ra) * ln)
                mid = (bx + math.sin(ra * 0.4) * ln * 0.55 + 3.0 * math.copysign(1, ang),
                       by - math.cos(ra * 0.4) * ln * 0.55)
                spine = _quad((bx, by), mid, tip, 10)
                left, right = [], []
                for i, q in enumerate(spine):
                    uu = i / (len(spine) - 1)
                    nx = spine[min(i + 1, len(spine) - 1)][0] - spine[max(i - 1, 0)][0]
                    ny = spine[min(i + 1, len(spine) - 1)][1] - spine[max(i - 1, 0)][1]
                    nl = math.hypot(nx, ny) or 1.0
                    wv = wd * 0.5 * (1 - uu) ** 0.8
                    left.append((q[0] - ny / nl * wv, q[1] + nx / nl * wv))
                    right.append((q[0] + ny / nl * wv, q[1] - nx / nl * wv))
                self.shape(Hs(left + right[::-1]), c.ink, 0)

        # glasses (boy) / lashes (girl) and eyes
        lens_c = ((-22, 4), (22, 4))
        lrx, lry = 19.0, 16.0
        expr = p.expr
        if not girl:
            for cx, cy in lens_c:
                ring = _ellipse(*H(cx, cy), lrx, lry, 40, tilt)
                self.shape(ring, "paper", 3.4)
            self.stroke(_quad(H(-4, 0), H(0, -4), H(4, 0), 8), 3.0)
            for sx in (-1, 1):
                self.stroke([H(sx * 40.5, 1), H(sx * 50.5, -3)], 2.8)
        for i, (cx, cy) in enumerate(lens_c):
            ex = cx
            if expr == "happy":
                arc = _quad(H(ex - 8, cy + 3), H(ex, cy - 7), H(ex + 8, cy + 3), 10)
                self.stroke(arc, 3.0)
            elif p.blink:
                self.stroke([H(ex - 7, cy + 1), H(ex + 7, cy + 1)], 2.8)
            else:
                gx = _clamp(p.glance[0], -2.0, 2.0) * 2.0
                gy = _clamp(p.glance[1], -2.0, 2.0) * 1.6
                r = 4.6 if expr != "surprise" else 3.4
                self.disc(H(ex + gx, cy + gy), r, c.ink)
                if girl and i == 0:
                    pass
            if girl and not (p.blink or expr == "happy"):
                self.stroke([H(ex + (-1 if i == 0 else 1) * 9, cy - 6),
                             H(ex + (-1 if i == 0 else 1) * 14, cy - 11)], 2.4)

        # brows only where they carry the expression
        brow = {
            "focus": (((-30, -17), (-22, -21), (-12, -15)), ((12, -15), (22, -21), (30, -17))),
            "surprise": (((-32, -22), (-22, -34), (-10, -25)), ((10, -25), (22, -34), (32, -22))),
            "think": (((-32, -20), (-22, -30), (-12, -22)), ((12, -17), (22, -20), (32, -23))),
        }.get(expr)
        if brow:
            for b in brow:
                self.stroke(_quad(H(*b[0]), H(*b[1]), H(*b[2]), 8), 2.8)

        # nose
        self.stroke(_quad(H(1, 11), H(6, 20), H(-1, 22), 8), 2.4)

        if p.blush:
            for sx in (-1, 1):
                self.fill(_ellipse(*H(sx * 36, 25), 8, 4.5, 20, tilt), c.blush)

        # mouth
        my = 31.0
        if expr in ("grin", "happy"):
            top = _quad(H(-13, my - 2), H(0, my - 0.5), H(13, my - 2), 10)
            bot = _cubic(H(13, my - 2), H(12, my + 11), H(-12, my + 11), H(-13, my - 2), 14)
            mouth = top + bot[1:-1]
            self.fill(mouth, c.mouth)
            teeth = top + _quad(H(12, my + 1.5), H(0, my + 3.2), H(-12, my + 1.5), 8)
            self.fill(teeth, c.paper)
            self.fill(_quad(H(-6, my + 9), H(0, my + 5), H(6, my + 9), 8)
                      + _quad(H(6, my + 9), H(0, my + 13), H(-6, my + 9), 8)[1:-1], c.tongue)
            self.stroke(mouth, 2.6, closed=True)
        elif expr == "smile":
            self.stroke(_quad(H(-11, my - 1), H(0, my + 7), H(11, my - 1), 12), 2.8)
        elif expr == "focus":
            self.stroke(_quad(H(-8, my + 1), H(1, my + 3), H(9, my - 1), 8), 2.8)
        elif expr == "think":
            self.stroke(_cubic(H(-8, my + 3), H(-2, my - 1), H(4, my + 4), H(10, my - 1), 12), 2.8)
        elif expr == "talk":
            if p.talk_open < 0.22:
                self.stroke(_quad(H(-10, my - 1), H(0, my + 5), H(10, my - 1), 10), 2.8)
            else:
                h = 4.0 + p.talk_open * 9.0
                top = _quad(H(-11, my - 1), H(0, my), H(11, my - 1), 8)
                bot = _cubic(H(11, my - 1), H(10, my + h), H(-10, my + h), H(-11, my - 1), 12)
                mouth = top + bot[1:-1]
                self.fill(mouth, c.mouth)
                self.stroke(mouth, 2.6, closed=True)
        elif expr == "surprise":
            self.shape(_ellipse(*H(0, my + 4), 6.5, 9.0, 28, tilt), c.mouth, 2.6)

        if p.sweat:
            sx, sy = H(40, -20)
            drop = (_cubic((sx, sy - 9), (sx + 2, sy - 3), (sx + 6, sy + 2), (sx + 4, sy + 6), 8)
                    + _cubic((sx + 4, sy + 6), (sx + 2, sy + 9), (sx - 2, sy + 9), (sx - 4, sy + 6), 8)[1:]
                    + _cubic((sx - 4, sy + 6), (sx - 6, sy + 2), (sx - 2, sy - 3), (sx, sy - 9), 8)[1:-1])
            self.shape(drop, c.sweat, 2.0)

    # -- hands -----------------------------------------------------------
    def hand(self, wrist, elbow, side, style, aim):
        ux, uy = aim if aim is not None else _unit(elbow, wrist)
        px, py = -uy, ux
        # thumb side: up when pointing sideways, otherwise toward the body
        if abs(py) > abs(px):
            if py < 0:
                px, py = -px, -py
        else:
            want = 1.0 if side == "left" else -1.0
            if px * want < 0:
                px, py = -px, -py
        px, py = -px, -py  # shapes are authored with the thumb on -across

        def Hp(a, b):
            a, b = a * HAND_SCALE, b * HAND_SCALE
            return (wrist[0] + ux * a + px * b, wrist[1] + uy * a + py * b)

        if style == "fist":
            thumb = _quad(Hp(4, -4), Hp(9, -10), Hp(14, -9), 8)
            self.tube(thumb, 8.4, 8.4 - 2 * LINE_FINE)
            self.shape(_catmull([Hp(*q) for q in _FIST], 8, True), "paper", LINE_FINE)
        elif style == "point":
            finger = [Hp(7, 0.5), Hp(25, 0.5)]
            self.tube(finger, 9.0, 9.0 - 2 * LINE_FINE)
            self.shape(_catmull([Hp(*q) for q in _FIST], 8, True), "paper", LINE_FINE)
            self.tube(_quad(Hp(4, -4), Hp(9, -9), Hp(13, -8), 8), 8.0, 8.0 - 2 * LINE_FINE)
        else:  # mitten
            thumb = _quad(Hp(3, -5), Hp(9, -12), Hp(16, -12), 8)
            self.tube(thumb, 8.6, 8.6 - 2 * LINE_FINE)
            self.shape(_catmull([Hp(*q) for q in _MITTEN], 8, True), "paper", LINE_FINE)

    # -- accents ---------------------------------------------------------
    def accents(self, rig):
        c, t = self.c, self.t
        name = rig.name
        hc = rig.head_c
        if name == "wave":
            hd, wd = rig.hand_r, rig.wave_dir
            base = math.degrees(math.atan2(wd[1], wd[0]))
            for r_arc in (34.0, 44.0):
                pts = []
                for k in range(9):
                    a = math.radians(base + 38 + k * 7.0)
                    pts.append((hd[0] + wd[0] * 14 + r_arc * math.cos(a),
                                hd[1] + wd[1] * 14 + r_arc * math.sin(a)))
                self.stroke(pts, 2.2, c.soft_ink)
        elif name == "think":
            fy = math.sin(t * 2.4) * 2.5
            for (dx, dy, r) in ((56, -58 + fy, 4.0), (72, -78 - fy, 7.0)):
                self.shape(_ellipse(hc[0] + dx, hc[1] + dy, r, r * 0.9, 24), "paper", 2.2, c.soft_ink)
        elif name == "celebrate":
            for (a, b, col) in (((-50, -76), (-62, -92), c.yellow),
                                ((0, -84), (0, -102), c.green),
                                ((50, -76), (62, -92), c.red)):
                self.stroke([(hc[0] + a[0], hc[1] + a[1]), (hc[0] + b[0], hc[1] + b[1])], 3.0, col)
        elif name == "react":
            for (a, b, col) in (((-56, -38), (-72, -48), c.red),
                                ((-60, -18), (-77, -22), c.yellow)):
                self.stroke([(hc[0] + a[0], hc[1] + a[1]), (hc[0] + b[0], hc[1] + b[1])], 3.0, col)
        elif name == "run":
            hip = rig.hip
            for dy, ln in ((-30, 46), (-80, 36), (-130, 26)):
                y = hip[1] + dy
                x0 = hip[0] - 62 - ln * 0.4
                self.stroke([(x0 - ln, y), (x0, y)], 2.6, c.soft_ink)

    # -- compose -----------------------------------------------------------
    def figure(self, rig):
        self.shadow(rig)
        self.leg(rig.hip_l, rig.knee_l, rig.ank_l)
        self.leg(rig.hip_r, rig.knee_r, rig.ank_r)
        p = rig.p
        self.shoe(rig.ank_l, p.face_l, p.toe_l)
        self.shoe(rig.ank_r, p.face_r, p.toe_r)
        self.torso(rig)
        self.head(rig)
        for side, sh, el, hd, style, aim in (
                ("left", rig.sh_l, rig.elbow_l, rig.hand_l, rig.style_l, rig.aim_l),
                ("right", rig.sh_r, rig.elbow_r, rig.hand_r, rig.style_r, rig.aim_r)):
            self.tube(_round_corner(sh, el, hd, 0.2))
            self.hand(hd, el, side, style, aim)
        self.accents(rig)


# ----------------------------------------------------------------------
# Public entry point
# ----------------------------------------------------------------------


def draw_character(d, theme, x, ground, scale, t, pose="idle",
                   point=None, poses=None, zoom=1.0, variant="boy", quality=4):
    """Draw a smooth, expressive stick-figure character onto ``d``.

    Poses (``POSES``): ``idle`` relaxed stance with breathing; ``point``
    reaches toward ``point`` (image pixels) with a focused face; ``wave``
    raised, waving hand and happy eyes; ``dance`` bounce, foot taps and
    raised index fingers; ``think`` hand-on-chin; ``walk`` counter-swinging
    stride; ``talk`` open-handed gestures and a moving mouth; ``celebrate``
    jump with both index fingers up; ``react`` startled recoil with a sweat
    drop; ``run`` forward-leaning sprint with pumping arms; ``cross`` arms
    folded; ``hips`` hands on hips.

    ``poses`` is an optional timeline ``[{"at": seconds, "pose": name}, ...]``.
    ``variant`` selects "boy" (glasses and hair tufts) or "girl" (bob hair).
    ``quality`` is the supersampling factor (1 disables anti-aliasing).
    """
    s = max(1e-4, float(scale) * float(zoom))
    name, lt = _resolve_pose(pose, poses, t)
    if variant not in VARIANTS:
        variant = "boy"

    ink = rgb(theme.ink)
    paper = rgb(theme.bg)
    cols = SimpleNamespace(
        ink=ink,
        paper=paper,
        soft_ink=rgb(mix(theme.ink, theme.bg, 0.4)),
        shadow_fill=rgb(mix(theme.bg, theme.ink, 0.07)),
        shadow_line=rgb(mix(theme.bg, theme.ink, 0.38)),
        mouth=rgb(PALETTE["mouth_dark"]),
        tongue=rgb(PALETTE["tongue"]),
        blush=rgb(mix(PALETTE["blush"], theme.bg, 0.55)),
        sweat=rgb(PALETTE["sweat"]),
        red=rgb(mix(PALETTE["warm_red"], theme.accent(0), 0.25)),
        green=rgb(mix(PALETTE["warm_green"], theme.accent(1), 0.25)),
        yellow=rgb(mix(PALETTE["warm_yellow"], theme.accent(2), 0.25)),
    )

    pt_local = None
    if point is not None:
        pt_local = ((point[0] - x) / s, (point[1] - ground) / s)

    rig = _solve(name, float(t), lt, pt_local, bool(poses))

    box = (x - 215 * s, ground - 490 * s, x + 215 * s, ground + 30 * s)

    def paint(pen):
        _Painter(pen, x, ground, s, cols, variant, float(t)).figure(rig)

    _with_pen(d, box, quality, paint)

    if name == "point" and point is not None:
        r = 6.0 * s
        pulse = 1.0 + 0.18 * math.sin(t * 5.0)
        m = r * 2.2
        pbox = (point[0] - m, point[1] - m, point[0] + m, point[1] + m)

        def ring(pen):
            pen.stroke(_ellipse(point[0], point[1], r * pulse, r * pulse, 40),
                       max(1.6, 1.8 * s), cols.red, closed=True)
            pen.disc(point, max(1.2, 1.4 * s), cols.red)

        _with_pen(d, pbox, quality, ring)
    return None


# ----------------------------------------------------------------------
# Preview sheet:  python figure_v4.py
# ----------------------------------------------------------------------
if __name__ == "__main__":
    import sys

    class _Theme:
        ink = "#15171C"
        bg = "#FFFFFF"

        @staticmethod
        def accent(i):
            return ["#D94E41", "#2E8B57", "#E6A82E"][i % 3]

    cols_n, cell_w, cell_h, sc = 4, 330, 440, 0.95
    names = list(POSES) + ["idle_girl", "talk_girl", "walk_girl", "wave_girl"]
    rows_n = math.ceil(len(names) / cols_n)
    sheet = Image.new("RGB", (cols_n * cell_w, rows_n * cell_h), "white")
    dd = ImageDraw.Draw(sheet)
    for i, nm in enumerate(names):
        base, _, var = nm.partition("_")
        cx = (i % cols_n) * cell_w + cell_w // 2
        gy = (i // cols_n) * cell_h + cell_h - 34
        tgt = (cx + 120, gy - 300) if base == "point" else None
        draw_character(dd, _Theme, cx, gy, sc, 1.3, pose=base, point=tgt,
                       variant=var or "boy")
    out = sys.argv[1] if len(sys.argv) > 1 else "figure_v4_preview.png"
    sheet.save(out)
    print("wrote", out)
