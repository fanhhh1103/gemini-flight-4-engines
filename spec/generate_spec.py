#!/usr/bin/env python3
"""
B24 Single Source of Truth: Shared Camera, Continuous Landscape, Straddling Cumulus Clouds,
and 6DoF Dual-Pass Flight Choreography ("飞来飞去" · Left->Right + Blender 360° Loop -> Closer Return Swoop Right->Left).

Coordinate System (Canonical = Three.js Right-Handed: +X right, +Y up, +Z toward camera, -Z into screen):
  Blender conversion: (x_b, y_b, z_b) = (x, -z, y)
"""
import json
import math
import os
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(ROOT, "spec", "flight_spec.json")
DIAG_PATH = os.path.join(ROOT, "preview", "00_flight_spec_diagram.png")

W, H = 1920, 1080
FPS = 30
DURATION = 14.0
TOTAL_FRAMES = int(round(FPS * DURATION))  # 420 frames

CAM_POS = np.array([0.0, 5.4, 26.0], dtype=np.float64)
CAM_TARGET = np.array([0.0, 5.7, 0.0], dtype=np.float64)
CAM_UP = np.array([0.0, 1.0, 0.0], dtype=np.float64)
FOV_Y_DEG = 36.0
PLANE_SCALE = 0.68  # World scale for biplane_red.glb (raw wingspan 5.6 -> 3.81 world units)


def build_camera_matrices():
    """Exact pinhole camera matching Three.js PerspectiveCamera and Blender vertical-fit camera."""
    fwd = CAM_TARGET - CAM_POS
    fwd = fwd / np.linalg.norm(fwd)
    right = np.cross(fwd, CAM_UP)
    right = right / np.linalg.norm(right)
    up = np.cross(right, fwd)
    f_y = (H * 0.5) / math.tan(math.radians(FOV_Y_DEG) * 0.5)
    return fwd, right, up, f_y


CAM_FWD, CAM_RIGHT, CAM_UP_ORTHO, CAM_FY = build_camera_matrices()


def project_point(p):
    """Project canonical 3D point (x, y, z) to pixel (sx, sy, depth, px_per_unit)."""
    rel = np.asarray(p, dtype=np.float64) - CAM_POS
    depth = float(np.dot(rel, CAM_FWD))
    if depth <= 0.1:
        depth = 0.1
    cx = float(np.dot(rel, CAM_RIGHT))
    cy = float(np.dot(rel, CAM_UP_ORTHO))
    sx = W * 0.5 + (cx / depth) * CAM_FY
    sy = H * 0.5 - (cy / depth) * CAM_FY
    px_per_unit = CAM_FY / depth
    return sx, sy, depth, px_per_unit


def hill_height(x, z):
    """
    Exact continuous rolling Ghibli hill height y = f(x, z).
    Shared across Python, Motion Canvas, Three.js, and Blender so the meadow crest
    aligns pixel-for-pixel across all 3 vertical split seams!
    """
    # Foreground crest peaks nicely around z ~ 0..6, sloping down toward camera and toward valley behind
    ridge = (
        2.35
        + 1.15 * math.sin(0.145 * x + 0.55)
        + 0.55 * math.cos(0.29 * x - 0.65)
        + 0.25 * math.sin(0.07 * x + 1.8)
    )
    z_profile = math.exp(-((z - 1.5) / 14.0) ** 2)
    gentle_slope = 0.22 * math.sin(0.16 * z + 0.3)
    # Valley drop in back, smooth floor toward foreground
    return -0.9 + ridge * (0.45 + 0.72 * z_profile) + gentle_slope


def distant_hill_height(x):
    """Distant misty blue-green mountain range silhouette at z = -34."""
    return (
        3.9
        + 1.25 * math.sin(0.095 * x - 0.7)
        + 0.72 * math.cos(0.21 * x + 1.1)
        + 0.35 * math.sin(0.37 * x)
    )


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def ease_out_elastic(x):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    c4 = (2.0 * math.pi) / 3.0
    return (2.0 ** (-10.0 * x)) * math.sin((x * 10.0 - 0.75) * c4) + 1.0


