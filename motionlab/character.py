"""Expressive character renderer for motionlab (v3)."""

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
    """Draw an expressive cartoon-stickman character onto PIL ImageDraw ``d``.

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

    def wobble_segment(p0, p1, seed, amp, steps=4):
        x0, y0 = p0
        x1, y1 = p1
        out = [p0]
        for k in range(1, steps):
            u = k / steps
            taper = math.sin(math.pi * u)
            bx = x0 + (x1 - x0) * u
            by = y0 + (y1 - y0) * u
            dx = (hash01(seed, k * 2) - 0.5) * 2.0 * amp * taper
            dy = (hash01(seed, k * 2 + 1) - 0.5) * 2.0 * amp * taper
            out.append((bx + dx, by + dy))
        out.append(p1)
        return out

    def pen_line(pts, width=2.4, color=ink, seed=1, amp=0.45):
        if len(pts) < 2:
            return
        full = [pts[0]]
        for seg_idx in range(len(pts) - 1):
            seg = wobble_segment(
                pts[seg_idx], pts[seg_idx + 1],
                seed + seg_idx * 17, amp, steps=4
            )
            full.extend(seg[1:])
        spts = [P(px, py) for px, py in full]
        d.line(spts, fill=color, width=stroke_w(width), joint="curve")

    def pen_poly(pts, fill=None, outline=ink, width=2.1, seed=5, amp=0.35):
        if len(pts) < 3:
            return
        full = []
        n = len(pts)
        for i in range(n):
            p0 = pts[i]
            p1 = pts[(i + 1) % n]
            seg = wobble_segment(p0, p1, seed + i * 13, amp, steps=3)
            full.extend(seg[:-1])
        spts = [P(px, py) for px, py in full]
        if fill is not None:
            d.polygon(spts, fill=fill)
        if outline is not None:
            d.line(spts + [spts[0]], fill=outline, width=stroke_w(width), joint="curve")

    def pen_oval(cx, cy, rx, ry, angle_deg=0.0, fill=None, outline=ink,
                 width=2.1, seed=10, amp=0.40, steps=22):
        rad = math.radians(angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        p1 = hash01(seed, 1) * math.tau
        p2 = hash01(seed, 2) * math.tau
        spts = []
        for i in range(steps):
            th = (i / steps) * math.tau
            w = amp * (
                0.65 * math.sin(2.0 * th + p1)
                + 0.35 * math.sin(3.0 * th + p2)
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
        # Explicitly choose the two IK elbow candidates and pick the one that
        # keeps the elbow cleanly outside the body/head (never crossing face).
        cand_pos = solve_ik(sh[0], sh[1], target[0], target[1], l1, l2, bend_dir=1.0)
        cand_neg = solve_ik(sh[0], sh[1], target[0], target[1], l1, l2, bend_dir=-1.0)
        if forward_walk:
            # In walk cycle, elbows bend naturally backward (-x)
            return cand_pos if cand_pos[0][0] <= cand_neg[0][0] else cand_neg
        if side == "left":
            # Viewer's left arm: elbow stays outward to the left (-x)
            return cand_pos if cand_pos[0][0] <= cand_neg[0][0] else cand_neg
        else:
            # Viewer's right arm: elbow stays outward to the right (+x)
            return cand_pos if cand_pos[0][0] >= cand_neg[0][0] else cand_neg

    def draw_limb(p0, p1, p2, width=3.1, seed=20, amp=0.35):
        pen_line([p0, p1, p2], width=width, color=ink, seed=seed, amp=amp)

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

        # Perpendicular vector pointing toward thumb side (inward/upward)
        px, py = -uy, ux
        if side == "right" and px > 0:
            px, py = -px, -py
        if side == "left" and px < 0:
            px, py = -px, -py

        def Hpt(along, perp):
            return (wrist[0] + ux * along + px * perp,
                    wrist[1] + uy * along + py * perp)

        # Wristband matching reference image (dark band on left wrist, white cuff on right)
        band_col = phone_dark if side == "left" else veshti_col
        band_poly = [Hpt(-2.5, -4.4), Hpt(1.8, -4.4), Hpt(1.8, 4.4), Hpt(-2.5, 4.4)]
        pen_poly(band_poly, fill=band_col, outline=ink, width=1.6, seed=seed, amp=0.1)

        if style in ("index_up", "point"):
            # Palm + extended index finger + curled fingers + thumb (matches 34765.jpg!)
            palm_pts = [
                Hpt(1.2, -5.2),
                Hpt(8.5, -5.8),
                Hpt(18.5, -4.6),   # Index finger tip
                Hpt(18.5, -1.2),
                Hpt(10.5, -1.0),
                Hpt(11.5, 2.2),    # Curled middle/ring knuckles
                Hpt(9.5, 5.6),
                Hpt(2.5, 5.8),
                Hpt(0.5, 2.0),
            ]
            pen_poly(palm_pts, fill=skin, outline=ink, width=1.8, seed=seed + 1, amp=0.18)
            # Thumb tucked on inner side
            thumb_pts = [
                Hpt(3.5, -4.8),
                Hpt(7.8, -8.5),
                Hpt(10.2, -6.5),
                Hpt(7.2, -2.5),
            ]
            pen_poly(thumb_pts, fill=skin, outline=ink, width=1.65, seed=seed + 2, amp=0.15)
            # Finger crease lines
            pen_line([Hpt(8.5, -1.0), Hpt(8.2, 5.2)], width=1.35, color=ink, seed=seed + 3, amp=0.1)
            pen_line([Hpt(6.0, 1.8), Hpt(10.8, 1.8)], width=1.35, color=ink, seed=seed + 4, amp=0.1)

        elif style == "open":
            # Expressive open hand for wave / talk / react
            hand_pts = [
                Hpt(1.0, -4.8),
                Hpt(6.5, -8.5),
                Hpt(9.2, -6.8),
                Hpt(6.8, -3.5),
                Hpt(14.5, -4.2),
                Hpt(15.2, -1.5),
                Hpt(15.8, 0.8),
                Hpt(14.5, 3.2),
                Hpt(11.5, 5.4),
                Hpt(2.0, 5.2),
            ]
            pen_poly(hand_pts, fill=skin, outline=ink, width=1.8, seed=seed + 1, amp=0.2)
            pen_line([Hpt(8.5, -1.5), Hpt(14.8, -1.2)], width=1.3, color=ink, seed=seed + 2, amp=0.1)
            pen_line([Hpt(8.5, 1.0), Hpt(14.2, 1.2)], width=1.3, color=ink, seed=seed + 3, amp=0.1)

        else:  # relaxed / chin
            ang = math.degrees(math.atan2(uy, ux))
            cx_h = wrist[0] + ux * 5.8
            cy_h = wrist[1] + uy * 5.8
            pen_oval(cx_h, cy_h, 7.2, 5.2, angle_deg=ang, fill=skin,
                     outline=ink, width=1.8, seed=seed + 1, amp=0.25, steps=16)
            pen_line([Hpt(4.5, -1.2), Hpt(9.5, -1.0)], width=1.3, color=ink, seed=seed + 2, amp=0.1)
            pen_line([Hpt(4.5, 1.4), Hpt(9.0, 1.5)], width=1.3, color=ink, seed=seed + 3, amp=0.1)

    def draw_sneaker(ankle, facing=1.0, angle_deg=0.0, seed=50):
        # Stylized chunky white sneaker matching 34765.jpg
        rad = math.radians(angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)

        def Spt(lx, ly):
            wx = ankle[0] + (lx * facing) * ca - ly * sa
            wy = ankle[1] + (lx * facing) * sa + ly * ca
            return (wx, wy)

        # Main sneaker upper + sole silhouette (ankle sits at (0, 0), ground at ly = +15)
        upper_pts = [
            Spt(-11.0, 0.0),    # Heel collar
            Spt(-12.5, 9.5),    # Back heel
            Spt(-11.5, 14.5),   # Heel sole bottom
            Spt(22.0, 14.5),    # Toe sole bottom
            Spt(23.5, 10.5),    # Toe bumper front
            Spt(21.0, 6.2),     # Toe box top
            Spt(8.0, 2.2),      # Instep / tongue
            Spt(1.5, -1.2),     # Tongue top
            Spt(-4.5, 1.0),     # Collar dip
        ]
        pen_poly(upper_pts, fill=shoe_white, outline=ink, width=2.0, seed=seed, amp=0.25)

        # Midsole / outsole band
        sole_pts = [
            Spt(-11.8, 10.8),
            Spt(22.8, 10.8),
            Spt(22.0, 14.5),
            Spt(-11.5, 14.5),
        ]
        pen_poly(sole_pts, fill=shoe_sole, outline=ink, width=1.6, seed=seed + 1, amp=0.15)

        # Toe cap curve & 3 crisp shoelace bars
        pen_line([Spt(15.0, 4.8), Spt(14.5, 10.6)], width=1.5, color=ink, seed=seed + 2, amp=0.15)
        for idx_l, (lx_a, ly_a) in enumerate(((3.2, 2.0), (6.5, 3.1), (9.8, 4.2))):
            pen_line([Spt(lx_a, ly_a), Spt(lx_a - 2.4, ly_a + 3.4)],
                     width=1.55, color=ink, seed=seed + 3 + idx_l, amp=0.1)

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
        pen_oval(ear_cx, ear_cy, 7.5, 9.2, angle_deg=tilt_deg - 8.0, fill=skin,
                 outline=ink, width=2.1, seed=290, amp=0.25, steps=16)
        pen_line([H(-34.5, 1.5), H(-37.5, 4.5), H(-34.5, 7.5)],
                 width=1.4, color=skin_shade, seed=291, amp=0.15)

        # 2. Main head oval
        pen_oval(head_cx, head_cy, 36.5, 40.5, angle_deg=tilt_deg, fill=skin,
                 outline=ink, width=2.3, seed=100, amp=0.45, steps=28)

        # 3. Tapered fade & messy tousled black hair crown (matches 34765.jpg!)
        fade_pts = [
            H(-35.5, -5.0),
            H(-35.5, -18.0),
            H(-22.0, -28.0),
            H(22.0, -28.0),
            H(35.5, -18.0),
            H(35.5, -6.0),
            H(28.0, -14.0),
            H(-28.0, -14.0),
        ]
        pen_poly(fade_pts, fill=hair_fade, outline=None, width=1.0, seed=294, amp=0.25)

        hair_pts = [
            H(-36.5, -11.0),
            H(-41.5, -18.0),
            H(-36.0, -24.0),
            H(-44.0, -33.0),
            H(-34.5, -39.0),
            H(-37.0, -49.0),
            H(-24.0, -48.0),
            H(-17.0, -58.0),
            H(-5.0, -52.5),
            H(5.0, -59.0),
            H(15.0, -51.0),
            H(27.5, -55.0),
            H(31.0, -44.5),
            H(42.5, -42.0),
            H(37.5, -31.0),
            H(44.5, -24.5),
            H(36.5, -16.0),
            H(35.5, -10.5),
            # Front hairline bangs
            H(28.5, -20.5),
            H(18.0, -25.5),
            H(7.5, -22.5),
            H(1.0, -26.5),
            H(-9.5, -23.5),
            H(-21.5, -25.5),
            H(-30.5, -19.0),
        ]
        pen_poly(hair_pts, fill=hair_col, outline=ink, width=2.0, seed=295, amp=0.35)

        # 4. Eyes
        eye_y = -3.5
        left_ex, right_ex = -13.0, 13.0
        if blink or expr == "happy_arcs":
            # Joyful curved crescent eyes from 34765.jpg!
            for idx_e, ex in enumerate((left_ex, right_ex)):
                if blink and expr != "happy_arcs":
                    pen_line([H(ex - 5.5, eye_y), H(ex, eye_y + 1.8), H(ex + 5.5, eye_y)],
                             width=2.1, color=ink, seed=300 + idx_e, amp=0.15)
                else:
                    pen_line([H(ex - 6.2, eye_y + 1.2), H(ex, eye_y - 4.2), H(ex + 6.2, eye_y + 1.2)],
                             width=2.4, color=ink, seed=302 + idx_e, amp=0.18)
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
                         outline=ink, width=1.85, seed=310 + idx_e, amp=0.25, steps=16)
                px_off = max(-2.0, min(2.0, glance_x))
                py_off = max(-2.0, min(2.0, glance_y))
                pcx, pcy = H(ex + px_off, eye_y + py_off)
                pen_oval(pcx, pcy, pr, pr * 1.15, angle_deg=tilt_deg, fill=ink,
                         outline=None, width=1.0, seed=320 + idx_e, amp=0.1, steps=12)

        # 5. Expressive Eyebrows
        if expr in ("happy_arcs", "grin"):
            pen_line([H(-19.5, -13.5), H(-13.0, -17.0), H(-6.5, -14.2)],
                     width=2.3, color=ink, seed=334, amp=0.18)
            pen_line([H(6.5, -14.2), H(13.0, -17.0), H(19.5, -13.5)],
                     width=2.3, color=ink, seed=335, amp=0.18)
        elif expr == "smile":
            pen_line([H(-19.0, -12.8), H(-13.0, -15.2), H(-7.0, -13.2)],
                     width=2.1, color=ink, seed=330, amp=0.18)
            pen_line([H(7.0, -13.0), H(13.0, -14.8), H(19.0, -12.5)],
                     width=2.1, color=ink, seed=331, amp=0.18)
        elif expr == "focus":
            pen_line([H(-19.0, -13.5), H(-13.0, -15.5), H(-7.0, -12.5)],
                     width=2.2, color=ink, seed=332, amp=0.18)
            pen_line([H(7.0, -11.2), H(13.0, -13.2), H(19.0, -11.8)],
                     width=2.2, color=ink, seed=333, amp=0.18)
        elif expr == "think":
            pen_line([H(-19.0, -14.8), H(-13.0, -17.8), H(-7.0, -14.8)],
                     width=2.15, color=ink, seed=336, amp=0.18)
            pen_line([H(7.0, -10.5), H(13.0, -12.2), H(19.0, -13.0)],
                     width=2.15, color=ink, seed=337, amp=0.18)
        elif expr == "talk":
            lift = talk_open * 2.0
            pen_line([H(-19.0, -13.2 - lift), H(-13.0, -15.6 - lift), H(-7.0, -13.2 - lift)],
                     width=2.1, color=ink, seed=338, amp=0.18)
            pen_line([H(7.0, -12.8 - lift * 0.7), H(13.0, -15.0 - lift * 0.7), H(19.0, -12.6 - lift * 0.7)],
                     width=2.1, color=ink, seed=339, amp=0.18)
        elif expr == "surprise":
            pen_line([H(-19.5, -15.0), H(-13.0, -19.2), H(-6.5, -15.8)],
                     width=2.2, color=ink, seed=340, amp=0.18)
            pen_line([H(6.5, -15.8), H(13.0, -19.2), H(19.5, -15.0)],
                     width=2.2, color=ink, seed=341, amp=0.18)

        # 6. Subtle nose
        pen_line([H(0.5, -1.0), H(2.6, 3.8), H(-0.4, 5.0)],
                 width=1.6, color=skin_shade, seed=350, amp=0.15)

        # 7. Cheek tint
        if cheek_tint:
            for idx_c, cx_off in enumerate((-19.0, 19.0)):
                ccx, ccy = H(cx_off, 5.0)
                pen_oval(ccx, ccy, 4.6, 2.5, angle_deg=tilt_deg, fill=blush_col,
                         outline=None, width=1.0, seed=355 + idx_c, amp=0.15, steps=12)

        # 8. Mouth (D-shaped grin with teeth & tongue matching 34765.jpg!)
        my = 14.5
        if expr in ("grin", "happy_arcs"):
            mouth_pts = [
                H(-12.5, my - 1.5),
                H(0.0, my - 0.5),
                H(12.5, my - 1.5),
                H(10.5, my + 6.5),
                H(0.0, my + 10.2),
                H(-10.5, my + 6.5),
            ]
            pen_poly(mouth_pts, fill=mouth_dark, outline=None, width=1.0, seed=362, amp=0.15)
            # Upper white teeth strip
            teeth_pts = [
                H(-11.2, my - 1.2),
                H(11.2, my - 1.2),
                H(9.5, my + 1.8),
                H(-9.5, my + 1.8),
            ]
            pen_poly(teeth_pts, fill=paper, outline=None, width=1.0, seed=363, amp=0.1)
            # Warm tongue curve at bottom
            tongue_pts = [
                H(-6.5, my + 6.8),
                H(0.0, my + 4.8),
                H(6.5, my + 6.8),
                H(0.0, my + 9.6),
            ]
            pen_poly(tongue_pts, fill=tongue_col, outline=None, width=1.0, seed=364, amp=0.1)
            pen_poly(mouth_pts, fill=None, outline=ink, width=1.9, seed=362, amp=0.15)

        elif expr == "smile":
            pen_line([H(-10.0, my - 1.2), H(-3.5, my + 2.8), H(3.5, my + 2.8), H(10.0, my - 1.2)],
                     width=2.1, color=ink, seed=360, amp=0.18)
        elif expr == "focus":
            pen_line([H(-7.5, my + 0.5), H(0.0, my + 1.8), H(8.5, my - 0.8)],
                     width=2.1, color=ink, seed=361, amp=0.18)
        elif expr == "think":
            pen_line([H(-6.5, my + 2.0), H(-1.0, my + 0.2), H(4.5, my + 1.8), H(8.5, my - 0.5)],
                     width=2.1, color=ink, seed=365, amp=0.18)
        elif expr == "talk":
            if talk_open < 0.22:
                pen_line([H(-9.0, my - 0.6), H(0.0, my + 2.2), H(9.0, my - 0.6)],
                         width=2.1, color=ink, seed=366, amp=0.18)
            else:
                h_open = 3.0 + talk_open * 6.5
                mouth_pts = [
                    H(-10.5, my - 1.0),
                    H(10.5, my - 1.0),
                    H(8.5, my + h_open * 0.7),
                    H(0.0, my + h_open),
                    H(-8.5, my + h_open * 0.7),
                ]
                pen_poly(mouth_pts, fill=mouth_dark, outline=ink, width=1.85, seed=367, amp=0.15)
        elif expr == "surprise":
            mcx, mcy = H(0.0, my + 3.0)
            pen_oval(mcx, mcy, 6.8, 9.2, angle_deg=tilt_deg, fill=mouth_dark,
                     outline=ink, width=2.0, seed=368, amp=0.2, steps=18)

        # 9. Sweat drop on strong beats
        if sweat:
            sx, sy = H(28.0, -14.0)
            drop = [
                P(sx, sy - 7.5),
                P(sx + 4.2, sy + 1.5),
                P(sx + 2.8, sy + 6.0),
                P(sx - 2.8, sy + 6.0),
                P(sx - 4.2, sy + 1.5),
            ]
            d.polygon(drop, fill=sweat_col)
            d.line(drop + [drop[0]], fill=ink, width=stroke_w(1.4), joint="curve")

    # ------------------------------------------------------------------
    # Proportions & pose kinematics (~372 local units tall, y=0 at feet)
    # ------------------------------------------------------------------
    L_THIGH = 70.0
    L_SHIN = 70.0
    L_UPPER_ARM = 50.0
    L_FOREARM = 46.0

    blink_cycle = (t * 0.97 + 0.4) % 3.6
    is_blink = blink_cycle < 0.14

    # Default contrapposto stance: weight subtly on right leg, feet planted apart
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
    # Outward knee bends: +1.0 bends screen-left, -1.0 bends screen-right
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
        # Matches reference image 34765.jpg joyful groove!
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
        # Joyful V-groove with index fingers pointing upward like 34765.jpg!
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
            # Reach toward target so fingertip touches when within reach, or aims directly at it
            reach_d = min(L_UPPER_ARM + L_FOREARM - 1.0, max(35.0, d_t - 18.0))
            hand_r_target = (sh_r[0] + ux_t * reach_d, sh_r[1] + uy_t * reach_d)
            hand_l_target = (hip_l[0] - 11.0, hip_l[1] - 4.0)
        else:
            dx_t = (tx + pulse) - sh_l[0]
            dy_t = ty - sh_l[1]
            d_t = max(1e-4, math.hypot(dx_t, dy_t))
            ux_t, uy_t = dx_t / d_t, dy_t / d_t
            aim_l = (ux_t, uy_t)
            reach_d = min(L_UPPER_ARM + L_FOREARM - 1.0, max(35.0, d_t - 18.0))
            hand_l_target = (sh_l[0] + ux_t * reach_d, sh_l[1] + uy_t * reach_d)
            hand_r_target = (hip_r[0] + 11.0, hip_r[1] - 4.0)

    elif active_pose == "wave":
        wave_ang = math.sin(t * 7.5) * 0.36
        # Right elbow out to the right, forearm waving cleanly outside the head
        el_r_fixed = (sh_r[0] + 38.0, sh_r[1] - 18.0)
        hand_r_target = (
            el_r_fixed[0] + math.sin(wave_ang + 0.25) * (L_FOREARM - 1.0),
            el_r_fixed[1] - math.cos(wave_ang + 0.25) * (L_FOREARM - 1.0),
        )
        hand_l_target = (hip_l[0] - 11.0, hip_l[1] - 4.0)

    elif active_pose == "dance":
        # Both arms in \/ groove with elbows out and index fingers pointing up (matches 34765.jpg!)
        beat = t * 5.2
        s_b = math.sin(beat)
        c_b = math.cos(beat)
        hand_l_target = (sh_l[0] - 46.0 + s_b * 8.0, sh_l[1] - 42.0 - c_b * 8.0)
        hand_r_target = (sh_r[0] + 46.0 + s_b * 8.0, sh_r[1] - 42.0 + c_b * 8.0)
        aim_l = (0.0, -1.0)
        aim_r = (0.0, -1.0)

    elif active_pose == "think":
        # Left arm crosses gently across waist; right hand touches chin cleanly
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
        # Wide joyful V-arms outside the head, index fingers pointing up (matches 34765.jpg!)
        pump = math.sin(t * 5.8) * 5.0
        hand_l_target = (sh_l[0] - 48.0, sh_l[1] - 52.0 + pump)
        hand_r_target = (sh_r[0] + 48.0, sh_r[1] - 52.0 + pump)
        aim_l = (0.0, -1.0)
        aim_r = (0.0, -1.0)

    elif active_pose == "react":
        # Startled hands raised wide outside shoulders (never crossing face!)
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
    # Render back-to-front in clean layered order
    # ------------------------------------------------------------------
    # 1. Ground shadow (fixed at y=0, unaffected by vertical bob)
    shadow_w = max(26.0, 36.0 + bob * 0.45)
    sh_pts = []
    for i in range(18):
        th = (i / 18.0) * math.tau
        sh_pts.append((x + (hip_cx * 0.5 + shadow_w * math.cos(th)) * s,
                       ground + (3.4 * math.sin(th)) * s))
    d.polygon(sh_pts, fill=shadow_col)

    # 2. Back arm (left arm)
    draw_limb(sh_l, elbow_l, hand_l, width=3.0, seed=60)
    draw_hand(hand_l, elbow_l, side="left", style=hand_l_style, aim_dir=aim_l, seed=65)

    # 3. Stick legs & chunky white sneakers
    draw_limb(hip_l, knee_l, ankle_l, width=3.15, seed=70)
    draw_sneaker(ankle_l, facing=foot_l_facing, angle_deg=foot_l_ang, seed=75)

    draw_limb(hip_r, knee_r, ankle_r, width=3.15, seed=80)
    draw_sneaker(ankle_r, facing=foot_r_facing, angle_deg=foot_r_ang, seed=85)

    # 4. Slender tan bare torso & neck (matches 34765.jpg)
    neck_bot_l = (sh_cx - 7.5, sh_cy + 1.0)
    neck_bot_r = (sh_cx + 7.5, sh_cy + 1.0)
    neck_top_l = (neck_top_x - 6.8, neck_top_y - 12.0)
    neck_top_r = (neck_top_x + 6.8, neck_top_y - 12.0)
    pen_poly([neck_bot_l, neck_top_l, neck_top_r, neck_bot_r],
             fill=skin, outline=ink, width=2.0, seed=88, amp=0.2)

    waist_l = (sh_l[0] * 0.35 + hip_l[0] * 0.65 + 1.8, sh_l[1] * 0.35 + hip_l[1] * 0.65)
    waist_r = (sh_r[0] * 0.35 + hip_r[0] * 0.65 - 1.8, sh_r[1] * 0.35 + hip_r[1] * 0.65)
    torso_poly = [sh_l, sh_r, waist_r, hip_r, hip_l, waist_l]
    pen_poly(torso_poly, fill=skin, outline=ink, width=2.15, seed=90, amp=0.35)

    # Subtle chest & navel dots on bare torso (from 34765.jpg)
    chest_y = sh_cy + 27.0
    for idx_d, dx_dot in enumerate((-8.5, 8.5)):
        pen_oval(sh_cx + dx_dot + math.sin(lean_rad) * 20.0, chest_y,
                 1.1, 1.1, fill=skin_shade, outline=None, seed=93 + idx_d, amp=0.0, steps=8)
    pen_line([
        (hip_cx + math.sin(lean_rad) * 14.0, hip_cy - 17.0),
        (hip_cx + math.sin(lean_rad) * 13.0, hip_cy - 13.5),
    ], width=1.5, color=skin_shade, seed=95, amp=0.1)

    # 5. Draped White Veshti / Mundu with Golden Kasavu Border (matches 34765.jpg!)
    v_top_l = (hip_l[0] - 2.0, hip_l[1] - 6.0)
    v_top_r = (hip_r[0] + 2.0, hip_r[1] - 6.0)
    v_knot = (hip_cx, hip_cy - 3.0)

    # Left drape flap
    left_hem_out = (hip_l[0] - 11.5, hip_l[1] + 54.0)
    left_hem_in = (hip_cx + 1.5, hip_cy + 58.0)
    pen_poly([v_top_l, v_knot, left_hem_in, left_hem_out],
             fill=veshti_col, outline=ink, width=2.0, seed=102, amp=0.35)
    # Left kasavu gold + olive border
    pen_line([
        (left_hem_out[0] + 0.8, left_hem_out[1] - 4.0),
        (left_hem_in[0] - 0.5, left_hem_in[1] - 4.0),
    ], width=3.6, color=kasavu_gold, seed=103, amp=0.2)
    pen_line([
        (left_hem_out[0] + 1.0, left_hem_out[1] - 7.0),
        (left_hem_in[0] - 0.5, left_hem_in[1] - 7.0),
    ], width=1.4, color=kasavu_olive, seed=104, amp=0.15)

    # Right drape flap (overlapping center fold)
    right_hem_in = (hip_cx - 3.0, hip_cy + 64.0)
    right_hem_out = (hip_r[0] + 9.5, hip_r[1] + 58.0)
    pen_poly([v_knot, v_top_r, right_hem_out, right_hem_in],
             fill=veshti_col, outline=ink, width=2.0, seed=105, amp=0.35)
    # Right kasavu gold + olive border
    pen_line([
        (right_hem_in[0] + 0.8, right_hem_in[1] - 4.0),
        (right_hem_out[0] - 0.8, right_hem_out[1] - 4.0),
    ], width=3.6, color=kasavu_gold, seed=106, amp=0.2)
    pen_line([
        (right_hem_in[0] + 1.0, right_hem_in[1] - 7.0),
        (right_hem_out[0] - 0.8, right_hem_out[1] - 7.0),
    ], width=1.4, color=kasavu_olive, seed=107, amp=0.15)

    # Central veshti fold pleats & waist knot
    pen_line([(hip_cx - 2.0, hip_cy + 4.0), (hip_cx - 6.0, hip_cy + 44.0)],
             width=1.6, color=veshti_fold, seed=108, amp=0.25)
    pen_line([(hip_cx + 3.5, hip_cy + 4.0), (hip_cx + 7.5, hip_cy + 46.0)],
             width=1.6, color=veshti_fold, seed=109, amp=0.25)
    pen_oval(hip_cx, hip_cy - 3.5, 5.5, 4.2, fill=veshti_col, outline=ink,
             width=1.7, seed=110, amp=0.2, steps=12)

    # 6. Folded White & Gold Angavastram (Shoulder Cloth) + Neck Headphones
    shawl_top_l = (sh_r[0] - 9.5, sh_r[1] - 3.0)
    shawl_top_r = (sh_r[0] + 4.5, sh_r[1] - 1.0)
    shawl_bot_r = (sh_r[0] + 6.5, sh_r[1] + 68.0)
    shawl_bot_l = (sh_r[0] - 7.5, sh_r[1] + 66.0)
    pen_poly([shawl_top_l, shawl_top_r, shawl_bot_r, shawl_bot_l],
             fill=veshti_col, outline=ink, width=1.9, seed=112, amp=0.25)
    pen_line([
        (shawl_bot_l[0] + 0.8, shawl_bot_l[1] - 4.5),
        (shawl_bot_r[0] - 0.8, shawl_bot_r[1] - 4.5),
    ], width=3.4, color=kasavu_gold, seed=113, amp=0.15)

    # Neck headphones resting on collarbones (matches 34765.jpg!)
    pen_line([
        (sh_cx - 12.0, sh_cy + 2.0),
        (sh_cx, sh_cy + 7.0),
        (sh_cx + 12.0, sh_cy + 2.0),
    ], width=3.6, color=phone_dark, seed=114, amp=0.15)
    cup_l = (sh_cx - 12.5, sh_cy - 2.0)
    cup_r = (sh_cx + 12.5, sh_cy - 2.0)
    pen_oval(cup_l[0], cup_l[1], 6.8, 9.2, angle_deg=-10.0, fill=phone_dark,
             outline=ink, width=1.8, seed=115, amp=0.2, steps=16)
    pen_oval(cup_l[0] - 1.0, cup_l[1], 3.0, 4.8, angle_deg=-10.0, fill=phone_cup,
             outline=ink, width=1.2, seed=116, amp=0.1, steps=12)
    pen_oval(cup_r[0], cup_r[1], 6.8, 9.2, angle_deg=10.0, fill=phone_dark,
             outline=ink, width=1.8, seed=117, amp=0.2, steps=16)
    pen_oval(cup_r[0] + 1.0, cup_r[1], 3.0, 4.8, angle_deg=10.0, fill=phone_cup,
             outline=ink, width=1.2, seed=118, amp=0.1, steps=12)

    # 7. Head, Hair & Expressive Face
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
        for idx_w, r_arc in enumerate((19.0, 26.0)):
            arc_pts = []
            for k in range(5):
                a = math.radians(-115 + k * 14)
                arc_pts.append((hand_r[0] + r_arc * math.cos(a),
                                hand_r[1] + r_arc * math.sin(a)))
            pen_line(arc_pts, width=1.5, color=soft_ink, seed=130 + idx_w, amp=0.2)

    elif active_pose == "think":
        float_y = math.sin(t * 2.4) * 2.5
        pen_oval(head_cx + 38.0, head_cy - 36.0 + float_y, 2.8, 2.8,
                 fill=paper, outline=soft_ink, width=1.5, seed=140, amp=0.2, steps=12)
        pen_oval(head_cx + 49.0, head_cy - 49.0 - float_y, 4.6, 4.0,
                 fill=paper, outline=soft_ink, width=1.5, seed=141, amp=0.2, steps=14)

    elif active_pose == "celebrate":
        sparks = [
            ((head_cx - 38.0, head_cy - 62.0), (head_cx - 47.0, head_cy - 74.0), warm_yellow),
            ((head_cx, head_cy - 66.0), (head_cx, head_cy - 80.0), warm_green),
            ((head_cx + 38.0, head_cy - 62.0), (head_cx + 47.0, head_cy - 74.0), warm_red),
        ]
        for idx_s, (p_a, p_b, col_s) in enumerate(sparks):
            pen_line([p_a, p_b], width=2.0, color=col_s, seed=150 + idx_s, amp=0.15)

    elif active_pose == "react":
        sparks = [
            ((head_cx - 42.0, head_cy - 40.0), (head_cx - 54.0, head_cy - 48.0), warm_red),
            ((head_cx - 46.0, head_cy - 22.0), (head_cx - 59.0, head_cy - 24.0), warm_yellow),
        ]
        for idx_r, (p_a, p_b, col_r) in enumerate(sparks):
            pen_line([p_a, p_b], width=2.0, color=col_r, seed=160 + idx_r, amp=0.15)

    elif active_pose == "point" and pt_local is not None:
        tx, ty = pt_local[0], pt_local[1] - bob
        pen_oval(tx, ty, 5.5, 5.5, fill=None, outline=warm_red,
                 width=1.6, seed=170, amp=0.2, steps=16)

    return None
