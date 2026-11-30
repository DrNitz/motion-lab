"""Clean line-art character renderer for motionlab (v4 - Base Poses Style).
Matches the 'Fundamental Base Poses' reference sheet:
- Thicker uniform outlines defining body volume
- Oval eyes with pupils
- Simplified hands/feet
- Specific facial expressions for emotions
"""
import math
from PIL import Image, ImageDraw
from .theme import rgb, mix

# Updated poses to match reference sheet labels where applicable
POSES = (
    "idle",      # Standing Neutral
    "point",     # Pointing
    "wave",      # Happy / Wave
    "dance",     # Happy / Dance
    "think",     # Sad / Think
    "walk",      # Running / Walk
    "talk",      # Talking
    "celebrate", # Happy / Celebrate
    "react",     # Surprise / React
    "punch",     # Punch
    "carry",     # Carrying
)

SS = 3  # supersample factor

def draw_character(d, theme, x, ground, scale, t, pose="idle",
                   point=None, poses=None, zoom=1.0):
    """Draw a smooth monochrome cartoon character matching Base Poses reference."""
    s = max(1e-4, float(scale) * float(zoom))
    active_pose = pose
    pose_start = 0.0
    
    # Handle pose sequencing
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
    
    # Colors
    ink = rgb(theme.ink)
    paper = rgb(theme.bg)
    soft_ink = rgb(mix(theme.ink, theme.bg, 0.45))
    shadow_col = rgb(mix(theme.bg, theme.ink, 0.22))
    
    bob = 0.0

    # ------------------------------------------------------------------
    # Geometry helpers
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
        if n < 2: return list(pts)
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
    # Proportions & Pose Kinematics
    # ------------------------------------------------------------------
    # Slightly chunkier proportions to match reference
    L_THIGH, L_SHIN = 65.0, 65.0
    L_UPPER_ARM, L_FOREARM = 48.0, 44.0
    HEAD_R = 32.0
    
    blink_cycle = (t * 0.97 + 0.4) % 3.6
    is_blink = blink_cycle < 0.14
    
    hip_cx, hip_cy = 0.0, -145.0
    pelvis_tilt_deg, lean_deg, head_tilt = 0.0, 0.0, 0.0
    expr, talk_open = "neutral", 0.0
    glance_x, glance_y = 0.0, 0.0
    show_sweat = False
    
    foot_l, foot_r = (-20.0, -12.0), (20.0, -12.0)
    foot_l_facing = foot_r_facing = 1.0
    foot_l_ang = foot_r_ang = 0.0
    knee_l_dir, knee_r_dir = 1.0, -1.0
    
    # Hand styles simplified for base pose look
    hand_l_style = hand_r_style = "fist" 
    aim_l = aim_r = None
    walk_arms = False
    
    pt_local = None
    if point is not None:
        pt_local = ((point[0] - x) / s, (point[1] - ground) / s)

    # --- POSE LOGIC ---
    if active_pose == "idle": # Standing Neutral
        breath = 0.5 + 0.5 * math.sin(t * 2.0)
        bob = -1.0 * breath
        hip_cx = math.sin(t * 1.0) * 0.5
        lean_deg = math.sin(t * 1.0) * 0.5
        expr = "neutral"
        hand_l_style = hand_r_style = "relaxed"
        
    elif active_pose == "point":
        dir_sign = -1.0 if (pt_local is not None and pt_local[0] < -4.0) else 1.0
        bob = -1.0
        hip_cx = 4.0 * dir_sign
        lean_deg = 5.0 * dir_sign
        head_tilt = 2.0 * dir_sign
        expr = "focus"
        if pt_local is not None:
            dx_e = pt_local[0] - hip_cx
            dy_e = (pt_local[1] - bob) - (-290.0)
            dd_ = max(1.0, math.hypot(dx_e, dy_e))
            glance_x, glance_y = (dx_e / dd_) * 2.0, (dy_e / dd_) * 1.5
        else:
            glance_x, glance_y = 1.5 * dir_sign, 0.0
            
        if dir_sign > 0:
            hand_r_style = "point"
            hand_l_style = "fist"
        else:
            hand_l_style = "point"
            hand_r_style = "fist"
            
    elif active_pose == "wave": # Happy
        bob = -2.0 * abs(math.sin(t * 4.0))
        hip_cx = 1.0
        lean_deg = -2.0
        head_tilt = 4.0 + math.sin(t * 4.0) * 2.0
        expr = "happy"
        hand_r_style = "open"
        hand_l_style = "relaxed"
        
    elif active_pose == "dance": # Happy/Dance
        beat = t * 5.0
        sway, bounce = math.sin(beat), abs(math.sin(beat))
        bob = -8.0 * bounce
        hip_cx = sway * 5.0
        pelvis_tilt_deg = sway * 4.0
        lean_deg = -sway * 5.0
        head_tilt = sway * 6.0
        expr = "happy"
        lift_l = max(0.0, sway) * 6.0
        lift_r = max(0.0, -sway) * 6.0
        foot_l = (-20.0 + sway * 3.0, -12.0 - lift_l)
        foot_r = (20.0 + sway * 3.0, -12.0 - lift_r)
        hand_l_style = hand_r_style = "open"
        
    elif active_pose == "think": # Sad/Think
        bob = -1.0
        hip_cx = -1.0
        lean_deg = -3.0
        head_tilt = -5.0
        expr = "sad"
        glance_x, glance_y = 1.0, -1.0
        hand_l_style = "relaxed"
        hand_r_style = "chin" # Hand on chin
        
    elif active_pose == "walk": # Running/Walk
        phase = t * 6.0
        swing = math.sin(phase)
        bob = -5.0 * abs(swing)
        pelvis_tilt_deg = swing * 2.0
        lean_deg = 8.0 # Leaning forward for run
        head_tilt = 2.0
        glance_x = 1.5
        stride = 24.0
        foot_l = (-swing * stride, -12.0 - max(0.0, -math.cos(phase)) * 12.0)
        foot_r = (swing * stride, -12.0 - max(0.0, math.cos(phase)) * 12.0)
        foot_l_ang = max(0.0, -math.cos(phase)) * 12.0
        foot_r_ang = max(0.0, math.cos(phase)) * 12.0
        knee_l_dir = knee_r_dir = -1.0
        walk_arms = True
        hand_l_style = hand_r_style = "fist"
        
    elif active_pose == "talk":
        bob = -1.2 * (0.5 + 0.5 * math.sin(t * 3.0))
        hip_cx = math.sin(t * 1.5) * 1.5
        lean_deg = 1.0
        head_tilt = math.sin(t * 2.5) * 2.0
        expr = "talk"
        talk_open = min(1.0, abs(math.sin(t * 8.0) * 0.6 + math.sin(t * 13.0) * 0.4))
        glance_x = 0.5
        hand_l_style = hand_r_style = "open"
        
    elif active_pose == "celebrate": # Happy
        bounce = abs(math.sin(t * 6.0))
        bob = -9.0 * bounce
        hip_cx = math.sin(t * 3.0) * 2.0
        lean_deg = -1.0
        head_tilt = math.sin(t * 6.0) * 3.0
        expr = "happy"
        is_blink = False
        foot_l = (-20.0, -12.0 - bounce * 3.0)
        foot_r = (20.0, -12.0 - bounce * 3.0)
        hand_l_style = hand_r_style = "open"
        
    elif active_pose == "react": # Surprise
        recoil = math.exp(-lt * 4.0) if poses else 0.5
        bob = 4.0 * recoil
        hip_cx = -4.0 - 2.0 * recoil
        lean_deg = -6.0 - 2.0 * recoil
        head_tilt = 3.0 + 1.5 * recoil
        expr = "surprise"
        is_blink = False
        glance_x, glance_y = 0.8, 0.2
        show_sweat = True
        hand_l_style = hand_r_style = "open"

    elif active_pose == "punch":
        dir_sign = 1.0 # Default punch right
        bob = -2.0
        hip_cx = 5.0 * dir_sign
        lean_deg = 8.0 * dir_sign
        head_tilt = 2.0 * dir_sign
        expr = "angry"
        glance_x = 2.0 * dir_sign
        # Punching arm extended
        if dir_sign > 0:
            hand_r_style = "fist_ext"
            hand_l_style = "guard"
        else:
            hand_l_style = "fist_ext"
            hand_r_style = "guard"
            
    elif active_pose == "carry":
        bob = -3.0 * (0.5 + 0.5 * math.sin(t * 3.5))
        hip_cx = 0.0
        lean_deg = -4.0 # Leaning back slightly under weight
        head_tilt = -2.0
        expr = "strain" # Worried/Strained
        glance_y = -0.5
        hand_l_style = hand_r_style = "hold" # Holding something in front

    # ------------------------------------------------------------------
    # Anchors
    # ------------------------------------------------------------------
    torso_len = 95.0
    lean_rad = math.radians(lean_deg)
    sh_cx = hip_cx + math.sin(lean_rad) * torso_len
    sh_cy = hip_cy - math.cos(lean_rad) * torso_len
    
    hip_span = 13.0
    pelv_rad = math.radians(pelvis_tilt_deg)
    hip_l = (hip_cx - math.cos(pelv_rad) * hip_span, hip_cy - math.sin(pelv_rad) * hip_span)
    hip_r = (hip_cx + math.cos(pelv_rad) * hip_span, hip_cy + math.sin(pelv_rad) * hip_span)
    
    sh_span = 17.0
    sh_tilt = math.radians(lean_deg * 0.4)
    sh_l = (sh_cx - math.cos(sh_tilt) * sh_span, sh_cy - math.sin(sh_tilt) * sh_span)
    sh_r = (sh_cx + math.cos(sh_tilt) * sh_span, sh_cy + math.sin(sh_tilt) * sh_span)
    
    neck_top_x = sh_cx + math.sin(lean_rad) * 12.0
    neck_top_y = sh_cy - math.cos(lean_rad) * 12.0
    
    head_rad = math.radians(lean_deg * 0.5 + head_tilt * 0.3)
    head_cx = neck_top_x + math.sin(head_rad) * 36.0
    head_cy = neck_top_y - math.cos(head_rad) * 36.0

    # ------------------------------------------------------------------
    # Arm Targets & IK
    # ------------------------------------------------------------------
    # Helper to set targets based on style
    def get_hand_target(style, side_shoulder, other_hip, dir_sign=1.0):
        sx, sy = side_shoulder
        ox, oy = other_hip
        
        if style == "relaxed":
            return (ox - 10.0 * dir_sign, oy - 5.0)
        elif style == "point":
            # Extended far out
            tx = 100.0 * dir_sign
            ty = -230.0
            return (sx + tx * 0.8, sy + (ty - sy) * 0.8)
        elif style == "open": # Waving/Celebrating
            return (sx + 35.0 * dir_sign, sy - 55.0)
        elif style == "fist": # Walking/Idle fighting
            return (sx + 10.0 * dir_sign, sy + 75.0)
        elif style == "fist_ext": # Punching
            return (sx + 70.0 * dir_sign, sy + 10.0)
        elif style == "guard": # Boxing guard
            return (sx + 20.0 * dir_sign, sy + 25.0)
        elif style == "chin": # Thinking
            return (head_cx + 5.0 * dir_sign, head_cy + 35.0)
        elif style == "hold": # Carrying
            return (sx + 15.0 * dir_sign, sy + 55.0)
        return (sx, sy + 50.0)

    # Determine targets
    h_l_tgt = get_hand_target(hand_l_style, sh_l, hip_r, -1.0)
    h_r_tgt = get_hand_target(hand_r_style, sh_r, hip_l, 1.0)
    
    # Override for specific poses if needed
    if active_pose == "point":
        dir_sign = -1.0 if (pt_local is not None and pt_local[0] < -4.0) else 1.0
        if pt_local:
            tgt = (pt_local[0], pt_local[1] - bob)
        else:
            tgt = (100.0 * dir_sign, -240.0)
        if dir_sign > 0: h_r_tgt = tgt
        else: h_l_tgt = tgt

    elbow_l, hand_l = solve_arm_ik(sh_l, h_l_tgt, L_UPPER_ARM, L_FOREARM, side="left", forward_walk=walk_arms)
    elbow_r, hand_r = solve_arm_ik(sh_r, h_r_tgt, L_UPPER_ARM, L_FOREARM, side="right", forward_walk=walk_arms)
    
    knee_l, ankle_l = solve_ik(hip_l[0], hip_l[1], foot_l[0], foot_l[1], L_THIGH, L_SHIN, bend_dir=knee_l_dir)
    knee_r, ankle_r = solve_ik(hip_r[0], hip_r[1], foot_r[0], foot_r[1], L_THIGH, L_SHIN, bend_dir=knee_r_dir)

    # ------------------------------------------------------------------
    # Supersampled Tile Setup
    # ------------------------------------------------------------------
    xs = [head_cx - 70, head_cx + 70, sh_l[0] - 100, sh_r[0] + 100,
          hand_l[0] - 30, hand_l[0] + 30, hand_r[0] - 30, hand_r[0] + 30,
          foot_l[0] - 35, foot_r[0] + 35, hip_cx - 50, hip_cx + 50]
    ys = [head_cy - 90, head_cy + 40, 20.0, sh_cy - 20,
          foot_l[1] - 10, foot_r[1] - 10,
          hand_l[1] - 30, hand_l[1] + 30, hand_r[1] - 30, hand_r[1] + 30]
    if pt_local is not None:
        xs += [pt_local[0] - 20, pt_local[0] + 20]
        ys += [pt_local[1] - 20, pt_local[1] + 20]
        
    left, right = min(xs) - 5.0, max(xs) + 5.0
    top, bottom = min(ys) - 5.0, max(ys) + 5.0
    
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

    # Drawing Helpers for "Base Pose" Style
    # Thicker lines, filled shapes
    OUTLINE_W = 3.5
    LIMB_W = 16.0 # Width of limbs (capsule radius approx)
    
    def stroke_w(v):
        return max(1, int(round(v * k)))

    def pen_line(pts, width=OUTLINE_W, color=None, caps=True, fix=False):
        if len(pts) < 2: return
        color = color or ink
        spts = [T(px, py, fix) for px, py in pts]
        w_px = stroke_w(width)
        dd.line(spts, fill=color, width=w_px, joint="curve")
        if caps and w_px >= 2:
            r = max(0.9, width * k * 0.5)
            cx, cy = T(pts[0][0], pts[0][1])
            dd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
            cx, cy = T(pts[-1][0], pts[-1][1])
            dd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)

    def pen_poly(pts, fill=None, outline=None, width=OUTLINE_W, smooth=True):
        if len(pts) < 3: return
        cpts = catmull_rom(pts, steps=12, closed=True) if smooth else pts
        spts = [T(px, py) for px, py in cpts]
        if fill is not None:
            dd.polygon(spts, fill=fill)
        if outline is not None:
            dd.line(spts + [spts[0]], fill=outline, width=stroke_w(width), joint="curve")

    def pen_oval(cx, cy, rx, ry, angle_deg=0.0, fill=None, outline=None, width=OUTLINE_W, steps=40):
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

    def draw_limb_capsule(p0, p1, radius, fill=paper, outline=ink, width=OUTLINE_W):
        """Draws a thick limb as a capsule/rounded rectangle."""
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        dlen = math.hypot(dx, dy)
        if dlen < 1e-4:
            pen_oval(p0[0], p0[1], radius, radius, fill=fill, outline=outline, width=width)
            return
            
        # Draw outline first (thick line)
        # Actually, for the reference style, limbs are often just thick lines with round caps
        # But to match the "body" look, we might want a polygon. 
        # Let's stick to thick lines with round caps for simplicity and smoothness, 
        # but make them THICK enough to look like the reference.
        pen_line([p0, p1], width=radius * 2.0, color=outline, caps=True)
        
        # If we need a fill different from outline (e.g. white inside black outline),
        # we'd need to draw a slightly thinner white line on top.
        # Reference seems to be black outline, white fill.
        pen_line([p0, p1], width=(radius * 2.0) - (width * 0.8), color=paper, caps=True)


    def draw_simple_hand(wrist, elbow, side="right", style="relaxed"):
        """Simplified hand shapes matching base poses."""
        dx, dy = wrist[0] - elbow[0], wrist[1] - elbow[1]
        dlen = math.hypot(dx, dy)
        ux, uy = (dx / dlen, dy / dlen) if dlen > 1e-5 else (0.0, 1.0)
        px, py = -uy, ux # Perpendicular
        
        # Base palm circle
        palm_r = 7.0
        pen_oval(wrist[0], wrist[1], palm_r, palm_r, 
                 angle_deg=math.degrees(math.atan2(uy, ux)),
                 fill=paper, outline=ink, width=OUTLINE_W)
                 
        if style == "point":
            # Index finger sticking out
            tip = (wrist[0] + ux * 18.0, wrist[1] + uy * 18.0)
            pen_line([wrist, tip], width=5.0, color=ink, caps=True)
            pen_line([wrist, tip], width=3.0, color=paper, caps=True) # Inner white
        elif style == "open":
            # Fingers splayed slightly
            for offset in [-0.4, 0.0, 0.4]:
                fx = wrist[0] + ux * 12.0 + px * offset * 8.0
                fy = wrist[1] + uy * 12.0 + py * offset * 8.0
                pen_line([wrist, (fx, fy)], width=4.5, color=ink, caps=True)
                pen_line([wrist, (fx, fy)], width=2.5, color=paper, caps=True)
        elif style == "fist" or style == "fist_ext" or style == "guard":
            # Just the palm circle is mostly enough, maybe a thumb bump
            thumb = (wrist[0] + ux * 4.0 + px * (6.0 if side=="right" else -6.0),
                     wrist[1] + uy * 4.0 + py * (6.0 if side=="right" else -6.0))
            pen_line([wrist, thumb], width=4.0, color=ink, caps=False)
        elif style == "hold":
            # Hands cupped together usually, but here just relaxed grip
            pass 

    def draw_simple_foot(ankle, facing=1.0, angle_deg=0.0):
        """Simplified foot oval/shape."""
        rad = math.radians(angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        
        # Foot is roughly an oval offset from ankle
        fx = ankle[0] + (8.0 * facing) * ca
        fy = ankle[1] + (8.0 * facing) * sa
        
        pen_oval(fx, fy + 4.0, 9.0, 5.0, angle_deg=angle_deg, 
                 fill=paper, outline=ink, width=OUTLINE_W)

    def draw_head_base(hcx, hcy, tilt, expression, blink, talk_v, gl_x, gl_y, sweat):
        def H(lx, ly):
            return rot_head(lx, ly, hcx, hcy, tilt)
            
        # Head Circle
        pen_oval(hcx, hcy, HEAD_R, HEAD_R * 1.02, angle_deg=tilt,
                 fill=paper, outline=ink, width=OUTLINE_W)
                 
        # Eyes (Oval with pupil style from reference)
        eye_y = -2.0
        gx = max(-1.5, min(1.5, gl_x))
        gy = max(-1.5, min(1.5, gl_y))
        
        def oval_at(pt, rx, ry, **kw):
            pen_oval(pt[0], pt[1], rx, ry, **kw)

        def draw_eye(ex, sgn):
            # White of eye
            ew, eh = 5.5, 6.5
            if expression == "surprise": ew, eh = 6.5, 8.0
            if expression == "happy": ew, eh = 5.0, 3.0 # Squinted happy

            # Eyelid/Brow logic
            brow_y = -11.0
            if expression == "angry": brow_y = -9.0
            if expression == "sad": brow_y = -13.0
            if expression == "surprise": brow_y = -15.0

            # Draw Eye White
            oval_at(H(ex + gx, eye_y + gy), ew, eh,
                    angle_deg=tilt, fill=paper, outline=ink, width=2.0)

            # Draw Pupil
            if expression != "happy":
                pr = 2.2
                if expression == "surprise": pr = 2.8
                oval_at(H(ex + gx * 1.2, eye_y + gy * 1.2), pr, pr, fill=ink)

            # Draw Brow
            bw = 6.0
            bh = 1.8
            if expression == "angry":
                # Slanted down towards nose
                angle = -20.0 * sgn
                oval_at(H(ex, brow_y), bw, bh, angle_deg=tilt + angle, fill=ink)
            elif expression == "sad":
                # Slanted up towards nose (inner brow high)
                angle = 15.0 * sgn
                oval_at(H(ex, brow_y), bw, bh, angle_deg=tilt + angle, fill=ink)
            elif expression == "surprise":
                oval_at(H(ex, brow_y), bw, bh, angle_deg=tilt, fill=ink)
            elif expression == "strain":
                oval_at(H(ex, brow_y - 2.0), bw, bh,
                        angle_deg=tilt - 10.0 * sgn, fill=ink)
            else:
                # Neutral/Focus
                oval_at(H(ex, brow_y), bw, bh, angle_deg=tilt, fill=ink)

        if blink and expression not in ("happy", "surprise"):
            # Closed eyes line
            for ex in (-10.0, 10.0):
                pen_line([H(ex - 4.0, eye_y), H(ex + 4.0, eye_y)], width=2.0, color=ink)
        else:
            draw_eye(-10.0, -1)
            draw_eye(10.0, 1)
            
        # Mouth
        my = 14.0
        if expression == "happy":
            # Big D-shape smile
            m_top = quad_bezier(H(-10.0, my), H(0.0, my + 2.0), H(10.0, my), steps=10)
            m_bot = cubic_bezier(H(10.0, my), H(8.0, my + 10.0), H(-8.0, my + 10.0), H(-10.0, my), steps=12)
            mpts = [T(qx, qy) for qx, qy in (m_top + m_bot[1:-1])]
            dd.polygon(mpts, fill=ink)
        elif expression == "sad":
            # Downturned mouth
            sm = quad_bezier(H(-7.0, my + 2.0), H(0.0, my - 1.0), H(7.0, my + 2.0), steps=10)
            pen_line(sm, width=2.0, color=ink, caps=False)
        elif expression == "surprise":
            # O mouth
            oval_at(H(0.0, my + 3.0), 4.0, 5.0, fill=ink)
        elif expression == "angry" or expression == "focus":
            # Straight or slight frown
            pen_line([H(-6.0, my + 1.0), H(6.0, my + 1.0)], width=2.0, color=ink)
        elif expression == "strain":
            # Wavy/worried mouth
            sm = quad_bezier(H(-6.0, my), H(0.0, my + 3.0), H(6.0, my), steps=8)
            pen_line(sm, width=2.0, color=ink)
        elif expression == "talk":
            if talk_v < 0.2:
                pen_line([H(-6.0, my + 1.0), H(6.0, my + 1.0)], width=2.0, color=ink)
            else:
                h_open = 2.0 + talk_v * 6.0
                m_top = quad_bezier(H(-7.0, my), H(0.0, my + 1.0), H(7.0, my), steps=8)
                m_bot = cubic_bezier(H(7.0, my), H(6.0, my + h_open), H(-6.0, my + h_open), H(-7.0, my), steps=10)
                mpts = [T(qx, qy) for qx, qy in (m_top + m_bot[1:-1])]
                dd.polygon(mpts, fill=ink)
        else: # neutral
            sm = quad_bezier(H(-6.0, my), H(0.0, my + 2.0), H(6.0, my), steps=10)
            pen_line(sm, width=2.0, color=ink, caps=False)
            
        # Sweat drop
        if sweat:
            sx, sy = H(24.0, -10.0)
            drop = (cubic_bezier((sx, sy - 5.0), (sx + 3.5, sy + 0.5), (sx + 2.5, sy + 3.5), (sx, sy + 4.5), steps=8)
                    + cubic_bezier((sx, sy + 4.5), (sx - 2.5, sy + 3.5), (sx - 3.5, sy + 0.5), (sx, sy - 5.0), steps=8)[1:-1])
            dpts = [T(qx, qy) for qx, qy in drop]
            dd.polygon(dpts, fill=paper)
            dd.line(dpts + [dpts[0]], fill=ink, width=stroke_w(1.5), joint="curve")

    # ------------------------------------------------------------------
    # Render Back-to-Front
    # ------------------------------------------------------------------
    
    # 1. Shadows
    for fx, fy in (foot_l, foot_r):
        for row, (x_off, half_w) in enumerate(((-1.5, 18.0), (1.5, 13.0))):
            yy = 1.5 + row * 3.0 - fy - 12.0 + 12.0
            pts = []
            for i in range(8):
                u = i / 7.0
                pts.append((fx + x_off - half_w + u * half_w * 2.0,
                            1.5 + row * 2.8 + math.sin(u * math.pi * 2.0) * 0.8))
            pen_line(pts, width=1.5, color=shadow_col, caps=True, fix=True)

    # 2. Back Arm
    draw_limb_capsule(sh_l, elbow_l, 7.5) # Thinner upper arm? No, uniform
    draw_limb_capsule(elbow_l, hand_l, 7.0)
    draw_simple_hand(hand_l, elbow_l, side="left", style=hand_l_style)

    # 3. Legs
    draw_limb_capsule(hip_l, knee_l, 8.5)
    draw_simple_foot(ankle_l, facing=foot_l_facing, angle_deg=foot_l_ang)
    draw_limb_capsule(hip_r, knee_r, 8.5)
    draw_simple_foot(ankle_r, facing=foot_r_facing, angle_deg=foot_r_ang)

    # 4. Torso & Pelvis
    # Neck
    pen_line([(sh_cx, sh_cy - 3.0), (neck_top_x, neck_top_y - 5.0)], width=OUTLINE_W, color=ink)
    pen_line([(sh_cx, sh_cy - 3.0), (neck_top_x, neck_top_y - 5.0)], width=OUTLINE_W - 1.5, color=paper)
    
    # Egg Torso
    torso_pts = [
        (sh_cx, sh_cy - 8.0),
        (sh_cx - 16.0, sh_cy - 3.0), (sh_cx - 18.0, sh_cy + 10.0),
        (sh_cx - 12.0, sh_cy + 35.0), (sh_cx - 10.0, sh_cy + 58.0),
        (sh_cx - 12.0, sh_cy + 80.0), (sh_cx, sh_cy + 90.0),
        (sh_cx + 12.0, sh_cy + 80.0), (sh_cx + 10.0, sh_cy + 58.0),
        (sh_cx + 12.0, sh_cy + 35.0), (sh_cx + 18.0, sh_cy + 10.0),
        (sh_cx + 16.0, sh_cy - 3.0),
    ]
    pen_poly(torso_pts, fill=paper, outline=ink, width=OUTLINE_W)
    
    # Pelvis
    pen_oval(hip_cx, hip_cy, 14.0, 10.0, angle_deg=pelvis_tilt_deg,
             fill=paper, outline=ink, width=OUTLINE_W)

    # 5. Head
    draw_head_base(head_cx, head_cy, head_tilt, expr, is_blink, talk_open,
                   glance_x, glance_y, show_sweat)

    # 6. Front Arm
    draw_limb_capsule(sh_r, elbow_r, 7.5)
    draw_limb_capsule(elbow_r, hand_r, 7.0)
    draw_simple_hand(hand_r, elbow_r, side="right", style=hand_r_style)

    # 7. Accents
    if active_pose == "wave":
        for r_arc in (18.0, 24.0):
            arc_pts = [(hand_r[0] + r_arc * math.cos(math.radians(-110 + kk * 6)),
                        hand_r[1] + r_arc * math.sin(math.radians(-110 + kk * 6))) for kk in range(8)]
            pen_line(arc_pts, width=1.5, color=soft_ink, caps=False)
    elif active_pose == "think":
        float_y = math.sin(t * 2.0) * 2.0
        pen_oval(head_cx + 32.0, head_cy - 30.0 + float_y, 2.2, 2.2, fill=paper, outline=soft_ink, width=1.5)
        pen_oval(head_cx + 42.0, head_cy - 42.0 - float_y, 3.8, 3.2, fill=paper, outline=soft_ink, width=1.5)
    elif active_pose == "celebrate":
        sparks = (((head_cx - 32.0, head_cy - 52.0), (head_cx - 40.0, head_cy - 62.0)),
                  ((head_cx, head_cy - 56.0), (head_cx, head_cy - 68.0)),
                  ((head_cx + 32.0, head_cy - 52.0), (head_cx + 40.0, head_cy - 62.0)))
        for p_a, p_b in sparks:
            pen_line([p_a, p_b], width=1.8, color=soft_ink, caps=True)
    elif active_pose == "react":
        sparks = (((head_cx - 36.0, head_cy - 34.0), (head_cx - 46.0, head_cy - 40.0)),
                  ((head_cx - 40.0, head_cy - 18.0), (head_cx - 50.0, head_cy - 20.0)))
        for p_a, p_b in sparks:
            pen_line([p_a, p_b], width=1.8, color=soft_ink, caps=True)
    elif active_pose == "point" and pt_local is not None:
        pen_oval(pt_local[0], pt_local[1] - bob + bob, 4.5, 4.5, fill=None, outline=soft_ink, width=1.5)

    # ------------------------------------------------------------------
    # Composite
    # ------------------------------------------------------------------
    if use_ss:
        small = tile.resize((w_small, h_small), Image.LANCZOS)
        bx, by = int(round(x + left * s)), int(round(ground + top * s))
        base.paste(small, (bx, by), small)
        
    return None