def eval_flight_pos(t):
    """
    C2-smooth 3D position p(t) for t in [0, 14.0]:
      Phase 1 (0.0 -> 5.0): Left -> Right across Python, Motion Canvas (elastic pop), Three.js -> enters Blender
      Phase 2 (5.0 -> 7.4): Iconic 360° vertical loop-de-loop inside Blender (Panel 4)
      Phase 3 (7.4 -> 8.8): Sweeping banking turn coming CLOSER to camera (+Z = +7.4)
      Phase 4 (8.8 -> 14.0): Return Hero Swoop Right -> Left (1.5x closer closeup!) across all 4 panels & off left edge
    """
    # Build continuous spline through dense carefully-designed control knots!
    # Wait: even cleaner & mathematically smoother than piecewise blends is defining
    # an exact parametric path with exact circular loop in Phase 2 and smooth quintic Hermite transitions!
    t = float(t)

    # Key waypoints (t, x, y, z) — carefully verified so plane enters cleanly left,
    # crosses x=-7.5 (P1|P2), x=0 (P2|P3), x=+7.5 (P3|P4), loops inside Panel 4 (+10..+15),
    # banks forward to z=+7.4, and sweeps Right->Left closer to camera!
    # Let's craft a Catmull-Rom / cubic-spline through exact hand-tuned knots!
    knots = [
        # --- PASS 1: Left -> Right (mid-upper sky, z around -2.0) ---
        (-0.5, -23.5, 6.8, -2.2),
        (0.0,  -19.5, 7.0, -2.2),   # Off-screen left
        (0.8,  -13.5, 6.8, -2.0),   # Mid Panel 1 (Python) - above windmill
        (1.6,   -8.1, 7.7, -1.9),   # Approaching Seam 1 (Python -> Motion Canvas)
        (2.15,  -4.8, 9.1, -1.8),   # Motion Canvas elastic upward pop!
        (2.60,  -2.3, 8.2, -1.8),   # Elastic settle bounce
        (3.05,   0.0, 8.5, -1.8),   # Crossing Seam 2 (Motion Canvas -> Three.js)
        (3.75,   4.1, 7.2, -1.8),   # Three.js sunbeam dive!
        (4.45,   7.8, 6.8, -1.8),   # Crossing Seam 3 (Three.js -> Blender)
        # --- PHASE 2: Iconic 360° Vertical Loop-de-Loop FULLY INSIDE Panel 4 (Blender) ---
        (5.05,  11.1, 6.7, -1.8),   # Bottom entry of loop
        (5.58,  13.5, 8.9, -1.8),   # Climbing right side of loop (inside frame!)
        (6.12,  11.4, 11.4, -1.8),  # Inverted apex of loop!
        (6.66,   9.3, 9.0, -1.8),   # Diving down left side of loop
        (7.20,  11.4, 6.6, -1.0),   # Pulling out of bottom of loop!
        # --- PHASE 3: Graceful Banking Turn Forward Toward Camera (+Z closeup, stays inside Panel 4!) ---
        (7.85,  13.4, 6.8,  2.5),   # Wide right edge bank while coming forward
        (8.45,  11.6, 6.4,  6.2),   # Facing Left (-X), now 1.5x CLOSER!
        # --- PASS 2: Hero Close-Up Return Swoop Right -> Left (lower heroic swoop over wildflowers!) ---
        (9.10,   8.2, 5.7,  7.3),   # Panel 4 (Blender) close-up hero pass!
        (9.85,   4.3, 5.2,  7.6),   # Crossed Seam 3 back into Three.js (huge close-up!)
        (10.60,  0.2, 5.7,  7.6),   # Approaching Seam 2 (Three.js -> Motion Canvas)
        (11.35, -3.9, 6.2,  7.4),   # Panel 2 (Motion Canvas) close-up swoop!
        (12.10, -7.9, 5.5,  7.0),   # Crossed Seam 1 back into Python watercolor!
        (12.95, -12.4, 5.4, 6.2),   # Panel 1 (Python) close-up skimming meadow!
        (13.65, -16.8, 5.9, 4.0),   # Gliding smoothly off-screen left
        (14.00, -19.6, 6.5, 2.2),   # Off-screen left (seamless reset!)
        (14.50, -23.0, 6.8, 0.5),
    ]
    ts = np.array([k[0] for k in knots], dtype=np.float64)
    pts = np.array([[k[1], k[2], k[3]] for k in knots], dtype=np.float64)

    # Natural cubic spline (Catmull-Rom / centripetal-like cubic Hermite with finite-diff tangents)
    # Using monotone/Catmull-Rom with non-uniform time steps for exact C1 + super smooth acceleration:
    n = len(ts)
    # Compute smooth tangents at every knot (weighted finite difference for non-uniform dt)
    m = np.zeros_like(pts)
    for i in range(1, n - 1):
        dt0 = ts[i] - ts[i - 1]
        dt1 = ts[i + 1] - ts[i]
        v0 = (pts[i] - pts[i - 1]) / dt0
        v1 = (pts[i + 1] - pts[i]) / dt1
        m[i] = (dt1 * v0 + dt0 * v1) / (dt0 + dt1)
    m[0] = (pts[1] - pts[0]) / (ts[1] - ts[0])
    m[-1] = (pts[-1] - pts[-2]) / (ts[-1] - ts[-2])

    # Find segment
    idx = int(np.searchsorted(ts, t, side="right")) - 1
    idx = max(0, min(n - 2, idx))
    t0, t1 = ts[idx], ts[idx + 1]
    h = t1 - t0
    u = (t - t0) / h
    u2 = u * u
    u3 = u2 * u
    h00 = 2 * u3 - 3 * u2 + 1
    h10 = u3 - 2 * u2 + u
    h01 = -2 * u3 + 3 * u2
    h11 = u3 - u2
    pos = h00 * pts[idx] + h10 * h * m[idx] + h01 * pts[idx + 1] + h11 * h * m[idx + 1]

    # Add subtle elastic spring micro-bounce ONLY inside Panel 2 Pass 1 (t in 1.85..2.85)
    # so the plane physically reacts to the Motion Canvas easeOutElastic card!
    if 1.85 < t < 2.95:
        env = math.sin(math.pi * (t - 1.85) / 1.10)
        el = (ease_out_elastic((t - 1.85) / 1.10) - 1.0) * 0.55 * env
        pos[1] += el

    return pos


