"""Minimal hand-drawn stickman renderer for motionlab (v3)."""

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
    "navy": "#1E3A5F",
    "warm_red": "#D94E41",
    "warm_green": "#2E8B57",
    "warm_yellow": "#E6A82E",
    "blush": "#E68A7E",
    "sweat": "#5B9BD5",
}


def draw_character(d, theme, x, ground, scale, t, pose="idle",
                   point=None, poses=None, zoom=1.0):
    """Draw a slender B1 line-art figure onto PIL ImageDraw ``d``.

    Supported poses and facial expressions:
    - ``idle``: relaxed contrapposto stance with gentle breathing and soft ``smile``.
    - ``point``: leaning reach toward target with attentive ``focus`` expression.
    - ``wave``: raised oscillating hand wave with warm open ``grin``.
    - ``dance``: rhythmic two-step bounce and arm groove with upbeat ``grin``.
    - ``think``: hand-on-chin contemplative pose with asymmetric ``think`` face.
    - ``walk``: natural counter-swinging stride with steady ``smile``.
    - ``talk``: expressive mid-torso hand gestures with animated ``talk`` mouth.
    - ``celebrate``: buoyant overhead V-arm cheer with radiant ``grin``.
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
    shadow_col = rgb(mix(theme.bg, theme.ink, 0.11))
    navy = rgb(mix(PALETTE["navy"], theme.ink, 0.22))
    warm_red = rgb(mix(PALETTE["warm_red"], theme.accent(0), 0.30))
    warm_green = rgb(mix(PALETTE["warm_green"], theme.accent(1), 0.30))
    warm_yellow = rgb(mix(PALETTE["warm_yellow"], theme.accent(2), 0.30))
    blush_col = rgb(mix(PALETTE["blush"], theme.bg, 0.25))
    sweat_col = rgb(mix(PALETTE["sweat"], theme.accent(1), 0.20))

    bob = 0.0

    def P(px, py):
        return (x + px * s, ground + (py + bob) * s)

    def hash01(seed, idx):
        n = ((seed * 374761393) + (idx * 668265263)) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        n = (n ^ (n >> 16)) & 0xFFFFFFFF
        return n / 4294967295.0

    def stroke_w(v):
        return max(1, int(v * s))

    def wobble_segment(p0, p1, seed, amp, steps=5):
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

    def pen_line(pts, width=2.4, color=ink, seed=1, amp=0.75):
        if len(pts) < 2:
            return
        full = [pts[0]]
        for seg_idx in range(len(pts) - 1):
            seg = wobble_segment(pts[seg_idx], pts[seg_idx + 1],
                                 seed + seg_idx * 17, amp, steps=5)
            full.extend(seg[1:])
        spts = [P(px, py) for px, py in full]
        d.line(spts, fill=color, width=stroke_w(width), joint="curve")

    def pen_oval(cx, cy, rx, ry, angle_deg=0.0, fill=None, outline=ink,
                 width=2.1, seed=10, amp=0.65, steps=24):
        rad = math.radians(angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        p1 = hash01(seed, 1) * math.tau
        p2 = hash01(seed, 2) * math.tau
        p3 = hash01(seed, 3) * math.tau
        spts = []
        for i in range(steps):
            th = (i / steps) * math.tau
            w = amp * (
                0.55 * math.sin(2.0 * th + p1)
                + 0.30 * math.sin(3.0 * th + p2)
                + 0.15 * math.sin(5.0 * th + p3)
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
        # For downward limb (dy > 0), base ~ +pi/2:
        # theta = base + bend_dir * alpha -> cos(theta) = -sin(bend_dir * alpha)
        # Thus bend_dir = +1.0 bends toward -x (screen left),
        # and bend_dir = -1.0 bends toward +x (screen right).
        dx = bx - ax
        dy = by - ay
        raw_dist = math.hypot(dx, dy)
        min_d = abs(l1 - l2) + 0.4
        max_d = l1 + l2 - 0.15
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

    def draw_limb(p0, p1, p2, width=2.35, seed=20, amp=0.60):
        # Single continuous polyline so shoulder-elbow-wrist never gap
        pen_line([p0, p1, p2], width=width, color=ink, seed=seed, amp=amp)

    def draw_hand(wrist, elbow, seed=40, pointing=False):
        dx = wrist[0] - elbow[0]
        dy = wrist[1] - elbow[1]
        dlen = math.hypot(dx, dy)
        if dlen > 1e-5:
            ux, uy = dx / dlen, dy / dlen
        else:
            ux, uy = 0.0, 1.0
        ang = math.degrees(math.atan2(uy, ux))
        # Overlap wrist into base of hand oval so hand never floats away
        hx = wrist[0] + ux * 4.2
        hy = wrist[1] + uy * 4.2
        pen_oval(hx, hy, 6.8, 4.8, angle_deg=ang, fill=paper,
                 outline=ink, width=1.85, seed=seed, amp=0.35, steps=16)
        if pointing:
            fx0 = hx + ux * 5.2
            fy0 = hy + uy * 5.2
            fx1 = hx + ux * 12.5
            fy1 = hy + uy * 12.5
            pen_line([(fx0, fy0), (fx1, fy1)],
                     width=1.8, color=ink, seed=seed + 3, amp=0.15)

    def draw_foot(ankle, angle_deg=0.0, seed=50):
        fx = ankle[0] + 3.0
        fy = ankle[1] + 4.0
        pen_oval(fx, fy, 13.0, 5.0, angle_deg=angle_deg, fill=paper,
                 outline=ink, width=1.9, seed=seed, amp=0.40, steps=18)
        rad = math.radians(angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        p_a = (fx - 8.5 * ca - 3.0 * sa, fy - 8.5 * sa + 3.0 * ca)
        p_b = (fx + 8.5 * ca - 3.0 * sa, fy + 8.5 * sa + 3.0 * ca)
        pen_line([p_a, p_b], width=1.5, color=navy, seed=seed + 2, amp=0.20)

    def rot_head(hx, hy, cx, cy, tilt_deg):
        rad = math.radians(tilt_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        return (cx + hx * ca - hy * sa, cy + hx * sa + hy * ca)

    def draw_face(head_cx, head_cy, tilt_deg, expr, blink=False,
                  talk_open=0.0, glance_x=0.0, glance_y=0.0,
                  cheek_tint=False, sweat=False):
        def H(lx, ly):
            return rot_head(lx, ly, head_cx, head_cy, tilt_deg)

        # Eyes
        eye_y = -4.0
        left_ex, right_ex = -12.5, 12.5
        if blink:
            for idx_e, ex in enumerate((left_ex, right_ex)):
                pen_line([H(ex - 5.0, eye_y), H(ex, eye_y + 1.5), H(ex + 5.0, eye_y)],
                         width=1.9, color=ink, seed=300 + idx_e, amp=0.2)
        else:
            erx, ery = 4.4, 5.6
            pr = 2.0
            if expr == "focus":
                ery = 4.3
            elif expr == "surprise":
                erx, ery = 5.2, 6.8
                pr = 1.6
            elif expr == "grin":
                ery = 5.0

            for idx_e, ex in enumerate((left_ex, right_ex)):
                ecx, ecy = H(ex, eye_y)
                pen_oval(ecx, ecy, erx, ery, angle_deg=tilt_deg, fill=paper,
                         outline=ink, width=1.7, seed=310 + idx_e, amp=0.35, steps=16)
                px_off = max(-1.8, min(1.8, glance_x))
                py_off = max(-1.8, min(1.8, glance_y))
                pcx, pcy = H(ex + px_off, eye_y + py_off)
                pen_oval(pcx, pcy, pr, pr * 1.15, angle_deg=tilt_deg, fill=ink,
                         outline=None, width=1.0, seed=320 + idx_e, amp=0.1, steps=12)

        # Eyebrows (asymmetric / expressive per pose)
        if expr == "smile":
            pen_line([H(-18.0, -13.5), H(-12.5, -15.2), H(-7.0, -13.8)],
                     width=1.8, color=ink, seed=330, amp=0.25)
            pen_line([H(7.0, -13.2), H(12.5, -14.3), H(18.0, -12.8)],
                     width=1.8, color=ink, seed=331, amp=0.25)
        elif expr == "focus":
            pen_line([H(-18.0, -14.5), H(-12.5, -15.8), H(-7.0, -13.5)],
                     width=1.9, color=ink, seed=332, amp=0.25)
            pen_line([H(7.0, -11.5), H(12.5, -13.2), H(18.0, -12.2)],
                     width=1.9, color=ink, seed=333, amp=0.25)
        elif expr == "grin":
            pen_line([H(-18.5, -14.5), H(-12.5, -17.2), H(-6.5, -14.8)],
                     width=1.85, color=ink, seed=334, amp=0.25)
            pen_line([H(6.5, -14.8), H(12.5, -17.2), H(18.5, -14.5)],
                     width=1.85, color=ink, seed=335, amp=0.25)
        elif expr == "think":
            pen_line([H(-18.0, -15.5), H(-12.5, -18.2), H(-7.0, -15.5)],
                     width=1.85, color=ink, seed=336, amp=0.25)
            pen_line([H(7.0, -11.0), H(12.5, -12.6), H(18.0, -13.5)],
                     width=1.85, color=ink, seed=337, amp=0.25)
        elif expr == "talk":
            lift = talk_open * 2.2
            pen_line([H(-18.0, -13.8 - lift), H(-12.5, -15.8 - lift), H(-7.0, -13.8 - lift)],
                     width=1.8, color=ink, seed=338, amp=0.25)
            pen_line([H(7.0, -13.2 - lift * 0.7), H(12.5, -15.0 - lift * 0.7), H(18.0, -13.0 - lift * 0.7)],
                     width=1.8, color=ink, seed=339, amp=0.25)
        elif expr == "surprise":
            pen_line([H(-18.5, -15.5), H(-12.5, -19.5), H(-6.5, -16.2)],
                     width=1.9, color=ink, seed=340, amp=0.25)
            pen_line([H(6.5, -16.2), H(12.5, -19.5), H(18.5, -15.5)],
                     width=1.9, color=ink, seed=341, amp=0.25)

        # Minimal nose
        pen_line([H(0.5, -1.5), H(2.8, 4.2), H(-0.5, 5.5)],
                 width=1.55, color=soft_ink, seed=350, amp=0.2)

        # Cheek tint when expressive
        if cheek_tint:
            for idx_c, cx_off in enumerate((-18.5, 18.5)):
                ccx, ccy = H(cx_off, 5.5)
                pen_oval(ccx, ccy, 4.5, 2.6, angle_deg=tilt_deg, fill=blush_col,
                         outline=None, width=1.0, seed=355 + idx_c, amp=0.2, steps=12)

        # Mouth
        my = 15.5
        if expr == "smile":
            pen_line([H(-9.5, my - 1.5), H(-3.5, my + 2.5), H(3.5, my + 2.5), H(9.5, my - 1.5)],
                     width=2.0, color=ink, seed=360, amp=0.25)
        elif expr == "focus":
            pen_line([H(-7.5, my + 0.5), H(0.0, my + 1.8), H(8.0, my - 0.8)],
                     width=2.0, color=ink, seed=361, amp=0.25)
        elif expr == "grin":
            top_pts = [H(-11.5, my - 2.0), H(0.0, my - 0.8), H(11.5, my - 2.0)]
            bot_pts = [H(10.0, my + 4.5), H(0.0, my + 8.5), H(-10.0, my + 4.5)]
            poly = [P(px, py) for px, py in (top_pts + bot_pts)]
            d.polygon(poly, fill=warm_red)
            pen_line(top_pts + bot_pts + [top_pts[0]], width=1.9, color=ink, seed=362, amp=0.25)
        elif expr == "think":
            pen_line([H(-6.5, my + 2.0), H(-1.0, my + 0.2), H(4.5, my + 1.8), H(8.5, my - 0.5)],
                     width=2.0, color=ink, seed=363, amp=0.25)
        elif expr == "talk":
            if talk_open < 0.22:
                pen_line([H(-8.5, my - 0.8), H(0.0, my + 1.8), H(8.5, my - 0.8)],
                         width=2.0, color=ink, seed=364, amp=0.25)
            else:
                mcx, mcy = H(0.0, my + 1.5)
                pen_oval(mcx, mcy, 5.5 + talk_open * 3.0, 2.2 + talk_open * 4.8,
                         angle_deg=tilt_deg, fill=warm_red, outline=ink,
                         width=1.85, seed=365, amp=0.25, steps=16)
        elif expr == "surprise":
            mcx, mcy = H(0.0, my + 2.5)
            pen_oval(mcx, mcy, 6.8, 9.2, angle_deg=tilt_deg, fill=warm_red,
                     outline=ink, width=2.0, seed=366, amp=0.3, steps=18)

        # Sweat drop on strong beats
        if sweat:
            sx, sy = H(27.0, -16.0)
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
    # Proportions & pose kinematics (4.4 heads tall: ~362 local units)
    # ------------------------------------------------------------------
    L_THIGH = 71.0
    L_SHIN = 71.0
    L_UPPER_ARM = 54.0
    L_FOREARM = 50.0

    # Periodic blink (~every 3.6s, lasting 0.14s)
    blink_cycle = (t * 0.97 + 0.4) % 3.6
    is_blink = blink_cycle < 0.14

    # Default contrapposto stance: weight subtly on right leg, feet apart
    hip_cx = 2.0
    hip_cy = -150.0
    pelvis_tilt_deg = 2.5
    lean_deg = -1.2
    head_tilt = -2.2
    expr = "smile"
    talk_open = 0.0
    glance_x = 0.4
    glance_y = 0.0
    cheek_tint = False
    show_sweat = False

    foot_l = (-19.0, -4.0)
    foot_r = (17.0, -4.0)
    foot_l_ang = -4.0
    foot_r_ang = 5.0
    # Outward knee bends: +1.0 bends screen-left, -1.0 bends screen-right
    knee_l_dir = 1.0
    knee_r_dir = -1.0

    pt_local = None
    if point is not None:
        pt_local = ((point[0] - x) / s, (point[1] - ground) / s)

    if active_pose == "idle":
        breath = 0.5 + 0.5 * math.sin(t * 2.3)
        bob = -1.4 * breath
        hip_cx = 2.2 + math.sin(t * 1.15) * 1.0
        pelvis_tilt_deg = 2.8
        lean_deg = -1.2 + math.sin(t * 1.15) * 0.7
        head_tilt = -2.2 + math.sin(t * 1.4) * 1.1
        expr = "smile"

    elif active_pose == "point":
        dir_sign = 1.0
        if pt_local is not None and pt_local[0] < -4.0:
            dir_sign = -1.0
        bob = -1.0 * (0.5 + 0.5 * math.sin(t * 2.5))
        hip_cx = 3.5 * dir_sign
        pelvis_tilt_deg = 2.0 * dir_sign
        lean_deg = 5.5 * dir_sign
        head_tilt = 3.2 * dir_sign
        expr = "focus"
        glance_x = 1.6 * dir_sign
        glance_y = -0.5
        if dir_sign > 0:
            foot_l = (-21.0, -4.0)
            foot_r = (21.0, -4.0)
        else:
            foot_l = (-21.0, -4.0)
            foot_r = (21.0, -4.0)

    elif active_pose == "wave":
        bob = -2.0 * abs(math.sin(t * 3.8))
        hip_cx = 2.5
        pelvis_tilt_deg = 2.5
        lean_deg = -2.5
        head_tilt = 5.5 + math.sin(t * 3.8) * 1.8
        expr = "grin"
        cheek_tint = True
        glance_x = 0.5
        foot_l = (-18.0, -4.0)
        foot_r = (18.0, -4.0)

    elif active_pose == "dance":
        beat = t * 5.2
        sway = math.sin(beat)
        bounce = abs(math.sin(beat))
        bob = -8.5 * bounce
        hip_cx = sway * 6.5
        pelvis_tilt_deg = sway * 5.5
        lean_deg = -sway * 6.5
        head_tilt = sway * 7.5
        expr = "grin" if bounce > 0.35 else "smile"
        cheek_tint = True
        step_lift_l = max(0.0, sway) * 9.0
        step_lift_r = max(0.0, -sway) * 9.0
        foot_l = (-20.0 + sway * 4.5, -4.0 - step_lift_l)
        foot_r = (20.0 + sway * 4.5, -4.0 - step_lift_r)
        foot_l_ang = -7.0 - sway * 5.0
        foot_r_ang = 7.0 - sway * 5.0

    elif active_pose == "think":
        bob = -1.0 * (0.5 + 0.5 * math.sin(t * 2.0))
        hip_cx = -2.5
        pelvis_tilt_deg = -2.5
        lean_deg = -3.0
        head_tilt = -7.0 + math.sin(t * 1.8) * 1.0
        expr = "think"
        glance_x = 1.4
        glance_y = -1.4
        foot_l = (-18.0, -4.0)
        foot_r = (19.0, -4.0)

    elif active_pose == "walk":
        phase = t * 5.8
        swing = math.sin(phase)
        bob = -6.5 * abs(swing)
        hip_cx = 1.5
        pelvis_tilt_deg = swing * 3.0
        lean_deg = 6.0
        head_tilt = 1.5 + math.cos(phase * 2.0) * 1.0
        expr = "smile"
        glance_x = 1.3
        stride = 28.0
        lx = -swing * stride
        rx = swing * stride
        ly = -4.0 - max(0.0, -math.cos(phase)) * 16.0
        ry = -4.0 - max(0.0, math.cos(phase)) * 16.0
        foot_l = (lx, ly)
        foot_r = (rx, ry)
        foot_l_ang = 4.0 + max(0.0, -math.cos(phase)) * 14.0
        foot_r_ang = 4.0 + max(0.0, math.cos(phase)) * 14.0
        # Both knees bend forward (+x) in stride
        knee_l_dir = -1.0
        knee_r_dir = -1.0

    elif active_pose == "talk":
        bob = -1.6 * (0.5 + 0.5 * math.sin(t * 3.2))
        hip_cx = 2.0 + math.sin(t * 1.7) * 2.2
        pelvis_tilt_deg = 2.2
        lean_deg = 1.2 + math.sin(t * 1.7) * 1.2
        head_tilt = math.sin(t * 2.9) * 3.2
        expr = "talk"
        talk_open = min(1.0, abs(math.sin(t * 9.2) * 0.65 + math.sin(t * 14.5) * 0.35))
        glance_x = 0.6
        foot_l = (-19.0, -4.0)
        foot_r = (18.0, -4.0)

    elif active_pose == "celebrate":
        bounce = abs(math.sin(t * 5.8))
        bob = -10.5 * bounce
        hip_cx = math.sin(t * 2.9) * 2.5
        pelvis_tilt_deg = 0.0
        lean_deg = -1.5
        head_tilt = math.sin(t * 5.8) * 3.8
        expr = "grin"
        cheek_tint = True
        is_blink = False
        foot_l = (-21.0, -4.0 - bounce * 4.0)
        foot_r = (21.0, -4.0 - bounce * 4.0)

    elif active_pose == "react":
        recoil = math.exp(-lt * 4.0) if poses else (0.5 + 0.5 * math.sin(t * 4.0))
        bob = 5.5 * recoil + 1.2 * math.sin(t * 9.0)
        hip_cx = -5.0 - 3.0 * recoil
        pelvis_tilt_deg = -2.5
        lean_deg = -7.5 - 3.0 * recoil
        head_tilt = 5.0 + 2.2 * recoil
        expr = "surprise"
        is_blink = False
        glance_x = 1.0
        glance_y = 0.4
        show_sweat = True
        foot_l = (-23.0, -4.0)
        foot_r = (18.0, -4.0)

    # ------------------------------------------------------------------
    # Pelvis, dual-contour slender torso, shoulders, neck, and head
    # ------------------------------------------------------------------
    torso_len = 110.0
    lean_rad = math.radians(lean_deg)
    sh_cx = hip_cx + math.sin(lean_rad) * torso_len
    sh_cy = hip_cy - math.cos(lean_rad) * torso_len

    # Horizontal pelvis bar (with subtle contrapposto tilt)
    hip_span = 14.0
    pelv_rad = math.radians(pelvis_tilt_deg)
    hip_l = (hip_cx - math.cos(pelv_rad) * hip_span,
             hip_cy - math.sin(pelv_rad) * hip_span)
    hip_r = (hip_cx + math.cos(pelv_rad) * hip_span,
             hip_cy + math.sin(pelv_rad) * hip_span)

    # Shoulders
    sh_span = 20.0
    sh_tilt_rad = math.radians(lean_deg * 0.55)
    sh_l = (sh_cx - math.cos(sh_tilt_rad) * sh_span,
            sh_cy - math.sin(sh_tilt_rad) * sh_span)
    sh_r = (sh_cx + math.cos(sh_tilt_rad) * sh_span,
            sh_cy + math.sin(sh_tilt_rad) * sh_span)

    # Gentle waist contour points (slender, natural curve)
    waist_l = (
        (sh_l[0] * 0.45 + hip_l[0] * 0.55) + 2.2 - math.cos(lean_rad) * 1.5,
        (sh_l[1] * 0.45 + hip_l[1] * 0.55),
    )
    waist_r = (
        (sh_r[0] * 0.45 + hip_r[0] * 0.55) - 2.2 - math.cos(lean_rad) * 1.5,
        (sh_r[1] * 0.45 + hip_r[1] * 0.55),
    )

    neck_top_x = sh_cx + math.sin(lean_rad) * 17.0
    neck_top_y = sh_cy - math.cos(lean_rad) * 17.0

    head_rad = math.radians(lean_deg * 0.7 + head_tilt * 0.35)
    head_cx = neck_top_x + math.sin(head_rad) * 41.0
    head_cy = neck_top_y - math.cos(head_rad) * 41.0

    # ------------------------------------------------------------------
    # Arm targets & 2-bone IK
    # ------------------------------------------------------------------
    pointing_right = False
    pointing_left = False

    if active_pose == "point":
        dir_sign = -1.0 if (pt_local is not None and pt_local[0] < -4.0) else 1.0
        if pt_local is not None:
            tx = pt_local[0]
            ty = pt_local[1] - bob
        else:
            tx = 108.0 * dir_sign
            ty = -244.0
        pulse = math.sin(t * 5.0) * 1.5 * dir_sign
        if dir_sign > 0:
            dx_t = (tx + pulse) - sh_r[0]
            dy_t = ty - sh_r[1]
            d_t = math.hypot(dx_t, dy_t)
            # Pull wrist back by fingertip offset (16 units) so fingertip touches target
            if d_t > 20.0:
                ux_t, uy_t = dx_t / d_t, dy_t / d_t
                hand_r_target = (tx + pulse - ux_t * 16.0, ty - uy_t * 16.0)
            else:
                hand_r_target = (tx + pulse, ty)
            hand_l_target = (hip_l[0] - 11.0, hip_l[1] - 4.0)
            elbow_r_dir = -1.0
            elbow_l_dir = 1.0
            pointing_right = True
        else:
            dx_t = (tx + pulse) - sh_l[0]
            dy_t = ty - sh_l[1]
            d_t = math.hypot(dx_t, dy_t)
            if d_t > 20.0:
                ux_t, uy_t = dx_t / d_t, dy_t / d_t
                hand_l_target = (tx + pulse - ux_t * 16.0, ty - uy_t * 16.0)
            else:
                hand_l_target = (tx + pulse, ty)
            hand_r_target = (hip_r[0] + 11.0, hip_r[1] - 4.0)
            elbow_l_dir = 1.0
            elbow_r_dir = -1.0
            pointing_left = True

    elif active_pose == "wave":
        wave_ang = math.sin(t * 7.5) * 0.40
        el_ang = math.radians(-38.0)
        el_r = (sh_r[0] + math.cos(el_ang) * L_UPPER_ARM,
                sh_r[1] + math.sin(el_ang) * L_UPPER_ARM)
        hand_r_target = (
            el_r[0] + math.sin(wave_ang + 0.30) * (L_FOREARM - 1.0),
            el_r[1] - math.cos(wave_ang + 0.30) * (L_FOREARM - 1.0),
        )
        hand_l_target = (hip_l[0] - 11.0, hip_l[1] - 3.0)
        elbow_r_dir = -1.0
        elbow_l_dir = 1.0

    elif active_pose == "dance":
        beat = t * 5.2
        s_b = math.sin(beat)
        c_b = math.cos(beat)
        hand_l_target = (sh_l[0] - 34.0 + s_b * 12.0, sh_l[1] - 18.0 - c_b * 16.0)
        hand_r_target = (sh_r[0] + 32.0 + s_b * 12.0, sh_r[1] + 12.0 + c_b * 16.0)
        elbow_l_dir = 1.0
        elbow_r_dir = -1.0

    elif active_pose == "think":
        # Left arm crosses torso to support right elbow; right hand rests at chin
        hand_l_target = (sh_r[0] - 6.0, sh_r[1] + 50.0)
        chin_x = head_cx + math.sin(math.radians(head_tilt)) * 38.0 + 6.0
        chin_y = head_cy + math.cos(math.radians(head_tilt)) * 38.0 + 1.0
        hand_r_target = (chin_x, chin_y + math.sin(t * 3.0) * 1.2)
        elbow_l_dir = 1.0
        elbow_r_dir = -1.0

    elif active_pose == "walk":
        phase = t * 5.8
        swing = math.sin(phase)
        hand_l_target = (sh_l[0] + swing * 32.0, sh_l[1] + 92.0 - abs(swing) * 8.0)
        hand_r_target = (sh_r[0] - swing * 32.0, sh_r[1] + 92.0 - abs(swing) * 8.0)
        elbow_l_dir = -1.0
        elbow_r_dir = -1.0

    elif active_pose == "talk":
        g1 = math.sin(t * 4.2)
        g2 = math.cos(t * 3.4)
        hand_l_target = (sh_l[0] - 20.0 + g1 * 7.5, sh_l[1] + 54.0 + g2 * 8.5)
        hand_r_target = (sh_r[0] + 22.0 - g2 * 8.5, sh_r[1] + 50.0 + g1 * 9.5)
        elbow_l_dir = 1.0
        elbow_r_dir = -1.0

    elif active_pose == "celebrate":
        pump = math.sin(t * 5.8) * 5.5
        hand_l_target = (sh_l[0] - 34.0, sh_l[1] - 86.0 + pump)
        hand_r_target = (sh_r[0] + 34.0, sh_r[1] - 86.0 + pump)
        elbow_l_dir = 1.0
        elbow_r_dir = -1.0

    elif active_pose == "react":
        hand_l_target = (sh_l[0] - 22.0, sh_l[1] - 14.0)
        hand_r_target = (sh_r[0] + 22.0, sh_r[1] - 18.0)
        elbow_l_dir = 1.0
        elbow_r_dir = -1.0

    else:  # idle
        sway = math.sin(t * 2.3) * 1.2
        hand_l_target = (hip_l[0] - 12.0 - sway, hip_l[1] - 3.0)
        hand_r_target = (hip_r[0] + 12.0 + sway, hip_r[1] - 2.0)
        elbow_l_dir = 1.0
        elbow_r_dir = -1.0

    elbow_l, hand_l = solve_ik(
        sh_l[0], sh_l[1], hand_l_target[0], hand_l_target[1],
        L_UPPER_ARM, L_FOREARM, bend_dir=elbow_l_dir
    )
    elbow_r, hand_r = solve_ik(
        sh_r[0], sh_r[1], hand_r_target[0], hand_r_target[1],
        L_UPPER_ARM, L_FOREARM, bend_dir=elbow_r_dir
    )

    ankle_l_target = (foot_l[0], foot_l[1] - 4.0)
    ankle_r_target = (foot_r[0], foot_r[1] - 4.0)
    knee_l, ankle_l = solve_ik(
        hip_l[0], hip_l[1], ankle_l_target[0], ankle_l_target[1],
        L_THIGH, L_SHIN, bend_dir=knee_l_dir
    )
    knee_r, ankle_r = solve_ik(
        hip_r[0], hip_r[1], ankle_r_target[0], ankle_r_target[1],
        L_THIGH, L_SHIN, bend_dir=knee_r_dir
    )

    # ------------------------------------------------------------------
    # Render back-to-front in clean pen-and-ink layers
    # ------------------------------------------------------------------
    # 1. Ground shadow (fixed at y=0, unaffected by vertical bob)
    shadow_w = max(24.0, 33.0 + bob * 0.45)
    sh_pts = []
    for i in range(18):
        th = (i / 18.0) * math.tau
        sh_pts.append((x + (hip_cx * 0.5 + shadow_w * math.cos(th)) * s,
                       ground + (3.2 * math.sin(th)) * s))
    d.polygon(sh_pts, fill=shadow_col)

    # 2. Back arm (left arm)
    draw_limb(sh_l, elbow_l, hand_l, width=2.25, seed=60)
    draw_hand(hand_l, elbow_l, seed=65, pointing=pointing_left)

    # 3. Two separate near-parallel legs & feet (no X-crossing)
    draw_limb(hip_l, knee_l, ankle_l, width=2.45, seed=70)
    draw_foot(ankle_l, angle_deg=foot_l_ang, seed=75)

    draw_limb(hip_r, knee_r, ankle_r, width=2.45, seed=80)
    draw_foot(ankle_r, angle_deg=foot_r_ang, seed=85)

    # 4. Open slender torso: shoulder line, two parallel contour lines, pelvis bar, neck
    pen_line([sh_l, (sh_cx, sh_cy - 1.0), sh_r], width=2.25, color=ink, seed=90, amp=0.45)
    pen_line([sh_l, waist_l, hip_l], width=2.35, color=ink, seed=92, amp=0.65)
    pen_line([sh_r, waist_r, hip_r], width=2.35, color=ink, seed=94, amp=0.65)
    pen_line([hip_l, hip_r], width=2.35, color=ink, seed=96, amp=0.40)
    pen_line([(sh_cx, sh_cy), (neck_top_x, neck_top_y)], width=2.3, color=ink, seed=98, amp=0.35)

    # 5. Head & expressive face (preserved from v2)
    pen_oval(head_cx, head_cy, 35.0, 42.0, angle_deg=head_tilt, fill=paper,
             outline=ink, width=2.4, seed=100, amp=0.80, steps=28)
    draw_face(
        head_cx, head_cy, head_tilt, expr,
        blink=is_blink, talk_open=talk_open,
        glance_x=glance_x, glance_y=glance_y,
        cheek_tint=cheek_tint, sweat=show_sweat,
    )

    # 6. Front arm (right arm)
    draw_limb(sh_r, elbow_r, hand_r, width=2.3, seed=110)
    draw_hand(hand_r, elbow_r, seed=115, pointing=pointing_right)

    # 7. Minimal meaningful pose accents
    if active_pose == "wave":
        for idx_w, r_arc in enumerate((15.0, 22.0)):
            arc_pts = []
            for k in range(5):
                a = math.radians(-125 + k * 14)
                arc_pts.append((hand_r[0] + r_arc * math.cos(a),
                                hand_r[1] + r_arc * math.sin(a)))
            pen_line(arc_pts, width=1.4, color=soft_ink, seed=130 + idx_w, amp=0.2)

    elif active_pose == "think":
        float_y = math.sin(t * 2.4) * 2.5
        pen_oval(head_cx + 34.0, head_cy - 34.0 + float_y, 2.6, 2.6,
                 fill=paper, outline=soft_ink, width=1.4, seed=140, amp=0.2, steps=12)
        pen_oval(head_cx + 44.0, head_cy - 46.0 - float_y, 4.2, 3.8,
                 fill=paper, outline=soft_ink, width=1.4, seed=141, amp=0.25, steps=14)

    elif active_pose == "celebrate":
        sparks = [
            ((head_cx - 34.0, head_cy - 54.0), (head_cx - 42.0, head_cy - 66.0), warm_yellow),
            ((head_cx, head_cy - 58.0), (head_cx, head_cy - 72.0), warm_green),
            ((head_cx + 34.0, head_cy - 54.0), (head_cx + 42.0, head_cy - 66.0), warm_red),
        ]
        for idx_s, (p_a, p_b, col_s) in enumerate(sparks):
            pen_line([p_a, p_b], width=1.8, color=col_s, seed=150 + idx_s, amp=0.2)

    elif active_pose == "react":
        sparks = [
            ((head_cx - 36.0, head_cy - 36.0), (head_cx - 48.0, head_cy - 44.0), warm_red),
            ((head_cx - 40.0, head_cy - 20.0), (head_cx - 53.0, head_cy - 22.0), warm_yellow),
        ]
        for idx_r, (p_a, p_b, col_r) in enumerate(sparks):
            pen_line([p_a, p_b], width=1.8, color=col_r, seed=160 + idx_r, amp=0.2)

    elif active_pose == "point" and pt_local is not None:
        tx, ty = pt_local[0], pt_local[1] - bob
        pen_oval(tx, ty, 5.5, 5.5, fill=None, outline=warm_red,
                 width=1.5, seed=170, amp=0.25, steps=16)

    return None
