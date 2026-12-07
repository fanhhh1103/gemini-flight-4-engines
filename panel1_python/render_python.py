#!/usr/bin/env python3
"""
Panel 1 — Genuine Python Hand-Painted Gouache / Watercolor Storybook Renderer (numpy + Pillow).
Reads spec/flight_spec.json so hills, clouds, footpath, and Hakimi's red biplane align pixel-for-pixel
across the vertical seam at x = 480 with Panel 2 (Motion Canvas).

Usage:
  python3 panel1_python/render_python.py --preview   # Render key QC frames quickly
  python3 panel1_python/render_python.py --full      # Render all 420 frames in parallel (8 cores)
"""
import argparse
import concurrent.futures
import json
import math
import os
import time
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(ROOT, "spec", "flight_spec.json")
OUT_DIR = os.path.join(ROOT, "renders", "p1_python")
PREVIEW_DIR = os.path.join(ROOT, "preview")

STRIP_W = 560  # Render 0..560 (80px bleed past seam x=480)
H = 1080


# ---------------------------------------------------------------------------
# Procedural Painterly Noise & Bezier Curve Helpers
# ---------------------------------------------------------------------------

def make_paper_grain(w, h, seed=42):
    """Multi-octave cold-press watercolor paper tooth & fiber granulation."""
    rng = np.random.default_rng(seed)
    c1 = np.array(
        Image.fromarray(rng.uniform(0, 255, (h // 16, w // 16)).astype(np.uint8)).resize((w, h), Image.BICUBIC),
        dtype=np.float32,
    )
    c2 = np.array(
        Image.fromarray(rng.uniform(0, 255, (h // 4, w // 4)).astype(np.uint8)).resize((w, h), Image.BICUBIC),
        dtype=np.float32,
    )
    c3 = rng.uniform(0, 255, (h, w)).astype(np.float32)
    grain = (0.45 * c1 + 0.35 * c2 + 0.20 * c3) / 255.0 - 0.5  # [-0.5, 0.5]
    return grain


def make_wobble_noise(w, h, scale=18, seed=7):
    rng = np.random.default_rng(seed)
    small = rng.uniform(-1.0, 1.0, (max(4, h // scale), max(4, w // scale))).astype(np.float32)
    return np.array(
        Image.fromarray(((small + 1.0) * 127.5).astype(np.uint8)).resize((w, h), Image.BICUBIC),
        dtype=np.float32,
    ) / 127.5 - 1.0


def cubic_bezier(p0, p1, p2, p3, steps=16):
    pts = []
    for i in range(steps + 1):
        u = i / steps
        om = 1.0 - u
        x = (om ** 3) * p0[0] + 3 * (om ** 2) * u * p1[0] + 3 * om * (u ** 2) * p2[0] + (u ** 3) * p3[0]
        y = (om ** 3) * p0[1] + 3 * (om ** 2) * u * p1[1] + 3 * om * (u ** 2) * p2[1] + (u ** 3) * p3[1]
        pts.append((x, y))
    return pts


def quad_bezier(p0, p1, p2, steps=12):
    pts = []
    for i in range(steps + 1):
        u = i / steps
        om = 1.0 - u
        x = (om ** 2) * p0[0] + 2 * om * u * p1[0] + (u ** 2) * p2[0]
        y = (om ** 2) * p0[1] + 2 * om * u * p1[1] + (u ** 2) * p2[1]
        pts.append((x, y))
    return pts


def draw_tapered_curve(draw, pts, w0, w_mid, w1, fill):
    """Draw a smooth calligraphic variable-width stroke polygon along polyline `pts`."""
    n = len(pts)
    if n < 2:
        return
    left_side = []
    right_side = []
    for i, (x, y) in enumerate(pts):
        u = i / (n - 1)
        # Smooth quadratic taper w0 -> w_mid -> w1
        om = 1.0 - u
        w = (om * om) * w0 + 2.0 * om * u * w_mid + (u * u) * w1
        hw = max(0.4, w * 0.5)
        if i == 0:
            dx, dy = pts[1][0] - x, pts[1][1] - y
        elif i == n - 1:
            dx, dy = x - pts[i - 1][0], y - pts[i - 1][1]
        else:
            dx, dy = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        ln = math.hypot(dx, dy) + 1e-6
        nx, ny = -dy / ln, dx / ln
        left_side.append((x + nx * hw, y + ny * hw))
        right_side.append((x - nx * hw, y - ny * hw))
    draw.polygon(left_side + right_side[::-1], fill=fill)


def draw_four_point_star(draw, cx, cy, r_out, r_in, fill, outline=None, ow=1, rot=0.0):
    pts = []
    for k in range(8):
        ang = rot + k * (math.pi * 0.25)
        r = r_out if k % 2 == 0 else r_in
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    draw.polygon(pts, fill=fill)
    if outline and ow > 0:
        draw.line(pts + [pts[0]], fill=outline, width=ow, joint="curve")


def rounded_five_star_pts(cx, cy, r_out, r_in, rot=-math.pi * 0.5, steps_per_seg=5):
    """Puffy cute rounded 5-point star polygon (matches official 星猫.jpg hairpin & earrings)."""
    verts = []
    for k in range(10):
        ang = rot + k * (math.pi / 5.0)
        r = r_out if k % 2 == 0 else r_in
        verts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    # Smooth corners using quadratic midpoint chaining
    pts = []
    n = len(verts)
    for i in range(n):
        p_prev = verts[(i - 1) % n]
        p_curr = verts[i]
        p_next = verts[(i + 1) % n]
        m0 = ((p_prev[0] + p_curr[0]) * 0.5, (p_prev[1] + p_curr[1]) * 0.5)
        m1 = ((p_curr[0] + p_next[0]) * 0.5, (p_curr[1] + p_next[1]) * 0.5)
        pts.extend(quad_bezier(m0, p_curr, m1, steps=steps_per_seg)[:-1])
    return pts


def composite_gradient_polygon(base_img, poly_pts, color_stops, angle_deg=90.0, alpha_scale=1.0,
                               outline=None, outline_w=0, inner_highlight_pts=None, inner_highlight_col=None):
    """
    Fill a polygon with a smooth multi-stop linear watercolor gradient inside its tight bounding box,
    composite onto RGBA `base_img`, and optionally stroke its crisp ink outline.
    `color_stops`: list of (t in [0,1], (R, G, B)) or (t, (R, G, B, A)).
    """
    if len(poly_pts) < 3:
        return
    xs = [p[0] for p in poly_pts]
    ys = [p[1] for p in poly_pts]
    pad = max(4, int(outline_w) + 3)
    x0 = max(0, int(math.floor(min(xs))) - pad)
    y0 = max(0, int(math.floor(min(ys))) - pad)
    x1 = min(base_img.width, int(math.ceil(max(xs))) + pad)
    y1 = min(base_img.height, int(math.ceil(max(ys))) + pad)
    bw, bh = x1 - x0, y1 - y0
    if bw <= 1 or bh <= 1:
        return

    mask_im = Image.new("L", (bw, bh), 0)
    md = ImageDraw.Draw(mask_im)
    local_pts = [(p[0] - x0, p[1] - y0) for p in poly_pts]
    md.polygon(local_pts, fill=255)
    mask = np.array(mask_im, dtype=np.float32) / 255.0

    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    # Normalize projection across polygon bbox
    proj = (xx / max(1.0, bw - 1.0) - 0.5) * ca + (yy / max(1.0, bh - 1.0) - 0.5) * sa
    pmin, pmax = float(proj.min()), float(proj.max())
    t_arr = np.clip((proj - pmin) / max(1e-5, pmax - pmin), 0.0, 1.0)

    stops = sorted(color_stops, key=lambda s: s[0])
    ts = np.array([s[0] for s in stops], dtype=np.float32)
    cs = np.array([list(s[1][:3]) + [s[1][3] if len(s[1]) > 3 else 255] for s in stops], dtype=np.float32)

    rgba = np.zeros((bh, bw, 4), dtype=np.float32)
    for ch in range(4):
        rgba[..., ch] = np.interp(t_arr, ts, cs[:, ch])
    rgba[..., 3] *= mask * alpha_scale

    patch = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), "RGBA")
    base_img.alpha_composite(patch, (x0, y0))

    d = ImageDraw.Draw(base_img, "RGBA")
    if inner_highlight_pts and inner_highlight_col:
        d.polygon(inner_highlight_pts, fill=inner_highlight_col)
    if outline and outline_w > 0:
        d.line(poly_pts + [poly_pts[0]], fill=outline, width=max(1, int(round(outline_w))), joint="curve")


# ---------------------------------------------------------------------------
# Pre-Rendered 3x Supersampled Ghibli Landmarks (Cottage, Windmill Tower, Fence, Signpost)
# ---------------------------------------------------------------------------

def build_ghibli_landmarks_plate(spec, path_center_by_y):
    """
    Pre-render crisp 3x-supersampled watercolor storybook landmarks onto a 560x1080 RGBA plate:
      - Cozy red-roofed Ghibli hillside cottage tucked beside the windmill ridge
      - Upgraded rustic Ghibli wooden windmill tower (rotating sails rendered per frame)
      - Rustic wooden post-and-rail fence along the winding sandy footpath
      - Tiny wooden trail signpost beside the path bend
    Returns: (plate_rgba, chimney_flue_xy, fence_base_pts)
    """
    SS = 3
    pw, ph = STRIP_W * SS, H * SS
    plate = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(plate, "RGBA")

    def S(x, y):
        return (x * SS, y * SS)

    def spoly(pts, fill, outline=None, ow=1.6):
        p2 = [S(x, y) for x, y in pts]
        d.polygon(p2, fill=fill)
        if outline:
            d.line(p2 + [p2[0]], fill=outline, width=max(1, int(ow * SS)), joint="curve")

    def sell(x0, y0, x1, y1, fill, outline=None, ow=1.4):
        d.ellipse([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=fill, outline=outline,
                  width=max(1, int(ow * SS)) if outline else 0)

    def sline(pts, fill, w=1.6):
        d.line([S(x, y) for x, y in pts], fill=fill, width=max(1, int(w * SS)), joint="curve")

    ink_warm = (88, 60, 48, 225)
    ink_roof = (96, 44, 38, 230)

    # ------------------------------------------------------------------
    # 1. COZY RED-ROOFED GHIBLI HILLSIDE COTTAGE (tucked beside windmill ridge)
    # ------------------------------------------------------------------
    cx, cy = 122.0, 848.0  # Terrace beside windmill (wx=272, wy=837.6), framed by left ridge tree
    sc = 1.04

    def C(dx, dy):
        return (cx + dx * sc, cy + dy * sc)

    # Soft grounded watercolor shadow under cottage + garden bushes
    sell(cx - 46 * sc, cy - 3 * sc, cx + 46 * sc, cy + 12 * sc, (48, 86, 48, 125))

    # Lush watercolor garden shrubbery tucked behind left & right cottage corners
    for bx, by, br, col in [
        (-36, -6, 11.5, (58, 108, 56, 235)),
        (-28, -9, 9.5, (86, 138, 68, 235)),
        (36, -5, 11.0, (56, 104, 54, 235)),
        (29, -8, 8.8, (94, 146, 72, 235)),
    ]:
        sell(cx + (bx - br) * sc, cy + (by - br * 0.85) * sc,
             cx + (bx + br) * sc, cy + (by + br * 0.85) * sc, col)
    # Tiny pink & cream hydrangea blossoms on cottage bushes
    for hx_b, hy_b, hcol in [(-35, -8, (255, 206, 218, 230)), (-30, -11, (255, 246, 224, 230)),
                              (34, -7, (255, 212, 222, 230)), (38, -5, (238, 245, 255, 230))]:
        sell(cx + (hx_b - 2.3) * sc, cy + (hy_b - 2.3) * sc,
             cx + (hx_b + 2.3) * sc, cy + (hy_b + 2.3) * sc, hcol)

    # Side lean-to porch wing (right side of cottage)
    spoly([C(15, -26), C(36, -24), C(36, 3), C(15, 4)], fill=(238, 224, 198, 248), outline=ink_warm, ow=1.4)
    # Side porch cobblestone base
    spoly([C(15, -1), C(36, -1), C(36, 4), C(15, 5)], fill=(154, 144, 132, 245), outline=ink_warm, ow=1.0)
    # Side wing red roof slope
    spoly([C(13, -29), C(40, -21), C(38, -17), C(14, -22)], fill=(198, 78, 62, 250), outline=ink_roof, ow=1.4)
    sline([C(16, -25.5), C(37, -19.5)], (232, 114, 92, 195), w=1.5)

    # Main cottage left shaded gable wall (3/4 angled depth!)
    spoly([C(-32, -31), C(-14, -33), C(-14, 5), C(-31, 3)], fill=(196, 182, 166, 248), outline=ink_warm, ow=1.4)
    # Main cottage sunlit cream-plaster front wall
    spoly([C(-14, -33), C(22, -33), C(22, 5), C(-14, 5)], fill=(246, 234, 212, 252), outline=ink_warm, ow=1.5)
    # Warm sunlit upper plaster glow + soft under-eave shadow band
    spoly([C(-13, -32), C(21, -32), C(21, -24), C(-13, -24)], fill=(184, 164, 146, 110))

    # Cobblestone cottage plinth base
    spoly([C(-31, -2), C(-14, -1), C(-14, 5), C(-31, 3)], fill=(134, 126, 122, 245), outline=ink_warm, ow=1.1)
    spoly([C(-14, -1), C(22, -1), C(22, 5), C(-14, 5)], fill=(166, 156, 144, 248), outline=ink_warm, ow=1.1)
    for sx_st in (-10, -4, 3, 10, 16):
        sline([C(sx_st, -0.8), C(sx_st, 4.6)], (118, 106, 96, 160), w=0.8)

    # Charming Ghibli half-timbered dark oak beams on front & side walls
    timber = (118, 80, 56, 235)
    sline([C(-14, -20), C(22, -20)], timber, w=2.0)
    sline([C(-14, -33), C(-14, 4)], timber, w=2.2)
    sline([C(21.5, -33), C(21.5, 4)], timber, w=2.0)
    sline([C(4, -32), C(4, -20)], timber, w=1.7)
    sline([C(-13, -20), C(-6, -31)], timber, w=1.5)
    sline([C(21, -20), C(14, -31)], timber, w=1.5)
    sline([C(-31, -18), C(-14, -20)], (96, 68, 52, 210), w=1.6)

    # Cozy arched oak front door + stone step
    spoly([C(-9, -15), C(1, -15), C(1, 5), C(-9, 5)], fill=(116, 74, 48, 248), outline=(72, 46, 32, 235), ow=1.3)
    sell(cx - 9 * sc, cy - 19 * sc, cx + 1 * sc, cy - 11 * sc, (116, 74, 48, 248), outline=(72, 46, 32, 235), ow=1.3)
    sline([C(-4, -17), C(-4, 4)], (84, 52, 34, 180), w=0.9)
    sell(cx - 2 * sc, cy - 6.5 * sc, cx - 0.2 * sc, cy - 4.7 * sc, (238, 196, 92, 255))  # brass doorknob
    spoly([C(-11, 4.5), C(3, 4.5), C(4, 7.2), C(-12, 7.2)], fill=(198, 188, 172, 240), outline=ink_warm, ow=0.9)

    # Warm glowing golden cottage windows + sage green wooden shutters + flower box!
    for wx_c, wy_c, ww_c, wh_c in [(8, -14, 10, 10), (22, -13, 8.5, 8.5), (-25, -13, 7, 8)]:
        is_side = wx_c < 0
        # Shutters on front windows
        if not is_side:
            spoly([C(wx_c - 3.2, wy_c), C(wx_c - 0.4, wy_c), C(wx_c - 0.4, wy_c + wh_c), C(wx_c - 3.2, wy_c + wh_c)],
                  fill=(112, 146, 102, 242), outline=(66, 88, 62, 220), ow=1.0)
            spoly([C(wx_c + ww_c + 0.4, wy_c), C(wx_c + ww_c + 3.2, wy_c),
                   C(wx_c + ww_c + 3.2, wy_c + wh_c), C(wx_c + ww_c + 0.4, wy_c + wh_c)],
                  fill=(112, 146, 102, 242), outline=(66, 88, 62, 220), ow=1.0)
        # Warm glowing golden interior glass
        win_col = (242, 198, 114, 245) if is_side else (255, 228, 142, 252)
        spoly([C(wx_c, wy_c), C(wx_c + ww_c, wy_c), C(wx_c + ww_c, wy_c + wh_c), C(wx_c, wy_c + wh_c)],
              fill=win_col, outline=ink_warm, ow=1.2)
        # Soft warm inner window light reflection
        spoly([C(wx_c + 1.2, wy_c + 1.2), C(wx_c + ww_c * 0.48, wy_c + 1.2),
               C(wx_c + ww_c * 0.48, wy_c + wh_c * 0.48), C(wx_c + 1.2, wy_c + wh_c * 0.48)],
              fill=(255, 248, 206, 210))
        # Cream window muntin crossbars
        sline([C(wx_c + ww_c * 0.5, wy_c), C(wx_c + ww_c * 0.5, wy_c + wh_c)], (242, 232, 214, 235), w=1.1)
        sline([C(wx_c, wy_c + wh_c * 0.5), C(wx_c + ww_c, wy_c + wh_c * 0.5)], (242, 232, 214, 235), w=1.1)
    # Flower box beneath main front window
    spoly([C(7, -4.2), C(19, -4.2), C(18.2, -1.2), C(7.8, -1.2)], fill=(142, 82, 54, 248), outline=ink_warm, ow=0.9)
    for fx_b, fcol in [(9, (242, 92, 86, 250)), (12, (255, 222, 92, 250)), (15, (255, 148, 168, 250)), (17.5, (242, 92, 86, 250))]:
        sell(cx + (fx_b - 1.5) * sc, cy - 6.2 * sc, cx + (fx_b + 1.5) * sc, cy - 3.6 * sc, fcol)

    # Brick-and-cream chimney rising behind the roof slope
    ch_x0, ch_x1 = 9.0, 17.5
    ch_top_y = -63.0
    spoly([C(ch_x0, ch_top_y), C(ch_x1, ch_top_y), C(ch_x1, -40), C(ch_x0, -40)],
          fill=(212, 142, 114, 250), outline=ink_roof, ow=1.3)
    spoly([C(ch_x0, ch_top_y), C(ch_x0 + 3.2, ch_top_y), C(ch_x0 + 3.2, -40), C(ch_x0, -40)],
          fill=(166, 98, 78, 175))
    # Chimney stone cap lip
    spoly([C(ch_x0 - 1.5, ch_top_y - 2.6), C(ch_x1 + 1.5, ch_top_y - 2.6),
           C(ch_x1 + 1.5, ch_top_y + 1.4), C(ch_x0 - 1.5, ch_top_y + 1.4)],
          fill=(178, 102, 82, 252), outline=ink_roof, ow=1.2)
    chimney_flue_xy = C((ch_x0 + ch_x1) * 0.5, ch_top_y - 2.8)

    # Steep Ghibli Terracotta-Red Tiled Gable Roof!
    # Left gable triangle wall peek under eaves
    spoly([C(-32, -31), C(-22, -52), C(-14, -33)], fill=(214, 198, 180, 250), outline=ink_warm, ow=1.2)
    # Main sunlit red tiled front roof slope
    roof_front = [C(-23, -55), C(22, -55), C(28, -28), C(-15, -28)]
    spoly(roof_front, fill=(208, 78, 60, 252), outline=ink_roof, ow=1.6)
    # Warm sunlit upper-right gouache highlight wash on roof
    spoly([C(-10, -54), C(21, -54), C(25, -39), C(-4, -39)], fill=(236, 108, 82, 155))
    # Shaded lower eave shadow strip
    spoly([C(-15, -33), C(27, -33), C(28, -28), C(-15, -28)], fill=(148, 48, 42, 165))
    # Hand-painted terracotta roof shingle rows!
    for ry_f in (-49, -43.5, -38, -32.5):
        u_r = (ry_f - (-55)) / 27.0
        lx_r = -22.0 + u_r * 7.0
        rx_r = 22.0 + u_r * 5.8
        sline([C(lx_r, ry_f), C(rx_r, ry_f)], (152, 48, 38, 145), w=1.1)
    # Left overhanging gable roof bargeboard + cream trim!
    spoly([C(-36, -28), C(-23, -56), C(-19, -54), C(-31, -27)], fill=(154, 52, 44, 252), outline=ink_roof, ow=1.4)
    sline([C(-34, -28), C(-23, -54.5), C(-14, -29)], (248, 238, 218, 235), w=1.9)
    # Roof crest ridge cap tiles
    sline([C(-23, -55), C(22, -55)], (236, 128, 98, 240), w=2.5)
    sline([C(-23, -55.8), C(22, -55.8)], ink_roof, w=1.1)

    # Cute tiny gabled dormer window peeking out of the red roof!
    spoly([C(-4, -42), C(6, -42), C(6, -34), C(-4, -34)], fill=(246, 236, 216, 252), outline=ink_warm, ow=1.1)
    spoly([C(-2.2, -40.5), C(4.2, -40.5), C(4.2, -35.2), C(-2.2, -35.2)], fill=(255, 228, 144, 250), outline=ink_warm, ow=0.9)
    sline([C(1.0, -40.5), C(1.0, -35.2)], (242, 232, 214, 220), w=0.9)
    spoly([C(-6.5, -41.5), C(1.0, -48.5), C(8.5, -41.5)], fill=(184, 64, 50, 252), outline=ink_roof, ow=1.2)
    sline([C(-5.5, -41.5), C(1.0, -47.8), C(7.5, -41.5)], (248, 238, 220, 220), w=1.2)

    # ------------------------------------------------------------------
    # 2. UPGRADED GHIBLI WOODEN WINDMILL TOWER (EXACT spec["landmarks"]["windmill"]!)
    # ------------------------------------------------------------------
    wm = spec["landmarks"]["windmill"]
    wx, wy, ppu = wm["sx"], wm["sy"], wm["ppu"]
    sw = ppu / 38.0
    tw_b, tw_t, th = 22.0 * sw, 12.0 * sw, 68.0 * sw

    # Soft grounded watercolor shadow beneath windmill
    sell(wx - tw_b * 1.55, wy + 1, wx + tw_b * 1.55, wy + 16, (50, 88, 48, 120))
    # Tapered warm sunlit plaster & stone tower
    spoly([(wx - tw_b, wy + 8), (wx + tw_b, wy + 8), (wx + tw_t, wy - th), (wx - tw_t, wy - th)],
          fill=(238, 224, 198, 252), outline=(102, 76, 58, 225), ow=1.7)
    # Cool shaded left side of tower
    spoly([(wx - tw_b, wy + 8), (wx - 2 * sw, wy + 8), (wx - 2 * sw, wy - th), (wx - tw_t, wy - th)],
          fill=(186, 168, 148, 175))
    # Sunlit warm cream right rim
    spoly([(wx + 8 * sw, wy + 8), (wx + tw_b, wy + 8), (wx + tw_t, wy - th), (wx + 5 * sw, wy - th)],
          fill=(252, 244, 224, 130))
    # Rustic stone foundation skirt & timber trim bands
    spoly([(wx - tw_b, wy + 8), (wx + tw_b, wy + 8), (wx + tw_b * 0.94, wy - 2 * sw), (wx - tw_b * 0.94, wy - 2 * sw)],
          fill=(158, 148, 136, 210), outline=(102, 76, 58, 180), ow=1.0)
    for frac in (0.34, 0.68):
        ly = wy + 8 - (th + 8) * frac
        lw = tw_b * (1 - frac) + tw_t * frac
        sline([(wx - lw, ly), (wx + lw, ly)], (132, 98, 72, 165), w=1.4)
    # Terracotta conical roof with shaded left slope & sunny highlight!
    spoly([(wx - tw_t - 5.5 * sw, wy - th + 2), (wx + tw_t + 5.5 * sw, wy - th + 2), (wx, wy - th - 20.5 * sw)],
          fill=(198, 80, 62, 252), outline=ink_roof, ow=1.7)
    spoly([(wx - tw_t - 5.5 * sw, wy - th + 2), (wx - 1.5 * sw, wy - th + 2), (wx, wy - th - 20.5 * sw)],
          fill=(146, 54, 46, 165))
    sline([(wx + 1.5 * sw, wy - th - 16 * sw), (wx + tw_t + 2.5 * sw, wy - th + 0.5)], (240, 128, 98, 185), w=2.0)
    # Cozy oak arched doorway & glowing warm attic porthole window
    spoly([(wx - 5.2 * sw, wy - 10 * sw), (wx + 5.2 * sw, wy - 10 * sw), (wx + 5.2 * sw, wy + 7.5), (wx - 5.2 * sw, wy + 7.5)],
          fill=(96, 66, 48, 245), outline=(66, 44, 34, 230), ow=1.3)
    sell(wx - 5.2 * sw, wy - 14.5 * sw, wx + 5.2 * sw, wy - 5.5 * sw, (96, 66, 48, 245), outline=(66, 44, 34, 230), ow=1.3)
    sell(wx - 4.4 * sw, wy - 41 * sw, wx + 4.4 * sw, wy - 32.2 * sw, (255, 224, 134, 245), outline=(96, 68, 52, 230), ow=1.3)
    sline([(wx, wy - 40.5 * sw), (wx, wy - 32.8 * sw)], (104, 74, 54, 200), w=1.0)
    sline([(wx - 4.0 * sw, wy - 36.6 * sw), (wx + 4.0 * sw, wy - 36.6 * sw)], (104, 74, 54, 200), w=1.0)

    # ------------------------------------------------------------------
    # 3. RUSTIC WOODEN POST-AND-RAIL FENCE ALONG WINDING FOOTPATH
    # ------------------------------------------------------------------
    # Sample 6 perspective-scaled posts along the upper-left verge of the footpath (stopping cleanly before seam x=480!)
    fence_ys = [1062, 1028, 998, 972, 949, 929]
    posts = []
    tilts = [-0.04, 0.03, -0.02, 0.05, -0.03, 0.02]
    for idx, fy in enumerate(fence_ys):
        if fy not in path_center_by_y:
            continue
        pcx, pcw = path_center_by_y[fy]
        # Place cleanly along the upper-left grass edge of the sandy path
        fx = pcx - pcw * 1.18 - 4.0
        if fx > 436:
            continue
        # Perspective scale factor proportional to path width
        psc = pcw / 52.0
        post_h = 34.0 * psc
        post_w = 5.4 * psc
        posts.append((fx, float(fy), post_h, post_w, tilts[idx % len(tilts)], psc))

    # Draw horizontal split-wood rails first (behind post fronts for crisp 3D depth)
    wood_rail_lit = (196, 152, 102, 246)
    wood_rail_mid = (158, 114, 72, 248)
    wood_rail_dark = (104, 72, 46, 235)
    for i in range(len(posts) - 1):
        x0, y0, h0, w0, t0, s0 = posts[i]
        x1, y1, h1, w1, t1, s1 = posts[i + 1]
        for rail_frac in (0.34, 0.68):
            ry0 = y0 - h0 * rail_frac
            ry1 = y1 - h1 * rail_frac
            rx0 = x0 + t0 * h0 * rail_frac
            rx1 = x1 + t1 * h1 * rail_frac
            rw0 = 3.8 * s0
            rw1 = 3.8 * s1
            # Slight rustic hand-hewn sag in middle
            mx = (rx0 + rx1) * 0.5
            my = (ry0 + ry1) * 0.5 + 1.2 * s0
            mw = (rw0 + rw1) * 0.5
            rail_poly = [
                (rx0, ry0 - rw0 * 0.55), (mx, my - mw * 0.55), (rx1, ry1 - rw1 * 0.55),
                (rx1, ry1 + rw1 * 0.55), (mx, my + mw * 0.55), (rx0, ry0 + rw0 * 0.55),
            ]
            spoly(rail_poly, fill=wood_rail_mid, outline=wood_rail_dark, ow=1.2)
            # Warm sunlit top edge along wooden rail
            sline([(rx0, ry0 - rw0 * 0.32), (mx, my - mw * 0.32), (rx1, ry1 - rw1 * 0.32)], wood_rail_lit, w=1.4 * s0)

    # Draw weathered rustic vertical posts
    fence_base_pts = []
    for fx, fy, ph_p, pw_p, tilt, psc in posts:
        tx = fx + tilt * ph_p
        ty = fy - ph_p
        # Grounded soft grass shadow cast down-left
        sell(fx - pw_p * 2.2, fy - 2.5 * psc, fx + pw_p * 1.3, fy + 4.5 * psc, (46, 82, 44, 115))
        # Post body
        post_poly = [
            (fx - pw_p * 0.52, fy + 1.5),
            (fx + pw_p * 0.52, fy + 1.5),
            (tx + pw_p * 0.48, ty + 1.5),
            (tx, ty - 2.2 * psc),
            (tx - pw_p * 0.48, ty + 1.5),
        ]
        spoly(post_poly, fill=(154, 108, 68, 250), outline=(88, 58, 38, 235), ow=1.3)
        # Sunlit warm ochre-tan right face
        spoly([
            (fx + pw_p * 0.05, fy + 1.0),
            (fx + pw_p * 0.48, fy + 1.0),
            (tx + pw_p * 0.44, ty + 1.5),
            (tx + pw_p * 0.04, ty - 1.2 * psc),
        ], fill=(208, 166, 114, 210))
        # Subtle vertical wood grain stroke
        sline([(fx - pw_p * 0.14, fy - 2), (tx - pw_p * 0.12, ty + 4)], (104, 68, 42, 160), w=0.8)
        fence_base_pts.append((fx, fy, psc))

    # ------------------------------------------------------------------
    # 4. TINY WOODEN TRAIL SIGNPOST BESIDE THE PATH BEND!
    # ------------------------------------------------------------------
    # Positioned neatly on the upper-left meadow verge near the trail bend (x~272, y~978 -> wait, let's place right beside fence gap or foreground-right verge!)
    # Let's check lower-right verge at y=1030: path center ~290, pw~53 -> right verge is x~358, y~1030!
    # Wait: on the lower-right side of the path (x=358, y=1032) it's totally unobstructed by the fence on the left, super readable, and frames the path beautifully!
    sg_y = 1022
    if sg_y in path_center_by_y:
        pcx_s, pcw_s = path_center_by_y[sg_y]
        sg_x = pcx_s + pcw_s * 1.15 + 6.0
        sg_sc = pcw_s / 48.0
    else:
        sg_x, sg_y, sg_sc = 368.0, 1022.0, 1.08

    # Soft shadow beneath signpost
    sell(sg_x - 14 * sg_sc, sg_y - 2 * sg_sc, sg_x + 12 * sg_sc, sg_y + 6 * sg_sc, (46, 82, 44, 125))
    # Main weathered oak signpost pole
    sp_h = 56.0 * sg_sc
    sp_w = 5.4 * sg_sc
    spoly([
        (sg_x - sp_w * 0.55, sg_y + 2),
        (sg_x + sp_w * 0.55, sg_y + 2),
        (sg_x + sp_w * 0.45, sg_y - sp_h + 2),
        (sg_x, sg_y - sp_h - 3.5 * sg_sc),
        (sg_x - sp_w * 0.45, sg_y - sp_h + 2),
    ], fill=(148, 102, 64, 252), outline=(82, 52, 34, 238), ow=1.4)
    spoly([
        (sg_x + sp_w * 0.05, sg_y + 1),
        (sg_x + sp_w * 0.48, sg_y + 1),
        (sg_x + sp_w * 0.40, sg_y - sp_h + 2),
        (sg_x + sp_w * 0.04, sg_y - sp_h - 2.0 * sg_sc),
    ], fill=(202, 158, 106, 215))

    # Upper directional wooden arrow board pointing upper-left toward windmill & cottage!
    by1 = sg_y - sp_h + 13 * sg_sc
    board1 = [
        (sg_x + 10 * sg_sc, by1 - 5.5 * sg_sc),
        (sg_x - 22 * sg_sc, by1 - 7.5 * sg_sc),
        (sg_x - 31 * sg_sc, by1 - 2.2 * sg_sc),
        (sg_x - 22 * sg_sc, by1 + 3.2 * sg_sc),
        (sg_x + 10 * sg_sc, by1 + 4.8 * sg_sc),
    ]
    spoly(board1, fill=(214, 174, 120, 252), outline=(92, 60, 38, 238), ow=1.35)
    sline([(sg_x + 8 * sg_sc, by1 - 4.0 * sg_sc), (sg_x - 21 * sg_sc, by1 - 5.8 * sg_sc)], (242, 212, 162, 210), w=1.2)
    # Tiny rustic hand-painted faux-lettering squiggles on upper board
    sline([(sg_x - 19 * sg_sc, by1 - 1.5 * sg_sc), (sg_x - 12 * sg_sc, by1 - 1.0 * sg_sc),
           (sg_x - 6 * sg_sc, by1 - 2.0 * sg_sc), (sg_x + 3 * sg_sc, by1 - 0.8 * sg_sc)], (96, 64, 44, 195), w=1.4)

    # Lower directional wooden arrow board pointing upper-right up the trail!
    by2 = sg_y - sp_h + 28 * sg_sc
    board2 = [
        (sg_x - 9 * sg_sc, by2 - 4.2 * sg_sc),
        (sg_x + 21 * sg_sc, by2 - 7.0 * sg_sc),
        (sg_x + 29 * sg_sc, by2 - 1.8 * sg_sc),
        (sg_x + 21 * sg_sc, by2 + 3.4 * sg_sc),
        (sg_x - 9 * sg_sc, by2 + 5.6 * sg_sc),
    ]
    spoly(board2, fill=(198, 156, 104, 252), outline=(92, 60, 38, 238), ow=1.35)
    sline([(sg_x - 7 * sg_sc, by2 - 2.8 * sg_sc), (sg_x + 20 * sg_sc, by2 - 5.4 * sg_sc)], (236, 204, 152, 200), w=1.1)
    sline([(sg_x - 4 * sg_sc, by2 + 0.8 * sg_sc), (sg_x + 6 * sg_sc, by2 - 0.2 * sg_sc),
           (sg_x + 15 * sg_sc, by2 - 1.0 * sg_sc)], (96, 64, 44, 195), w=1.4)

    # Tiny nail heads fastening boards to pole
    for ny_n in (by1 - 0.5 * sg_sc, by2 + 0.5 * sg_sc):
        sell(sg_x - 1.2 * sg_sc, ny_n - 1.2 * sg_sc, sg_x + 1.2 * sg_sc, ny_n + 1.2 * sg_sc, (74, 52, 38, 240))
    fence_base_pts.append((sg_x, float(sg_y), sg_sc))

    out_plate = plate.resize((STRIP_W, H), Image.LANCZOS)
    return out_plate, chimney_flue_xy, fence_base_pts


# ---------------------------------------------------------------------------
# Watercolor Background (Sky, Golden-Rim & Lavender-Shadow Clouds, Hills, Path)
# ---------------------------------------------------------------------------

def build_watercolor_background(spec, grain):
    """Build lush hand-painted Ghibli gouache sky, straddling watercolor clouds, distant hills, meadow & path."""
    w, h = STRIP_W, H
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    # 1. Painterly watercolor sky gradient (deep cobalt-cerulean top -> warm misty pale azure horizon)
    t_sky = np.clip(yy / 640.0, 0.0, 1.0)
    wash = make_wobble_noise(w, h, scale=42, seed=11) * 0.045
    t_s = np.clip(t_sky + wash, 0.0, 1.0)
    sky_r = (64.0 * (1 - t_s) + 198.0 * t_s) + grain * 18.0
    sky_g = (116.0 * (1 - t_s) + 220.0 * t_s) + grain * 16.0
    sky_b = (178.0 * (1 - t_s) + 234.0 * t_s) + grain * 14.0
    bg = np.stack([sky_r, sky_g, sky_b], axis=-1)

    # Subtle radial dry-brush sunlit sky streaks + soft warm sunlit horizon glow toward right sun
    cx_ray, cy_ray = 320.0, 620.0
    ang = np.arctan2(yy - cy_ray, xx - cx_ray)
    rays = np.power(np.maximum(0.0, np.sin(ang * 28.0 + 0.4) * 0.5 + 0.5), 14.0)
    ray_mask = np.clip(1.0 - yy / 700.0, 0.0, 1.0) * (0.28 + 0.72 * np.clip(grain + 0.5, 0, 1))
    bg += rays[..., None] * ray_mask[..., None] * np.array([26.0, 28.0, 22.0], dtype=np.float32)

    sun_glow = np.exp(-(((xx - 540.0) / 360.0) ** 2 + ((yy - 360.0) / 320.0) ** 2)) * 0.22
    bg += sun_glow[..., None] * np.array([42.0, 34.0, 12.0], dtype=np.float32)

    img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGB")

    # 2. Hand-painted Gouache Cumulus Clouds (EXACT shared spec["clouds"] silhouette!)
    # Upgraded with richer sunlit golden top rims & cool violet-lavender volumetric underside shadows!
    cloud_noise = make_wobble_noise(w, h, scale=14, seed=23)
    cloud_fine = make_wobble_noise(w, h, scale=5, seed=31)
    cloud_mottle = make_wobble_noise(w, h, scale=24, seed=67)
    rng = np.random.default_rng(101)

    ordered_clouds = [c for c in spec["clouds"] if c["id"] == "cloud_horizon_ribbon"] + [
        c for c in spec["clouds"] if c["id"] != "cloud_horizon_ribbon"
    ]

    for cloud in ordered_clouds:
        puffs = [p for p in cloud["projected"] if p["sx"] + p["sr"] > -60 and p["sx"] - p["sr"] < w + 60]
        if not puffs:
            continue
        is_ribbon = cloud["id"] == "cloud_horizon_ribbon"

        dist_field = np.full((h, w), 9999.0, dtype=np.float32)
        shad_field = np.full((h, w), 9999.0, dtype=np.float32)
        mid_shad_field = np.full((h, w), 9999.0, dtype=np.float32)
        hi_field = np.full((h, w), 9999.0, dtype=np.float32)
        rim_gold_field = np.full((h, w), 9999.0, dtype=np.float32)

        for p in puffs:
            px, py, pr = float(p["sx"]), float(p["sy"]), float(p["sr"])
            y0, y1 = max(0, int(py - pr * 1.4)), min(h, int(py + pr * 1.4))
            x0, x1 = max(0, int(px - pr * 1.4)), min(w, int(px + pr * 1.4))
            if x0 >= x1 or y0 >= y1:
                continue
            ly, lx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            sy_scale = 1.45 if is_ribbon else 1.0
            # Outer silhouette locked to exact spec puff center & radius!
            d = np.sqrt((lx - px) ** 2 + ((ly - py) * sy_scale) ** 2) - pr
            dist_field[y0:y1, x0:x1] = np.minimum(dist_field[y0:y1, x0:x1], d)
            # Cool violet-lavender deep underside shadow (lower-left away from sun)
            ds = np.sqrt((lx - (px - pr * 0.16)) ** 2 + ((ly - (py + pr * 0.22)) * sy_scale) ** 2) - pr * 0.90
            shad_field[y0:y1, x0:x1] = np.minimum(shad_field[y0:y1, x0:x1], ds)
            # Soft lilac-mauve mid-tone shadow transition
            dm = np.sqrt((lx - (px - pr * 0.08)) ** 2 + ((ly - (py + pr * 0.11)) * sy_scale) ** 2) - pr * 0.94
            mid_shad_field[y0:y1, x0:x1] = np.minimum(mid_shad_field[y0:y1, x0:x1], dm)
            # Luminous cream-ivory sunlit crown
            dh = np.sqrt((lx - (px + pr * 0.17)) ** 2 + ((ly - (py - pr * 0.18)) * sy_scale) ** 2) - pr * 0.78
            hi_field[y0:y1, x0:x1] = np.minimum(hi_field[y0:y1, x0:x1], dh)
            # Golden sunlit upper-right rim kiss
            dg = np.sqrt((lx - (px + pr * 0.24)) ** 2 + ((ly - (py - pr * 0.28)) * sy_scale) ** 2) - pr * 0.80
            rim_gold_field[y0:y1, x0:x1] = np.minimum(rim_gold_field[y0:y1, x0:x1], dg)

        wobble = cloud_noise * (11.0 if not is_ribbon else 6.0) + cloud_fine * 4.5
        df = dist_field + wobble
        alpha = np.clip(1.0 - (df / 4.5), 0.0, 1.0)
        if np.max(alpha) < 0.02:
            continue

        sf = np.clip(1.0 - ((shad_field + wobble) / 30.0), 0.0, 1.0)
        mf = np.clip(1.0 - ((mid_shad_field + wobble * 0.9) / 28.0), 0.0, 1.0)
        hf = np.clip(1.0 - ((hi_field + wobble * 0.8) / 24.0), 0.0, 1.0)
        gf = np.clip(1.0 - ((rim_gold_field + wobble * 0.7) / 18.0), 0.0, 1.0)

        # Classic watercolor edge bloom ring (cool violet-blue on bottom, warm gold on sunlit top-right!)
        edge_band = np.exp(-((df + 3.0) / 5.2) ** 2)
        sun_rim_mask = edge_band * np.clip(gf * 1.25, 0.0, 1.0)
        cool_rim_mask = edge_band * (1.0 - np.clip(gf * 1.15, 0.0, 1.0)) * 0.25

        base_col = np.array([244.0, 234.0, 220.0], dtype=np.float32)       # Warm sunlit apricot-cream
        mid_shad_col = np.array([188.0, 180.0, 210.0], dtype=np.float32)   # Soft dusty mauve-lavender
        deep_shad_col = np.array([136.0, 140.0, 182.0], dtype=np.float32)  # Rich cool violet-lavender shadow!
        hi_col = np.array([255.0, 250.0, 238.0], dtype=np.float32)         # Luminous gouache ivory
        gold_rim_col = np.array([255, 240, 192], dtype=np.float32)         # Soft warm sunlit golden top rim!
        cool_bloom_col = np.array([110.0, 116.0, 158.0], dtype=np.float32)

        brush_var = (cloud_mottle * 0.5 + 0.5) * 0.30 + (grain * 0.45)
        mid_w = np.clip(mf * (1.0 - hf * 0.78) * (0.58 + brush_var), 0.0, 0.78)
        deep_w = np.clip(sf * (1.0 - hf * 0.90) * (0.72 + brush_var * 0.8), 0.0, 0.80)
        hi_w = np.clip(hf * (0.82 + cloud_fine * 0.22), 0.0, 1.0)

        col = base_col[None, None, :] * (1.0 - mid_w[..., None]) + mid_shad_col[None, None, :] * mid_w[..., None]
        col = col * (1.0 - deep_w[..., None] * 0.70) + deep_shad_col[None, None, :] * (deep_w[..., None] * 0.70)
        col = col * (1.0 - hi_w[..., None] * 0.68) + hi_col[None, None, :] * (hi_w[..., None] * 0.68)
        # Apply sunlit golden top-right rim glow (stronger on towering cumulus, softer on distant ribbon!)
        rim_strength = 0.36 if is_ribbon else 0.74
        gold_w = np.clip(sun_rim_mask * rim_strength + gf * hi_w * (0.12 if is_ribbon else 0.26), 0.0, 0.78)
        col = col * (1.0 - gold_w[..., None]) + gold_rim_col[None, None, :] * gold_w[..., None]
        col = col * (1.0 - cool_rim_mask[..., None]) + cool_bloom_col[None, None, :] * cool_rim_mask[..., None]
        col += grain[..., None] * 19.0

        cur = np.array(img, dtype=np.float32)
        a = alpha[..., None] * (0.88 if is_ribbon else 0.96)
        comp = cur * (1.0 - a) + np.clip(col, 0, 255) * a
        img = Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8), "RGB")

    # 3. Distant misty blue-sage ridge (EXACT hill_curves["distant"])
    cur = np.array(img, dtype=np.float32)
    dist_pts = spec["landmarks"]["hill_curves"]["distant"]
    xs_d = np.array([p[0] for p in dist_pts], dtype=np.float32)
    ys_d = np.array([p[1] for p in dist_pts], dtype=np.float32)
    y_dist_col = np.interp(np.arange(w, dtype=np.float32), xs_d, ys_d) + cloud_fine[0] * 3.0
    mask_dist = np.clip((yy - y_dist_col[None, :]) / 4.0, 0.0, 1.0)
    dist_depth = np.clip((yy - y_dist_col[None, :]) / 240.0, 0.0, 1.0)
    dist_col = np.stack([
        118.0 + dist_depth * 32.0 + cloud_mottle * 8.0 + grain * 18.0,
        152.0 + dist_depth * 24.0 + cloud_mottle * 7.0 + grain * 16.0,
        166.0 + dist_depth * 18.0 + cloud_mottle * 6.0 + grain * 16.0,
    ], axis=-1)
    cur = cur * (1 - mask_dist[..., None] * 0.92) + np.clip(dist_col, 0, 255) * (mask_dist[..., None] * 0.92)
    img = Image.fromarray(np.clip(cur, 0, 255).astype(np.uint8), "RGB")

    # 4. Distant watercolor meadow trees along ridge (richer 3-tone dappled Miyazaki gouache foliage!)
    cur = np.array(img, dtype=np.float32)
    tree_df = np.full((h, w), 9999.0, dtype=np.float32)
    tree_hi = np.full((h, w), 9999.0, dtype=np.float32)
    tree_sh = np.full((h, w), 9999.0, dtype=np.float32)
    for tr in spec["landmarks"]["trees"]:
        tx, ty, tr_r = float(tr["sx"]), float(tr["sy"]), float(tr["sr"])
        if tx + tr_r * 2.5 < 0 or tx - tr_r * 2.5 > w:
            continue
        blobs = [
            (tx - tr_r * 0.35, ty - tr_r * 0.42, tr_r * 0.68),
            (tx + tr_r * 0.34, ty - tr_r * 0.38, tr_r * 0.65),
            (tx, ty - tr_r * 0.78, tr_r * 0.78),
        ]
        for bx, by, br in blobs:
            y0, y1 = max(0, int(by - br * 1.4)), min(h, int(by + br * 1.4))
            x0, x1 = max(0, int(bx - br * 1.4)), min(w, int(bx + br * 1.4))
            if x0 >= x1 or y0 >= y1:
                continue
            ly, lx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            d = np.sqrt((lx - bx) ** 2 + (ly - by) ** 2) - br
            tree_df[y0:y1, x0:x1] = np.minimum(tree_df[y0:y1, x0:x1], d)
            dh = np.sqrt((lx - (bx + br * 0.24)) ** 2 + (ly - (by - br * 0.28)) ** 2) - br * 0.66
            tree_hi[y0:y1, x0:x1] = np.minimum(tree_hi[y0:y1, x0:x1], dh)
            ds = np.sqrt((lx - (bx - br * 0.22)) ** 2 + (ly - (by + br * 0.24)) ** 2) - br * 0.74
            tree_sh[y0:y1, x0:x1] = np.minimum(tree_sh[y0:y1, x0:x1], ds)
    t_wob = cloud_noise * 6.5 + cloud_fine * 3.5
    t_alpha = np.clip(1.0 - (tree_df + t_wob) / 3.5, 0.0, 1.0)
    t_hi_w = np.clip(1.0 - (tree_hi + t_wob) / 14.0, 0.0, 1.0)
    t_sh_w = np.clip(1.0 - (tree_sh + t_wob) / 16.0, 0.0, 1.0)
    t_deep = np.array([50.0, 88.0, 62.0], dtype=np.float32)
    t_mid = np.array([82.0, 130.0, 72.0], dtype=np.float32)
    t_sun = np.array([154.0, 190.0, 92.0], dtype=np.float32)
    t_col = t_mid[None, None, :] * (1 - t_sh_w[..., None] * 0.55) + t_deep[None, None, :] * (t_sh_w[..., None] * 0.55)
    t_col = t_col * (1 - t_hi_w[..., None] * 0.74) + t_sun[None, None, :] * (t_hi_w[..., None] * 0.74)
    t_col += (cloud_fine[..., None] * 10.0) + grain[..., None] * 20.0
    cur = cur * (1 - t_alpha[..., None] * 0.95) + np.clip(t_col, 0, 255) * (t_alpha[..., None] * 0.95)
    img = Image.fromarray(np.clip(cur, 0, 255).astype(np.uint8), "RGB")

    # 5. Midground ridge + Foreground rolling Ghibli emerald watercolor meadow (EXACT curves!)
    cur = np.array(img, dtype=np.float32)
    hill_noise = make_wobble_noise(w, h, scale=30, seed=55)
    hill_shadow_mask = np.zeros((h, w), dtype=np.float32)
    y_hill_min = h
    for curve_name, c_top, c_bot in [
        ("mid_ridge", np.array([122.0, 170.0, 86.0]), np.array([76.0, 128.0, 68.0])),
        ("main_crest", np.array([108.0, 166.0, 74.0]), np.array([56.0, 108.0, 56.0])),
    ]:
        pts = spec["landmarks"]["hill_curves"][curve_name]
        xs = np.array([p[0] for p in pts], dtype=np.float32)
        ys = np.array([p[1] for p in pts], dtype=np.float32)
        y_line = np.interp(np.arange(w, dtype=np.float32), xs, ys)
        y_hill_min = min(y_hill_min, int(np.floor(y_line.min())) - 4)
        mask = np.clip((yy - y_line[None, :]) / 3.0, 0.0, 1.0)
        hill_shadow_mask = np.maximum(hill_shadow_mask, mask)
        depth_t = np.clip((yy - y_line[None, :]) / 360.0, 0.0, 1.0)
        col = c_top[None, None, :] * (1 - depth_t[..., None]) + c_bot[None, None, :] * depth_t[..., None]
        # Warm dappled sunlight patches + painterly diagonal grass brush strokes
        sun_patch = np.clip(hill_noise * 0.8 + 0.3, 0, 1) * (1 - depth_t * 0.5)
        col += sun_patch[..., None] * np.array([28.0, 34.0, 8.0], dtype=np.float32)
        hatch = np.sin((xx * 0.35 + yy * 0.14) + hill_noise * 6.0) * 6.0
        col += hatch[..., None] + grain[..., None] * 24.0
        ridge_hi = np.exp(-((yy - y_line[None, :] - 4.0) / 8.0) ** 2) * 24.0
        col += ridge_hi[..., None] * np.array([0.95, 1.0, 0.42], dtype=np.float32)
        cur = cur * (1 - mask[..., None]) + np.clip(col, 0, 255) * mask[..., None]

    # Softly taper drifting cloud shadow mask near Seam 1 (x=445..480) so Seam 1 stays 100% locked!
    seam_fade = np.clip((476.0 - xx) / 48.0, 0.0, 1.0)
    hill_shadow_mask *= seam_fade
    y_hill_min = max(0, y_hill_min)

    img = Image.fromarray(np.clip(cur, 0, 255).astype(np.uint8), "RGB")

    # 6. Winding sandy watercolor footpath (EXACT spec["landmarks"]["dirt_path"]!)
    path_pts = spec["landmarks"]["dirt_path"]
    path_center_by_y = {}
    if len(path_pts) >= 2:
        p_ys = np.array([p["sy"] for p in path_pts], dtype=np.float32)
        p_xs = np.array([p["sx"] for p in path_pts], dtype=np.float32)
        p_ws = np.array([max(10.0, p["ppu"] * 1.05) for p in path_pts], dtype=np.float32)
        order = np.argsort(p_ys)
        p_ys, p_xs, p_ws = p_ys[order], p_xs[order], p_ws[order]
        y_min_p, y_max_p = float(p_ys[0]), float(p_ys[-1])
        cur = np.array(img, dtype=np.float32)
        y_grid = np.arange(h, dtype=np.float32)
        px_col = np.interp(y_grid, p_ys, p_xs)
        pw_col = np.interp(y_grid, p_ys, p_ws) * 0.5
        for yi in range(h):
            if y_min_p <= yi <= y_max_p:
                path_center_by_y[yi] = (float(px_col[yi]), float(pw_col[yi]))
        dist_p = np.abs(xx - px_col[:, None]) - (pw_col[:, None] + cloud_fine * 3.5)
        y_mask = ((yy >= y_min_p) & (yy <= y_max_p)).astype(np.float32)
        p_alpha = np.clip(1.0 - dist_p / 5.0, 0.0, 1.0) * y_mask
        center_hi = np.clip(1.0 - np.abs(xx - px_col[:, None]) / np.maximum(pw_col[:, None], 1.0), 0.0, 1.0)
        pebble = (cloud_fine * 8.0) * (1.0 - center_hi * 0.5)
        p_col = np.stack([
            204.0 + 38.0 * center_hi + pebble + grain * 22.0,
            184.0 + 38.0 * center_hi + pebble * 0.9 + grain * 20.0,
            142.0 + 36.0 * center_hi + pebble * 0.7 + grain * 18.0,
        ], axis=-1)
        cur = cur * (1 - p_alpha[..., None] * 0.92) + np.clip(p_col, 0, 255) * (p_alpha[..., None] * 0.92)
        img = Image.fromarray(np.clip(cur, 0, 255).astype(np.uint8), "RGB")

    # 7. Pre-render 3x supersampled Ghibli Cottage, Windmill Tower, Fence & Trail Signpost!
    landmarks_plate, chimney_flue_xy, fence_base_pts = build_ghibli_landmarks_plate(spec, path_center_by_y)

    # 8. Pre-sample meadow grass tufts, multi-petal wildflowers, and drifting dandelion seeds / petals
    pts_main = spec["landmarks"]["hill_curves"]["main_crest"]
    xs_m = np.array([p[0] for p in pts_main], dtype=np.float32)
    ys_m = np.array([p[1] for p in pts_main], dtype=np.float32)

    tufts = []
    for _ in range(360):
        gx = float(rng.uniform(-10, w + 10))
        y_top = float(np.interp(gx, xs_m, ys_m))
        gy = float(rng.uniform(y_top + 6, h + 18))
        yi = int(max(0, min(h - 1, gy)))
        if yi in path_center_by_y:
            pcx, pcw = path_center_by_y[yi]
            if abs(gx - pcx) < pcw * 0.92:
                continue
        depth_fac = (gy - y_top) / max(1.0, (h - y_top))
        height = 20.0 + 58.0 * depth_fac + float(rng.uniform(-5, 12))
        col_g = (
            int(64 + 56 * (1 - depth_fac) + rng.integers(-12, 14)),
            int(122 + 54 * (1 - depth_fac) + rng.integers(-12, 16)),
            int(50 + 24 * (1 - depth_fac) + rng.integers(-8, 10)),
            int(178 + 65 * depth_fac),
        )
        phase = float(rng.uniform(0, 6.28))
        lean = float(rng.uniform(-0.32, 0.32))
        tufts.append((gx, gy, height, col_g, phase, lean, depth_fac))

    # Add cozy grass tufts tucked right around fence post, signpost, cottage & windmill bases!
    for fbx, fby, fsc in fence_base_pts:
        for _ in range(6):
            gx = fbx + float(rng.uniform(-9.0, 9.0)) * fsc
            gy = fby + float(rng.uniform(1.0, 8.0)) * fsc
            gh = float(rng.uniform(14.0, 26.0)) * fsc
            col_g = (int(rng.integers(72, 108)), int(rng.integers(134, 174)), int(rng.integers(52, 74)), 228)
            tufts.append((gx, gy, gh, col_g, float(rng.uniform(0, 6.28)), float(rng.uniform(-0.38, 0.38)), 0.55))
    # Subtle soft mid-ridge grass tufts nestling the cottage & windmill bases into the meadow
    for b_x0, b_x1, b_y in [(82.0, 162.0, 855.0), (240.0, 304.0, 847.0)]:
        for _ in range(12):
            gx = float(rng.uniform(b_x0, b_x1))
            gy = b_y + float(rng.uniform(-1.5, 4.5))
            gh = float(rng.uniform(8.0, 15.0))
            col_g = (int(rng.integers(82, 118)), int(rng.integers(138, 176)), int(rng.integers(58, 78)), 195)
            tufts.append((gx, gy, gh, col_g, float(rng.uniform(0, 6.28)), float(rng.uniform(-0.35, 0.35)), 0.22))
    tufts.sort(key=lambda t: t[1])

    flowers = []
    flower_palette = [
        (255, 252, 238),  # creamy daisy white
        (255, 224, 96),   # sunlit buttercup
        (255, 194, 212),  # sakura pastel pink
        (228, 242, 255),  # sky forget-me-not
    ]
    for _ in range(125):
        fx = float(rng.uniform(6, w - 6))
        y_top = float(np.interp(fx, xs_m, ys_m))
        fy = float(rng.uniform(y_top + 14, h - 10))
        yi = int(max(0, min(h - 1, fy)))
        if yi in path_center_by_y:
            pcx, pcw = path_center_by_y[yi]
            if abs(fx - pcx) < pcw * 1.05:
                continue
        depth_fac = (fy - y_top) / max(1.0, (h - y_top))
        r = 2.6 + 4.8 * depth_fac
        fc = flower_palette[int(rng.integers(0, len(flower_palette)))]
        phase = float(rng.uniform(0, 6.28))
        flowers.append((fx, fy, r, fc, phase))

    # Pre-sample drifting white dandelion seeds & pastel flower petals!
    floaters = []
    petal_cols = [(255, 248, 238), (255, 206, 220), (255, 234, 146), (242, 248, 255)]
    for i in range(28):
        kind = "dandelion" if i < 15 else "petal"
        x0 = float(rng.uniform(0, STRIP_W))
        y0 = float(rng.uniform(625, 1035)) if kind == "dandelion" else float(rng.uniform(700, 1050))
        vx = float(rng.uniform(16.0, 32.0))
        vy = float(rng.uniform(-9.0, -2.5))
        amp = float(rng.uniform(8.0, 20.0))
        freq = float(rng.uniform(1.1, 2.2))
        ph = float(rng.uniform(0, 6.28))
        sc_f = float(rng.uniform(0.62, 1.04)) if kind == "dandelion" else float(rng.uniform(0.72, 1.18))
        pcol = petal_cols[i % len(petal_cols)]
        floaters.append((kind, x0, y0, vx, vy, amp, freq, ph, sc_f, pcol))

    bg_arr = np.array(img, dtype=np.float32)
    shadow_slice_mask = hill_shadow_mask[y_hill_min:h, :]
    return bg_arr, y_hill_min, shadow_slice_mask, landmarks_plate, chimney_flue_xy, tufts, flowers, floaters


# ---------------------------------------------------------------------------
# Animated World Details (Cloud Shadows, Chimney Smoke, Windmill Sails, 5 Swallows, Dandelions)
# ---------------------------------------------------------------------------

def apply_drifting_cloud_shadows(bg_arr, y_min, shadow_mask, t):
    """Apply gentle drifting dappled cloud shadows moving smoothly across the rolling hills."""
    out = bg_arr.copy()
    sub = out[y_min:, :, :]
    sh, sw = shadow_mask.shape
    yy = np.arange(sh, dtype=np.float32)[:, None]
    xx = np.arange(sw, dtype=np.float32)[None, :]
    # Multi-scale drifting organic cloud shadow lobes gliding slowly rightward in the breeze
    drift_x = xx - t * 24.0
    drift_y = yy - t * 3.5
    w1 = np.sin(drift_x * 0.014 + drift_y * 0.010 + 0.6) * np.cos(drift_x * 0.008 - drift_y * 0.015 + 1.2)
    w2 = np.sin(drift_x * 0.022 - drift_y * 0.018 + 2.4) * 0.55
    lobe = np.clip((w1 + w2 - 0.12) * 1.15, 0.0, 1.0)
    # Soft cool emerald-teal shadow tint (subtle & atmospheric, never muddy!)
    s_amt = (lobe * shadow_mask * 0.21)[..., None]
    tint = np.array([0.74, 0.84, 0.90], dtype=np.float32)[None, None, :]
    out[y_min:, :, :] = sub * (1.0 - s_amt) + (sub * tint) * s_amt
    return out


def draw_chimney_smoke(draw, flue_xy, t):
    """Animated gently curling cream watercolor chimney smoke rising from the hillside cottage."""
    fx, fy = flue_xy
    n_puffs = 12
    for i in range(n_puffs):
        u = (t * 0.28 + i / float(n_puffs)) % 1.0
        # Gentle S-curve rise drifting slightly rightward with the summer breeze
        px = fx + u * 44.0 + math.sin(u * 7.2 - t * 2.1 + i * 0.3) * (4.0 + 13.0 * u)
        py = fy - 4.0 - u * 102.0 - math.sin(u * 3.1) * 4.0
        r = 3.6 + u * 16.5
        # Smooth fade-in at chimney mouth & gentle dissipation aloft
        env = math.sin(min(1.0, u * 5.0) * math.pi * 0.5) * ((1.0 - u) ** 1.35)
        a_main = int(env * 168)
        a_hi = int(env * 135)
        if a_main < 4:
            continue
        # Cool soft pearl-lavender underside puff
        draw.ellipse([px - r * 1.08, py - r * 0.78, px + r * 0.96, py + r * 0.90],
                     fill=(230, 226, 232, int(a_main * 0.78)))
        # Warm cream-ivory sunlit top puff
        draw.ellipse([px - r * 0.88 + r * 0.14, py - r * 0.88 - r * 0.10,
                      px + r * 0.92 + r * 0.14, py + r * 0.74 - r * 0.10],
                     fill=(255, 250, 240, a_hi))


def draw_windmill_sails(img, spec, t):
    """4 rotating 3x-supersampled hand-painted cream canvas lattice sails on the Panel 1 windmill."""
    wm = spec["landmarks"]["windmill"]
    wx, wy, ppu = wm["sx"], wm["sy"], wm["ppu"]
    s = ppu / 38.0
    th = 68.0 * s
    hub_x, hub_y = wx, wy - th + 8.0 * s
    base_ang = t * 0.85 + 0.4
    sail_len = 56.0 * s

    SS = 3
    half_box = int(math.ceil(sail_len + 26.0 * s))
    box_w = half_box * 2
    patch = Image.new("RGBA", (box_w * SS, box_w * SS), (0, 0, 0, 0))
    pd = ImageDraw.Draw(patch, "RGBA")
    cx_p = half_box * SS
    cy_p = half_box * SS

    for k in range(4):
        a = base_ang + k * (math.pi * 0.5)
        ca, sa = math.cos(a), math.sin(a)
        nx, ny = -sa, ca
        ex, ey = cx_p + ca * sail_len * SS, cy_p + sa * sail_len * SS
        p1 = (cx_p + (ca * 11 + nx * 2) * s * SS, cy_p + (sa * 11 + ny * 2) * s * SS)
        p2 = (cx_p + (ca * sail_len + nx * 2 * s) * SS, cy_p + (sa * sail_len + ny * 2 * s) * SS)
        p3 = (cx_p + (ca * sail_len + nx * 13.5 * s) * SS, cy_p + (sa * sail_len + ny * 13.5 * s) * SS)
        p4 = (cx_p + (ca * 11 + nx * 12.2) * s * SS, cy_p + (sa * 11 + ny * 12.2) * s * SS)
        pd.polygon([p1, p2, p3, p4], fill=(248, 240, 222, 228))
        pd.line([p1, p2, p3, p4, p1], fill=(122, 92, 66, 205), width=max(2, int(1.3 * SS)), joint="curve")
        for r_frac in (0.34, 0.54, 0.74, 0.88):
            dist = sail_len * r_frac
            c0 = (cx_p + (ca * dist + nx * 2 * s) * SS, cy_p + (sa * dist + ny * 2 * s) * SS)
            c1 = (cx_p + (ca * dist + nx * 13.0 * s) * SS, cy_p + (sa * dist + ny * 13.0 * s) * SS)
            pd.line([c0, c1], fill=(128, 96, 70, 185), width=max(1, int(1.0 * SS)))
        m0 = (cx_p + (ca * 11 + nx * 7.2) * s * SS, cy_p + (sa * 11 + ny * 7.2) * s * SS)
        m1 = (cx_p + (ca * sail_len + nx * 7.8 * s) * SS, cy_p + (sa * sail_len + ny * 7.8 * s) * SS)
        pd.line([m0, m1], fill=(138, 106, 78, 165), width=max(1, int(0.9 * SS)))
        pd.line([cx_p, cy_p, ex, ey], fill=(108, 76, 52, 242), width=max(3, int(3.1 * s * SS)))

    hr = 5.4 * s * SS
    pd.ellipse([cx_p - hr, cy_p - hr, cx_p + hr, cy_p + hr],
               fill=(118, 78, 52, 255), outline=(74, 48, 32, 238), width=max(2, int(1.5 * SS)))
    hr2 = 2.0 * s * SS
    pd.ellipse([cx_p - hr2, cy_p - hr2 * 1.1, cx_p + hr2 * 0.9, cy_p + hr2 * 0.8], fill=(224, 184, 118, 220))

    small = patch.resize((box_w, box_w), Image.LANCZOS)
    img.paste(small, (int(round(hub_x - half_box)), int(round(hub_y - half_box))), small)


def draw_swallows(draw, t):
    """Lively flock of 5 graceful hand-painted Miyazaki curved swallows soaring across the sky."""
    # Kept cleanly in y=132..282 so they never clash with the top `Python` header (y=32..103)!
    swallows = [
        (58 + (t * 17.5) % 540, 158 + math.sin(t * 1.5 + 0.2) * 14, 1.12, 0.0, 0.08),
        (118 + (t * 16.0) % 540, 206 + math.cos(t * 1.3 + 0.9) * 12, 0.94, 1.3, -0.05),
        (178 + (t * 14.5) % 540, 144 + math.sin(t * 1.7 + 2.0) * 10, 0.80, 2.5, 0.04),
        (334 + (t * 12.8) % 540, 174 + math.sin(t * 1.4 + 3.4) * 12, 0.86, 3.8, -0.07),
        (396 + (t * 11.2) % 540, 232 + math.cos(t * 1.6 + 4.7) * 11, 0.68, 5.1, 0.06),
    ]
    ink_sw = (38, 46, 68, 222)
    belly_sw = (246, 238, 222, 205)
    for bx, by, sc, ph, tilt in swallows:
        if bx > STRIP_W + 30:
            continue
        # Graceful wingbeat with brief airy gliding pauses
        raw_wave = math.sin(t * 6.4 + ph)
        flap = (raw_wave * 0.72 + math.sin(t * 3.2 + ph) * 0.28) * 9.5 * sc
        ca, sa = math.cos(tilt), math.sin(tilt)

        def R(lx, ly):
            return (bx + lx * ca - ly * sa, by + lx * sa + ly * ca)

        # Swept crescent left & right swallow wings via smooth cubic Beziers!
        l_wing = cubic_bezier(R(0, 0), R(-6.5 * sc, -8.5 * sc + flap * 0.25),
                              R(-14.5 * sc, -7.0 * sc + flap * 0.75), R(-22.0 * sc, 1.5 * sc + flap), steps=10)
        r_wing = cubic_bezier(R(0, 0), R(6.5 * sc, -8.5 * sc + flap * 0.25),
                              R(14.5 * sc, -7.0 * sc + flap * 0.75), R(22.0 * sc, 1.5 * sc + flap), steps=10)
        draw_tapered_curve(draw, l_wing, 3.6 * sc, 2.8 * sc, 0.8 * sc, ink_sw)
        draw_tapered_curve(draw, r_wing, 3.6 * sc, 2.8 * sc, 0.8 * sc, ink_sw)
        # Sleek swallow torso + tiny pale cream belly + signature forked tail!
        body = [R(-3.2 * sc, -1.2 * sc), R(4.8 * sc, -0.6 * sc), R(6.5 * sc, 0.8 * sc),
                R(2.2 * sc, 2.6 * sc), R(-4.2 * sc, 1.8 * sc)]
        draw.polygon(body, fill=ink_sw)
        draw.line([R(-0.5 * sc, 1.6 * sc), R(3.2 * sc, 1.5 * sc)], fill=belly_sw, width=max(1, int(1.6 * sc)))
        # Forked swallow tail V
        draw.line([R(-3.2 * sc, 1.0 * sc), R(-10.5 * sc, 4.8 * sc)], fill=ink_sw, width=max(1, int(1.5 * sc)))
        draw.line([R(-3.2 * sc, 1.4 * sc), R(-9.6 * sc, 7.6 * sc)], fill=ink_sw, width=max(1, int(1.4 * sc)))


def draw_dandelions_and_petals(draw, floaters, t):
    """Drifting white dandelion fluff seeds and pastel flower petals floating in the summer breeze."""
    for kind, x0, y0, vx, vy, amp, freq, ph, sc_f, pcol in floaters:
        px = (x0 + t * vx) % (STRIP_W + 40) - 20
        py = y0 + math.sin(t * freq + ph) * amp + ((t * vy) % 160.0) * 0.35
        if px < -12 or px > STRIP_W + 12 or py < 480 or py > H + 12:
            continue
        if kind == "dandelion":
            # Soft airy gossamer fluff glow
            r_glow = 4.6 * sc_f
            draw.ellipse([px - r_glow, py - r_glow, px + r_glow, py + r_glow], fill=(255, 254, 246, 52))
            tilt = math.sin(t * 2.1 + ph) * 0.35
            sx_b = px + math.sin(tilt) * 5.2 * sc_f
            sy_b = py + math.cos(tilt) * 5.2 * sc_f
            draw.line([(px, py), (sx_b, sy_b)], fill=(238, 232, 214, 155), width=1)
            draw.ellipse([sx_b - 1.1 * sc_f, sy_b - 1.1 * sc_f, sx_b + 1.1 * sc_f, sy_b + 1.1 * sc_f],
                         fill=(178, 146, 102, 185))
            for k in range(6):
                ang = -math.pi * 0.90 + k * (math.pi * 0.80 / 5.0) + tilt * 0.6
                ex = px + math.cos(ang) * 4.4 * sc_f
                ey = py + math.sin(ang) * 3.8 * sc_f
                draw.line([(px, py), (ex, ey)], fill=(255, 255, 250, 178), width=1)
            draw.ellipse([px - 1.2 * sc_f, py - 1.2 * sc_f, px + 1.2 * sc_f, py + 1.2 * sc_f],
                         fill=(255, 255, 252, 210))
        else:
            # Fluttering pastel wildflower petal tumbling lazily in the breeze
            rot = t * 2.4 + ph
            ca, sa = math.cos(rot), math.sin(rot)
            rx, ry = 4.2 * sc_f, 2.3 * sc_f
            pts = [
                (px + (-rx) * ca, py + (-rx) * sa),
                (px + (-0.1 * rx) * ca - (-ry) * sa, py + (-0.1 * rx) * sa + (-ry) * ca),
                (px + (rx) * ca, py + (rx) * sa),
                (px + (-0.1 * rx) * ca - (ry) * sa, py + (-0.1 * rx) * sa + (ry) * ca),
            ]
            draw.polygon(pts, fill=(*pcol, 215))


# ---------------------------------------------------------------------------
# Award-Winning 3x-Supersampled Watercolor Hakimi (Gemini Star-Cat) & Biplane
# ---------------------------------------------------------------------------

def draw_hakimi_biplane_watercolor(scale_2d, t, prop_angle, is_return_pass=False):
    """
    Draw a lush 3x-supersampled hand-painted Miyazaki gouache illustration of Hakimi (Gemini star-cat)
    matching official Q版 星猫.jpg piloting her vintage crimson red biplane (facing RIGHT +X in local coords;
    caller flips/rotates to match exact 3D pose!).
    Centered EXACTLY at (cw * 0.50, ch * 0.50) so fuselage (0, 0) locks 0-pixel to spec["frames"]
    and Seam 1 (x = 480) with Panel 2!
    """
    SS = 3
    # Even dimensions that are exact multiples of SS so downsampled center is exact (0, 0)!
    cw = max(120, int(round(390 * scale_2d / 2.0)) * 2 * SS)
    ch = max(120, int(round(340 * scale_2d / 2.0)) * 2 * SS)
    sprite = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(sprite, "RGBA")

    cx, cy = cw * 0.50, ch * 0.50
    s = scale_2d * SS

    def P(x, y):
        return (cx + x * s, cy + y * s)

    def poly(pts, fill, outline=None, ow=2.0):
        p2 = [P(x, y) for x, y in pts]
        d.polygon(p2, fill=fill)
        if outline:
            d.line(p2 + [p2[0]], fill=outline, width=max(1, int(round(ow * s))), joint="curve")

    def ell(x0, y0, x1, y1, fill, outline=None, ow=1.8):
        bx = [cx + x0 * s, cy + y0 * s, cx + x1 * s, cy + y1 * s]
        d.ellipse(bx, fill=fill, outline=outline, width=max(1, int(round(ow * s))) if outline else 0)

    def line(pts, fill, w=2.0):
        d.line([P(x, y) for x, y in pts], fill=fill, width=max(1, int(round(w * s))), joint="curve")

    def gpoly(pts, stops, angle_deg=90.0, alpha_scale=1.0, outline=None, ow=2.0, hi_pts=None, hi_col=None):
        p2 = [P(x, y) for x, y in pts]
        hi2 = [P(x, y) for x, y in hi_pts] if hi_pts else None
        composite_gradient_polygon(
            sprite, p2, stops, angle_deg=angle_deg, alpha_scale=alpha_scale,
            outline=outline, outline_w=ow * s if outline else 0,
            inner_highlight_pts=hi2, inner_highlight_col=hi_col,
        )

    ink = (66, 40, 50, 232)          # Soft warm plum-sepia picture-book ink
    hair_ink = (68, 52, 92, 232)     # Soft periwinkle-plum anime hair ink
    red_main = (198, 42, 48, 255)
    red_hi = (236, 86, 72, 255)
    red_warm = (248, 126, 98, 210)
    red_dark = (128, 20, 32, 255)
    cream = (246, 234, 208, 255)
    brass = (224, 174, 68, 255)
    brass_dk = (132, 86, 28, 240)

    # Hair gradient palette matching official 星猫.jpg!
    # Airy periwinkle-blue (#7485d8 / #8b9ae8) -> lavender (#b294e2) -> pastel orchid-pink (#d995dd -> #f2a8d8)
    HAIR_GRAD = [
        (0.00, (116, 133, 216)),  # #7485d8
        (0.32, (139, 154, 232)),  # #8b9ae8
        (0.62, (186, 148, 224)),  # soft lavender transition
        (0.84, (217, 149, 221)),  # #d995dd orchid-pink
        (1.00, (242, 168, 216)),  # #f2a8d8 pastel pink curl tips
    ]
    HAIR_GRAD_DEEP = [
        (0.00, (98, 114, 198)),
        (0.45, (140, 128, 210)),
        (0.80, (198, 132, 208)),
        (1.00, (232, 152, 206)),
    ]

    # ------------------------------------------------------------------
    # 1. SPARKLING FLOATING GOLDEN NANO BANANA WITH STAR RING!
    # ------------------------------------------------------------------
    ban_bob = math.sin(t * 4.2) * 5.2
    bx, by = -114.0, -25.0 + ban_bob
    # Soft warm golden watercolor aura
    ell(bx - 22, by - 22, bx + 22, by + 22, (255, 240, 158, 52))
    ell(bx - 15, by - 15, bx + 15, by + 15, (255, 244, 186, 78))
    # Tilted luminous golden star ring orbiting the Nano Banana!
    ring_pts = []
    ring_tilt = -0.34 + math.sin(t * 2.4) * 0.08
    ct, st = math.cos(ring_tilt), math.sin(ring_tilt)
    for k in range(37):
        ang = (k / 36.0) * math.tau
        rx, ry = math.cos(ang) * 20.5, math.sin(ang) * 7.8
        ring_pts.append((bx + rx * ct - ry * st, by + rx * st + ry * ct))
    # Back half of ring behind banana
    line(ring_pts[18:], (255, 224, 108, 175), w=1.5)
    # Plump curved golden banana body (smooth Bezier crescent!)
    ban_outer = cubic_bezier((bx - 8.5, by + 11.5), (bx + 4.5, by + 11.0),
                             (bx + 12.5, by - 1.5), (bx + 4.5, by - 13.0), steps=12)
    ban_inner = cubic_bezier((bx + 1.5, by - 11.8), (bx + 4.8, by - 2.2),
                             (bx - 0.5, by + 5.8), (bx - 10.0, by + 8.5), steps=12)
    gpoly(ban_outer + ban_inner, [
        (0.0, (255, 236, 106)),
        (0.55, (252, 206, 56)),
        (1.0, (226, 154, 28)),
    ], angle_deg=120.0, outline=(142, 92, 20, 232), ow=1.5)
    # Sunlit creamy highlight ridge & dark stem nub
    ban_hi = cubic_bezier((bx - 6.0, by + 9.2), (bx + 3.2, by + 7.8),
                          (bx + 8.5, by - 1.5), (bx + 3.4, by - 10.2), steps=10)
    line(ban_hi, (255, 252, 202, 220), w=1.7)
    poly([(bx + 2.2, by - 12.2), (bx + 5.2, by - 14.8), (bx + 6.8, by - 13.4), (bx + 4.2, by - 11.2)],
         fill=(128, 82, 34, 245), outline=(82, 52, 20, 230), ow=0.9)
    ell(bx - 10.5, by + 8.2, bx - 7.8, by + 11.0, (118, 76, 34, 240))
    # Front half of star ring + 3 twinkling orbiting 4-point star sparkles!
    line(ring_pts[:19], (255, 236, 144, 225), w=1.8)
    for k, (phase_o, sz_o) in enumerate([(0.2, 4.8), (2.3, 3.6), (4.4, 4.2)]):
        oa = t * 2.6 + phase_o
        ox_l, oy_l = math.cos(oa) * 20.5, math.sin(oa) * 7.8
        sx_o = bx + ox_l * ct - oy_l * st
        sy_o = by + ox_l * st + oy_l * ct
        tw = 0.72 + 0.28 * math.sin(t * 9.0 + k * 2.1)
        draw_four_point_star(d, cx + sx_o * s, cy + sy_o * s, sz_o * tw * s, sz_o * 0.34 * tw * s,
                             fill=(255, 252, 220, 245), outline=(238, 178, 44, 220), ow=max(1, int(0.9 * s)))

    # ------------------------------------------------------------------
    # 2. FAR-SIDE LANDING GEAR STRUTS & VINTAGE WIRE-SPOKED WHEEL
    # ------------------------------------------------------------------
    line([(20, 15), (30, 44)], (84, 54, 40, 240), w=3.6)
    line([(46, 15), (30, 44)], (84, 54, 40, 240), w=3.6)
    line([(21, 16), (30.5, 43)], (146, 102, 64, 165), w=1.2)
    ell(17, 33, 43, 57, (50, 42, 46, 252), outline=ink, ow=2.0)
    ell(23.5, 39.5, 36.5, 50.5, (232, 214, 178, 255), outline=(124, 96, 68, 215), ow=1.2)
    ell(28, 43, 32, 47, brass, outline=brass_dk, ow=1.0)

    # ------------------------------------------------------------------
    # 3. TAIL FIN, RUDDER TRIM & TAIL WHEEL
    # ------------------------------------------------------------------
    gpoly([(-84, -3), (-98, -32), (-76, -34), (-62, -6)], [
        (0.0, (236, 86, 72)), (0.55, (198, 42, 48)), (1.0, (148, 24, 34))
    ], angle_deg=110.0, outline=ink, ow=2.1)
    # Vintage cream rudder trim band + tail wheel
    line([(-86, -24), (-74, -25)], (248, 236, 206, 225), w=3.2)
    line([(-78, -33), (-72, -6)], (128, 22, 32, 165), w=1.3)
    ell(-84, 6, -74, 16, (54, 44, 48, 248), outline=ink, ow=1.2)

    # ------------------------------------------------------------------
    # 4. BIG FLUFFY PERIWINKLE CAT TAIL + BILLOWING CRIMSON SCARF (behind cockpit!)
    # ------------------------------------------------------------------
    # Big prominent fluffy periwinkle cat tail (from 星猫.jpg!) arching proudly ABOVE the scarf & hair!
    tail_wag = math.sin(t * 7.8) * 5.2
    tail_top = cubic_bezier((-20, -22), (-36, -42 + tail_wag * 0.35),
                            (-56, -64 + tail_wag * 0.8), (-74, -52 + tail_wag), steps=14)
    # Fluffy soft-tufted cat tail curl at the tip!
    tip_x, tip_y = -74.0, -52.0 + tail_wag
    tail_tip = (
        cubic_bezier((tip_x, tip_y), (tip_x - 6.0, tip_y + 3.5),
                     (tip_x - 7.0, tip_y + 11.5), (tip_x - 1.5, tip_y + 15.5), steps=8) +
        [(tip_x - 4.0, tip_y + 12.2), (tip_x + 0.8, tip_y + 15.8), (tip_x + 5.2, tip_y + 14.5)]
    )
    tail_bot = cubic_bezier((tip_x + 5.2, tip_y + 14.5), (-55, -45 + tail_wag * 0.72),
                            (-42, -31 + tail_wag * 0.35), (-22, -14), steps=14)
    tail_poly = tail_top + tail_tip + tail_bot
    gpoly(tail_poly, [
        (0.0, (152, 166, 240)),   # sunlit fluffy periwinkle top
        (0.52, (116, 133, 216)),  # #7485d8 core
        (1.0, (86, 98, 178)),     # cool indigo underside
    ], angle_deg=118.0, outline=hair_ink, ow=1.75)
    # Soft sunlit fluff highlight ribbon & tiny fur-notch stroke along upper tail curve
    tail_hi = cubic_bezier((-29, -27), (-43, -45 + tail_wag * 0.4),
                           (-56, -57 + tail_wag * 0.78), (-69, -50 + tail_wag * 0.96), steps=10)
    line(tail_hi, (198, 206, 254, 195), w=2.2)

    # Billowing Ghibli crimson pilot scarf trailing smoothly behind Hakimi's neck!
    scarf_top, scarf_bot = [], []
    for k in range(11):
        u = k / 10.0
        sx_sc = -13.0 - u * 78.0
        wy_wave = math.sin(t * 14.0 - u * 5.4) * (6.2 * u + 1.3)
        sy_sc = -23.5 + wy_wave - u * 2.5
        half_w = 5.4 - u * 1.3
        scarf_top.append((sx_sc, sy_sc - half_w))
        scarf_bot.append((sx_sc, sy_sc + half_w))
    gpoly(scarf_top + scarf_bot[::-1], [
        (0.0, (242, 68, 60)),
        (0.55, (216, 34, 42)),
        (1.0, (154, 18, 28)),
    ], angle_deg=90.0, outline=(116, 18, 24, 228), ow=1.55)
    line([(x, y + 2.1) for x, y in scarf_top[1:-1]], (255, 132, 108, 195), w=1.9)
    # Cute trailing scarf fringe tassels
    end_x, end_y = scarf_top[-1][0], (scarf_top[-1][1] + scarf_bot[-1][1]) * 0.5
    for dy_f in (-2.8, 0.0, 2.8):
        line([(end_x, end_y + dy_f), (end_x - 6.0, end_y + dy_f + math.sin(t * 18.0 + dy_f) * 1.8)],
             (216, 44, 48, 220), w=1.35)

    # ------------------------------------------------------------------
    # 5. MAIN CURVED VINTAGE CRIMSON FUSELAGE + CREAM COWL + BRASS RIVETS
    # ------------------------------------------------------------------
    fuse_pts = [
        (-86, -4), (-52, -16), (-12, -20), (34, -22), (76, -18),
        (82, -6), (80, 12), (54, 22), (8, 22), (-46, 14), (-84, 6),
    ]
    gpoly(fuse_pts, [
        (0.00, (238, 90, 74)),   # sunlit gouache vermilion top
        (0.38, (202, 44, 48)),   # classic vintage crimson
        (0.78, (152, 24, 34)),   # deep burgundy underside
        (1.00, (112, 18, 28)),   # rich belly shadow
    ], angle_deg=90.0, outline=ink, ow=2.3)
    # Warm sunlit painterly sheen brush-patch on upper fuselage
    poly([(-72, -4), (-34, -14), (20, -17), (64, -14), (62, -7), (16, -8), (-42, -3)], fill=(248, 118, 92, 145))
    # Subtle warm meadow bounce-light strip along lower fuselage belly
    line([(-64, 9), (-16, 16), (36, 18), (64, 14)], (218, 116, 86, 110), w=2.2)
    # Vintage cream racing stripe + thin gold pinstripe along fuselage!
    line([(-72, 0), (-20, 2), (44, 1), (64, -1)], (250, 236, 202, 235), w=4.2)
    line([(-70, -2.5), (-20, -0.5), (44, -1.5), (63, -3.2)], (232, 182, 74, 180), w=1.1)
    # Panel seam line & tiny gleaming brass rivets along fuselage!
    line([(24, -19), (24, 20)], (118, 22, 30, 145), w=1.1)
    for rx_r, ry_r in [(21, -14), (21, -5), (21, 8), (21, 15), (27, -14), (27, -5), (27, 8),
                       (-36, -12), (-36, 8), (-60, -7), (-60, 6)]:
        ell(rx_r - 1.3, ry_r - 1.3, rx_r + 1.3, ry_r + 1.3, brass, outline=brass_dk, ow=0.6)

    # Cream painted nose engine cowl + brass rivets + exhaust manifold pipes
    gpoly([(64, -20), (80, -18), (86, -6), (84, 10), (76, 18), (62, 18)], [
        (0.0, (255, 248, 232)), (0.55, (242, 226, 196)), (1.0, (198, 178, 148))
    ], angle_deg=95.0, outline=ink, ow=2.1)
    # Cowling air vent louvers + gleaming brass cowl rivets
    for vy_l in (-11, -5, 1, 7):
        line([(71, vy_l), (79, vy_l + 0.5)], (134, 108, 86, 185), w=1.4)
    for ry_c in (-16, -9, -1, 7, 14):
        ell(65.0, ry_c - 1.3, 67.6, ry_c + 1.3, brass, outline=brass_dk, ow=0.65)
    # Exhaust pipe stubs with soft bronze sheen
    for ex_p, ey_p in [(50, 2), (40, 4)]:
        ell(ex_p, ey_p, ex_p + 7.5, ey_p + 5.5, (108, 84, 70, 242), outline=ink, ow=1.0)
        ell(ex_p + 1.5, ey_p + 1.0, ex_p + 4.5, ey_p + 3.0, (172, 142, 114, 195))

    # Leather cockpit coaming rim with tiny brass tack rivets
    ell(-29, -26, 14, -12, (106, 60, 38, 255), outline=ink, ow=2.0)
    ell(-24, -24, 10, -16, (66, 36, 26, 255))  # dark cozy cockpit interior
    for rx_l, ry_l in [(-24, -18), (-16, -15), (-6, -14), (4, -15), (10, -18)]:
        ell(rx_l - 1.1, ry_l - 1.1, rx_l + 1.1, ry_l + 1.1, brass, outline=brass_dk, ow=0.5)

    # ------------------------------------------------------------------
    # 6. HAKIMI (GEMINI STAR-CAT) — OFFICIAL Q版 星猫.jpg WATERCOLOR PORTRAIT!
    # ------------------------------------------------------------------
    hx, hy = -6.5, -49.5  # Centered proudly above cockpit rim, aligned across Seam 1!
    hair_w = math.sin(t * 10.5) * 3.4
    hair_w2 = math.sin(t * 10.5 - 1.1) * 4.4

    # 6a. Layered Flowing Wavy S-Curved Hair Ringlets (Periwinkle-Blue -> Pastel Orchid-Pink, exact 星猫.jpg!)
    # Far lower-right wavy curl peeking softly under chin/neck
    back_r = (
        cubic_bezier((hx + 12, hy + 2), (hx + 24, hy + 8), (hx + 23, hy + 19), (hx + 16, hy + 24), steps=10) +
        cubic_bezier((hx + 16, hy + 24), (hx + 9, hy + 23), (hx + 8, hy + 12), (hx + 12, hy + 2), steps=8)
    )
    gpoly(back_r, HAIR_GRAD_DEEP, angle_deg=110.0, outline=hair_ink, ow=1.5)

    # Ringlet 1 (deep lower billowing S-wave with curled-up pastel-pink tip!)
    ring1 = (
        cubic_bezier((hx - 12, hy + 4), (hx - 24, hy + 9 + hair_w * 0.4),
                     (hx - 34, hy + 22 + hair_w2 * 0.7), (hx - 47, hy + 20 + hair_w2 * 0.9), steps=12) +
        cubic_bezier((hx - 47, hy + 20 + hair_w2 * 0.9), (hx - 53, hy + 18 + hair_w2),
                     (hx - 49, hy + 28 + hair_w2 * 0.9), (hx - 37, hy + 29 + hair_w * 0.7), steps=10) +
        cubic_bezier((hx - 37, hy + 29 + hair_w * 0.7), (hx - 25, hy + 30 + hair_w * 0.4),
                     (hx - 17, hy + 25), (hx - 10, hy + 20), steps=10)
    )
    gpoly(ring1, HAIR_GRAD_DEEP, angle_deg=135.0, outline=hair_ink, ow=1.55)

    # Ringlet 2 (voluminous mid-back wavy S-curl with soft spiral orchid-pink tip!)
    ring2 = (
        cubic_bezier((hx - 16, hy - 12), (hx - 28, hy - 10 + hair_w * 0.3),
                     (hx - 33, hy + 2 + hair_w * 0.6), (hx - 44, hy + 6 + hair_w2 * 0.8), steps=12) +
        cubic_bezier((hx - 44, hy + 6 + hair_w2 * 0.8), (hx - 52, hy + 9 + hair_w2),
                     (hx - 48, hy + 18 + hair_w2 * 0.9), (hx - 38, hy + 18 + hair_w * 0.7), steps=10) +
        cubic_bezier((hx - 38, hy + 18 + hair_w * 0.7), (hx - 28, hy + 18 + hair_w * 0.4),
                     (hx - 23, hy + 24 + hair_w * 0.2), (hx - 15, hy + 19), steps=10) +
        [(hx - 14, hy - 4)]
    )
    gpoly(ring2, HAIR_GRAD, angle_deg=132.0, outline=hair_ink, ow=1.65)
    # Soft glossy curl accent waves inside Ringlet 2
    line(cubic_bezier((hx - 22, hy - 3), (hx - 30, hy + 1 + hair_w * 0.45),
                      (hx - 36, hy + 10 + hair_w2 * 0.7), (hx - 44, hy + 11 + hair_w2 * 0.85), steps=10),
         (214, 190, 250, 175), w=1.35)

    # Ringlet 3 (upper bouncy wavy side-curl flowing gently below the cat tail!)
    ring3 = (
        cubic_bezier((hx - 18, hy - 13), (hx - 29, hy - 17 + hair_w * 0.3),
                     (hx - 37, hy - 12 + hair_w * 0.6), (hx - 43, hy - 5 + hair_w2 * 0.75), steps=10) +
        cubic_bezier((hx - 43, hy - 5 + hair_w2 * 0.75), (hx - 46, hy + 1 + hair_w2 * 0.7),
                     (hx - 36, hy + 3 + hair_w * 0.5), (hx - 29, hy - 1 + hair_w * 0.3), steps=10) +
        cubic_bezier((hx - 29, hy - 1 + hair_w * 0.3), (hx - 23, hy - 4), (hx - 19, hy - 5), (hx - 18, hy - 13), steps=6)
    )
    gpoly(ring3, HAIR_GRAD, angle_deg=135.0, outline=hair_ink, ow=1.55)

    # 6b. Navy High-Neck Off-Shoulder Top + Jewel-Like 4-Point Iridescent Chest Star Gem + Puffy White Sleeves!
    # Bare milk-white chibi shoulders & neck cleanly peeking between mock-neck collar and off-shoulder bodice!
    poly([(hx - 13.5, hy + 21.5), (hx + 14.0, hy + 21.5), (hx + 15.0, hy + 29.5), (hx - 14.5, hy + 29.5)],
         fill=(255, 243, 236, 255), outline=ink, ow=1.45)
    # Navy high mock-neck collar
    poly([(hx - 5.2, hy + 19.5), (hx + 6.2, hy + 19.5), (hx + 7.0, hy + 25.0), (hx - 5.8, hy + 25.0)],
         fill=(44, 48, 92, 255), outline=ink, ow=1.4)
    # Off-shoulder navy dress bodice with scalloped bare-shoulder cutouts
    gpoly([
        (hx - 15.5, hy + 27.5), (hx - 9.5, hy + 26.8), (hx - 5.8, hy + 24.4),
        (hx + 7.0, hy + 24.4), (hx + 10.5, hy + 26.8), (hx + 16.0, hy + 27.5),
        (hx + 16.5, hy + 37.5), (hx - 16.5, hy + 37.5),
    ], [(0.0, (66, 74, 130)), (0.5, (46, 52, 98)), (1.0, (34, 38, 76))],
        angle_deg=95.0, outline=ink, ow=1.65)
    # Puffy white left/back sleeve resting softly by cockpit edge
    ell(hx - 19.5, hy + 26.5, hx - 9.8, hy + 36.2, (251, 250, 255, 255), outline=ink, ow=1.5)
    ell(hx - 17.5, hy + 30.5, hx - 10.8, hy + 35.2, (214, 218, 240, 175))
    # Puffy white front/right sleeve (resting on coaming in Pass 1; raised high waving in Pass 2!)
    if not is_return_pass:
        ell(hx + 9.8, hy + 26.5, hx + 20.5, hy + 36.2, (251, 250, 255, 255), outline=ink, ow=1.5)
        ell(hx + 11.2, hy + 30.5, hx + 19.5, hy + 35.2, (214, 218, 240, 170))
        ell(hx + 15.5, hy + 29.2, hx + 21.5, hy + 34.6, (46, 52, 98, 255), outline=ink, ow=1.25)
        ell(hx + 18.5, hy + 28.8, hx + 24.0, hy + 33.6, (255, 242, 234, 255), outline=ink, ow=1.35)
    # Glowing 4-Point Iridescent Chest Star Gem (jewel-crisp on deep navy, subtle aura!)
    gx_s, gy_s = hx + 2.2, hy + 31.2
    ell(gx_s - 5.2, gy_s - 5.2, gx_s + 5.2, gy_s + 5.2, (168, 228, 255, 48))
    star4 = []
    for k in range(8):
        ang = k * math.pi * 0.25
        rr = 5.5 if k % 2 == 0 else 1.7
        star4.append((gx_s + math.cos(ang) * rr, gy_s + math.sin(ang) * rr))
    gpoly(star4, [(0.0, (132, 232, 255)), (0.48, (255, 255, 255)), (1.0, (250, 162, 228))],
          angle_deg=135.0, outline=(86, 92, 168, 225), ow=0.95)

    # 6c. Far Side Hair Bun + Far Cat Ear (with Sakura-Pink Inner Ear & Fluffy White Tufts!)
    ell(hx + 14.5, hy - 16.5, hx + 25.5, hy - 5.5, (116, 132, 214, 255), outline=hair_ink, ow=1.7)
    d.arc([cx + (hx + 17) * s, cy + (hy - 14) * s, cx + (hx + 23.5) * s, cy + (hy - 7.5) * s],
          30, 300, fill=(84, 96, 174, 190), width=max(1, int(1.3 * s)))

    # Far Cat Ear (fluffy periwinkle outer, warm sakura-pink inner, white serrated fur tuft!)
    far_ear_out = (
        cubic_bezier((hx + 4, hy - 22), (hx + 9, hy - 35), (hx + 15, hy - 44), (hx + 19, hy - 45), steps=8) +
        cubic_bezier((hx + 19, hy - 45), (hx + 23, hy - 36), (hx + 24, hy - 26), (hx + 21, hy - 16), steps=8)
    )
    gpoly(far_ear_out, [(0.0, (104, 118, 206)), (1.0, (138, 152, 230))], angle_deg=90.0, outline=hair_ink, ow=2.0)
    far_ear_in = [
        (hx + 7.5, hy - 23.5), (hx + 17.5, hy - 40.5), (hx + 20.5, hy - 20.5),
    ]
    gpoly(far_ear_in, [(0.0, (250, 176, 206)), (1.0, (238, 134, 174))], angle_deg=100.0, outline=(168, 96, 134, 160), ow=0.9)
    # Fluffy white inner ear tuft on far ear!
    poly([
        (hx + 16.5, hy - 31.5), (hx + 12.8, hy - 28.0), (hx + 15.8, hy - 26.8),
        (hx + 12.2, hy - 23.2), (hx + 19.5, hy - 20.0), (hx + 20.2, hy - 27.0),
    ], fill=(255, 253, 255, 248))

    # 6d. Plump Milk-White Chibi Face (3/4 view facing +X)
    face_pts = (
        cubic_bezier((hx - 20, hy - 6), (hx - 21, hy - 22), (hx - 6, hy - 24), (hx + 6, hy - 23), steps=10) +
        cubic_bezier((hx + 6, hy - 23), (hx + 20, hy - 21), (hx + 23, hy - 8), (hx + 22, hy + 4), steps=10) +
        cubic_bezier((hx + 22, hy + 4), (hx + 21, hy + 18), (hx + 12, hy + 22.5), (hx + 2, hy + 22.5), steps=10) +
        cubic_bezier((hx + 2, hy + 22.5), (hx - 11, hy + 22.5), (hx - 20, hy + 14), (hx - 20, hy - 6), steps=10)
    )
    gpoly(face_pts, [(0.0, (255, 246, 238)), (0.75, (255, 240, 232)), (1.0, (250, 224, 218))],
          angle_deg=90.0, outline=ink, ow=1.75)

    # Rosy peach cheek glow + cute diagonal anime blush hatches (`///`)!
    ell(hx - 12.5, hy + 4.5, hx - 1.5, hy + 11.8, (255, 160, 178, 128))
    ell(hx + 7.5, hy + 4.0, hx + 18.5, hy + 11.2, (255, 160, 178, 138))
    for bx_h in (-9.6, -7.2, -4.8):
        line([(hx + bx_h, hy + 9.2), (hx + bx_h + 1.6, hy + 6.4)], (242, 108, 138, 185), w=1.05)
    for bx_h in (10.2, 12.6, 15.0):
        line([(hx + bx_h, hy + 8.6), (hx + bx_h + 1.6, hy + 5.8)], (242, 108, 138, 185), w=1.05)

    # 6e. BIG EXPRESSIVE WINGED-LASH HETEROCHROMIA EYES (Magenta-Pink + Honey-Amber Gold!)
    def draw_anime_eye(ex, ey, rx, ry, iris_top, iris_mid, iris_glow, pupil_col, is_near=True):
        # Clean white sclera oval
        ell(ex - rx * 1.06, ey - ry * 0.96, ex + rx * 1.06, ey + ry * 0.98, (255, 253, 255, 255))
        # Multi-stop glowing anime iris!
        iris_pts = []
        for k in range(24):
            a = k * math.tau / 24.0
            iris_pts.append((ex + math.cos(a) * rx * 0.88, ey + 0.4 + math.sin(a) * ry * 0.90))
        gpoly(iris_pts, [
            (0.00, iris_top),
            (0.42, iris_mid),
            (0.76, iris_glow),
            (1.00, iris_mid),
        ], angle_deg=90.0, outline=pupil_col, ow=1.2)
        # Luminous lower crescent glow inside iris
        ell(ex - rx * 0.52, ey + ry * 0.14, ex + rx * 0.52, ey + ry * 0.72, (*iris_glow, 225))
        # Deep glossy pupil in center
        ell(ex - rx * 0.36, ey - ry * 0.24, ex + rx * 0.36, ey + ry * 0.36, pupil_col)
        # Twin crisp white anime sparkle catchlights!
        ell(ex - rx * 0.62, ey - ry * 0.62, ex - rx * 0.06, ey - ry * 0.04, (255, 255, 255, 255))
        ell(ex + rx * 0.18, ey + ry * 0.16, ex + rx * 0.52, ey + ry * 0.50, (255, 255, 255, 245))
        # Expressive thick winged upper eyelash (upturned cat-eye outer wing!)
        if is_near:
            lash = cubic_bezier((ex - rx * 1.28, ey - ry * 0.25), (ex - rx * 0.6, ey - ry * 1.18),
                                (ex + rx * 0.65, ey - ry * 1.12), (ex + rx * 1.12, ey - ry * 0.28), steps=12)
            draw_tapered_curve(d, [P(x, y) for x, y in lash], 1.2 * s, 3.6 * s, 1.8 * s, (54, 24, 40, 252))
            # Cute outward cat-eye lash flick on outer-left corner
            wing = cubic_bezier((ex - rx * 1.05, ey - ry * 0.42), (ex - rx * 1.38, ey - ry * 0.62),
                                (ex - rx * 1.50, ey - ry * 0.85), (ex - rx * 1.56, ey - ry * 0.96), steps=6)
            draw_tapered_curve(d, [P(x, y) for x, y in wing], 2.4 * s, 1.6 * s, 0.5 * s, (54, 24, 40, 252))
        else:
            lash = cubic_bezier((ex - rx * 1.08, ey - ry * 0.28), (ex - rx * 0.55, ey - ry * 1.12),
                                (ex + rx * 0.60, ey - ry * 1.16), (ex + rx * 1.26, ey - ry * 0.28), steps=12)
            draw_tapered_curve(d, [P(x, y) for x, y in lash], 1.8 * s, 3.4 * s, 1.2 * s, (54, 24, 40, 252))
            wing = cubic_bezier((ex + rx * 1.02, ey - ry * 0.42), (ex + rx * 1.32, ey - ry * 0.64),
                                (ex + rx * 1.44, ey - ry * 0.88), (ex + rx * 1.50, ey - ry * 0.98), steps=6)
            draw_tapered_curve(d, [P(x, y) for x, y in wing], 2.2 * s, 1.5 * s, 0.5 * s, (54, 24, 40, 252))
        # Delicate lower lash hint & subtle eyelid crease
        line([(ex - rx * 0.45, ey + ry * 0.98), (ex + rx * 0.45, ey + ry * 0.98)], (92, 54, 68, 145), w=1.0)
        line([(ex - rx * 0.55, ey - ry * 1.32), (ex + rx * 0.55, ey - ry * 1.32)], (128, 86, 98, 120), w=0.9)

    # Near eye: Vivid Magenta-Pink!
    draw_anime_eye(hx - 2.6, hy + 0.5, 6.2, 7.2,
                   (142, 22, 92), (222, 52, 146), (255, 162, 216), (62, 16, 48, 255), is_near=True)
    # Far eye: Warm Honey-Amber Gold!
    draw_anime_eye(hx + 13.8, hy + 0.2, 5.4, 6.8,
                   (156, 84, 16), (232, 152, 34), (255, 232, 112), (76, 38, 14, 255), is_near=False)

    # Signature playful ':3' cat grin WITH adorable tiny white fang!
    m_col = (84, 36, 50, 248)
    m_l = quad_bezier((hx + 2.6, hy + 9.2), (hx + 5.6, hy + 13.2), (hx + 8.4, hy + 9.8), steps=8)
    m_r = quad_bezier((hx + 8.4, hy + 9.8), (hx + 11.2, hy + 13.2), (hx + 13.8, hy + 9.0), steps=8)
    line(m_l, m_col, w=1.8)
    line(m_r, m_col, w=1.8)
    # Cute tiny pointed white fang on lower-right corner of grin!
    poly([(hx + 10.2, hy + 11.1), (hx + 12.2, hy + 10.6), (hx + 11.4, hy + 13.0)],
         fill=(255, 255, 255, 255), outline=m_col, ow=0.8)

    # 6f. Sculpted Layered Periwinkle Bangs + Cheek Forelocks + Glossy Curved Highlight + Eyebrows!
    # Delicate expressive eyebrows peeking cleanly through bangs
    line(quad_bezier((hx - 6.8, hy - 8.6), (hx - 2.8, hy - 11.0), (hx + 1.0, hy - 8.8), steps=6), (94, 78, 134, 210), w=1.5)
    line(quad_bezier((hx + 9.6, hy - 8.8), (hx + 13.2, hy - 11.0), (hx + 16.8, hy - 8.6), steps=6), (94, 78, 134, 210), w=1.5)

    # Sculpted curved cheek-framing forelocks (dipping into pastel orchid-pink at the curled tips!)
    left_forelock = (
        cubic_bezier((hx - 18, hy - 8), (hx - 23, hy + 4), (hx - 20, hy + 16), (hx - 15, hy + 21), steps=10) +
        cubic_bezier((hx - 15, hy + 21), (hx - 12, hy + 15), (hx - 15, hy + 6), (hx - 13, hy - 5), steps=10)
    )
    gpoly(left_forelock, HAIR_GRAD, angle_deg=95.0, outline=hair_ink, ow=1.7)

    # Main sculpted bangs crown (airy periwinkle-blue -> soft lavender at tips!)
    bangs_pts = (
        cubic_bezier((hx - 22, hy - 3), (hx - 23, hy - 22), (hx - 9, hy - 28), (hx + 6, hy - 27), steps=12) +
        cubic_bezier((hx + 6, hy - 27), (hx + 20, hy - 24), (hx + 24, hy - 14), (hx + 22, hy - 3), steps=10) +
        # Delicate sculpted pointed anime bang tufts framing forehead cleanly above her big eyes!
        quad_bezier((hx + 22, hy - 3), (hx + 18, hy - 12), (hx + 14.5, hy - 13.5), steps=5) +
        quad_bezier((hx + 14.5, hy - 13.5), (hx + 11.2, hy - 9.0), (hx + 7.2, hy - 6.0), steps=6) +
        quad_bezier((hx + 7.2, hy - 6.0), (hx + 5.2, hy - 11.5), (hx + 2.2, hy - 14.5), steps=5) +
        quad_bezier((hx + 2.2, hy - 14.5), (hx - 1.5, hy - 8.5), (hx - 5.2, hy - 7.0), steps=5) +
        quad_bezier((hx - 5.2, hy - 7.0), (hx - 8.0, hy - 12.2), (hx - 11.4, hy - 13.4), steps=5) +
        quad_bezier((hx - 11.4, hy - 13.4), (hx - 14.5, hy - 5.5), (hx - 17.5, hy + 3.0), steps=5) +
        [(hx - 22, hy - 3)]
    )
    gpoly(bangs_pts, [
        (0.00, (112, 128, 212)),  # airy periwinkle crown
        (0.55, (142, 156, 234)),  # luminous periwinkle mid
        (1.00, (182, 158, 228)),  # soft orchid-lavender bang tips
    ], angle_deg=95.0, outline=hair_ink, ow=1.75)

    # Glossy curved anime hair highlight halo across bangs (clearly visible below sleek crown goggles!)
    hi_band = cubic_bezier((hx - 14.5, hy - 14.0), (hx - 4.0, hy - 20.5),
                           (hx + 8.5, hy - 20.0), (hx + 17.5, hy - 13.5), steps=14)
    draw_tapered_curve(d, [P(x, y) for x, y in hi_band], 1.4 * s, 3.8 * s, 1.4 * s, (238, 230, 255, 228))
    ell(hx - 7.5, hy - 17.4, hx - 2.2, hy - 14.6, (255, 252, 255, 225))
    ell(hx + 4.8, hy - 17.6, hx + 9.8, hy - 15.0, (255, 252, 255, 220))

    # 6g. Near Spiral Side Hair Bun + Near Fluffy Cat Ear + Thick Curly Top Ahoge!
    ell(hx - 27.5, hy - 16.0, hx - 14.5, hy - 3.0, (124, 138, 222, 255), outline=hair_ink, ow=1.7)
    ell(hx - 24.5, hy - 14.5, hx - 17.5, hy - 8.5, (172, 180, 246, 175))
    spiral_pts = []
    for k in range(16):
        u = k / 15.0
        a = u * math.pi * 2.8 + 0.5
        rr = 0.8 + u * 4.4
        spiral_pts.append((hx - 21.0 + math.cos(a) * rr, hy - 9.5 + math.sin(a) * rr))
    line(spiral_pts, (74, 84, 158, 195), w=1.15)

    # Near prominent fluffy periwinkle cat ear + warm sakura-pink inner ear + fluffy white tufts!
    near_ear_out = (
        cubic_bezier((hx - 20.5, hy - 16), (hx - 25.5, hy - 29), (hx - 26.5, hy - 41), (hx - 23.5, hy - 47), steps=8) +
        cubic_bezier((hx - 23.5, hy - 47), (hx - 15.5, hy - 42), (hx - 8.5, hy - 34), (hx - 3.0, hy - 24), steps=8)
    )
    gpoly(near_ear_out, [(0.0, (108, 122, 210)), (0.55, (132, 146, 228)), (1.0, (148, 160, 236))],
          angle_deg=110.0, outline=hair_ink, ow=1.85)
    near_ear_in = [
        (hx - 19.2, hy - 19.5), (hx - 22.0, hy - 41.0), (hx - 7.5, hy - 25.2),
    ]
    gpoly(near_ear_in, [(0.0, (252, 180, 210)), (1.0, (238, 134, 176))], angle_deg=105.0,
          outline=(176, 98, 138, 165), ow=0.95)
    poly([
        (hx - 20.5, hy - 33.5), (hx - 15.5, hy - 30.2), (hx - 18.6, hy - 28.2),
        (hx - 13.6, hy - 24.4), (hx - 16.5, hy - 22.5), (hx - 11.8, hy - 20.2),
        (hx - 19.4, hy - 19.2), (hx - 21.2, hy - 27.5),
    ], fill=(255, 253, 255, 250))

    # Thick iconic curly top ahoge looping gracefully up & curling inward (exact 星猫.jpg!)
    ahoge_bob = math.sin(t * 9.5 + 0.8) * 2.2
    ahoge_pts = (
        cubic_bezier((hx - 1.5, hy - 26.0), (hx - 7.0, hy - 36.0 + ahoge_bob * 0.4),
                     (hx - 3.0, hy - 49.0 + ahoge_bob), (hx + 6.5, hy - 48.0 + ahoge_bob), steps=12) +
        cubic_bezier((hx + 6.5, hy - 48.0 + ahoge_bob), (hx + 13.5, hy - 46.5 + ahoge_bob),
                     (hx + 13.0, hy - 37.0 + ahoge_bob * 0.8), (hx + 7.2, hy - 37.5 + ahoge_bob * 0.7), steps=10)
    )
    draw_tapered_curve(d, [P(x, y) for x, y in ahoge_pts], 4.6 * s, 5.2 * s, 1.7 * s, hair_ink)
    draw_tapered_curve(d, [P(x, y) for x, y in ahoge_pts], 2.9 * s, 3.5 * s, 0.9 * s, (124, 138, 222, 255))

    # 6h. Sleek Compact Vintage Brass Aviator Goggles perched neatly high on crown (clear of bangs & star!)
    line([(hx - 16, hy - 24.0), (hx + 19, hy - 22.2)], (102, 60, 34, 235), w=2.8)
    for gx_g, gy_g, grx, gry in [(hx + 1.8, hy - 25.0, 5.2, 4.3), (hx + 13.5, hy - 23.8, 4.6, 4.0)]:
        ell(gx_g - grx, gy_g - gry, gx_g + grx, gy_g + gry, (132, 218, 255, 240), outline=(216, 152, 42, 255), ow=2.2)
        ell(gx_g - grx * 0.55, gy_g - gry * 0.55, gx_g - grx * 0.02, gy_g - gry * 0.02, (255, 255, 255, 238))

    # 6i. ICONIC GOLDEN-RIMMED RAINBOW PASTEL STAR HAIRPIN (+ 2 CLEAR GOLD BAR PINS + DANGLING MINI STAR) + STAR EARRINGS!
    stx, sty = hx - 12.6, hy - 14.8
    # 2 prominent parallel slanted gold bar pins extending cleanly from inner side of the rainbow star!
    for dy_bar in (-2.2, 1.8):
        line([(stx - 11.0, sty + 5.2 + dy_bar), (stx - 1.5, sty - 0.6 + dy_bar)], (138, 86, 22, 245), w=2.7)
        line([(stx - 10.6, sty + 5.0 + dy_bar), (stx - 1.8, sty - 0.4 + dy_bar)], (255, 222, 92, 255), w=1.5)
    # Outer thick gleaming warm-gold rim of puffy 5-point star
    star_outer = rounded_five_star_pts(stx, sty, 9.8, 5.2, rot=-math.pi * 0.42, steps_per_seg=4)
    gpoly(star_outer, [(0.0, (255, 224, 102)), (0.55, (238, 174, 46)), (1.0, (196, 126, 26))],
          angle_deg=135.0, outline=(122, 72, 24, 240), ow=1.45)
    # Inner puffy rainbow pastel star (Yellow -> Mint -> Cyan -> Pastel Pink gradient!)
    star_inner = rounded_five_star_pts(stx, sty, 7.3, 3.9, rot=-math.pi * 0.42, steps_per_seg=4)
    gpoly(star_inner, [
        (0.00, (255, 244, 120)),  # sunny pastel yellow
        (0.35, (158, 248, 202)),  # fresh pastel mint
        (0.66, (124, 222, 255)),  # airy pastel cyan
        (1.00, (255, 156, 216)),  # dreamy pastel pink
    ], angle_deg=135.0)
    ell(stx - 3.0, sty - 3.6, stx - 0.8, sty - 1.6, (255, 255, 255, 238))

    # Dangling mini pastel star hanging gently below the big star hairpin!
    d_sway = math.sin(t * 11.5) * 1.4
    line([(stx + 0.5, sty + 7.5), (stx + 0.2 + d_sway * 0.5, sty + 11.2)], (228, 174, 54, 235), w=1.1)
    ell(stx - 0.6 + d_sway * 0.3, sty + 8.6, stx + 1.4 + d_sway * 0.3, sty + 10.6, (255, 228, 118, 250))
    mini_star = rounded_five_star_pts(stx + 0.2 + d_sway, sty + 13.8, 3.8, 1.9, rot=-math.pi * 0.5, steps_per_seg=3)
    gpoly(mini_star, [(0.0, (255, 240, 146)), (0.5, (174, 236, 255)), (1.0, (242, 168, 232))],
          angle_deg=130.0, outline=(128, 86, 42, 228), ow=0.9)

    # Tiny pastel star earrings peeking near cheek hair locks!
    for ex_e, ey_e, r_e in [(hx - 14.8, hy + 12.0, 3.4), (hx + 18.8, hy + 10.2, 2.9)]:
        ear_star = rounded_five_star_pts(ex_e, ey_e, r_e, r_e * 0.48, rot=-math.pi * 0.5, steps_per_seg=3)
        gpoly(ear_star, [(0.0, (255, 242, 134)), (0.55, (164, 236, 255)), (1.0, (244, 174, 228))],
              angle_deg=120.0, outline=(120, 78, 42, 225), ow=0.85)

    # ------------------------------------------------------------------
    # 7. WOOD-GRAIN INTERPLANE STRUTS + RIGGING WIRES + GOUACHE BIPLANE WINGS
    # ------------------------------------------------------------------
    # Vintage delicate X-rigging wires between struts
    line([(20.5, 10), (49.5, -26)], (64, 48, 42, 125), w=1.0)
    line([(46.5, 10), (23.5, -26)], (64, 48, 42, 125), w=1.0)

    # Varnished wood-grain interplane struts with brass fitting collars!
    for (x0, y0, x1, y1) in [(20, 12, 24, -28), (46, 12, 50, -28)]:
        strut_poly = [(x0 - 2.3, y0), (x0 + 2.3, y0), (x1 + 2.1, y1), (x1 - 2.1, y1)]
        gpoly(strut_poly, [(0.0, (206, 146, 86)), (0.5, (152, 94, 48)), (1.0, (102, 58, 28))],
              angle_deg=0.0, outline=(72, 42, 24, 235), ow=1.25)
        line([(x0 - 0.5, y0 - 2), (x1 - 0.4, y1 + 2)], (96, 54, 24, 165), w=0.8)
        ell(x0 - 2.6, y0 - 2.2, x0 + 2.6, y0 + 1.8, brass, outline=brass_dk, ow=0.6)
        ell(x1 - 2.4, y1 - 1.8, x1 + 2.4, y1 + 2.2, brass, outline=brass_dk, ow=0.6)

    # Lower foreground biplane wing airfoil (warmer layered gouache shading + rib highlights!)
    gpoly([(-6, 10), (54, 8), (64, 18), (-14, 19)], [
        (0.0, (238, 88, 72)), (0.45, (198, 42, 48)), (1.0, (132, 20, 32))
    ], angle_deg=95.0, outline=ink, ow=1.95)
    poly([(-4, 10.8), (52, 8.8), (56, 13.5), (-8, 14.0)], fill=(248, 120, 94, 165))
    for rx_w in (4, 18, 32, 46):
        line([(rx_w, 9.5), (rx_w + 4, 17.5)], (134, 22, 32, 115), w=1.0)
    line([(-9, 17.2), (60, 16.5)], (248, 232, 198, 160), w=1.2)

    # Upper biplane wing (EXACT coordinates aligned across Seam 1, richer gouache warmth!)
    gpoly([(6, -34), (68, -36), (76, -24), (10, -23)], [
        (0.0, (242, 94, 76)), (0.48, (198, 42, 48)), (1.0, (134, 22, 32))
    ], angle_deg=95.0, outline=ink, ow=2.0)
    poly([(8, -33.2), (66, -35.2), (70, -29.2), (12, -28.4)], fill=(252, 128, 100, 170))
    for rx_w in (18, 32, 46, 60):
        line([(rx_w, -34.5), (rx_w + 4, -24.5)], (134, 22, 32, 115), w=1.0)
    line([(11, -24.5), (73, -25.5)], (248, 232, 198, 165), w=1.2)

    # ------------------------------------------------------------------
    # 8. SUBTLE TINTED CURVED COCKPIT WINDSCREEN + PASS-2 WAVING HAND (cleanly clear of Hakimi's face!)
    # ------------------------------------------------------------------
    # Sleek curved pale sky-cyan glass windscreen mounted cleanly ahead of cockpit rim (zero chin overlap!)
    ws_pts = (
        cubic_bezier((9.0, -19.5), (12.5, -27.5), (17.5, -33.2), (22.0, -32.2), steps=10) +
        cubic_bezier((22.0, -32.2), (20.2, -25.8), (17.6, -21.0), (14.5, -18.8), steps=8) +
        [(9.0, -19.5)]
    )
    gpoly(ws_pts, [
        (0.0, (226, 248, 255, 178)),
        (0.55, (148, 220, 250, 142)),
        (1.0, (108, 186, 232, 155)),
    ], angle_deg=110.0, outline=(196, 146, 54, 242), ow=1.45)
    # Crisp white glass glare streaks on curved windscreen
    line([(13.0, -23.0), (18.8, -30.5)], (255, 255, 255, 232), w=1.55)
    line([(15.8, -22.2), (19.0, -27.2)], (255, 255, 255, 165), w=0.95)

    # Cheerful Waving Puffy White Sleeve & Cute Chibi Hand raised cleanly ABOVE upper wing on Pass 2!
    if is_return_pass:
        wave = math.sin(t * 14.0) * 6.5
        wx_h = hx + 25.5 + wave * 0.42
        wy_h = hy + 3.0 + abs(wave) * 0.25
        slv_pts = (
            cubic_bezier((hx + 10, hy + 24), (hx + 15, hy + 14), (hx + 19, hy + 9), (wx_h - 4.0, wy_h + 4.2), steps=8) +
            cubic_bezier((wx_h + 2.5, wy_h + 7.2), (hx + 24, hy + 18), (hx + 20, hy + 28), (hx + 13, hy + 31), steps=8)
        )
        gpoly(slv_pts, [(0.0, (255, 254, 255)), (1.0, (220, 224, 246))], angle_deg=110.0, outline=ink, ow=1.55)
        # Cute navy wrist cuff
        poly([(wx_h - 4.8, wy_h + 3.0), (wx_h + 2.4, wy_h + 6.0), (wx_h + 1.0, wy_h + 8.8), (wx_h - 6.0, wy_h + 5.6)],
             fill=(46, 52, 98, 255), outline=ink, ow=1.25)
        # Adorable waving chibi hand with little thumb!
        ell(wx_h - 4.4, wy_h - 4.8, wx_h + 5.0, wy_h + 4.6, (255, 242, 234, 255), outline=ink, ow=1.5)
        ell(wx_h - 6.2, wy_h - 1.6, wx_h - 1.6, wy_h + 2.6, (255, 242, 234, 255), outline=ink, ow=1.2)
        # Tiny joyful motion ticks beside waving hand!
        line([(wx_h + 7.2, wy_h - 3.8), (wx_h + 10.6, wy_h - 6.8)], (255, 248, 226, 215), w=1.45)
        line([(wx_h + 8.4, wy_h + 0.8), (wx_h + 12.2, wy_h + 0.4)], (255, 248, 226, 205), w=1.45)

    # ------------------------------------------------------------------
    # 9. SPINNING WOODEN PROPELLER + PAINTERLY MOTION BLUR DISC AT (+86, -3)
    # ------------------------------------------------------------------
    px_p, py_p = 86.0, -3.0
    ell(px_p - 6.5, py_p - 34, px_p + 8.5, py_p + 30, (255, 246, 220, 92), outline=(255, 250, 234, 140), ow=1.6)
    ell(px_p - 3.8, py_p - 25, px_p + 5.8, py_p + 21, (255, 250, 232, 62))
    blade_len = 28.0 * (0.45 + 0.55 * abs(math.sin(prop_angle)))
    # Tapered varnished mahogany propeller blade
    blade_pts = [
        (px_p + 1.0, py_p - blade_len),
        (px_p + 3.6, py_p - blade_len * 0.45),
        (px_p + 2.4, py_p),
        (px_p + 3.6, py_p + blade_len * 0.45),
        (px_p + 1.0, py_p + blade_len),
        (px_p - 1.6, py_p + blade_len * 0.45),
        (px_p - 0.4, py_p),
        (px_p - 1.6, py_p - blade_len * 0.45),
    ]
    poly(blade_pts, fill=(134, 80, 40, 228), outline=(74, 42, 22, 210), ow=1.2)
    # Gleaming brass spinner cone with crisp white highlight!
    ell(px_p - 5.2, py_p - 9.2, px_p + 7.2, py_p + 3.2, brass, outline=ink, ow=1.8)
    ell(px_p - 2.2, py_p - 7.2, px_p + 2.2, py_p - 3.2, (255, 250, 212, 230))

    # Downsample 3x -> 1x with crisp Lanczos for museum-grade watercolor anti-aliasing!
    out = sprite.resize((cw // SS, ch // SS), Image.LANCZOS)
    return out


# ---------------------------------------------------------------------------
# Worker Globals & Per-Frame Rendering
# ---------------------------------------------------------------------------

_G_SPEC = None
_G_BG_ARR = None
_G_Y_HILL_MIN = 0
_G_SHADOW_MASK = None
_G_LANDMARKS = None
_G_CHIMNEY_XY = None
_G_TUFTS = None
_G_FLOWERS = None
_G_FLOATERS = None
_G_GRAIN = None


def _init_worker():
    global _G_SPEC, _G_BG_ARR, _G_Y_HILL_MIN, _G_SHADOW_MASK
    global _G_LANDMARKS, _G_CHIMNEY_XY, _G_TUFTS, _G_FLOWERS, _G_FLOATERS, _G_GRAIN
    with open(SPEC_PATH, "r", encoding="utf-8") as f:
        _G_SPEC = json.load(f)
    _G_GRAIN = make_paper_grain(STRIP_W, H, seed=42)
    (_G_BG_ARR, _G_Y_HILL_MIN, _G_SHADOW_MASK, _G_LANDMARKS,
     _G_CHIMNEY_XY, _G_TUFTS, _G_FLOWERS, _G_FLOATERS) = build_watercolor_background(_G_SPEC, _G_GRAIN)


def render_single_frame(frame_idx, save_path=None):
    spec = _G_SPEC
    fr = spec["frames"][frame_idx]
    t = fr["t"]

    # 1. Static watercolor sky, golden-rim clouds, ridge trees, hills + animated drifting dappled cloud shadows!
    frame_arr = apply_drifting_cloud_shadows(_G_BG_ARR, _G_Y_HILL_MIN, _G_SHADOW_MASK, t)
    img = Image.fromarray(np.clip(frame_arr, 0, 255).astype(np.uint8), "RGB")

    # 2. Composite pre-rendered 3x-supersampled Ghibli Cottage, Windmill Tower, Fence & Trail Signpost!
    img.paste(_G_LANDMARKS, (0, 0), _G_LANDMARKS)
    draw = ImageDraw.Draw(img, "RGBA")

    # 3. Animated gently curling cream chimney smoke + 3x supersampled windmill sails + 5 curved swallows!
    draw_chimney_smoke(draw, _G_CHIMNEY_XY, t)
    draw_windmill_sails(img, spec, t)
    draw = ImageDraw.Draw(img, "RGBA")
    draw_swallows(draw, t)

    # 4. Painterly dashed gouache contrail behind plane (last 52 frames in same pass!)
    cur_pass = fr["pass"]
    trail_pts = []
    for k in range(max(0, frame_idx - 52), frame_idx + 1):
        fk = spec["frames"][k]
        if fk["pass"] != cur_pass:
            continue
        tx, ty = fk["tail_sx"], fk["tail_sy"]
        if -120 <= tx <= STRIP_W + 120:
            trail_pts.append((k, tx, ty, fk["scale_2d"]))
    if len(trail_pts) >= 2:
        for i in range(1, len(trail_pts)):
            k0, x0, y0, sc0 = trail_pts[i - 1]
            k1, x1, y1, sc1 = trail_pts[i]
            age = (frame_idx - k1) / 52.0
            a = int(max(0.0, 1.0 - age) * 188)
            if i % 2 == 0:
                r = (4.2 + age * 14.5) * sc1
                draw.ellipse([x1 - r, y1 - r * 0.72, x1 + r, y1 + r * 0.72],
                             fill=(252, 247, 236, int(a * 0.54)))
            draw.line([x0, y0, x1, y1], fill=(255, 250, 240, a), width=max(1, int((5.0 - age * 3.0) * sc1)))

    # 5. 3x-Supersampled Hand-Painted Hakimi + Red Biplane (EXACT center locked to spec!)
    sx, sy = fr["screen_x"], fr["screen_y"]
    if -280 <= sx <= STRIP_W + 280:
        scale_2d = fr["scale_2d"]
        facing = fr["facing"]
        ang = fr["screen_angle"]
        sprite = draw_hakimi_biplane_watercolor(scale_2d, t, fr["prop_angle"], is_return_pass=(cur_pass == 2))

        if facing < 0:
            sprite = sprite.transpose(Image.FLIP_LEFT_RIGHT)
            rel_ang = math.atan2(math.sin(ang - math.pi), math.cos(ang - math.pi))
            rot_deg = -math.degrees(rel_ang)
        else:
            rot_deg = -math.degrees(ang)

        rot_sprite = sprite.rotate(rot_deg, resample=Image.BICUBIC, expand=True)
        px = int(round(sx - rot_sprite.width * 0.5))
        py = int(round(sy - rot_sprite.height * 0.5))
        img.paste(rot_sprite, (px, py), rot_sprite)

        # Delicate hand-drawn painterly wind speedlines around plane!
        draw = ImageDraw.Draw(img, "RGBA")
        dir_x = -1 if facing > 0 else 1
        for k, (oy, ln) in enumerate([(-42, 72), (-14, 95), (22, 82), (48, 58)]):
            jitter = math.sin(t * 18.0 + k * 2.1) * 14.0
            lx0 = sx + dir_x * (72 * scale_2d + jitter)
            ly0 = sy + oy * scale_2d
            lx1 = lx0 + dir_x * (ln * scale_2d)
            ly1 = ly0 + math.tan(ang) * (lx1 - lx0) * 0.25
            draw.line([lx0, ly0, lx1, ly1], fill=(252, 248, 236, 132), width=max(1, int(2.1 * scale_2d)))

    # 6. Foreground swaying tapered painterly gouache grass blades & multi-petal wildflowers
    draw = ImageDraw.Draw(img, "RGBA")
    for gx, gy, gh, gcol, ph, lean, dfac in _G_TUFTS:
        sway = math.sin(t * 2.6 + gx * 0.018 + ph) * (6.0 + 10.0 * dfac)
        tx = gx + lean * gh + sway
        ty = gy - gh
        mx = (gx + tx) * 0.5 + sway * 0.28
        my = (gy + ty) * 0.5
        bw = 2.0 + 3.2 * dfac
        blade = [(gx - bw, gy), (mx - bw * 0.55, my), (tx, ty), (mx + bw * 0.55, my), (gx + bw, gy)]
        draw.polygon(blade, fill=gcol)
        if dfac > 0.45:
            tip_col = (min(255, gcol[0] + 45), min(255, gcol[1] + 45), min(255, gcol[2] + 15), 145)
            draw.line([(mx, my), (tx, ty)], fill=tip_col, width=max(1, int(bw * 0.7)))

    for fx, fy, fr_r, fc, ph in _G_FLOWERS:
        sway = math.sin(t * 2.6 + fx * 0.018 + ph) * 3.5
        cx_f = fx + sway
        if fr_r > 4.4:
            # Cute 5-petal hand-painted watercolor blossom!
            pr = fr_r * 0.56
            off = fr_r * 0.56
            for pk in range(5):
                pa = ph + pk * (math.tau / 5.0)
                px_f = cx_f + math.cos(pa) * off
                py_f = fy + math.sin(pa) * off * 0.85
                draw.ellipse([px_f - pr, py_f - pr, px_f + pr, py_f + pr], fill=(*fc, 238))
            draw.ellipse([cx_f - fr_r * 0.36, fy - fr_r * 0.34, cx_f + fr_r * 0.36, fy + fr_r * 0.34],
                         fill=(242, 184, 46, 245))
        else:
            draw.ellipse([cx_f - fr_r, fy - fr_r, cx_f + fr_r, fy + fr_r], fill=(*fc, 232))
            if fr_r > 3.2:
                draw.ellipse([cx_f - 1.3, fy - 1.3, cx_f + 1.3, fy + 1.3], fill=(238, 178, 44, 240))

    # 7. Drifting white dandelion seeds & pastel flower petals in the breeze!
    draw_dandelions_and_petals(draw, _G_FLOATERS, t)

    # 8. Subtle warm watercolor cold-press paper tooth overlay across whole frame!
    arr = np.array(img, dtype=np.float32)
    arr += _G_GRAIN[..., None] * 9.0
    out_img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")

    if save_path is None:
        save_path = os.path.join(OUT_DIR, f"frame_{frame_idx:04d}.png")
    out_img.save(save_path, compress_level=3)
    return frame_idx


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--frames", type=str, default="")
    args = parser.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)

    t0 = time.time()
    if args.preview:
        _init_worker()
        for fidx, tag in [(26, "p1_pass1"), (49, "p1_seam1"), (374, "p1_pass2_closeup")]:
            p = os.path.join(PREVIEW_DIR, f"01_{tag}_f{fidx:03d}.png")
            render_single_frame(fidx, save_path=p)
            print(f"Saved preview {p}")
        print(f"Preview done in {time.time() - t0:.2f}s")
    else:
        with open(SPEC_PATH, "r", encoding="utf-8") as f:
            total = json.load(f)["meta"]["total_frames"]
        frame_list = [int(x) for x in args.frames.split(",")] if args.frames else list(range(total))
        workers = min(8, os.cpu_count() or 4)
        print(f"Rendering {len(frame_list)} Python watercolor frames on {workers} cores...")
        with concurrent.futures.ProcessPoolExecutor(max_workers=workers, initializer=_init_worker) as ex:
            done = 0
            for _ in ex.map(render_single_frame, frame_list, chunksize=8):
                done += 1
                if done % 60 == 0 or done == len(frame_list):
                    print(f"  Python panel: {done}/{len(frame_list)} ({time.time() - t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