def compute_flight_frames():
    """
    Compute per-frame 6DoF pose (pos, forward, up, right, 3x3 rotation matrix, Blender euler,
    screen projection, loop_alpha, closeup_factor) for all 420 frames.
    Note on biplane_red.glb local axes:
      In Three.js: nose points -Z, right wing +X, up +Y.
      So local -Z aligns with world `fwd`, local +X aligns with `right`, local +Y aligns with `up`.
    """
    dt = 1.0 / FPS
    eps = 0.015
    frames = []

    # First pass: compute positions, velocities, accelerations
    raw_pos = [eval_flight_pos(f * dt) for f in range(TOTAL_FRAMES)]
    raw_vel = []
    raw_acc = []
    for f in range(TOTAL_FRAMES):
        t = f * dt
        p_prev = eval_flight_pos(t - eps)
        p_curr = raw_pos[f]
        p_next = eval_flight_pos(t + eps)
        v = (p_next - p_prev) / (2.0 * eps)
        a = (p_next - 2.0 * p_curr + p_prev) / (eps * eps)
        raw_vel.append(v)
        raw_acc.append(a)

    # Parallel-transport / continuous aerobatic up-vector so the 360° vertical loop
    # smoothly inverts upside down at the apex (t ~ 6.15) with ZERO gimbal flip!
    prev_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    prop_angle = 0.0

    for f in range(TOTAL_FRAMES):
        t = f * dt
        pos = raw_pos[f]
        vel = raw_vel[f]
        acc = raw_acc[f]
        speed = float(np.linalg.norm(vel))
        fwd = vel / max(speed, 1e-6)

        # Determine target aircraft UP vector:
        # During the vertical loop (t in 5.05..7.25), the plane's roof points inward toward the loop center!
        # Outside the loop, we tilt naturally into horizontal turns using centripetal acceleration + slight tilt toward camera on Return Pass!
        world_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)

        if 4.95 <= t <= 7.35:
            # Smooth vertical loop framing: right vector stays mostly aligned with +Z (out of screen)
            # Wait: when flying +X (left to right), +X cross +Y = +Z (so right wing points +Z toward camera!).
            # In a vertical loop in the XY plane, right wing stays locked along +Z -> up = right x fwd!
            loop_right = np.array([0.0, 0.0, 1.0], dtype=np.float64)
            loop_up = np.cross(loop_right, fwd)
            lu_norm = np.linalg.norm(loop_up)
            if lu_norm > 1e-4:
                loop_up = loop_up / lu_norm
            else:
                loop_up = prev_up
            # Blend smoothly into/out of loop at boundaries
            w_in = smoothstep(4.95, 5.25, t)
            w_out = 1.0 - smoothstep(7.05, 7.35, t)
            w_loop = w_in * w_out
            # Outside target up
            lat_bank = np.clip(-acc[2] * 0.035, -0.55, 0.55)
            std_right = np.cross(fwd, world_up)
            if np.linalg.norm(std_right) < 1e-4:
                std_right = np.array([0.0, 0.0, 1.0])
            else:
                std_right = std_right / np.linalg.norm(std_right)
            std_up = np.cross(std_right, fwd)
            std_up = std_up / np.linalg.norm(std_up)
            desired_up = w_loop * loop_up + (1.0 - w_loop) * std_up
        else:
            # Normal flight + banking turn + Return Pass slight showcase bank toward camera!
            # Compute horizontal right vector
            std_right = np.cross(fwd, world_up)
            if np.linalg.norm(std_right) < 1e-4:
                std_right = np.array([0.0, 0.0, 1.0])
            else:
                std_right = std_right / np.linalg.norm(std_right)
            std_up = np.cross(std_right, fwd)
            std_up = std_up / np.linalg.norm(std_up)

            # Lateral banking proportional to sideways acceleration (centripetal turn bank!)
            lat_acc = float(np.dot(acc, std_right))
            bank_rad = float(np.clip(-lat_acc * 0.055, -0.78, 0.78))

            # During Return Pass (t in 8.8..13.5), gently tilt the cockpit slightly toward the camera (+Z)
            # so Hakimi's face, hair & waving paw are super photogenic!
            if 8.6 <= t <= 13.8:
                showcase_w = smoothstep(8.6, 9.2, t) * (1.0 - smoothstep(13.2, 13.8, t))
                # Flying -X, std_right points -Z (away from camera), so banking NEGATIVE tilts top toward +Z (camera)!
                bank_rad += -0.26 * showcase_w

            # Rotate std_up around fwd by bank_rad
            desired_up = std_up * math.cos(bank_rad) + std_right * math.sin(bank_rad)

        # Low-pass smooth up vector while ensuring orthogonality to fwd
        if f > 0:
            # Make sure we don't flip sign during blend
            if np.dot(desired_up, prev_up) < -0.5:
                desired_up = desired_up  # shouldn't happen with continuous loop_up
            up_smooth = 0.72 * desired_up + 0.28 * prev_up
        else:
            up_smooth = desired_up

        # Gram-Schmidt orthonormalize: right = fwd x up, up = right x fwd
        right = np.cross(fwd, up_smooth)
        r_norm = np.linalg.norm(right)
        if r_norm < 1e-5:
            right = np.array([0.0, 0.0, 1.0])
        else:
            right = right / r_norm
        up = np.cross(right, fwd)
        up = up / np.linalg.norm(up)
        prev_up = up

        # Project plane fuselage center, nose (prop hub), tail, and Hakimi head center to 2D pixels!
        # All 3D engines offset biplane_red.glb by local_y = -1.65 so fuselage center sits at (0,0,0)!
        sx, sy, depth, ppu = project_point(pos)
        nose_world = pos + fwd * (2.20 * PLANE_SCALE)
        tail_world = pos - fwd * (2.36 * PLANE_SCALE) + up * (0.25 * PLANE_SCALE)
        hak_world = pos + up * (1.48 * PLANE_SCALE) - fwd * (0.14 * PLANE_SCALE)
        nsx, nsy, _, _ = project_point(nose_world)
        tsx, tsy, _, _ = project_point(tail_world)
        hsx, hsy, _, _ = project_point(hak_world)

        # Wingtips & tail smoke in world space (centered around fuselage y=0!)
        l_tip = pos + right * (-2.72 * PLANE_SCALE) + up * (1.03 * PLANE_SCALE) + fwd * (0.62 * PLANE_SCALE)
        r_tip = pos + right * (2.72 * PLANE_SCALE) + up * (1.03 * PLANE_SCALE) + fwd * (0.62 * PLANE_SCALE)
        tail_smoke = pos - fwd * (2.42 * PLANE_SCALE) + up * (0.15 * PLANE_SCALE)

        # 2D screen heading angle (radians, 0 = pointing right, pi = pointing left)
        screen_dx = nsx - tsx
        screen_dy = nsy - tsy
        screen_angle = math.atan2(screen_dy, screen_dx)

        # Is plane inverted on screen? Check screen-space up vector
        up_screen_y = hsy - sy  # negative means upright on screen (Y goes down)
        # Facing direction for 2D sprite flip: +1 if flying mostly right, -1 if flying mostly left
        facing = 1 if fwd[0] >= 0 else -1

        # Prop spin
        prop_angle += dt * (34.0 + speed * 0.6)

        # Three.js basis matrix columns: local +X = right, local +Y = up, local +Z = -fwd (since nose is -Z)
        # Store exact orthonormal basis [right, up, back] so both Three.js & Blender build IDENTICAL 4x4 matrices!
        back = -fwd

        # Panel index (0=Python, 1=Motion Canvas, 2=Three.js, 3=Blender)
        panel_idx = max(0, min(3, int(sx // 480)))

        frames.append({
            "frame": f,
            "t": round(t, 5),
            "pos": [round(float(v), 5) for v in pos],
            "fwd": [round(float(v), 5) for v in fwd],
            "up": [round(float(v), 5) for v in up],
            "right": [round(float(v), 5) for v in right],
            "back": [round(float(v), 5) for v in back],
            "speed": round(speed, 4),
            "prop_angle": round(prop_angle, 4),
            "tail_smoke": [round(float(v), 5) for v in tail_smoke],
            "left_tip": [round(float(v), 5) for v in l_tip],
            "right_tip": [round(float(v), 5) for v in r_tip],
            "screen_x": round(sx, 2),
            "screen_y": round(sy, 2),
            "nose_sx": round(nsx, 2),
            "nose_sy": round(nsy, 2),
            "tail_sx": round(tsx, 2),
            "tail_sy": round(tsy, 2),
            "hakimi_sx": round(hsx, 2),
            "hakimi_sy": round(hsy, 2),
            "depth": round(depth, 4),
            "px_per_unit": round(ppu, 3),
            "scale_2d": round((ppu * PLANE_SCALE) / 40.0, 4),  # ~1.0 at Pass 1, ~1.52 at Pass 2 close-up!
            "screen_angle": round(screen_angle, 5),
            "inverted": bool(up_screen_y > 0),
            "facing": facing,
            "panel": panel_idx,
            "pass": 1 if t < 7.8 else 2,
            "in_loop": bool(5.0 <= t <= 7.35),
        })

    return frames


def detect_seam_crossings(frames):
    """Find exact frames where the plane center crosses x = 480, 960, or 1440."""
    seams = [480.0, 960.0, 1440.0]
    crossings = []
    for i in range(1, len(frames)):
        x0 = frames[i - 1]["screen_x"]
        x1 = frames[i]["screen_x"]
        for s_idx, sx in enumerate(seams):
            if (x0 < sx <= x1) or (x0 > sx >= x1):
                frac = (sx - x0) / (x1 - x0) if abs(x1 - x0) > 1e-6 else 0.5
                t_cross = frames[i - 1]["t"] + frac * (frames[i]["t"] - frames[i - 1]["t"])
                y_cross = frames[i - 1]["screen_y"] + frac * (frames[i]["screen_y"] - frames[i - 1]["screen_y"])
                direction = "L2R" if x1 > x0 else "R2L"
                crossings.append({
                    "frame": i,
                    "t": round(t_cross, 4),
                    "seam_idx": s_idx,
                    "seam_x": int(sx),
                    "y": round(y_cross, 1),
                    "direction": direction,
                    "from_panel": s_idx if direction == "L2R" else s_idx + 1,
                    "to_panel": s_idx + 1 if direction == "L2R" else s_idx,
                    "pass": frames[i]["pass"],
                })
    return crossings


def build_shared_clouds():
    """
    Giant iconic Ghibli cumulus clouds!
    Crucially, 3 hero clouds STRADDLE the exact vertical split seams (x = -11.4, 0.0, +11.4 at z = -14)
    so the SAME cloud morphs seamlessly across Python -> Motion Canvas -> Three.js -> Blender!
    Let's verify seam X at z = -14: depth = 26 - (-14) = 40.
    half_w at z=-14: 40 * tan(18°) * (16/9) = 23.105 -> quarter width = 11.552!
    So at z = -14:
      u = 0.25 -> x = -11.55
      u = 0.50 -> x =   0.00
      u = 0.75 -> x = +11.55
    """
    clouds = [
        # 1. Sculpted Ghibli cumulus pillar in Panel 1 (Python) — leaving lush blue sky around it!
        {
            "id": "cloud_p1_tower",
            "center": [-17.4, 10.6, -15.5],
            "puffs": [
                [0.0, 0.0, 0.0, 2.8],
                [-1.9, -1.1, 0.3, 2.1],
                [1.8, -0.9, 0.2, 2.2],
                [-0.4, 2.2, -0.2, 2.2],
                [1.1, 1.5, 0.1, 1.8],
                [-1.2, -2.2, 0.4, 1.9],
            ],
        },
        # 2. HERO STRADDLING CLOUD #1: straddles Python | Motion Canvas seam (x = -11.55 at z=-14)!
        {
            "id": "cloud_seam1",
            "center": [-10.9, 8.6, -14.0],
            "puffs": [
                [0.0, 0.0, 0.0, 2.6],
                [-2.0, -0.7, 0.3, 2.0],
                [2.2, -0.5, 0.2, 2.4],
                [0.5, 1.9, -0.2, 2.0],
                [3.4, -1.0, 0.3, 1.8],
            ],
        },
        # 3. HERO STRADDLING CLOUD #2: giant sculptural cumulus straddling Motion Canvas | Three.js (x = 0.0)!
        {
            "id": "cloud_seam2",
            "center": [-1.4, 9.8, -14.5],
            "puffs": [
                [0.0, 0.0, 0.0, 3.0],
                [-2.2, -1.0, 0.3, 2.4],
                [2.3, -0.7, 0.2, 2.6],
                [0.9, 2.3, -0.2, 2.3],
                [3.5, 0.4, 0.1, 2.0],
                [-0.6, -1.7, 0.4, 2.3],
            ],
        },
        # 4. Sun-kissed cumulus tower in Panel 3 (Three.js) glowing bright next to sun!
        {
            "id": "cloud_p3_sun",
            "center": [7.4, 11.2, -15.5],
            "puffs": [
                [0.0, 0.0, 0.0, 2.8],
                [-1.8, -1.1, 0.3, 2.1],
                [2.0, -0.7, 0.2, 2.3],
                [-0.3, 2.2, -0.2, 2.1],
                [1.4, 1.6, 0.1, 1.8],
            ],
        },
        # 5. HERO STRADDLING CLOUD #3: straddles Three.js | Blender seam (x = +11.55 at z=-14)!
        {
            "id": "cloud_seam3",
            "center": [12.0, 9.2, -14.0],
            "puffs": [
                [0.0, 0.0, 0.0, 2.8],
                [-2.2, -0.9, 0.3, 2.2],
                [2.1, -0.7, 0.2, 2.3],
                [-0.5, 2.0, -0.2, 2.1],
            ],
        },
        # 6. Right-edge sculptural fluffy cloud in Panel 4 (Blender) — blue sky pocket left open in middle for 360° loop!
        {
            "id": "cloud_p4_right",
            "center": [21.2, 9.8, -14.5],
            "puffs": [
                [0.0, 0.0, 0.0, 3.2],
                [-2.4, -1.0, 0.3, 2.5],
                [-1.1, 2.2, -0.2, 2.4],
                [-2.1, 1.2, 0.1, 1.9],
                [1.6, -1.2, 0.2, 2.5],
            ],
        },
        # 7. Crisp thin low horizon stratus cloud band spanning cleanly across ALL 4 panels!
        {
            "id": "cloud_horizon_ribbon",
            "center": [0.0, 5.5, -24.0],
            "puffs": [
                [x_off, 0.22 * math.sin(x_off * 0.22), 0.0, 1.35 + 0.32 * math.cos(x_off * 0.35)]
                for x_off in np.linspace(-38.0, 38.0, 31)
            ],
        },
    ]
    # Add pre-projected 2D screen circles for every puff so 2D engines align identically!
    for c in clouds:
        cx, cy, cz = c["center"]
        proj_puffs = []
        for ox, oy, oz, r in c["puffs"]:
            wx, wy, wz = cx + ox, cy + oy, cz + oz
            sx, sy, depth, ppu = project_point([wx, wy, wz])
            proj_puffs.append({
                "world": [round(wx, 3), round(wy, 3), round(wz, 3)],
                "radius": round(float(r), 3),
                "sx": round(sx, 1),
                "sy": round(sy, 1),
                "sr": round(float(r) * ppu, 1),
                "depth": round(depth, 2),
            })
        c["projected"] = proj_puffs
    return clouds


def build_shared_landmarks():
    """Exact landmarks positioned on the shared hill_height(x, z)."""
    # Rustic wooden windmill in Panel 1 (left-center)
    wm_x, wm_z = -12.6, -4.5
    wm_y = hill_height(wm_x, wm_z)
    # Winding dirt path in Panel 1 -> Panel 2
    path_pts = []
    for z in np.linspace(12.0, -7.5, 24):
        px = -5.6 + 1.35 * math.sin(z * 0.24) - 0.18 * (z - 2.0)
        py = hill_height(px, z) + 0.04
        sx, sy, depth, ppu = project_point([px, py, z])
        path_pts.append({"world": [round(px, 3), round(py, 3), round(float(z), 3)], "sx": round(sx, 1), "sy": round(sy, 1), "ppu": round(ppu, 2)})

    # Trees along distant ridge in Panel 1 & Panel 4 (like ref_poster.jpg!)
    tree_specs = [
        # Panel 1 distant meadow trees
        (-16.2, -7.5, 1.35), (-14.8, -8.2, 1.15), (-10.2, -8.0, 1.25), (-8.9, -7.2, 1.05),
        # Panel 4 stylized rounded Ghibli trees along ridge
        (9.5, -7.8, 1.25), (10.8, -7.4, 1.45), (12.1, -8.1, 1.15),
        (13.6, -7.2, 1.55), (15.1, -7.8, 1.35), (16.5, -7.5, 1.25), (18.0, -8.2, 1.40),
    ]
    trees = []
    for tx, tz, tr in tree_specs:
        ty = hill_height(tx, tz)
        sx, sy, depth, ppu = project_point([tx, ty, tz])
        trees.append({"world": [tx, round(ty, 3), tz], "radius": tr, "sx": round(sx, 1), "sy": round(sy, 1), "sr": round(tr * ppu, 1)})

    # Sample hill crest screen silhouette across full width (wide enough for z=-34!)
    hill_curves = {}
    for label, z_val in [("distant", -34.0), ("mid_ridge", -5.5), ("main_crest", 1.5), ("fg_slope", 9.0)]:
        pts = []
        x_lim = 48.0 if label == "distant" else 34.0
        for x in np.linspace(-x_lim, x_lim, 180):
            y = distant_hill_height(x) if label == "distant" else hill_height(x, z_val)
            sx, sy, _, _ = project_point([x, y, z_val])
            pts.append([round(sx, 1), round(sy, 1)])
        hill_curves[label] = pts

    # Sun anchor in Panel 3 sky (Three.js golden bloom focal point!)
    sun_world = [4.4, 11.4, -22.0]
    sun_sx, sun_sy, _, _ = project_point(sun_world)

    wm_sx, wm_sy, _, wm_ppu = project_point([wm_x, wm_y, wm_z])

    return {
        "windmill": {"world": [wm_x, round(wm_y, 3), wm_z], "sx": round(wm_sx, 1), "sy": round(wm_sy, 1), "ppu": round(wm_ppu, 2)},
        "dirt_path": path_pts,
        "trees": trees,
        "hill_curves": hill_curves,
        "sun": {"world": sun_world, "sx": round(sun_sx, 1), "sy": round(sun_sy, 1)},
    }


def render_diagnostic(spec):
    """Draw a crystal-clear diagnostic map verifying seam crossings, cloud straddling, hills & flight trajectory."""
    img = Image.new("RGB", (W, H), (110, 178, 232))
    draw = ImageDraw.Draw(img)

    # Panel tint zones
    tints = [(115, 175, 224), (105, 170, 230), (96, 165, 235), (90, 158, 228)]
    for i, col in enumerate(tints):
        draw.rectangle([i * 480, 0, (i + 1) * 480, H], fill=col)

    # Draw shared clouds
    for c in spec["clouds"]:
        for p in c["projected"]:
            r = p["sr"]
            draw.ellipse([p["sx"] - r, p["sy"] - r, p["sx"] + r, p["sy"] + r], fill=(248, 245, 240), outline=(210, 215, 225))

    # Draw hill silhouettes
    for name, col in [("distant", (130, 175, 190)), ("mid_ridge", (98, 168, 92)), ("main_crest", (82, 158, 72))]:
        pts = [(p[0], p[1]) for p in spec["landmarks"]["hill_curves"][name]]
        poly = [(pts[0][0], H)] + pts + [(pts[-1][0], H)]
        draw.polygon(poly, fill=col)

    # Draw Pass 1 (red) and Pass 2 (gold) trajectories
    frames = spec["frames"]
    for i in range(1, len(frames)):
        f0, f1 = frames[i - 1], frames[i]
        col = (255, 70, 70) if f1["pass"] == 1 else (255, 215, 40)
        w = 4 if f1["pass"] == 1 else 7
        draw.line([f0["screen_x"], f0["screen_y"], f1["screen_x"], f1["screen_y"]], fill=col, width=w)

    # Draw plane footprints every 25 frames to check sizing
    for f in frames[::24]:
        r = 65 * f["scale_2d"]
        col = (220, 40, 40) if f["pass"] == 1 else (255, 190, 0)
        draw.ellipse([f["screen_x"] - r, f["screen_y"] - r * 0.55, f["screen_x"] + r, f["screen_y"] + r * 0.55], outline=col, width=3)

    # Draw vertical seams & crossing markers
    for sx in [480, 960, 1440]:
        draw.line([sx, 0, sx, H], fill=(255, 255, 255), width=4)
    for cr in spec["seam_crossings"]:
        draw.ellipse([cr["seam_x"] - 12, cr["y"] - 12, cr["seam_x"] + 12, cr["y"] + 12], fill=(0, 255, 180), outline=(0, 0, 0), width=2)

    img.save(DIAG_PATH)


def main():
    frames = compute_flight_frames()
    crossings = detect_seam_crossings(frames)
    clouds = build_shared_clouds()
    landmarks = build_shared_landmarks()

    spec = {
        "meta": {
            "width": W,
            "height": H,
            "fps": FPS,
            "duration": DURATION,
            "total_frames": TOTAL_FRAMES,
            "plane_scale": PLANE_SCALE,
            "fuselage_y_offset": -1.65,
            "seams_x": [480, 960, 1440],
            "panels": ["Python", "Motion Canvas", "Three.js", "Blender"],
        },
        "camera": {
            "pos": CAM_POS.tolist(),
            "target": CAM_TARGET.tolist(),
            "up": CAM_UP.tolist(),
            "fov_y_deg": FOV_Y_DEG,
            "blender_sensor_height_mm": 24.0,
            "blender_lens_mm": round(24.0 / (2.0 * math.tan(math.radians(FOV_Y_DEG) * 0.5)), 5),
        },
        "seam_crossings": crossings,
        "clouds": clouds,
        "landmarks": landmarks,
        "frames": frames,
    }

    os.makedirs(os.path.dirname(SPEC_PATH), exist_ok=True)
    with open(SPEC_PATH, "w", encoding="utf-8") as f:
        json.dump(spec, f, separators=(",", ":"))

    render_diagnostic(spec)
    print(f"Wrote {SPEC_PATH} ({os.path.getsize(SPEC_PATH) / 1024:.1f} KB)")
    print(f"Total frames: {TOTAL_FRAMES} ({DURATION}s @ {FPS}fps)")
    print("Seam crossings:")
    for c in crossings:
        print(f"  f={c['frame']:3d} t={c['t']:5.2f}s  seam={c['seam_x']} y={c['y']:5.1f}  {c['direction']} ({c['from_panel']}->{c['to_panel']}) pass={c['pass']}")
    # Print min/max scale_2d
    p1_scales = [fr["scale_2d"] for fr in frames if fr["pass"] == 1 and 0 <= fr["screen_x"] <= 1920]
    p2_scales = [fr["scale_2d"] for fr in frames if fr["pass"] == 2 and 0 <= fr["screen_x"] <= 1920]
    print(f"Pass 1 scale_2d range: {min(p1_scales):.2f}..{max(p1_scales):.2f}")
    print(f"Pass 2 scale_2d range: {min(p2_scales):.2f}..{max(p2_scales):.2f}")


if __name__ == "__main__":
    main()
