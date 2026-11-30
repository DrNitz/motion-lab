"""Clean line-art character renderer for motionlab (v4).

Drop-in replacement for figure_v3: same API, same poses, but rebuilt to match
the smooth monochrome vector-stickman reference sheet:
  * circle head, tuft hair, dot eyes, simple smile
  * short neck, rounded egg torso, separate pelvis oval
  * single-flow stick limbs with mitten hands & leaf feet
  * grey scribble ground shadow
  * 3x supersampled offscreen tile -> LANCZOS downscale = anti-aliased strokes
"""
import math
from PIL import Image, ImageDraw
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

SS = 3  # supersample factor (smoothness of every stroke)


def draw_character(d, theme, x, ground, scale, t, pose="idle",
                   point=None, poses=None, zoom=1.0):
    """Draw a smooth monochrome cartoon stickman onto PIL ImageDraw `d`."""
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
    soft_ink = rgb(mix(theme.ink, theme.bg, 0.45))
    shadow_col = rgb(mix(theme.bg, theme.ink, 0.22))

    bob = 0.0

    # ------------------------------------------------------------------
    # Geometry helpers (pure smooth curves, no drift noise)
    # ------------------------------------------------------------------
    def cubic_bezier(p0, p1, p2, p3, steps=14):
        out = []
        for i in range(steps + 1):
            u = i / steps
            iu = 1.0 - u
            b0, b1 = iu * iu * iu, 3.0 * iu * iu * u
            b2, b3 = 3.0 * iu * u * u, u * u * u
            out.append((b0 * p0[0] + b1 * p1[0] + b2 * p2[0] + b3 * p3[0],
                        b0 * p0[1] + b1 * p1[1] + b2 * p2[1] + b3 * p3[1]))
        return out

    def quad_bezier(p0, p1, p2, steps=12):
        out = []
        for i in range(steps + 1):
            u = i / steps
            iu = 1.0 - u
            out.append((iu * iu * p0[0] + 2.0 * iu * u * p1[0] + u * u * p2[0],
                        iu * iu * p0[1] + 2.0 * iu * u * p1[1] + u * u * p2[1]))
        return out

    def catmull_rom(pts, steps=10, closed=False):
        n = len(pts)
        if n < 2:
            return list(pts)
        if n == 2:
            return quad_bezier(pts[0], ((pts[0][0] + pts[1][0]) * 0.5,
                                        (pts[0][1] + pts[1][1]) * 0.5),
                               pts[1], steps=steps)
        out = []
        count = n if closed else n - 1
        for i in range(count):
            p0 = pts[(i - 1) % n] if closed else pts[max(0, i - 1)]
            p1 = pts[i]
            p2 = pts[(i + 1) % n]
            p3 = pts[(i + 2) % n] if closed else pts[min(n - 1, i + 2)]
            for k in range(steps):
                u = k / steps
                u2, u3 = u * u, u * u * u
                qx = 0.5 * ((2.0 * p1[0]) + (-p0[0] + p2[0]) * u
                            + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * u2
                            + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * u3)
                qy = 0.5 * ((2.0 * p1[1]) + (-p0[1] + p2[1]) * u
                            + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * u2
                            + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * u3)
                out.append((qx, qy))
        if not closed:
            out.append(pts[-1])
        return out

    def solve_ik(ax, ay, bx, by, l1, l2, bend_dir=1.0):
        dx, dy = bx - ax, by - ay
        raw = math.hypot(dx, dy)
        dist = max(abs(l1 - l2) + 0.5, min(l1 + l2 - 0.1, raw))
        ux, uy = (dx / raw, dy / raw) if raw > 1e-5 else (0.0, 1.0)
        ex, ey = ax + ux * dist, ay + uy * dist
        cos_a = (l1 * l1 + dist * dist - l2 * l2) / (2.0 * l1 * dist)
        alpha = math.acos(max(-1.0, min(1.0, cos_a)))
        base = math.atan2(uy, ux)
        th = base + bend_dir * alpha
        return (ax + l1 * math.cos(th), ay + l1 * math.sin(th)), (ex, ey)

    def solve_arm_ik(sh, target, l1, l2, side="right", forward_walk=False):
        cp = solve_ik(sh[0], sh[1], target[0], target[1], l1, l2, 1.0)
        cn = solve_ik(sh[0], sh[1], target[0], target[1], l1, l2, -1.0)
        if forward_walk:
            return cp if cp[0][0] <= cn[0][0] else cn
        if side == "left":
            return cp if cp[0][0] <= cn[0][0] else cn
        return cp if cp[0][0] >= cn[0][0] else cn

    def rot_head(hx, hy, cx, cy, tilt_deg):
        rad = math.radians(tilt_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        return (cx + hx * ca - hy * sa, cy + hx * sa + hy * ca)

    # ------------------------------------------------------------------
    # Proportions & pose kinematics (~360 local units tall, y=0 at feet)
    # ------------------------------------------------------------------
    L_THIGH, L_SHIN = 70.0, 70.0
    L_UPPER_ARM, L_FOREARM = 50.0, 46.0
    HEAD_R = 34.0
    blink_cycle = (t * 0.97 + 0.4) % 3.6
    is_blink = blink_cycle < 0.14
    hip_cx, hip_cy = 1.5, -152.0
    pelvis_tilt_deg, lean_deg, head_tilt = 2.0, -1.0, -2.0
    expr, talk_open = "smile", 0.0
    glance_x, glance_y = 0.4, 0.0
    show_sweat = False
    foot_l, foot_r = (-22.0, -14.5), (21.0, -14.5)
    foot_l_facing = foot_r_facing = 1.0
    foot_l_ang = foot_r_ang = 0.0
    knee_l_dir, knee_r_dir = 1.0, -1.0
    hand_l_style = hand_r_style = "relaxed"
    aim_l = aim_r = None
    walk_arms = False
    pt_local = None
    if point is not None:
        pt_local = ((point[0] - x) / s, (point[1] - ground) / s)

    if active_pose == "idle":
        breath = 0.5 + 0.5 * math.sin(t * 2.3)
        bob = -1.5 * breath
        hip_cx = 1.5 + math.sin(t * 1.15) * 1.0
        lean_deg = -1.0 + math.sin(t * 1.15) * 0.7
        head_tilt = -2.0 + math.sin(t * 1.4) * 1.1
    elif active_pose == "point":
        dir_sign = -1.0 if (pt_local is not None and pt_local[0] < -4.0) else 1.0
        bob = -1.0 * (0.5 + 0.5 * math.sin(t * 2.5))
        hip_cx = 3.5 * dir_sign
        pelvis_tilt_deg = 2.0 * dir_sign
        lean_deg = 6.0 * dir_sign
        head_tilt = 3.5 * dir_sign
        expr = "focus"
        if pt_local is not None:
            dx_e = pt_local[0] - hip_cx
            dy_e = (pt_local[1] - bob) - (-308.0)
            dd_ = max(1.0, math.hypot(dx_e, dy_e))
            glance_x, glance_y = (dx_e / dd_) * 2.0, (dy_e / dd_) * 1.8
        else:
            glance_x, glance_y = 1.8 * dir_sign, -0.4
        if dir_sign > 0:
            hand_r_style = "point"
        else:
            hand_l_style = "point"
    elif active_pose == "wave":
        bob = -2.2 * abs(math.sin(t * 3.8))
        hip_cx = 2.0
        lean_deg = -2.2
        head_tilt = 5.0 + math.sin(t * 3.8) * 1.8
        expr = "happy_arcs"
        hand_r_style = "open"
    elif active_pose == "dance":
        beat = t * 5.2
        sway, bounce = math.sin(beat), abs(math.sin(beat))
        bob = -9.0 * bounce
        hip_cx = sway * 6.0
        pelvis_tilt_deg = sway * 4.5
        lean_deg = -sway * 5.5
        head_tilt = sway * 7.0
        expr = "happy_arcs"
        lift_l = max(0.0, sway) * 8.0
        lift_r = max(0.0, -sway) * 8.0
        foot_l = (-23.0 + sway * 4.0, -14.5 - lift_l)
        foot_r = (23.0 + sway * 4.0, -14.5 - lift_r)
        foot_l_ang = foot_r_ang = sway * 5.0
        hand_l_style = hand_r_style = "index_up"
    elif active_pose == "think":
        bob = -1.0 * (0.5 + 0.5 * math.sin(t * 2.0))
        hip_cx = -2.0
        pelvis_tilt_deg = -2.0
        lean_deg = -2.8
        head_tilt = -6.5 + math.sin(t * 1.8) * 1.0
        expr = "think"
        glance_x, glance_y = 1.5, -1.5
    elif active_pose == "walk":
        phase = t * 5.8
        swing = math.sin(phase)
        bob = -6.5 * abs(swing)
        pelvis_tilt_deg = swing * 3.0
        lean_deg = 6.0
        head_tilt = 1.5 + math.cos(phase * 2.0) * 1.0
        glance_x = 1.4
        stride = 26.0
        foot_l = (-swing * stride, -14.5 - max(0.0, -math.cos(phase)) * 15.0)
        foot_r = (swing * stride, -14.5 - max(0.0, math.cos(phase)) * 15.0)
        foot_l_ang = max(0.0, -math.cos(phase)) * 14.0
        foot_r_ang = max(0.0, math.cos(phase)) * 14.0
        knee_l_dir = knee_r_dir = -1.0
        walk_arms = True
    elif active_pose == "talk":
        bob = -1.6 * (0.5 + 0.5 * math.sin(t * 3.2))
        hip_cx = 1.5 + math.sin(t * 1.7) * 2.0
        lean_deg = 1.2 + math.sin(t * 1.7) * 1.2
        head_tilt = math.sin(t * 2.9) * 3.0
        expr = "talk"
        talk_open = min(1.0, abs(math.sin(t * 9.2) * 0.65 + math.sin(t * 14.5) * 0.35))
        glance_x = 0.6
        hand_l_style = hand_r_style = "open"
    elif active_pose == "celebrate":
        bounce = abs(math.sin(t * 5.8))
        bob = -10.5 * bounce
        hip_cx = math.sin(t * 2.9) * 2.5
        pelvis_tilt_deg = 0.0
        lean_deg = -1.2
        head_tilt = math.sin(t * 5.8) * 3.8
        expr = "happy_arcs"
        is_blink = False
        foot_l = (-23.0, -14.5 - bounce * 4.0)
        foot_r = (23.0, -14.5 - bounce * 4.0)
        hand_l_style = hand_r_style = "index_up"
    elif active_pose == "react":
        recoil = math.exp(-lt * 4.0) if poses else (0.5 + 0.5 * math.sin(t * 4.0))
        bob = 5.0 * recoil + 1.2 * math.sin(t * 9.0)
        hip_cx = -5.0 - 2.5 * recoil
        pelvis_tilt_deg = -2.0
        lean_deg = -7.0 - 2.5 * recoil
        head_tilt = 4.5 + 2.0 * recoil
        expr = "surprise"
        is_blink = False
        glance_x, glance_y = 1.0, 0.4
        show_sweat = True
        foot_l, foot_r = (-25.0, -14.5), (20.0, -14.5)
        hand_l_style = hand_r_style = "open"

    # ------------------------------------------------------------------
    # Torso / shoulder / neck / head anchors
    # ------------------------------------------------------------------
    torso_len = 104.0
    lean_rad = math.radians(lean_deg)
    sh_cx = hip_cx + math.sin(lean_rad) * torso_len
    sh_cy = hip_cy - math.cos(lean_rad) * torso_len
    hip_span = 14.5
    pelv_rad = math.radians(pelvis_tilt_deg)
    hip_l = (hip_cx - math.cos(pelv_rad) * hip_span, hip_cy - math.sin(pelv_rad) * hip_span)
    hip_r = (hip_cx + math.cos(pelv_rad) * hip_span, hip_cy + math.sin(pelv_rad) * hip_span)
    sh_span = 18.5
    sh_tilt = math.radians(lean_deg * 0.5)
    sh_l = (sh_cx - math.cos(sh_tilt) * sh_span, sh_cy - math.sin(sh_tilt) * sh_span)
    sh_r = (sh_cx + math.cos(sh_tilt) * sh_span, sh_cy + math.sin(sh_tilt) * sh_span)
    neck_top_x = sh_cx + math.sin(lean_rad) * 14.0
    neck_top_y = sh_cy - math.cos(lean_rad) * 14.0
    head_rad = math.radians(lean_deg * 0.65 + head_tilt * 0.35)
    head_cx = neck_top_x + math.sin(head_rad) * 39.0
    head_cy = neck_top_y - math.cos(head_rad) * 39.0

    # ------------------------------------------------------------------
    # Arm targets & 2-bone IK
    # ------------------------------------------------------------------
    if active_pose == "point":
        dir_sign = -1.0 if (pt_local is not None and pt_local[0] < -4.0) else 1.0
        if pt_local is not None:
            tx, ty = pt_local[0], pt_local[1] - bob
        else:
            tx, ty = 112.0 * dir_sign, -246.0
        pulse = math.sin(t * 5.0) * 1.5 * dir_sign
        sh = sh_r if dir_sign > 0 else sh_l
        dx_t, dy_t = (tx + pulse) - sh[0], ty - sh[1]
        d_t = max(1e-4, math.hypot(dx_t, dy_t))
        ux_t, uy_t = dx_t / d_t, dy_t / d_t
        reach_d = min(L_UPPER_ARM + L_FOREARM - 2.0, max(35.0, d_t - 20.0))
        tgt = (sh[0] + ux_t * reach_d, sh[1] + uy_t * reach_d)
        if dir_sign > 0:
            aim_r = (ux_t, uy_t)
            hand_r_target, hand_l_target = tgt, (hip_l[0] - 11.0, hip_l[1] - 4.0)
        else:
            aim_l = (ux_t, uy_t)
            hand_l_target, hand_r_target = tgt, (hip_r[0] + 11.0, hip_r[1] - 4.0)
    elif active_pose == "wave":
        wave_ang = math.sin(t * 7.5) * 0.36
        el = (sh_r[0] + 38.0, sh_r[1] - 18.0)
        hand_r_target = (el[0] + math.sin(wave_ang + 0.25) * (L_FOREARM - 1.0),
                         el[1] - math.cos(wave_ang + 0.25) * (L_FOREARM - 1.0))
        hand_l_target = (hip_l[0] - 11.0, hip_l[1] - 4.0)
    elif active_pose == "dance":
        s_b, c_b = math.sin(t * 5.2), math.cos(t * 5.2)
        hand_l_target = (sh_l[0] - 46.0 + s_b * 8.0, sh_l[1] - 42.0 - c_b * 8.0)
        hand_r_target = (sh_r[0] + 46.0 + s_b * 8.0, sh_r[1] - 42.0 + c_b * 8.0)
        aim_l = aim_r = (0.0, -1.0)
    elif active_pose == "think":
        hand_l_target = (sh_r[0] - 8.0, sh_r[1] + 54.0)
        chin_x = head_cx + math.sin(math.radians(head_tilt)) * 37.0 + 6.0
        chin_y = head_cy + math.cos(math.radians(head_tilt)) * 37.0 + 1.0
        hand_r_target = (chin_x, chin_y + math.sin(t * 3.0) * 1.2)
    elif active_pose == "walk":
        swing = math.sin(t * 5.8)
        hand_l_target = (sh_l[0] + swing * 30.0, sh_l[1] + 86.0 - abs(swing) * 7.0)
        hand_r_target = (sh_r[0] - swing * 30.0, sh_r[1] + 86.0 - abs(swing) * 7.0)
    elif active_pose == "talk":
        g1, g2 = math.sin(t * 4.2), math.cos(t * 3.4)
        hand_l_target = (sh_l[0] - 28.0 + g1 * 7.0, sh_l[1] + 44.0 + g2 * 8.0)
        hand_r_target = (sh_r[0] + 30.0 - g2 * 8.0, sh_r[1] + 40.0 + g1 * 9.0)
    elif active_pose == "celebrate":
        pump = math.sin(t * 5.8) * 5.0
        hand_l_target = (sh_l[0] - 48.0, sh_l[1] - 52.0 + pump)
        hand_r_target = (sh_r[0] + 48.0, sh_r[1] - 52.0 + pump)
        aim_l = aim_r = (0.0, -1.0)
    elif active_pose == "react":
        hand_l_target = (sh_l[0] - 44.0, sh_l[1] - 24.0)
        hand_r_target = (sh_r[0] + 44.0, sh_r[1] - 28.0)
    else:  # idle
        sway = math.sin(t * 2.3) * 1.2
        hand_l_target = (hip_l[0] - 11.0 - sway, hip_l[1] - 5.0)
        hand_r_target = (hip_r[0] + 11.0 + sway, hip_r[1] - 4.0)

    elbow_l, hand_l = solve_arm_ik(sh_l, hand_l_target, L_UPPER_ARM, L_FOREARM,
                                   side="left", forward_walk=walk_arms)
    elbow_r, hand_r = solve_arm_ik(sh_r, hand_r_target, L_UPPER_ARM, L_FOREARM,
                                   side="right", forward_walk=walk_arms)
    knee_l, ankle_l = solve_ik(hip_l[0], hip_l[1], foot_l[0], foot_l[1],
                               L_THIGH, L_SHIN, bend_dir=knee_l_dir)
    knee_r, ankle_r = solve_ik(hip_r[0], hip_r[1], foot_r[0], foot_r[1],
                               L_THIGH, L_SHIN, bend_dir=knee_r_dir)

    # ------------------------------------------------------------------
    # Supersampled tile setup (anti-aliased output)
    # ------------------------------------------------------------------
    xs = [head_cx - 80, head_cx + 80, sh_l[0] - 115, sh_r[0] + 115,
          hand_l[0] - 40, hand_l[0] + 40, hand_r[0] - 40, hand_r[0] + 40,
          foot_l[0] - 45, foot_r[0] + 45, hip_cx - 60, hip_cx + 60]
    ys = [head_cy - 105, head_cy + 50, 25.0, sh_cy - 30,
          foot_l[1] - 10, foot_r[1] - 10,
          hand_l[1] - 40, hand_l[1] + 40, hand_r[1] - 40, hand_r[1] + 40]
    if pt_local is not None:
        xs += [pt_local[0] - 25, pt_local[0] + 25]
        ys += [pt_local[1] - 25, pt_local[1] + 25]
    left, right = min(xs) - 6.0, max(xs) + 6.0
    top, bottom = min(ys) - 6.0, max(ys) + 6.0

    base = getattr(d, "_image", None)
    use_ss = base is not None and SS > 1
    if use_ss:
        w_small = max(2, int(round((right - left) * s)))
        h_small = max(2, int(round((bottom - top) * s)))
        tile = Image.new("RGBA", (w_small * SS, h_small * SS), (0, 0, 0, 0))
        dd = ImageDraw.Draw(tile)
        k = s * SS

        def T(px, py, fix=False):
            yy = py if fix else py + bob
            return ((px - left) * k, (yy - top) * k)
    else:
        dd = d
        k = s

        def T(px, py, fix=False):
            yy = py if fix else py + bob
            return (x + px * k, ground + yy * k)

    def stroke_w(v):
        return max(1, int(round(v * k)))

    def round_cap(pt, width, color):
        r = max(0.9, width * k * 0.5)
        cx, cy = T(pt[0], pt[1])
        dd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)

    def pen_line(pts, width=2.3, color=None, caps=True, fix=False):
        if len(pts) < 2:
            return
        color = color or ink
        spts = [T(px, py, fix) for px, py in pts]
        w_px = stroke_w(width)
        dd.line(spts, fill=color, width=w_px, joint="curve")
        if caps and w_px >= 2:
            round_cap(pts[0], width, color)
            round_cap(pts[-1], width, color)

    def pen_poly(pts, fill=None, outline=None, width=2.3, smooth=True):
        if len(pts) < 3:
            return
        cpts = catmull_rom(pts, steps=10, closed=True) if smooth else pts
        spts = [T(px, py) for px, py in cpts]
        if fill is not None:
            dd.polygon(spts, fill=fill)
        if outline is not None:
            dd.line(spts + [spts[0]], fill=outline, width=stroke_w(width), joint="curve")

    def pen_oval(cx, cy, rx, ry, angle_deg=0.0, fill=None, outline=None,
                 width=2.3, steps=56):
        rad = math.radians(angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        spts = []
        for i in range(steps):
            th = (i / steps) * math.tau
            lx, ly = rx * math.cos(th), ry * math.sin(th)
            spts.append(T(cx + lx * ca - ly * sa, cy + lx * sa + ly * ca))
        if fill is not None:
            dd.polygon(spts, fill=fill)
        if outline is not None:
            dd.line(spts + [spts[0]], fill=outline, width=stroke_w(width), joint="curve")

    def draw_capsule(p0, p1, radius, fill=paper, outline=ink, width=2.0, steps=12):
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        dlen = math.hypot(dx, dy)
        if dlen < 1e-4:
            pen_oval(p0[0], p0[1], radius, radius, fill=fill, outline=outline, width=width)
            return
        base_ang = math.atan2(dy, dx)
        pts = []
        for i in range(steps + 1):
            a = base_ang - math.pi * 0.5 + (i / steps) * math.pi
            pts.append((p1[0] + math.cos(a) * radius, p1[1] + math.sin(a) * radius))
        for i in range(steps + 1):
            a = base_ang + math.pi * 0.5 + (i / steps) * math.pi
            pts.append((p0[0] + math.cos(a) * radius, p0[1] + math.sin(a) * radius))
        spts = [T(qx, qy) for qx, qy in pts]
        if fill is not None:
            dd.polygon(spts, fill=fill)
        if outline is not None:
            dd.line(spts + [spts[0]], fill=outline, width=stroke_w(width), joint="curve")

    def draw_limb(p0, p1, p2, width=2.5, softness=0.24):
        v1x, v1y = p0[0] - p1[0], p0[1] - p1[1]
        v2x, v2y = p2[0] - p1[0], p2[1] - p1[1]
        d1, d2 = math.hypot(v1x, v1y), math.hypot(v2x, v2y)
        if d1 > 1e-4 and d2 > 1e-4:
            trim = min(d1, d2) * softness
            q_in = (p1[0] + v1x / d1 * trim, p1[1] + v1y / d1 * trim)
            q_out = (p1[0] + v2x / d2 * trim, p1[1] + v2y / d2 * trim)
            pts = (quad_bezier(p0, ((p0[0] + q_in[0]) * 0.5, (p0[1] + q_in[1]) * 0.5), q_in, steps=8)[:-1]
                   + quad_bezier(q_in, p1, q_out, steps=10)
                   + quad_bezier(q_out, ((q_out[0] + p2[0]) * 0.5, (q_out[1] + p2[1]) * 0.5), p2, steps=8)[1:])
        else:
            pts = quad_bezier(p0, p1, p2, steps=14)
        pen_line(pts, width=width, color=ink, caps=True)

    def draw_mitten(wrist, elbow, side="right", style="relaxed", aim_dir=None):
        dx, dy = wrist[0] - elbow[0], wrist[1] - elbow[1]
        dlen = math.hypot(dx, dy)
        ux, uy = aim_dir if aim_dir is not None else ((dx / dlen, dy / dlen) if dlen > 1e-5 else (0.0, 1.0))
        px, py = -uy, ux
        if side == "right" and px > 0:
            px, py = -px, -py
        if side == "left" and px < 0:
            px, py = -px, -py

        def Hpt(along, perp):
            return (wrist[0] + ux * along + px * perp,
                    wrist[1] + uy * along + py * perp)

        ang = math.degrees(math.atan2(uy, ux))
        if style in ("index_up", "point"):
            draw_capsule(Hpt(7.0, -2.6), Hpt(21.0, -2.6), 2.7)
        if style == "open":
            draw_capsule(Hpt(5.0, 5.0), Hpt(12.5, 10.0), 2.6)
        palm_c = Hpt(8.0, 0.0)
        pen_oval(palm_c[0], palm_c[1], 8.6, 7.2, angle_deg=ang,
                 fill=paper, outline=ink, width=2.1)
        if style != "open":
            thumb = quad_bezier(Hpt(4.5, 3.0), Hpt(8.0, 5.4), Hpt(11.0, 4.2), steps=8)
            pen_line(thumb, width=1.6, color=ink, caps=False)

    def draw_foot(ankle, facing=1.0, angle_deg=0.0):
        rad = math.radians(angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)

        def Spt(lx, ly):
            wx = ankle[0] + (lx * facing) * ca - ly * sa
            wy = ankle[1] + (lx * facing) * sa + ly * ca
            return (wx, wy)

        outline = (cubic_bezier(Spt(0.0, 1.0), Spt(-8.0, 3.0), Spt(-10.5, 9.0), Spt(-8.0, 12.5), steps=10)
                   + cubic_bezier(Spt(-8.0, 12.5), Spt(-4.0, 14.5), Spt(8.0, 14.5), Spt(15.0, 12.5), steps=10)[1:]
                   + cubic_bezier(Spt(15.0, 12.5), Spt(19.5, 10.5), Spt(18.5, 7.0), Spt(13.0, 5.0), steps=8)[1:]
                   + cubic_bezier(Spt(13.0, 5.0), Spt(8.0, 3.2), Spt(4.0, 2.0), Spt(0.0, 1.0), steps=8)[1:-1])
        spts = [T(qx, qy) for qx, qy in outline]
        dd.polygon(spts, fill=paper)
        dd.line(spts + [spts[0]], fill=ink, width=stroke_w(2.2), joint="curve")

    def draw_head(hcx, hcy, tilt, expression, blink, talk_v, gl_x, gl_y, sweat):
        def H(lx, ly):
            return rot_head(lx, ly, hcx, hcy, tilt)

        # hair tuft (three smooth spikes, like reference sheet)
        spikes = (
            quad_bezier(H(-8.0, -HEAD_R + 2.0), H(-13.0, -HEAD_R - 8.0), H(-9.0, -HEAD_R - 15.0), steps=8),
            quad_bezier(H(0.0, -HEAD_R + 0.5), H(1.0, -HEAD_R - 10.0), H(6.0, -HEAD_R - 16.0), steps=8),
            quad_bezier(H(9.0, -HEAD_R + 2.0), H(14.0, -HEAD_R - 6.0), H(18.0, -HEAD_R - 10.0), steps=8),
        )
        # head circle
        pen_oval(hcx, hcy, HEAD_R, HEAD_R * 1.04, angle_deg=tilt,
                 fill=paper, outline=ink, width=2.3)
        for sp in spikes:
            pen_line(sp, width=2.2, color=ink, caps=True)
        # eyes
        eye_y = -4.0
        gx = max(-2.0, min(2.0, gl_x))
        gy = max(-2.0, min(2.0, gl_y))
        if blink and expression != "happy_arcs":
            for ex in (-11.5, 11.5):
                lid = quad_bezier(H(ex - 4.5, eye_y), H(ex, eye_y + 1.8), H(ex + 4.5, eye_y), steps=8)
                pen_line(lid, width=1.9, color=ink, caps=False)
        elif expression == "happy_arcs":
            for ex in (-11.5, 11.5):
                arc = quad_bezier(H(ex - 5.0, eye_y + 1.5), H(ex, eye_y - 4.0), H(ex + 5.0, eye_y + 1.5), steps=10)
                pen_line(arc, width=2.1, color=ink, caps=False)
        else:
            for ex in (-11.5, 11.5):
                pcx, pcy = H(ex + gx, eye_y + gy)
                r = 2.5 if expression != "surprise" else 3.1
                pen_oval(pcx, pcy, r, r, fill=ink, outline=None, width=1.0, steps=20)
        # brows
        if expression == "focus":
            for ex, sgn in ((-11.5, 1), (11.5, -1)):
                b = quad_bezier(H(ex - 5.0, -12.5), H(ex, -14.5), H(ex + 5.0, -12.0 + sgn * 0.8), steps=8)
                pen_line(b, width=1.8, color=ink, caps=False)
        elif expression == "surprise":
            for ex in (-11.5, 11.5):
                b = quad_bezier(H(ex - 5.0, -13.5), H(ex, -17.5), H(ex + 5.0, -13.5), steps=8)
                pen_line(b, width=1.9, color=ink, caps=False)
        elif expression == "think":
            b_l = quad_bezier(H(-16.5, -12.0), H(-11.5, -15.0), H(-6.5, -12.5), steps=8)
            b_r = quad_bezier(H(6.5, -10.5), H(11.5, -12.0), H(16.5, -12.8), steps=8)
            pen_line(b_l, width=1.8, color=ink, caps=False)
            pen_line(b_r, width=1.8, color=ink, caps=False)
        # mouth
        my = 13.0
        if expression in ("grin", "happy_arcs"):
            m_top = quad_bezier(H(-9.5, my - 1.0), H(0.0, my + 0.5), H(9.5, my - 1.0), steps=10)
            m_bot = cubic_bezier(H(9.5, my - 1.0), H(8.5, my + 7.0), H(-8.5, my + 7.0), H(-9.5, my - 1.0), steps=12)
            mpts = [T(qx, qy) for qx, qy in (m_top + m_bot[1:-1])]
            dd.polygon(mpts, fill=ink)
        elif expression == "smile":
            sm = quad_bezier(H(-8.0, my - 1.0), H(0.0, my + 4.0), H(8.0, my - 1.0), steps=10)
            pen_line(sm, width=1.9, color=ink, caps=False)
        elif expression == "focus":
            fc = quad_bezier(H(-6.0, my + 0.5), H(0.5, my + 1.6), H(7.0, my - 0.6), steps=8)
            pen_line(fc, width=1.9, color=ink, caps=False)
        elif expression == "think":
            tk = cubic_bezier(H(-5.5, my + 1.8), H(-1.0, my - 0.2), H(3.5, my + 1.8), H(7.5, my - 0.4), steps=10)
            pen_line(tk, width=1.9, color=ink, caps=False)
        elif expression == "talk":
            if talk_v < 0.22:
                sm = quad_bezier(H(-7.5, my - 0.5), H(0.0, my + 2.6), H(7.5, my - 0.5), steps=8)
                pen_line(sm, width=1.9, color=ink, caps=False)
            else:
                h_open = 2.6 + talk_v * 5.6
                m_top = quad_bezier(H(-8.0, my - 0.8), H(0.0, my - 0.2), H(8.0, my - 0.8), steps=8)
                m_bot = cubic_bezier(H(8.0, my - 0.8), H(7.2, my + h_open), H(-7.2, my + h_open), H(-8.0, my - 0.8), steps=12)
                mpts = [T(qx, qy) for qx, qy in (m_top + m_bot[1:-1])]
                dd.polygon(mpts, fill=ink)
        elif expression == "surprise":
            mcx, mcy = H(0.0, my + 2.5)
            pen_oval(mcx, mcy, 4.6, 6.2, angle_deg=tilt, fill=ink, outline=None, width=1.0)
        # sweat drop
        if sweat:
            sx, sy = H(26.0, -12.0)
            drop = (cubic_bezier((sx, sy - 6.0), (sx + 4.2, sy + 0.5), (sx + 3.0, sy + 4.0), (sx, sy + 5.5), steps=8)
                    + cubic_bezier((sx, sy + 5.5), (sx - 3.0, sy + 4.0), (sx - 4.2, sy + 0.5), (sx, sy - 6.0), steps=8)[1:-1])
            dpts = [T(qx, qy) for qx, qy in drop]
            dd.polygon(dpts, fill=paper)
            dd.line(dpts + [dpts[0]], fill=ink, width=stroke_w(1.5), joint="curve")

    # ------------------------------------------------------------------
    # Render back-to-front
    # ------------------------------------------------------------------
    # 1. scribble ground shadows (fixed to ground, no bob)
    for fx, fy in (foot_l, foot_r):
        for row, (x_off, half_w) in enumerate(((-2.0, 20.0), (2.0, 15.0))):
            yy = 2.0 + row * 3.4 - fy - 14.5 + 14.5
            pts = []
            for i in range(9):
                u = i / 8.0
                pts.append((fx + x_off - half_w + u * half_w * 2.0,
                            2.0 + row * 3.2 + math.sin(u * math.pi * 2.0) * 0.9))
            pen_line(pts, width=1.9, color=shadow_col, caps=True, fix=True)
    # 2. back arm
    draw_limb(sh_l, elbow_l, hand_l, width=2.5)
    draw_mitten(hand_l, elbow_l, side="left", style=hand_l_style, aim_dir=aim_l)
    # 3. legs + feet
    draw_limb(hip_l, knee_l, ankle_l, width=2.6)
    draw_foot(ankle_l, facing=foot_l_facing, angle_deg=foot_l_ang)
    draw_limb(hip_r, knee_r, ankle_r, width=2.6)
    draw_foot(ankle_r, facing=foot_r_facing, angle_deg=foot_r_ang)
    # 4. neck (hidden ends), egg torso, pelvis oval
    pen_line([(sh_cx, sh_cy - 4.0), (neck_top_x, neck_top_y - 6.0)], width=2.3, color=ink)
    torso_pts = [
        (sh_cx, sh_cy - 9.0),
        (sh_cx - 17.0, sh_cy - 4.0), (sh_cx - 19.5, sh_cy + 12.0),
        (sh_cx - 12.5, sh_cy + 38.0), (sh_cx - 11.0, sh_cy + 62.0),
        (sh_cx - 13.0, sh_cy + 86.0), (sh_cx, sh_cy + 96.0),
        (sh_cx + 13.0, sh_cy + 86.0), (sh_cx + 11.0, sh_cy + 62.0),
        (sh_cx + 12.5, sh_cy + 38.0), (sh_cx + 19.5, sh_cy + 12.0),
        (sh_cx + 17.0, sh_cy - 4.0),
    ]
    pen_poly(torso_pts, fill=paper, outline=ink, width=2.3)
    pen_oval(hip_cx, hip_cy, 15.5, 11.5, angle_deg=pelvis_tilt_deg,
             fill=paper, outline=ink, width=2.3)
    # 5. head + face
    draw_head(head_cx, head_cy, head_tilt, expr, is_blink, talk_open,
              glance_x, glance_y, show_sweat)
    # 6. front arm
    draw_limb(sh_r, elbow_r, hand_r, width=2.5)
    draw_mitten(hand_r, elbow_r, side="right", style=hand_r_style, aim_dir=aim_r)
    # 7. monochrome pose accents
    if active_pose == "wave":
        for r_arc in (20.0, 27.0):
            arc_pts = [(hand_r[0] + r_arc * math.cos(math.radians(-115 + kk * 7)),
                        hand_r[1] + r_arc * math.sin(math.radians(-115 + kk * 7))) for kk in range(9)]
            pen_line(arc_pts, width=1.6, color=soft_ink, caps=False)
    elif active_pose == "think":
        float_y = math.sin(t * 2.4) * 2.5
        pen_oval(head_cx + 36.0, head_cy - 34.0 + float_y, 2.6, 2.6,
                 fill=paper, outline=soft_ink, width=1.5)
        pen_oval(head_cx + 47.0, head_cy - 47.0 - float_y, 4.4, 3.8,
                 fill=paper, outline=soft_ink, width=1.5)
    elif active_pose == "celebrate":
        sparks = (((head_cx - 36.0, head_cy - 58.0), (head_cx - 45.0, head_cy - 70.0)),
                  ((head_cx, head_cy - 62.0), (head_cx, head_cy - 76.0)),
                  ((head_cx + 36.0, head_cy - 58.0), (head_cx + 45.0, head_cy - 70.0)))
        for p_a, p_b in sparks:
            pen_line([p_a, p_b], width=1.9, color=soft_ink, caps=True)
    elif active_pose == "react":
        sparks = (((head_cx - 40.0, head_cy - 38.0), (head_cx - 52.0, head_cy - 46.0)),
                  ((head_cx - 44.0, head_cy - 20.0), (head_cx - 57.0, head_cy - 22.0)))
        for p_a, p_b in sparks:
            pen_line([p_a, p_b], width=1.9, color=soft_ink, caps=True)
    elif active_pose == "point" and pt_local is not None:
        pen_oval(pt_local[0], pt_local[1] - bob + bob, 5.5, 5.5,
                 fill=None, outline=soft_ink, width=1.6)

    # ------------------------------------------------------------------
    # Composite supersampled tile back onto the canvas
    # ------------------------------------------------------------------
    if use_ss:
        small = tile.resize((w_small, h_small), Image.LANCZOS)
        bx, by = int(round(x + left * s)), int(round(ground + top * s))
        base.paste(small, (bx, by), small)
    return None