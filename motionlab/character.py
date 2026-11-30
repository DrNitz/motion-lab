"""Smooth, expressive character renderer for motionlab (v3)."""

import math
from PIL import ImageDraw
from .theme import rgb, mix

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
)

PALETTE = {
    "skin": "#D9A077",
    "skin_shade": "#C2855C",
    "hair": "#11131B",
    "hair_fade": "#4E413B",
    "veshti": "#F7F5F0",
    "veshti_fold": "#DDD8CC",
    "kasavu_gold": "#D4AF37",
    "kasavu_olive": "#9B873A",
    "phone_dark": "#252A37",
    "phone_cup": "#3E475C",
    "shoe_white": "#F7F5F0",
    "shoe_sole": "#DCD7CC",
    "mouth_dark": "#9E3B33",
    "tongue": "#E0786B",
    "blush": "#DF8275",
    "sweat": "#5B9BD5",
    "warm_red": "#D94E41",
    "warm_green": "#2E8B57",
    "warm_yellow": "#E6A82E",
}


def draw_character(d, theme, x, ground, scale, t, pose="idle",
                   point=None, poses=None, zoom=1.0):
    """Draw a smooth, expressive cartoon-stickman character onto PIL ImageDraw ``d``.

    Supported poses and facial expressions:
    - ``idle``: relaxed contrapposto stance with gentle breathing and soft ``smile``.
    - ``point``: leaning reach toward target with attentive ``focus`` expression.
    - ``wave``: raised oscillating hand wave with joyful curved eyes and ``grin``.
    - ``dance``: rhythmic bounce, knee groove, and raised index-finger ``grin``.
    - ``think``: hand-on-chin contemplative pose with asymmetric ``think`` face.
    - ``walk``: natural counter-swinging stride with steady ``smile``.
    - ``talk``: expressive mid-torso hand gestures with animated ``talk`` mouth.
    - ``celebrate``: buoyant cheer with raised index-pointing hands and radiant ``grin``.
    - ``react``: startled backward recoil with wide-eyed ``surprise`` and sweat mark.
    """
    s = max(1e-4, float(scale) * float(zoom))

    active_pose = pose
    pose_start = 0.0
    if poses:
        chosen = None
        for entry in poses:
            if entry.get("at", 0.0) <= t:
                chosen = entry
        if chosen is not None:
            active_pose = chosen.get("pose", pose)
            pose_start = float(chosen.get("at", 0.0))
    if active_pose not in POSES:
        active_pose = "idle"
    lt = max(0.0, float(t) - pose_start)

    ink = rgb(theme.ink)
    paper = rgb(theme.bg)
    soft_ink = rgb(mix(theme.ink, theme.bg, 0.35))
    shadow_col = rgb(mix(theme.bg, theme.ink, 0.12))

    skin = rgb(PALETTE["skin"])
    skin_shade = rgb(PALETTE["skin_shade"])
    hair_col = rgb(PALETTE["hair"])
    hair_fade = rgb(PALETTE["hair_fade"])
    veshti_col = rgb(PALETTE["veshti"])
    veshti_fold = rgb(PALETTE["veshti_fold"])
    kasavu_gold = rgb(PALETTE["kasavu_gold"])
    kasavu_olive = rgb(PALETTE["kasavu_olive"])
    phone_dark = rgb(PALETTE["phone_dark"])
    phone_cup = rgb(PALETTE["phone_cup"])
    shoe_white = rgb(PALETTE["shoe_white"])
    shoe_sole = rgb(PALETTE["shoe_sole"])
    mouth_dark = rgb(PALETTE["mouth_dark"])
    tongue_col = rgb(PALETTE["tongue"])
    blush_col = rgb(mix(PALETTE["blush"], PALETTE["skin"], 0.35))
    sweat_col = rgb(PALETTE["sweat"])
    warm_red = rgb(mix(PALETTE["warm_red"], theme.accent(0), 0.25))
    warm_green = rgb(mix(PALETTE["warm_green"], theme.accent(1), 0.25))
    warm_yellow = rgb(mix(PALETTE["warm_yellow"], theme.accent(2), 0.25))

    bob = 0.0

    def P(px, py):
        return (x + px * s, ground + (py + bob) * s)

    def hash01(seed, idx):
        n = ((seed * 374761393) + (idx * 668265263)) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        n = (n ^ (n >> 16)) & 0xFFFFFFFF
        return n / 4294967295.0

    def stroke_w(v):
        return max(1, int(round(v * s)))

    def cubic_bezier(p0, p1, p2, p3, steps=12):
        out = []
        for i in range(steps + 1):
            u = i / steps
            iu = 1.0 - u
            b0 = iu * iu * iu
            b1 = 3.0 * iu * iu * u
            b2 = 3.0 * iu * u * u
            b3 = u * u * u
            out.append((
                b0 * p0[0] + b1 * p1[0] + b2 * p2[0] + b3 * p3[0],
                b0 * p0[1] + b1 * p1[1] + b2 * p2[1] + b3 * p3[1],
            ))
        return out

    def quad_bezier(p0, p1, p2, steps=10):
        out = []
        for i in range(steps + 1):
            u = i / steps
            iu = 1.0 - u
            out.append((
                iu * iu * p0[0] + 2.0 * iu * u * p1[0] + u * u * p2[0],
                iu * iu * p0[1] + 2.0 * iu * u * p1[1] + u * u * p2[1],
            ))
        return out

    def catmull_rom(pts, steps=8, closed=False):
        n = len(pts)
        if n < 2:
            return list(pts)
        if n == 2:
            return quad_bezier(
                pts[0],
                ((pts[0][0] + pts[1][0]) * 0.5, (pts[0][1] + pts[1][1]) * 0.5),
                pts[1],
                steps=steps,
            )
        out = []
        count = n if closed else n - 1
        for i in range(count):
            p0 = pts[(i - 1) % n] if closed else pts[max(0, i - 1)]
            p1 = pts[i]
            p2 = pts[(i + 1) % n]
            p3 = pts[(i + 2) % n] if closed else pts[min(n - 1, i + 2)]
            for k in range(steps):
                u = k / steps
                u2 = u * u
                u3 = u2 * u
                qx = 0.5 * (
                    (2.0 * p1[0])
                    + (-p0[0] + p2[0]) * u
                    + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * u2
                    + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * u3
                )
                qy = 0.5 * (
                    (2.0 * p1[1])
                    + (-p0[1] + p2[1]) * u
                    + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * u2
                    + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * u3
                )
                out.append((qx, qy))
        if not closed:
            out.append(pts[-1])
        return out

    def smooth_drift(pts, seed=1, amp=0.22):
        # Low-frequency single-arch organic drift (never high-frequency kinks)
        n = len(pts)
        if n < 3 or amp <= 0.0:
            return pts
        p0, p1 = pts[0], pts[-1]
        dx = p1[0] - p0[0]
        dy = p1[1] - p0[1]
        dlen = math.hypot(dx, dy)
        if dlen < 1e-4:
            return pts
        nx, ny = -dy / dlen, dx / dlen
        sign = (hash01(seed, 1) - 0.5) * 2.0 * amp
        out = []
        for i, (px, py) in enumerate(pts):
            u = i / (n - 1)
            w = math.sin(math.pi * u) * sign
            out.append((px + nx * w, py + ny * w))
        return out

    def round_cap(pt, width, color):
        r = max(0.8, width * 0.48) * s
        cx, cy = P(pt[0], pt[1])
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)

    def pen_line(pts, width=2.4, color=ink, seed=1, amp=0.20, caps=True):
        if len(pts) < 2:
            return
        drifted = smooth_drift(pts, seed=seed, amp=amp)
        spts = [P(px, py) for px, py in drifted]
        w_px = stroke_w(width)
        d.line(spts, fill=color, width=w_px, joint="curve")
        if caps and w_px >= 2:
            round_cap(drifted[0], width, color)
            round_cap(drifted[-1], width, color)

    def pen_poly(pts, fill=None, outline=ink, width=2.1, seed=5, smooth=True):
        if len(pts) < 3:
            return
        cpts = catmull_rom(pts, steps=7, closed=True) if smooth else pts
        spts = [P(px, py) for px, py in cpts]
        if fill is not None:
            d.polygon(spts, fill=fill)
        if outline is not None:
            d.line(spts + [spts[0]], fill=outline, width=stroke_w(width), joint="curve")

    def pen_oval(cx, cy, rx, ry, angle_deg=0.0, fill=None, outline=ink,
                 width=2.1, seed=10, amp=0.22, steps=32):
        rad = math.radians(angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        p1 = hash01(seed, 1) * math.tau
        p2 = hash01(seed, 2) * math.tau
        spts = []
        for i in range(steps):
            th = (i / steps) * math.tau
            w = amp * (
                0.70 * math.sin(2.0 * th + p1)
                + 0.30 * math.sin(3.0 * th + p2)
            )
            lx = (rx + w) * math.cos(th)
            ly = (ry + w) * math.sin(th)
            wx = cx + lx * ca - ly * sa
            wy = cy + lx * sa + ly * ca
            spts.append(P(wx, wy))
        if fill is not None:
            d.polygon(spts, fill=fill)
        if outline is not None:
            d.line(spts + [spts[0]], fill=outline, width=stroke_w(width), joint="curve")

    def draw_capsule(p0, p1, radius, fill=skin, outline=ink, width=1.6, steps=10):
        # Smooth stadium/capsule shape with semicircular ends (ideal for fingers & cuffs)
        dx = p1[0] - p0[0]
        dy = p1[1] - p0[1]
        dlen = math.hypot(dx, dy)
        if dlen < 1e-4:
            pen_oval(p0[0], p0[1], radius, radius, fill=fill, outline=outline,
                     width=width, amp=0.0, steps=14)
            return
        ux, uy = dx / dlen, dy / dlen
        px, py = -uy, ux
        base_ang = math.atan2(uy, ux)
        pts = []
        for i in range(steps + 1):
            a = base_ang - math.pi * 0.5 + (i / steps) * math.pi
            pts.append((p1[0] + math.cos(a) * radius, p1[1] + math.sin(a) * radius))
        for i in range(steps + 1):
            a = base_ang + math.pi * 0.5 + (i / steps) * math.pi
            pts.append((p0[0] + math.cos(a) * radius, p0[1] + math.sin(a) * radius))
        spts = [P(qx, qy) for qx, qy in pts]
        if fill is not None:
            d.polygon(spts, fill=fill)
        if outline is not None:
            d.line(spts + [spts[0]], fill=outline, width=stroke_w(width), joint="curve")

    def solve_ik(ax, ay, bx, by, l1, l2, bend_dir=1.0):
        dx = bx - ax
        dy = by - ay
        raw_dist = math.hypot(dx, dy)
        min_d = abs(l1 - l2) + 0.5
        max_d = l1 + l2 - 0.1
        dist = max(min_d, min(max_d, raw_dist))
        if raw_dist > 1e-5:
            ux, uy = dx / raw_dist, dy / raw_dist
        else:
            ux, uy = 0.0, 1.0
        ex = ax + ux * dist
        ey = ay + uy * dist
        cos_a = (l1 * l1 + dist * dist - l2 * l2) / (2.0 * l1 * dist)
        alpha = math.acos(max(-1.0, min(1.0, cos_a)))
        base = math.atan2(uy, ux)
        theta = base + bend_dir * alpha
        jx = ax + l1 * math.cos(theta)
        jy = ay + l1 * math.sin(theta)
        return (jx, jy), (ex, ey)

    def solve_arm_ik(sh, target, l1, l2, side="right", forward_walk=False):
        cand_pos = solve_ik(sh[0], sh[1], target[0], target[1], l1, l2, bend_dir=1.0)
        cand_neg = solve_ik(sh[0], sh[1], target[0], target[1], l1, l2, bend_dir=-1.0)
        if forward_walk:
            return cand_pos if cand_pos[0][0] <= cand_neg[0][0] else cand_neg
        if side == "left":
            return cand_pos if cand_pos[0][0] <= cand_neg[0][0] else cand_neg
        else:
            return cand_pos if cand_pos[0][0] >= cand_neg[0][0] else cand_neg

    def draw_limb(p0, p1, p2, width=3.1, seed=20, curve_softness=0.22):
        # Smooth organic limb with rounded elbow/knee bend (no sharp polygon corner)
        v1x, v1y = p0[0] - p1[0], p0[1] - p1[1]
        v2x, v2y = p2[0] - p1[0], p2[1] - p1[1]
        d1 = math.hypot(v1x, v1y)
        d2 = math.hypot(v2x, v2y)
        if d1 > 1e-4 and d2 > 1e-4:
            trim = min(d1, d2) * curve_softness
            q_in = (p1[0] + (v1x / d1) * trim, p1[1] + (v1y / d1) * trim)
            q_out = (p1[0] + (v2x / d2) * trim, p1[1] + (v2y / d2) * trim)
            bend_arc = quad_bezier(q_in, p1, q_out, steps=8)
            upper = quad_bezier(
                p0,
                ((p0[0] + q_in[0]) * 0.5, (p0[1] + q_in[1]) * 0.5),
                q_in,
                steps=6,
            )
            lower = quad_bezier(
                q_out,
                ((q_out[0] + p2[0]) * 0.5, (q_out[1] + p2[1]) * 0.5),
                p2,
                steps=6,
            )
            pts = upper[:-1] + bend_arc + lower[1:]
        else:
            pts = quad_bezier(p0, p1, p2, steps=12)
        pen_line(pts, width=width, color=ink, seed=seed, amp=0.18, caps=True)

    def draw_hand(wrist, elbow, side="right", style="relaxed",
                  aim_dir=None, seed=40):
        dx = wrist[0] - elbow[0]
        dy = wrist[1] - elbow[1]
        dlen = math.hypot(dx, dy)
        if aim_dir is not None:
            ux, uy = aim_dir
        elif dlen > 1e-5:
            ux, uy = dx / dlen, dy / dlen
        else:
            ux, uy = (0.0, -1.0) if style == "index_up" else (0.0, 1.0)

        # Perpendicular vector pointing toward thumb side (inward)
        px, py = -uy, ux
        if side == "right" and px > 0:
            px, py = -px, -py
        if side == "left" and px < 0:
            px, py = -px, -py

        def Hpt(along, perp):
            return (wrist[0] + ux * along + px * perp,
                    wrist[1] + uy * along + py * perp)

        ang_deg = math.degrees(math.atan2(uy, ux))

        # Smooth rounded wristband matching 34765.jpg (dark on left, white on right)
        band_col = phone_dark if side == "left" else veshti_col
        draw_capsule(
            Hpt(0.2, -3.6), Hpt(0.2, 3.6), radius=2.3,
            fill=band_col, outline=ink, width=1.65, steps=8
        )

        if style in ("index_up", "point"):
            # Smooth rounded palm base
            palm_c = Hpt(7.2, 0.2)
            pen_oval(palm_c[0], palm_c[1], 7.4, 6.2, angle_deg=ang_deg, fill=skin,
                     outline=ink, width=1.85, seed=seed + 1, amp=0.15, steps=22)

            # Three smoothly rounded curled fingers (ring, middle, pinky)
            for idx_f, (f_len, f_off, f_rad) in enumerate((
                (11.5, 4.2, 2.05),
                (12.8, 1.4, 2.15),
                (12.2, -1.3, 2.15),
            )):
                draw_capsule(
                    Hpt(6.0, f_off), Hpt(f_len, f_off), radius=f_rad,
                    fill=skin, outline=ink, width=1.55, steps=8
                )

            # Extended round-tipped index finger
            draw_capsule(
                Hpt(7.0, -3.5), Hpt(20.5, -3.5), radius=2.25,
                fill=skin, outline=ink, width=1.75, steps=10
            )

            # Soft rounded thumb tucked on inner palm
            draw_capsule(
                Hpt(4.5, -4.8), Hpt(10.2, -7.2), radius=2.3,
                fill=skin, outline=ink, width=1.65, steps=8
            )

        elif style == "open":
            # Smooth rounded palm + 4 softly splayed round-tipped fingers + thumb
            palm_c = Hpt(6.8, 0.2)
            pen_oval(palm_c[0], palm_c[1], 7.2, 6.4, angle_deg=ang_deg, fill=skin,
                     outline=ink, width=1.85, seed=seed + 1, amp=0.15, steps=22)
            fingers = (
                (Hpt(8.5, -4.0), Hpt(17.5, -5.6), 2.05),
                (Hpt(9.5, -1.4), Hpt(19.2, -1.8), 2.15),
                (Hpt(9.2, 1.4), Hpt(18.5, 1.8), 2.10),
                (Hpt(8.0, 4.0), Hpt(15.8, 5.2), 1.95),
            )
            for p_base, p_tip, r_f in fingers:
                draw_capsule(p_base, p_tip, radius=r_f, fill=skin, outline=ink, width=1.55, steps=8)
            draw_capsule(
                Hpt(4.2, -4.8), Hpt(10.5, -9.2), radius=2.35,
                fill=skin, outline=ink, width=1.65, steps=8
            )

        else:  # relaxed / chin
            palm_c = Hpt(7.5, 0.0)
            pen_oval(palm_c[0], palm_c[1], 8.2, 6.0, angle_deg=ang_deg, fill=skin,
                     outline=ink, width=1.85, seed=seed + 1, amp=0.15, steps=24)
            # Soft curved finger-tuck arc inside hand
            arc1 = quad_bezier(Hpt(5.5, -2.5), Hpt(9.5, -1.5), Hpt(11.5, 1.5), steps=8)
            arc2 = quad_bezier(Hpt(5.0, 1.0), Hpt(8.5, 2.0), Hpt(10.0, 4.2), steps=8)
            pen_line(arc1, width=1.35, color=ink, seed=seed + 2, amp=0.05)
            pen_line(arc2, width=1.35, color=ink, seed=seed + 3, amp=0.05)

    def draw_sneaker(ankle, facing=1.0, angle_deg=0.0, seed=50):
        # Smooth curved white sneaker matching 34765.jpg
        rad = math.radians(angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)

        def Spt(lx, ly):
            wx = ankle[0] + (lx * facing) * ca - ly * sa
            wy = ankle[1] + (lx * facing) * sa + ly * ca
            return (wx, wy)

        # Build smooth closed sneaker silhouette using cubic Bezier segments
        c_heel_top = Spt(-9.5, 0.5)
        c_heel_bot = Spt(-11.5, 13.8)
        c_toe_bot = Spt(21.5, 13.8)
        c_toe_top = Spt(20.5, 6.0)
        c_tongue = Spt(2.0, -0.5)
        c_collar = Spt(-4.5, 1.2)

        shoe_outline = (
            cubic_bezier(c_heel_top, Spt(-12.5, 4.0), Spt(-13.2, 10.5), c_heel_bot, steps=8)
            + cubic_bezier(c_heel_bot, Spt(-2.0, 14.8), Spt(12.0, 14.8), c_toe_bot, steps=10)[1:]
            + cubic_bezier(c_toe_bot, Spt(24.8, 12.8), Spt(24.5, 7.5), c_toe_top, steps=8)[1:]
            + cubic_bezier(c_toe_top, Spt(14.5, 4.0), Spt(7.5, 1.2), c_tongue, steps=8)[1:]
            + cubic_bezier(c_tongue, Spt(-0.5, -1.5), Spt(-2.5, 0.8), c_collar, steps=6)[1:]
            + cubic_bezier(c_collar, Spt(-6.5, 1.5), Spt(-8.2, 0.2), c_heel_top, steps=5)[1:-1]
        )
        spts = [P(qx, qy) for qx, qy in shoe_outline]
        d.polygon(spts, fill=shoe_white)

        # Smooth midsole band
        sole_curve = cubic_bezier(Spt(-11.8, 10.6), Spt(-2.0, 11.4), Spt(12.0, 11.4), Spt(22.6, 10.6), steps=10)
        sole_bot = cubic_bezier(c_toe_bot, Spt(12.0, 14.8), Spt(-2.0, 14.8), c_heel_bot, steps=10)
        sole_spts = [P(qx, qy) for qx, qy in (sole_curve + sole_bot)]
        d.polygon(sole_spts, fill=shoe_sole)
        d.line([P(qx, qy) for qx, qy in sole_curve], fill=ink, width=stroke_w(1.5), joint="curve")

        # Main sneaker outline on top
        d.line(spts + [spts[0]], fill=ink, width=stroke_w(2.0), joint="curve")

        # Smooth toe cap curve & 3 rounded shoelace bars
        toe_cap = quad_bezier(Spt(15.2, 4.6), Spt(16.2, 7.6), Spt(14.8, 10.6), steps=7)
        pen_line(toe_cap, width=1.5, color=ink, seed=seed + 2, amp=0.05)
        for idx_l, (lx_a, ly_a) in enumerate(((3.4, 2.0), (6.7, 3.1), (10.0, 4.2))):
            lace = quad_bezier(
                Spt(lx_a, ly_a),
                Spt(lx_a - 1.5, ly_a + 1.6),
                Spt(lx_a - 2.4, ly_a + 3.4),
                steps=5,
            )
            pen_line(lace, width=1.55, color=ink, seed=seed + 3 + idx_l, amp=0.05)

    def rot_head(hx, hy, cx, cy, tilt_deg):
        rad = math.radians(tilt_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        return (cx + hx * ca - hy * sa, cy + hx * sa + hy * ca)

    def draw_head_and_face(head_cx, head_cy, tilt_deg, expr, blink=False,
                           talk_open=0.0, glance_x=0.0, glance_y=0.0,
                           cheek_tint=False, sweat=False):
        def H(lx, ly):
            return rot_head(lx, ly, head_cx, head_cy, tilt_deg)

        # 1. Ear on left/back side (matches 34765.jpg)
        ear_cx, ear_cy = H(-36.5, 4.5)
        pen_oval(ear_cx, ear_cy, 7.6, 9.4, angle_deg=tilt_deg - 8.0, fill=skin,
                 outline=ink, width=2.1, seed=290, amp=0.15, steps=22)
        ear_inner = quad_bezier(H(-34.2, 1.2), H(-38.0, 4.5), H(-34.2, 7.8), steps=7)
        pen_line(ear_inner, width=1.45, color=skin_shade, seed=291, amp=0.05)

        # 2. Main head oval (smooth 40-step curve)
        pen_oval(head_cx, head_cy, 36.5, 40.5, angle_deg=tilt_deg, fill=skin,
                 outline=ink, width=2.3, seed=100, amp=0.25, steps=40)

        # 3. Tapered fade & flowing tousled black hair locks (smooth Bezier curves, no triangles!)
        fade_curve = (
            cubic_bezier(H(-35.6, -4.0), H(-36.2, -14.0), H(-26.0, -25.0), H(0.0, -26.0), steps=10)
            + cubic_bezier(H(0.0, -26.0), H(26.0, -25.0), H(36.2, -14.0), H(35.6, -5.0), steps=10)[1:]
            + cubic_bezier(H(35.6, -5.0), H(26.0, -14.0), H(-26.0, -14.0), H(-35.6, -4.0), steps=10)[1:-1]
        )
        d.polygon([P(qx, qy) for qx, qy in fade_curve], fill=hair_fade)

        # Smooth flowing hair silhouette built from curved locks & swooping bangs
        hair_outline = (
            # Left temple up into curled side lock
            cubic_bezier(H(-36.2, -10.5), H(-42.5, -13.5), H(-43.5, -19.5), H(-37.5, -22.5), steps=8)
            # Upper-left swooping wave
            + cubic_bezier(H(-37.5, -22.5), H(-45.5, -28.0), H(-44.0, -36.5), H(-35.0, -38.5), steps=8)[1:]
            # Top-left tousled curl
            + cubic_bezier(H(-35.0, -38.5), H(-39.5, -47.5), H(-31.5, -52.5), H(-23.5, -47.5), steps=8)[1:]
            # Crown center-left wave
            + cubic_bezier(H(-23.5, -47.5), H(-20.0, -58.5), H(-9.5, -58.5), H(-4.5, -51.5), steps=8)[1:]
            # Crown center-right crest
            + cubic_bezier(H(-4.5, -51.5), H(1.5, -60.5), H(13.5, -59.0), H(16.5, -50.0), steps=8)[1:]
            # Top-right tousled curl
            + cubic_bezier(H(16.5, -50.0), H(25.5, -56.5), H(34.5, -51.5), H(31.5, -43.0), steps=8)[1:]
            # Upper-right swooping wave
            + cubic_bezier(H(31.5, -43.0), H(43.5, -43.5), H(44.5, -33.5), H(37.5, -29.5), steps=8)[1:]
            # Right side lock down to temple
            + cubic_bezier(H(37.5, -29.5), H(45.0, -24.5), H(42.5, -15.5), H(35.8, -10.5), steps=8)[1:]
            # Flowing curved bangs across forehead (right to left)
            + cubic_bezier(H(35.8, -10.5), H(31.0, -21.0), H(22.5, -26.5), H(14.5, -22.0), steps=8)[1:]
            + cubic_bezier(H(14.5, -22.0), H(8.5, -27.5), H(1.5, -27.5), H(-3.5, -22.5), steps=7)[1:]
            + cubic_bezier(H(-3.5, -22.5), H(-12.5, -27.5), H(-26.5, -25.0), H(-36.2, -10.5), steps=9)[1:-1]
        )
        h_spts = [P(qx, qy) for qx, qy in hair_outline]
        d.polygon(h_spts, fill=hair_col)
        d.line(h_spts + [h_spts[0]], fill=ink, width=stroke_w(2.05), joint="curve")

        # 4. Eyes
        eye_y = -3.5
        left_ex, right_ex = -13.0, 13.0
        if blink or expr == "happy_arcs":
            for idx_e, ex in enumerate((left_ex, right_ex)):
                if blink and expr != "happy_arcs":
                    lid = quad_bezier(H(ex - 5.5, eye_y), H(ex, eye_y + 2.2), H(ex + 5.5, eye_y), steps=8)
                    pen_line(lid, width=2.1, color=ink, seed=300 + idx_e, amp=0.05)
                else:
                    arc = quad_bezier(H(ex - 6.5, eye_y + 1.5), H(ex, eye_y - 5.2), H(ex + 6.5, eye_y + 1.5), steps=10)
                    pen_line(arc, width=2.45, color=ink, seed=302 + idx_e, amp=0.05)
        else:
            erx, ery = 5.0, 6.0
            pr = 2.2
            if expr == "focus":
                ery = 4.8
            elif expr == "surprise":
                erx, ery = 5.8, 7.2
                pr = 1.7

            for idx_e, ex in enumerate((left_ex, right_ex)):
                ecx, ecy = H(ex, eye_y)
                pen_oval(ecx, ecy, erx, ery, angle_deg=tilt_deg, fill=paper,
                         outline=ink, width=1.85, seed=310 + idx_e, amp=0.12, steps=22)
                px_off = max(-2.0, min(2.0, glance_x))
                py_off = max(-2.0, min(2.0, glance_y))
                pcx, pcy = H(ex + px_off, eye_y + py_off)
                pen_oval(pcx, pcy, pr, pr * 1.15, angle_deg=tilt_deg, fill=ink,
                         outline=None, width=1.0, seed=320 + idx_e, amp=0.0, steps=16)

        # 5. Smooth curved Eyebrows
        if expr in ("happy_arcs", "grin"):
            b_l = quad_bezier(H(-19.5, -13.2), H(-13.0, -18.2), H(-6.5, -14.0), steps=8)
            b_r = quad_bezier(H(6.5, -14.0), H(13.0, -18.2), H(19.5, -13.2), steps=8)
            pen_line(b_l, width=2.3, color=ink, seed=334, amp=0.05)
            pen_line(b_r, width=2.3, color=ink, seed=335, amp=0.05)
        elif expr == "smile":
            b_l = quad_bezier(H(-19.0, -12.6), H(-13.0, -16.0), H(-7.0, -13.0), steps=8)
            b_r = quad_bezier(H(7.0, -12.8), H(13.0, -15.6), H(19.0, -12.4), steps=8)
            pen_line(b_l, width=2.1, color=ink, seed=330, amp=0.05)
            pen_line(b_r, width=2.1, color=ink, seed=331, amp=0.05)
        elif expr == "focus":
            b_l = quad_bezier(H(-19.0, -13.5), H(-13.0, -16.2), H(-7.0, -12.2), steps=8)
            b_r = quad_bezier(H(7.0, -11.0), H(13.0, -13.8), H(19.0, -11.6), steps=8)
            pen_line(b_l, width=2.2, color=ink, seed=332, amp=0.05)
            pen_line(b_r, width=2.2, color=ink, seed=333, amp=0.05)
        elif expr == "think":
            b_l = quad_bezier(H(-19.0, -14.6), H(-13.0, -18.8), H(-7.0, -14.6), steps=8)
            b_r = quad_bezier(H(7.0, -10.5), H(13.0, -12.4), H(19.0, -13.2), steps=8)
            pen_line(b_l, width=2.15, color=ink, seed=336, amp=0.05)
            pen_line(b_r, width=2.15, color=ink, seed=337, amp=0.05)
        elif expr == "talk":
            lift = talk_open * 2.0
            b_l = quad_bezier(H(-19.0, -13.0 - lift), H(-13.0, -16.4 - lift), H(-7.0, -13.0 - lift), steps=8)
            b_r = quad_bezier(H(7.0, -12.6 - lift * 0.7), H(13.0, -15.8 - lift * 0.7), H(19.0, -12.4 - lift * 0.7), steps=8)
            pen_line(b_l, width=2.1, color=ink, seed=338, amp=0.05)
            pen_line(b_r, width=2.1, color=ink, seed=339, amp=0.05)
        elif expr == "surprise":
            b_l = quad_bezier(H(-19.5, -14.8), H(-13.0, -20.5), H(-6.5, -15.6), steps=8)
            b_r = quad_bezier(H(6.5, -15.6), H(13.0, -20.5), H(19.5, -14.8), steps=8)
            pen_line(b_l, width=2.2, color=ink, seed=340, amp=0.05)
            pen_line(b_r, width=2.2, color=ink, seed=341, amp=0.05)

        # 6. Smooth curved nose
        nose_pts = quad_bezier(H(0.5, -1.0), H(3.2, 3.8), H(-0.5, 5.2), steps=7)
        pen_line(nose_pts, width=1.6, color=skin_shade, seed=350, amp=0.05)

        # 7. Cheek tint
        if cheek_tint:
            for idx_c, cx_off in enumerate((-19.0, 19.0)):
                ccx, ccy = H(cx_off, 5.0)
                pen_oval(ccx, ccy, 4.6, 2.5, angle_deg=tilt_deg, fill=blush_col,
                         outline=None, width=1.0, seed=355 + idx_c, amp=0.0, steps=14)

        # 8. Smooth curved Mouth (D-shaped grin with teeth & tongue matching 34765.jpg)
        my = 14.5
        if expr in ("grin", "happy_arcs"):
            m_top = quad_bezier(H(-12.5, my - 1.5), H(0.0, my - 0.2), H(12.5, my - 1.5), steps=10)
            m_bot = cubic_bezier(
                H(12.5, my - 1.5),
                H(11.8, my + 7.5),
                H(-11.8, my + 7.5),
                H(-12.5, my - 1.5),
                steps=14,
            )
            m_full = m_top + m_bot[1:-1]
            m_spts = [P(qx, qy) for qx, qy in m_full]
            d.polygon(m_spts, fill=mouth_dark)

            # Upper teeth band
            t_bot = quad_bezier(H(11.2, my + 1.4), H(0.0, my + 2.2), H(-11.2, my + 1.4), steps=8)
            t_spts = [P(qx, qy) for qx, qy in (m_top + t_bot)]
            d.polygon(t_spts, fill=paper)

            # Rounded tongue curve
            tg_top = quad_bezier(H(-6.5, my + 6.2), H(0.0, my + 4.4), H(6.5, my + 6.2), steps=8)
            tg_bot = quad_bezier(H(6.5, my + 6.2), H(0.0, my + 9.4), H(-6.5, my + 6.2), steps=8)
            d.polygon([P(qx, qy) for qx, qy in (tg_top + tg_bot[1:-1])], fill=tongue_col)

            d.line(m_spts + [m_spts[0]], fill=ink, width=stroke_w(1.9), joint="curve")

        elif expr == "smile":
            sm = quad_bezier(H(-10.0, my - 1.2), H(0.0, my + 4.2), H(10.0, my - 1.2), steps=10)
            pen_line(sm, width=2.1, color=ink, seed=360, amp=0.05)
        elif expr == "focus":
            fc = quad_bezier(H(-7.5, my + 0.6), H(0.5, my + 2.0), H(8.5, my - 0.8), steps=8)
            pen_line(fc, width=2.1, color=ink, seed=361, amp=0.05)
        elif expr == "think":
            tk = cubic_bezier(H(-6.5, my + 2.2), H(-1.5, my - 0.2), H(4.0, my + 2.2), H(8.5, my - 0.6), steps=10)
            pen_line(tk, width=2.1, color=ink, seed=365, amp=0.05)
        elif expr == "talk":
            if talk_open < 0.22:
                sm = quad_bezier(H(-9.0, my - 0.6), H(0.0, my + 2.8), H(9.0, my - 0.6), steps=8)
                pen_line(sm, width=2.1, color=ink, seed=366, amp=0.05)
            else:
                h_open = 3.2 + talk_open * 6.8
                m_top = quad_bezier(H(-10.5, my - 1.0), H(0.0, my - 0.2), H(10.5, my - 1.0), steps=8)
                m_bot = cubic_bezier(
                    H(10.5, my - 1.0),
                    H(9.5, my + h_open),
                    H(-9.5, my + h_open),
                    H(-10.5, my - 1.0),
                    steps=12,
                )
                m_spts = [P(qx, qy) for qx, qy in (m_top + m_bot[1:-1])]
                d.polygon(m_spts, fill=mouth_dark)
                d.line(m_spts + [m_spts[0]], fill=ink, width=stroke_w(1.85), joint="curve")
        elif expr == "surprise":
            mcx, mcy = H(0.0, my + 3.0)
            pen_oval(mcx, mcy, 6.8, 9.2, angle_deg=tilt_deg, fill=mouth_dark,
                     outline=ink, width=2.0, seed=368, amp=0.1, steps=22)

        # 9. Smooth teardrop sweat drop on strong beats
        if sweat:
            sx, sy = H(28.0, -14.0)
            drop = (
                cubic_bezier((sx, sy - 7.5), (sx + 2.0, sy - 3.0), (sx + 5.2, sy + 1.0), (sx + 3.6, sy + 4.8), steps=7)
                + cubic_bezier((sx + 3.6, sy + 4.8), (sx + 1.8, sy + 7.2), (sx - 1.8, sy + 7.2), (sx - 3.6, sy + 4.8), steps=6)[1:]
                + cubic_bezier((sx - 3.6, sy + 4.8), (sx - 5.2, sy + 1.0), (sx - 2.0, sy - 3.0), (sx, sy - 7.5), steps=7)[1:-1]
            )
            d_spts = [P(qx, qy) for qx, qy in drop]
            d.polygon(d_spts, fill=sweat_col)
            d.line(d_spts + [d_spts[0]], fill=ink, width=stroke_w(1.4), joint="curve")

    # ------------------------------------------------------------------
    # Proportions & pose kinematics (~372 local units tall, y=0 at feet)
    # ------------------------------------------------------------------
    L_THIGH = 70.0
    L_SHIN = 70.0
    L_UPPER_ARM = 50.0
    L_FOREARM = 46.0

    blink_cycle = (t * 0.97 + 0.4) % 3.6
    is_blink = blink_cycle < 0.14

    hip_cx = 1.5
    hip_cy = -152.0
    pelvis_tilt_deg = 2.0
    lean_deg = -1.0
    head_tilt = -2.0
    expr = "smile"
    talk_open = 0.0
    glance_x = 0.4
    glance_y = 0.0
    cheek_tint = False
    show_sweat = False

    foot_l = (-22.0, -14.5)
    foot_r = (21.0, -14.5)
    foot_l_facing = -1.0
    foot_r_facing = 1.0
    foot_l_ang = 0.0
    foot_r_ang = 0.0
    knee_l_dir = 1.0
    knee_r_dir = -1.0

    hand_l_style = "relaxed"
    hand_r_style = "relaxed"
    aim_l = None
    aim_r = None
    walk_arms = False

    pt_local = None
    if point is not None:
        pt_local = ((point[0] - x) / s, (point[1] - ground) / s)

    if active_pose == "idle":
        breath = 0.5 + 0.5 * math.sin(t * 2.3)
        bob = -1.5 * breath
        hip_cx = 1.5 + math.sin(t * 1.15) * 1.0
        pelvis_tilt_deg = 2.0
        lean_deg = -1.0 + math.sin(t * 1.15) * 0.7
        head_tilt = -2.0 + math.sin(t * 1.4) * 1.1
        expr = "smile"

    elif active_pose == "point":
        dir_sign = -1.0 if (pt_local is not None and pt_local[0] < -4.0) else 1.0
        bob = -1.0 * (0.5 + 0.5 * math.sin(t * 2.5))
        hip_cx = 3.5 * dir_sign
        pelvis_tilt_deg = 2.0 * dir_sign
        lean_deg = 6.0 * dir_sign
        head_tilt = 3.5 * dir_sign
        expr = "focus"
        if pt_local is not None:
            dx_eye = pt_local[0] - hip_cx
            dy_eye = (pt_local[1] - bob) - (-308.0)
            dist_eye = max(1.0, math.hypot(dx_eye, dy_eye))
            glance_x = (dx_eye / dist_eye) * 2.0
            glance_y = (dy_eye / dist_eye) * 1.8
        else:
            glance_x = 1.8 * dir_sign
            glance_y = -0.4
        if dir_sign > 0:
            hand_r_style = "point"
        else:
            hand_l_style = "point"

    elif active_pose == "wave":
        bob = -2.2 * abs(math.sin(t * 3.8))
        hip_cx = 2.0
        pelvis_tilt_deg = 2.0
        lean_deg = -2.2
        head_tilt = 5.0 + math.sin(t * 3.8) * 1.8
        expr = "happy_arcs"
        cheek_tint = True
        hand_r_style = "open"

    elif active_pose == "dance":
        beat = t * 5.2
        sway = math.sin(beat)
        bounce = abs(math.sin(beat))
        bob = -9.0 * bounce
        hip_cx = sway * 6.0
        pelvis_tilt_deg = sway * 4.5
        lean_deg = -sway * 5.5
        head_tilt = sway * 7.0
        expr = "happy_arcs"
        cheek_tint = True
        step_lift_l = max(0.0, sway) * 8.0
        step_lift_r = max(0.0, -sway) * 8.0
        foot_l = (-23.0 + sway * 4.0, -14.5 - step_lift_l)
        foot_r = (23.0 + sway * 4.0, -14.5 - step_lift_r)
        foot_l_ang = sway * 5.0
        foot_r_ang = sway * 5.0
        hand_l_style = "index_up"
        hand_r_style = "index_up"

    elif active_pose == "think":
        bob = -1.0 * (0.5 + 0.5 * math.sin(t * 2.0))
        hip_cx = -2.0
        pelvis_tilt_deg = -2.0
        lean_deg = -2.8
        head_tilt = -6.5 + math.sin(t * 1.8) * 1.0
        expr = "think"
        glance_x = 1.5
        glance_y = -1.5

    elif active_pose == "walk":
        phase = t * 5.8
        swing = math.sin(phase)
        bob = -6.5 * abs(swing)
        hip_cx = 1.5
        pelvis_tilt_deg = swing * 3.0
        lean_deg = 6.0
        head_tilt = 1.5 + math.cos(phase * 2.0) * 1.0
        expr = "smile"
        glance_x = 1.4
        stride = 26.0
        lx = -swing * stride
        rx = swing * stride
        ly = -14.5 - max(0.0, -math.cos(phase)) * 15.0
        ry = -14.5 - max(0.0, math.cos(phase)) * 15.0
        foot_l = (lx, ly)
        foot_r = (rx, ry)
        foot_l_facing = 1.0
        foot_r_facing = 1.0
        foot_l_ang = max(0.0, -math.cos(phase)) * 14.0
        foot_r_ang = max(0.0, math.cos(phase)) * 14.0
        knee_l_dir = -1.0
        knee_r_dir = -1.0
        walk_arms = True

    elif active_pose == "talk":
        bob = -1.6 * (0.5 + 0.5 * math.sin(t * 3.2))
        hip_cx = 1.5 + math.sin(t * 1.7) * 2.0
        pelvis_tilt_deg = 2.0
        lean_deg = 1.2 + math.sin(t * 1.7) * 1.2
        head_tilt = math.sin(t * 2.9) * 3.0
        expr = "talk"
        talk_open = min(1.0, abs(math.sin(t * 9.2) * 0.65 + math.sin(t * 14.5) * 0.35))
        glance_x = 0.6
        hand_l_style = "open"
        hand_r_style = "open"

    elif active_pose == "celebrate":
        bounce = abs(math.sin(t * 5.8))
        bob = -10.5 * bounce
        hip_cx = math.sin(t * 2.9) * 2.5
        pelvis_tilt_deg = 0.0
        lean_deg = -1.2
        head_tilt = math.sin(t * 5.8) * 3.8
        expr = "happy_arcs"
        cheek_tint = True
        is_blink = False
        foot_l = (-23.0, -14.5 - bounce * 4.0)
        foot_r = (23.0, -14.5 - bounce * 4.0)
        hand_l_style = "index_up"
        hand_r_style = "index_up"

    elif active_pose == "react":
        recoil = math.exp(-lt * 4.0) if poses else (0.5 + 0.5 * math.sin(t * 4.0))
        bob = 5.0 * recoil + 1.2 * math.sin(t * 9.0)
        hip_cx = -5.0 - 2.5 * recoil
        pelvis_tilt_deg = -2.0
        lean_deg = -7.0 - 2.5 * recoil
        head_tilt = 4.5 + 2.0 * recoil
        expr = "surprise"
        is_blink = False
        glance_x = 1.0
        glance_y = 0.4
        show_sweat = True
        foot_l = (-25.0, -14.5)
        foot_r = (20.0, -14.5)
        hand_l_style = "open"
        hand_r_style = "open"

    # ------------------------------------------------------------------
    # Torso, shoulders, neck, and head anchors
    # ------------------------------------------------------------------
    torso_len = 104.0
    lean_rad = math.radians(lean_deg)
    sh_cx = hip_cx + math.sin(lean_rad) * torso_len
    sh_cy = hip_cy - math.cos(lean_rad) * torso_len

    hip_span = 14.5
    pelv_rad = math.radians(pelvis_tilt_deg)
    hip_l = (hip_cx - math.cos(pelv_rad) * hip_span,
             hip_cy - math.sin(pelv_rad) * hip_span)
    hip_r = (hip_cx + math.cos(pelv_rad) * hip_span,
             hip_cy + math.sin(pelv_rad) * hip_span)

    sh_span = 18.5
    sh_tilt_rad = math.radians(lean_deg * 0.5)
    sh_l = (sh_cx - math.cos(sh_tilt_rad) * sh_span,
            sh_cy - math.sin(sh_tilt_rad) * sh_span)
    sh_r = (sh_cx + math.cos(sh_tilt_rad) * sh_span,
            sh_cy + math.sin(sh_tilt_rad) * sh_span)

    neck_top_x = sh_cx + math.sin(lean_rad) * 14.0
    neck_top_y = sh_cy - math.cos(lean_rad) * 14.0

    head_rad = math.radians(lean_deg * 0.65 + head_tilt * 0.35)
    head_cx = neck_top_x + math.sin(head_rad) * 39.0
    head_cy = neck_top_y - math.cos(head_rad) * 39.0

    # ------------------------------------------------------------------
    # Arm targets & outward-guaranteed 2-bone IK
    # ------------------------------------------------------------------
    if active_pose == "point":
        dir_sign = -1.0 if (pt_local is not None and pt_local[0] < -4.0) else 1.0
        if pt_local is not None:
            tx = pt_local[0]
            ty = pt_local[1] - bob
        else:
            tx = 112.0 * dir_sign
            ty = -246.0
        pulse = math.sin(t * 5.0) * 1.5 * dir_sign
        if dir_sign > 0:
            dx_t = (tx + pulse) - sh_r[0]
            dy_t = ty - sh_r[1]
            d_t = max(1e-4, math.hypot(dx_t, dy_t))
            ux_t, uy_t = dx_t / d_t, dy_t / d_t
            aim_r = (ux_t, uy_t)
            reach_d = min(L_UPPER_ARM + L_FOREARM - 2.0, max(35.0, d_t - 20.0))
            hand_r_target = (sh_r[0] + ux_t * reach_d, sh_r[1] + uy_t * reach_d)
            hand_l_target = (hip_l[0] - 11.0, hip_l[1] - 4.0)
        else:
            dx_t = (tx + pulse) - sh_l[0]
            dy_t = ty - sh_l[1]
            d_t = max(1e-4, math.hypot(dx_t, dy_t))
            ux_t, uy_t = dx_t / d_t, dy_t / d_t
            aim_l = (ux_t, uy_t)
            reach_d = min(L_UPPER_ARM + L_FOREARM - 2.0, max(35.0, d_t - 20.0))
            hand_l_target = (sh_l[0] + ux_t * reach_d, sh_l[1] + uy_t * reach_d)
            hand_r_target = (hip_r[0] + 11.0, hip_r[1] - 4.0)

    elif active_pose == "wave":
        wave_ang = math.sin(t * 7.5) * 0.36
        el_r_fixed = (sh_r[0] + 38.0, sh_r[1] - 18.0)
        hand_r_target = (
            el_r_fixed[0] + math.sin(wave_ang + 0.25) * (L_FOREARM - 1.0),
            el_r_fixed[1] - math.cos(wave_ang + 0.25) * (L_FOREARM - 1.0),
        )
        hand_l_target = (hip_l[0] - 11.0, hip_l[1] - 4.0)

    elif active_pose == "dance":
        beat = t * 5.2
        s_b = math.sin(beat)
        c_b = math.cos(beat)
        hand_l_target = (sh_l[0] - 46.0 + s_b * 8.0, sh_l[1] - 42.0 - c_b * 8.0)
        hand_r_target = (sh_r[0] + 46.0 + s_b * 8.0, sh_r[1] - 42.0 + c_b * 8.0)
        aim_l = (0.0, -1.0)
        aim_r = (0.0, -1.0)

    elif active_pose == "think":
        hand_l_target = (sh_r[0] - 8.0, sh_r[1] + 54.0)
        chin_x = head_cx + math.sin(math.radians(head_tilt)) * 37.0 + 6.0
        chin_y = head_cy + math.cos(math.radians(head_tilt)) * 37.0 + 1.0
        hand_r_target = (chin_x, chin_y + math.sin(t * 3.0) * 1.2)

    elif active_pose == "walk":
        phase = t * 5.8
        swing = math.sin(phase)
        hand_l_target = (sh_l[0] + swing * 30.0, sh_l[1] + 86.0 - abs(swing) * 7.0)
        hand_r_target = (sh_r[0] - swing * 30.0, sh_r[1] + 86.0 - abs(swing) * 7.0)

    elif active_pose == "talk":
        g1 = math.sin(t * 4.2)
        g2 = math.cos(t * 3.4)
        hand_l_target = (sh_l[0] - 28.0 + g1 * 7.0, sh_l[1] + 44.0 + g2 * 8.0)
        hand_r_target = (sh_r[0] + 30.0 - g2 * 8.0, sh_r[1] + 40.0 + g1 * 9.0)

    elif active_pose == "celebrate":
        pump = math.sin(t * 5.8) * 5.0
        hand_l_target = (sh_l[0] - 48.0, sh_l[1] - 52.0 + pump)
        hand_r_target = (sh_r[0] + 48.0, sh_r[1] - 52.0 + pump)
        aim_l = (0.0, -1.0)
        aim_r = (0.0, -1.0)

    elif active_pose == "react":
        hand_l_target = (sh_l[0] - 44.0, sh_l[1] - 24.0)
        hand_r_target = (sh_r[0] + 44.0, sh_r[1] - 28.0)

    else:  # idle
        sway = math.sin(t * 2.3) * 1.2
        hand_l_target = (hip_l[0] - 11.0 - sway, hip_l[1] - 5.0)
        hand_r_target = (hip_r[0] + 11.0 + sway, hip_r[1] - 4.0)

    elbow_l, hand_l = solve_arm_ik(
        sh_l, hand_l_target, L_UPPER_ARM, L_FOREARM,
        side="left", forward_walk=walk_arms
    )
    elbow_r, hand_r = solve_arm_ik(
        sh_r, hand_r_target, L_UPPER_ARM, L_FOREARM,
        side="right", forward_walk=walk_arms
    )

    knee_l, ankle_l = solve_ik(
        hip_l[0], hip_l[1], foot_l[0], foot_l[1],
        L_THIGH, L_SHIN, bend_dir=knee_l_dir
    )
    knee_r, ankle_r = solve_ik(
        hip_r[0], hip_r[1], foot_r[0], foot_r[1],
        L_THIGH, L_SHIN, bend_dir=knee_r_dir
    )

    # ------------------------------------------------------------------
    # Render back-to-front with smooth curved contours
    # ------------------------------------------------------------------
    # 1. Ground shadow (fixed at y=0, unaffected by vertical bob)
    shadow_w = max(26.0, 36.0 + bob * 0.45)
    sh_pts = []
    for i in range(24):
        th = (i / 24.0) * math.tau
        sh_pts.append((x + (hip_cx * 0.5 + shadow_w * math.cos(th)) * s,
                       ground + (3.4 * math.sin(th)) * s))
    d.polygon(sh_pts, fill=shadow_col)

    # 2. Back arm (left arm)
    draw_limb(sh_l, elbow_l, hand_l, width=3.0, seed=60)
    draw_hand(hand_l, elbow_l, side="left", style=hand_l_style, aim_dir=aim_l, seed=65)

    # 3. Smooth stick legs & rounded white sneakers
    draw_limb(hip_l, knee_l, ankle_l, width=3.15, seed=70, curve_softness=0.25)
    draw_sneaker(ankle_l, facing=foot_l_facing, angle_deg=foot_l_ang, seed=75)

    draw_limb(hip_r, knee_r, ankle_r, width=3.15, seed=80, curve_softness=0.25)
    draw_sneaker(ankle_r, facing=foot_r_facing, angle_deg=foot_r_ang, seed=85)

    # 4. Smooth tan bare torso & neck (no boxy trapezoid corners)
    neck_bot_l = (sh_cx - 7.5, sh_cy + 1.5)
    neck_bot_r = (sh_cx + 7.5, sh_cy + 1.5)
    neck_top_l = (neck_top_x - 6.8, neck_top_y - 12.0)
    neck_top_r = (neck_top_x + 6.8, neck_top_y - 12.0)
    neck_outline = (
        quad_bezier(neck_bot_l, ((neck_bot_l[0] + neck_top_l[0]) * 0.5 + 0.6, (neck_bot_l[1] + neck_top_l[1]) * 0.5), neck_top_l, steps=6)
        + [neck_top_r]
        + quad_bezier(neck_top_r, ((neck_bot_r[0] + neck_top_r[0]) * 0.5 - 0.6, (neck_bot_r[1] + neck_top_r[1]) * 0.5), neck_bot_r, steps=6)[1:]
    )
    n_spts = [P(qx, qy) for qx, qy in neck_outline]
    d.polygon(n_spts, fill=skin)
    d.line(n_spts + [n_spts[0]], fill=ink, width=stroke_w(2.0), joint="curve")

    waist_l = (sh_l[0] * 0.35 + hip_l[0] * 0.65 + 1.8, sh_l[1] * 0.35 + hip_l[1] * 0.65)
    waist_r = (sh_r[0] * 0.35 + hip_r[0] * 0.65 - 1.8, sh_r[1] * 0.35 + hip_r[1] * 0.65)
    torso_outline = (
        # Rounded left shoulder cap -> soft waist -> hip
        cubic_bezier(
            (sh_cx - 8.0, sh_cy - 1.5),
            (sh_l[0] - 3.5, sh_l[1] - 1.5),
            (sh_l[0] - 2.5, sh_l[1] + 10.0),
            waist_l,
            steps=10,
        )
        + quad_bezier(waist_l, ((waist_l[0] + hip_l[0]) * 0.5, (waist_l[1] + hip_l[1]) * 0.5), hip_l, steps=6)[1:]
        + [hip_r]
        + quad_bezier(hip_r, ((waist_r[0] + hip_r[0]) * 0.5, (waist_r[1] + hip_r[1]) * 0.5), waist_r, steps=6)[1:]
        # Soft waist -> rounded right shoulder cap
        + cubic_bezier(
            waist_r,
            (sh_r[0] + 2.5, sh_r[1] + 10.0),
            (sh_r[0] + 3.5, sh_r[1] - 1.5),
            (sh_cx + 8.0, sh_cy - 1.5),
            steps=10,
        )[1:]
        + quad_bezier((sh_cx + 8.0, sh_cy - 1.5), (sh_cx, sh_cy + 1.0), (sh_cx - 8.0, sh_cy - 1.5), steps=6)[1:-1]
    )
    t_spts = [P(qx, qy) for qx, qy in torso_outline]
    d.polygon(t_spts, fill=skin)
    d.line(t_spts + [t_spts[0]], fill=ink, width=stroke_w(2.15), joint="curve")

    # Subtle chest & navel dots on bare torso
    chest_y = sh_cy + 27.0
    for idx_d, dx_dot in enumerate((-8.5, 8.5)):
        pen_oval(sh_cx + dx_dot + math.sin(lean_rad) * 20.0, chest_y,
                 1.1, 1.1, fill=skin_shade, outline=None, seed=93 + idx_d, amp=0.0, steps=10)
    pen_line([
        (hip_cx + math.sin(lean_rad) * 14.0, hip_cy - 17.0),
        (hip_cx + math.sin(lean_rad) * 13.0, hip_cy - 13.5),
    ], width=1.5, color=skin_shade, seed=95, amp=0.05)

    # 5. Softly Draped White Veshti / Mundu with Curved Golden Kasavu Border (no boxy edges!)
    v_top_l = (hip_l[0] - 1.5, hip_l[1] - 6.0)
    v_top_r = (hip_r[0] + 1.5, hip_r[1] - 6.0)
    v_knot = (hip_cx, hip_cy - 3.5)

    # Left veshti drape with curved hip & gently undulating hem
    left_hem_out = (hip_l[0] - 11.5, hip_l[1] + 53.0)
    left_hem_in = (hip_cx + 1.5, hip_cy + 58.0)
    l_waist = quad_bezier(v_top_l, ((v_top_l[0] + v_knot[0]) * 0.5, v_top_l[1] + 2.8), v_knot, steps=7)
    l_inner = quad_bezier(v_knot, (hip_cx - 1.5, hip_cy + 28.0), left_hem_in, steps=8)
    l_hem = cubic_bezier(
        left_hem_in,
        (left_hem_in[0] - 8.0, left_hem_in[1] + 1.5),
        (left_hem_out[0] + 8.0, left_hem_out[1] - 2.0),
        left_hem_out,
        steps=10,
    )
    l_outer = cubic_bezier(
        left_hem_out,
        (hip_l[0] - 13.0, hip_l[1] + 34.0),
        (hip_l[0] - 8.5, hip_l[1] + 10.0),
        v_top_l,
        steps=10,
    )
    lv_full = l_waist + l_inner[1:] + l_hem[1:] + l_outer[1:-1]
    lv_spts = [P(qx, qy) for qx, qy in lv_full]
    d.polygon(lv_spts, fill=veshti_col)

    # Curved left kasavu gold + olive border following the curved hem
    l_gold = [(qx, qy - 4.2) for qx, qy in l_hem[1:-1]]
    l_olive = [(qx, qy - 7.0) for qx, qy in l_hem[1:-1]]
    d.line([P(qx, qy) for qx, qy in l_gold], fill=kasavu_gold, width=stroke_w(3.5), joint="curve")
    d.line([P(qx, qy) for qx, qy in l_olive], fill=kasavu_olive, width=stroke_w(1.35), joint="curve")
    d.line(lv_spts + [lv_spts[0]], fill=ink, width=stroke_w(2.0), joint="curve")

    # Right veshti drape with curved hip & gently undulating hem
    right_hem_in = (hip_cx - 3.0, hip_cy + 63.0)
    right_hem_out = (hip_r[0] + 9.5, hip_r[1] + 57.0)
    r_waist = quad_bezier(v_knot, ((v_knot[0] + v_top_r[0]) * 0.5, v_top_r[1] + 2.8), v_top_r, steps=7)
    r_outer = cubic_bezier(
        v_top_r,
        (hip_r[0] + 7.5, hip_r[1] + 10.0),
        (hip_r[0] + 11.5, hip_r[1] + 36.0),
        right_hem_out,
        steps=10,
    )
    r_hem = cubic_bezier(
        right_hem_out,
        (right_hem_out[0] - 7.0, right_hem_out[1] - 2.0),
        (right_hem_in[0] + 7.0, right_hem_in[1] + 1.5),
        right_hem_in,
        steps=10,
    )
    r_inner = cubic_bezier(
        right_hem_in,
        (hip_cx - 4.5, hip_cy + 36.0),
        (hip_cx - 2.5, hip_cy + 14.0),
        v_knot,
        steps=9,
    )
    rv_full = r_waist + r_outer[1:] + r_hem[1:] + r_inner[1:-1]
    rv_spts = [P(qx, qy) for qx, qy in rv_full]
    d.polygon(rv_spts, fill=veshti_col)

    # Curved right kasavu gold + olive border following the curved hem
    r_gold = [(qx, qy - 4.2) for qx, qy in r_hem[1:-1]]
    r_olive = [(qx, qy - 7.0) for qx, qy in r_hem[1:-1]]
    d.line([P(qx, qy) for qx, qy in r_gold], fill=kasavu_gold, width=stroke_w(3.5), joint="curve")
    d.line([P(qx, qy) for qx, qy in r_olive], fill=kasavu_olive, width=stroke_w(1.35), joint="curve")
    d.line(rv_spts + [rv_spts[0]], fill=ink, width=stroke_w(2.0), joint="curve")

    # Softly curved veshti fold pleats & rounded waist knot
    pleat_l = quad_bezier((hip_cx - 2.2, hip_cy + 4.0), (hip_cx - 5.5, hip_cy + 24.0), (hip_cx - 6.5, hip_cy + 44.0), steps=8)
    pleat_r = quad_bezier((hip_cx + 3.5, hip_cy + 4.0), (hip_cx + 6.5, hip_cy + 25.0), (hip_cx + 8.0, hip_cy + 46.0), steps=8)
    pen_line(pleat_l, width=1.6, color=veshti_fold, seed=108, amp=0.1)
    pen_line(pleat_r, width=1.6, color=veshti_fold, seed=109, amp=0.1)
    pen_oval(hip_cx, hip_cy - 3.5, 5.8, 4.3, fill=veshti_col, outline=ink,
             width=1.7, seed=110, amp=0.15, steps=16)

    # 6. Softly Draped White & Gold Angavastram (Shoulder Cloth) + Neck Headphones
    shawl_top_l = (sh_r[0] - 9.0, sh_r[1] - 3.5)
    shawl_top_r = (sh_r[0] + 4.2, sh_r[1] - 1.5)
    shawl_bot_r = (sh_r[0] + 6.5, sh_r[1] + 67.0)
    shawl_bot_l = (sh_r[0] - 7.5, sh_r[1] + 65.0)
    shawl_outline = (
        quad_bezier(shawl_top_l, (sh_r[0] - 2.2, sh_r[1] - 5.2), shawl_top_r, steps=6)
        + quad_bezier(shawl_top_r, (sh_r[0] + 6.8, sh_r[1] + 32.0), shawl_bot_r, steps=8)[1:]
        + quad_bezier(shawl_bot_r, (sh_r[0] - 0.5, sh_r[1] + 68.2), shawl_bot_l, steps=6)[1:]
        + quad_bezier(shawl_bot_l, (sh_r[0] - 7.2, sh_r[1] + 31.0), shawl_top_l, steps=8)[1:-1]
    )
    sw_spts = [P(qx, qy) for qx, qy in shawl_outline]
    d.polygon(sw_spts, fill=veshti_col)
    sw_gold = quad_bezier(
        (shawl_bot_l[0] + 0.6, shawl_bot_l[1] - 4.2),
        (sh_r[0] - 0.5, sh_r[1] + 63.6),
        (shawl_bot_r[0] - 0.6, shawl_bot_r[1] - 4.2),
        steps=6,
    )
    d.line([P(qx, qy) for qx, qy in sw_gold], fill=kasavu_gold, width=stroke_w(3.3), joint="curve")
    d.line(sw_spts + [sw_spts[0]], fill=ink, width=stroke_w(1.9), joint="curve")

    # Neck headphones resting smoothly on collarbones
    band_arc = quad_bezier(
        (sh_cx - 12.0, sh_cy + 1.5),
        (sh_cx, sh_cy + 8.5),
        (sh_cx + 12.0, sh_cy + 1.5),
        steps=10,
    )
    pen_line(band_arc, width=3.6, color=phone_dark, seed=114, amp=0.05)
    cup_l = (sh_cx - 12.5, sh_cy - 2.0)
    cup_r = (sh_cx + 12.5, sh_cy - 2.0)
    pen_oval(cup_l[0], cup_l[1], 6.8, 9.2, angle_deg=-10.0, fill=phone_dark,
             outline=ink, width=1.8, seed=115, amp=0.1, steps=20)
    pen_oval(cup_l[0] - 1.0, cup_l[1], 3.0, 4.8, angle_deg=-10.0, fill=phone_cup,
             outline=ink, width=1.2, seed=116, amp=0.05, steps=16)
    pen_oval(cup_r[0], cup_r[1], 6.8, 9.2, angle_deg=10.0, fill=phone_dark,
             outline=ink, width=1.8, seed=117, amp=0.1, steps=20)
    pen_oval(cup_r[0] + 1.0, cup_r[1], 3.0, 4.8, angle_deg=10.0, fill=phone_cup,
             outline=ink, width=1.2, seed=118, amp=0.05, steps=16)

    # 7. Head, Flowing Hair & Expressive Face
    draw_head_and_face(
        head_cx, head_cy, head_tilt, expr,
        blink=is_blink, talk_open=talk_open,
        glance_x=glance_x, glance_y=glance_y,
        cheek_tint=cheek_tint, sweat=show_sweat,
    )

    # 8. Front arm (right arm)
    draw_limb(sh_r, elbow_r, hand_r, width=3.05, seed=120)
    draw_hand(hand_r, elbow_r, side="right", style=hand_r_style, aim_dir=aim_r, seed=125)

    # 9. Minimal meaningful pose accents
    if active_pose == "wave":
        for idx_w, r_arc in enumerate((21.0, 28.0)):
            arc_pts = []
            for k in range(9):
                a = math.radians(-115 + k * 7)
                arc_pts.append((hand_r[0] + r_arc * math.cos(a),
                                hand_r[1] + r_arc * math.sin(a)))
            pen_line(arc_pts, width=1.5, color=soft_ink, seed=130 + idx_w, amp=0.05)

    elif active_pose == "think":
        float_y = math.sin(t * 2.4) * 2.5
        pen_oval(head_cx + 38.0, head_cy - 36.0 + float_y, 2.8, 2.8,
                 fill=paper, outline=soft_ink, width=1.5, seed=140, amp=0.1, steps=16)
        pen_oval(head_cx + 49.0, head_cy - 49.0 - float_y, 4.6, 4.0,
                 fill=paper, outline=soft_ink, width=1.5, seed=141, amp=0.1, steps=18)

    elif active_pose == "celebrate":
        sparks = [
            ((head_cx - 38.0, head_cy - 62.0), (head_cx - 47.0, head_cy - 74.0), warm_yellow),
            ((head_cx, head_cy - 66.0), (head_cx, head_cy - 80.0), warm_green),
            ((head_cx + 38.0, head_cy - 62.0), (head_cx + 47.0, head_cy - 74.0), warm_red),
        ]
        for idx_s, (p_a, p_b, col_s) in enumerate(sparks):
            pen_line([p_a, p_b], width=2.0, color=col_s, seed=150 + idx_s, amp=0.05)

    elif active_pose == "react":
        sparks = [
            ((head_cx - 42.0, head_cy - 40.0), (head_cx - 54.0, head_cy - 48.0), warm_red),
            ((head_cx - 46.0, head_cy - 22.0), (head_cx - 59.0, head_cy - 24.0), warm_yellow),
        ]
        for idx_r, (p_a, p_b, col_r) in enumerate(sparks):
            pen_line([p_a, p_b], width=2.0, color=col_r, seed=160 + idx_r, amp=0.05)

    elif active_pose == "point" and pt_local is not None:
        tx, ty = pt_local[0], pt_local[1] - bob
        pen_oval(tx, ty, 5.5, 5.5, fill=None, outline=warm_red,
                 width=1.6, seed=170, amp=0.05, steps=20)

    return None
