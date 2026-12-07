#!/usr/bin/env python3
"""
B24 Final 4-Way Split-Screen Compositor (`Python | Motion Canvas | Three.js | Blender`).
Composites the 4 genuinely rendered engine strips at 1920x1080 with:
  - Exact pixel-aligned seam slicing (480px per panel)
  - Sleek slim luminous vertical seam dividers + subtle soft halo at x = 480, 960, 1440
  - Dynamic dimensional-morph crossing bursts with twinkling multi-scale Gemini 4-point star sparkles
  - Subtle, classy active-engine glow highlight tracking which panel Hakimi is flying inside
  - Authentic engine-styled header labels + discreet `@evanpunk2077` watermark
  - Built-in deliverable export (`--export-deliverables`) for hero stills & 2x3 keyframe progression sheet
"""
import argparse
import concurrent.futures
import json
import math
import os
import shutil
import time
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(ROOT, "spec", "flight_spec.json")
RENDERS_DIR = os.path.join(ROOT, "renders")
OUT_DIR = os.path.join(RENDERS_DIR, "final")
PREVIEW_DIR = os.path.join(ROOT, "preview")
DELIVER_DIR = os.environ.get("B24_DELIVER_DIR", os.path.join(ROOT, "dist"))

W, H = 1920, 1080
PANEL_W = 480
SEAMS_X = (480, 960, 1440)

# Gemini iridescent star sparkle palette (vivid pastel gold, sky-cyan, orchid-pink, periwinkle, solar cream)
# Saturated outer color ensures every 4-point star sparkles crisply even over bright white clouds!
SPARKLE_PALETTE = [
    (255, 204, 58),   # warm Gemini gold
    (66, 198, 255),   # vivid sky cyan
    (255, 118, 208),  # orchid pink
    (128, 146, 255),  # periwinkle blue
    (255, 226, 112),  # sunlit lemon gold
]


def load_font(candidates, size):
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def draw_4pt_star(draw, cx, cy, r_long, r_short, fill, rot_rad=0.0):
    """Draw a crisp 4-point Gemini star centered at (cx, cy) with optional rotation."""
    pts = []
    for i in range(8):
        ang = rot_rad + i * (math.pi * 0.25)
        r = r_long if (i % 2 == 0) else r_short
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    draw.polygon(pts, fill=fill)


def _scale_alpha(img_rgba, factor):
    """Return a copy of img_rgba whose alpha channel is scaled by factor in [0, 1]."""
    if factor >= 0.999:
        return img_rgba
    arr = np.asarray(img_rgba, dtype=np.uint8).copy()
    arr[..., 3] = np.clip(arr[..., 3].astype(np.float32) * factor, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def build_static_overlay():
    """Pre-render sleek luminous vertical seam dividers + crisp balanced headers + bottom-right tag."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # 1. Sleek slim luminous vertical seam dividers at x = 480, 960, 1440
    # Layer A: wide whisper-soft atmospheric halo
    wide_halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    wd = ImageDraw.Draw(wide_halo, "RGBA")
    for sx in SEAMS_X:
        wd.rectangle([sx - 7, 0, sx + 7, H], fill=(246, 250, 255, 76))
    wide_halo = wide_halo.filter(ImageFilter.GaussianBlur(radius=9.5))
    ov = Image.alpha_composite(ov, wide_halo)

    # Layer B: tight luminous inner sheen
    tight_halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(tight_halo, "RGBA")
    for sx in SEAMS_X:
        td.rectangle([sx - 2, 0, sx + 2, H], fill=(255, 253, 246, 155))
    tight_halo = tight_halo.filter(ImageFilter.GaussianBlur(radius=2.6))
    ov = Image.alpha_composite(ov, tight_halo)

    # Layer C: razor-sleek 3px feathered luminous core (center 1px pure white, ±1px pearlescent)
    d = ImageDraw.Draw(ov, "RGBA")
    for sx in SEAMS_X:
        d.line([(sx - 1, 0), (sx - 1, H)], fill=(255, 253, 248, 165), width=1)
        d.line([(sx + 1, 0), (sx + 1, H)], fill=(255, 253, 248, 165), width=1)
        d.line([(sx, 0), (sx, H)], fill=(255, 255, 255, 248), width=1)

    # 2. Panel 1 Header: `Python` — warm editorial italic serif + hand-painted ochre brush underline
    f_py = load_font([
        "/System/Library/Fonts/Supplemental/Georgia Bold Italic.ttf",
        "/System/Library/Fonts/Supplemental/Baskerville.ttc",
    ], 54)
    py_glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    py_gd = ImageDraw.Draw(py_glow, "RGBA")
    py_gd.text((30, 32), "Python", font=f_py, fill=(255, 247, 226, 185))
    py_glow = py_glow.filter(ImageFilter.GaussianBlur(radius=5.5))
    ov = Image.alpha_composite(ov, py_glow)
    d = ImageDraw.Draw(ov, "RGBA")
    d.rounded_rectangle([28, 95, 224, 102], radius=4, fill=(214, 182, 118, 225))
    d.text((30, 32), "Python", font=f_py, fill=(46, 36, 32, 246))

    # 3. Panel 2 Header: `Motion Canvas` — bold crisp white sans + dark graphic ink stroke + dual accent pills
    f_mc = load_font([
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Avenir Next.ttc",
    ], 42)
    d.text(
        (506, 38), "Motion Canvas", font=f_mc,
        fill=(255, 255, 255, 255),
        stroke_width=5, stroke_fill=(26, 33, 56, 255),
    )
    d.rounded_rectangle([508, 92, 578, 99], radius=4, fill=(255, 209, 102, 255), outline=(26, 33, 56, 255), width=2)
    d.rounded_rectangle([586, 92, 624, 99], radius=4, fill=(76, 201, 240, 255), outline=(26, 33, 56, 255), width=2)

    # 4. Panel 3 Header: `Three.js` — crisp modern sans + refined cobalt-cyan WebGL bloom
    f_th = load_font([
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
    ], 46)
    th_sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    th_sd = ImageDraw.Draw(th_sh, "RGBA")
    th_sd.text((990, 38), "Three.js", font=f_th, fill=(22, 68, 148, 125))
    th_sh = th_sh.filter(ImageFilter.GaussianBlur(radius=6.5))
    ov = Image.alpha_composite(ov, th_sh)

    th_glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    th_gd = ImageDraw.Draw(th_glow, "RGBA")
    th_gd.text((988, 36), "Three.js", font=f_th, fill=(72, 185, 255, 215))
    th_glow = th_glow.filter(ImageFilter.GaussianBlur(radius=8.0))
    ov = Image.alpha_composite(ov, th_glow)
    d = ImageDraw.Draw(ov, "RGBA")
    d.text((988, 36), "Three.js", font=f_th, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(38, 108, 205, 160))
    # Subtle matching thin WebGL horizon accent line
    d.rounded_rectangle([990, 93, 1112, 98], radius=3, fill=(140, 224, 255, 195))

    # 5. Panel 4 Header: `Blender` — friendly chunky white display font + soft Cycles shadow + subtle amber accent
    f_bl = load_font([
        "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    ], 50)
    bl_sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bl_sd = ImageDraw.Draw(bl_sh, "RGBA")
    bl_sd.text((1471, 37), "Blender", font=f_bl, fill=(18, 42, 86, 138))
    bl_sh = bl_sh.filter(ImageFilter.GaussianBlur(radius=6.0))
    ov = Image.alpha_composite(ov, bl_sh)
    d = ImageDraw.Draw(ov, "RGBA")
    d.text((1468, 34), "Blender", font=f_bl, fill=(255, 255, 255, 255))
    d.rounded_rectangle([1470, 93, 1572, 98], radius=3, fill=(255, 178, 86, 205))

    # 6. Discreet crisp creator tag bottom-right with subtle grounding shadow
    f_sig = load_font(["/System/Library/Fonts/Avenir Next.ttc", "/System/Library/Fonts/Helvetica.ttc"], 20)
    sig_sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sig_sd = ImageDraw.Draw(sig_sh, "RGBA")
    sig_sd.text((W - 187, H - 37), "@evanpunk2077", font=f_sig, fill=(10, 22, 16, 115))
    sig_sh = sig_sh.filter(ImageFilter.GaussianBlur(radius=2.5))
    ov = Image.alpha_composite(ov, sig_sh)
    d = ImageDraw.Draw(ov, "RGBA")
    d.text((W - 188, H - 38), "@evanpunk2077", font=f_sig, fill=(255, 255, 255, 152))

    return ov


def build_active_header_overlays():
    """Pre-render 4 subtle, classy active-engine glow overlays (clipped to top header zone) for panels 0..3."""
    f_py = load_font([
        "/System/Library/Fonts/Supplemental/Georgia Bold Italic.ttf",
        "/System/Library/Fonts/Supplemental/Baskerville.ttc",
    ], 54)
    f_mc = load_font([
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Avenir Next.ttc",
    ], 42)
    f_th = load_font([
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
    ], 46)
    f_bl = load_font([
        "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    ], 50)

    overlays = []
    # Top-edge subtle active indicator bar colors per engine
    top_colors = [
        (255, 224, 142),  # Python: warm sunlit parchment gold
        (255, 214, 102),  # Motion Canvas: crisp vector amber-gold
        (110, 222, 255),  # Three.js: electric WebGL sky-cyan
        (255, 174, 82),   # Blender: warm Cycles orange-gold
    ]

    for p in range(4):
        x0 = p * PANEL_W
        x1 = x0 + PANEL_W
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        tc = top_colors[p]

        # 1. Refined slim top-edge luminous indicator strip + whisper gradient wash
        wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        wd = ImageDraw.Draw(wash, "RGBA")
        wd.rectangle([x0 + 3, 0, x1 - 3, 6], fill=(*tc, 185))
        wash = wash.filter(ImageFilter.GaussianBlur(radius=9.5))
        # Crop strictly inside panel bounds so glow never bleeds into neighbors
        mask_arr = np.zeros((H, W), dtype=np.uint8)
        mask_arr[:, x0 + 1:x1 - 1] = 255
        wash_arr = np.asarray(wash, dtype=np.uint8).copy()
        wash_arr[..., 3] = np.where(mask_arr > 0, wash_arr[..., 3], 0)
        ov = Image.alpha_composite(ov, Image.fromarray(wash_arr, "RGBA"))

        d_top = ImageDraw.Draw(ov, "RGBA")
        d_top.rectangle([x0 + 2, 0, x1 - 2, 2], fill=(*tc, 210))
        d_top.line([(x0 + 2, 0), (x1 - 2, 0)], fill=(255, 255, 255, 200), width=1)

        # 2. Engine-specific tasteful header halo & accent illumination
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow, "RGBA")

        if p == 0:
            # Python: warm sunlit gold-cream halo behind italic serif + illuminated brush bar + mini star glint
            gd.text((30, 32), "Python", font=f_py, fill=(255, 236, 176, 235))
            gd.rounded_rectangle([24, 92, 230, 105], radius=6, fill=(255, 214, 118, 225))
            glow = glow.filter(ImageFilter.GaussianBlur(radius=9.5))
            ov = Image.alpha_composite(ov, glow)
            d = ImageDraw.Draw(ov, "RGBA")
            d.rounded_rectangle([28, 95, 224, 102], radius=4, fill=(255, 222, 134, 245))
            d.text((30, 32), "Python", font=f_py, fill=(44, 33, 28, 245))
            draw_4pt_star(d, 234, 38, 10.5, 2.5, (255, 246, 200, 235))
        elif p == 1:
            # Motion Canvas: crisp luminous gold/cyan halo behind title + glowing timeline pills
            gd.text((506, 38), "Motion Canvas", font=f_mc, fill=(130, 226, 255, 200), stroke_width=6, stroke_fill=(255, 214, 108, 185))
            gd.rounded_rectangle([504, 89, 628, 102], radius=6, fill=(255, 222, 120, 215))
            glow = glow.filter(ImageFilter.GaussianBlur(radius=9.0))
            ov = Image.alpha_composite(ov, glow)
            d = ImageDraw.Draw(ov, "RGBA")
            d.text((506, 38), "Motion Canvas", font=f_mc, fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(26, 33, 56, 255))
            d.rounded_rectangle([508, 92, 578, 99], radius=4, fill=(255, 228, 128, 255), outline=(26, 33, 56, 255), width=2)
            d.rounded_rectangle([586, 92, 624, 99], radius=4, fill=(120, 230, 255, 255), outline=(26, 33, 56, 255), width=2)
            draw_4pt_star(d, 834, 42, 10.0, 2.4, (255, 244, 186, 235))
        elif p == 2:
            # Three.js: heightened azure-cyan WebGL bloom (contrasts cleanly even against bright sunlit sky!)
            gd.text((988, 36), "Three.js", font=f_th, fill=(36, 148, 255, 245))
            gd.rounded_rectangle([984, 89, 1178, 102], radius=6, fill=(44, 168, 255, 235))
            glow = glow.filter(ImageFilter.GaussianBlur(radius=10.5))
            ov = Image.alpha_composite(ov, glow)
            d = ImageDraw.Draw(ov, "RGBA")
            d.text((988, 36), "Three.js", font=f_th, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(44, 134, 242, 220))
            d.rounded_rectangle([990, 93, 1172, 98], radius=3, fill=(215, 248, 255, 250))
            draw_4pt_star(d, 1188, 41, 11.5, 2.7, (76, 198, 255, 240))
            draw_4pt_star(d, 1188, 41, 7.5, 1.8, (255, 255, 255, 250))
        else:
            # Blender: warm cinema amber-gold Cycles rim glow + luminous orange-gold bar + star glint
            gd.text((1468, 34), "Blender", font=f_bl, fill=(255, 182, 86, 225))
            gd.rounded_rectangle([1466, 90, 1654, 101], radius=5, fill=(255, 180, 76, 230))
            glow = glow.filter(ImageFilter.GaussianBlur(radius=10.5))
            ov = Image.alpha_composite(ov, glow)
            d = ImageDraw.Draw(ov, "RGBA")
            d.text((1468, 34), "Blender", font=f_bl, fill=(255, 255, 255, 255))
            d.rounded_rectangle([1470, 93, 1648, 98], radius=3, fill=(255, 218, 146, 248))
            draw_4pt_star(d, 1672, 42, 11.0, 2.6, (255, 236, 182, 240))

        # Clip strictly inside top header zone & panel width so nothing ever leaks across seams
        ov_arr = np.asarray(ov, dtype=np.uint8).copy()
        ov_arr[:, :x0 + 1, 3] = 0
        ov_arr[:, x1 - 1:, 3] = 0
        ov_arr[114:, :, 3] = 0
        overlays.append(Image.fromarray(ov_arr, "RGBA"))

    return overlays


def compute_active_panel_weights(fr):
    """Smooth active weight in [0, 1] per panel tracking Hakimi's screen_x with crossfade across seams."""
    sx = fr["screen_x"]
    # Fade gracefully to 0 when Hakimi is completely off-screen at start/end for clean seamless loop
    vis = max(0.0, min(1.0, (sx + 105.0) / 115.0)) * max(0.0, min(1.0, (2025.0 - sx) / 115.0))
    if vis <= 0.001:
        return [0.0, 0.0, 0.0, 0.0]

    # Smooth feather width across panel boundaries
    feather = 56.0
    weights = []
    for p in range(4):
        x0 = p * PANEL_W
        x1 = x0 + PANEL_W
        if p == 0:
            left_ok = 1.0
        else:
            left_ok = max(0.0, min(1.0, (sx - (x0 - feather)) / (2.0 * feather)))
        if p == 3:
            right_ok = 1.0
        else:
            right_ok = max(0.0, min(1.0, ((x1 + feather) - sx) / (2.0 * feather)))
        # Smoothstep for silky visual transition
        w = left_ok * right_ok
        w = w * w * (3.0 - 2.0 * w)
        weights.append(w * vis)
    return weights


def draw_crossing_burst(canvas_rgba, cr, dt_signed):
    """
    Elevated dimensional-morph crossing burst right where Hakimi pierces a seam:
      - Luminous vertical portal energy shimmer hugging the seam divider
      - Soft iridescent central core bloom + crisp central 4-point Gemini star flare
      - Crisp twinkling multi-scale Gemini 4-point mini star sparkles scattering outward from (seam_x, y_cross)!
    """
    # Window: anticipation [-0.22..0.0], peak at 0.0, sparkling scatter tail [0.0..+0.42]
    if dt_signed < -0.22 or dt_signed > 0.42:
        return canvas_rgba

    cx = float(cr["seam_x"])
    cy = float(cr["y"])
    dir_sign = 1.0 if cr["direction"] == "L2R" else -1.0
    pass_scale = 1.24 if cr["pass"] == 2 else 1.0

    # Main portal core envelope (brightest right around dt_signed = 0)
    if dt_signed < 0.0:
        u = (dt_signed + 0.22) / 0.22
        core_inten = (u * u) * (3.0 - 2.0 * u)
    else:
        u = max(0.0, 1.0 - dt_signed / 0.34)
        core_inten = u ** 1.35

    # 1. Soft blurred portal glow + vertical seam shimmer pulse
    glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_layer, "RGBA")

    if core_inten > 0.02:
        # Tall sleek seam pulse along x = cx
        h_beam = 165.0 * pass_scale * (0.45 + 0.55 * core_inten)
        w_beam = 11.0 * pass_scale * core_inten
        gd.ellipse(
            [cx - w_beam, cy - h_beam, cx + w_beam, cy + h_beam],
            fill=(255, 252, 236, int(195 * core_inten)),
        )
        # Soft pastel periwinkle-gold outer halo
        r_outer = 62.0 * pass_scale * core_inten
        gd.ellipse(
            [cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer],
            fill=(210, 232, 255, int(115 * core_inten)),
        )
        # Warm golden-white inner core
        r_inner = 38.0 * pass_scale * core_inten
        gd.ellipse(
            [cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner],
            fill=(255, 246, 206, int(180 * core_inten)),
        )

    # Expanding subtle portal ring right after crossing
    if -0.04 <= dt_signed <= 0.30:
        ring_p = (dt_signed + 0.04) / 0.34
        ring_a = math.sin(ring_p * math.pi) ** 1.2 * 0.72
        rx = (18.0 + 78.0 * ring_p) * pass_scale
        ry = (32.0 + 108.0 * ring_p) * pass_scale
        gd.ellipse(
            [cx - rx, cy - ry, cx + rx, cy + ry],
            outline=(255, 252, 232, int(185 * ring_a)),
            width=max(2, int(4 * (1.0 - ring_p) + 1)),
        )

    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=8.5))

    # 2. Crisp unblurred Gemini 4-point central star + multi-scale scattering mini star sparkles!
    crisp_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(crisp_layer, "RGBA")

    # Central hero 4-point Gemini star (iridescent gold-periwinkle outer prism + razor crisp white core)
    if core_inten > 0.04:
        r_long = 62.0 * pass_scale * core_inten
        r_short = 9.5 * pass_scale * core_inten
        draw_4pt_star(
            sd, cx, cy, r_long * 1.12, r_short * 1.18,
            fill=(255, 214, 96, int(175 * core_inten)),
            rot_rad=0.0,
        )
        draw_4pt_star(
            sd, cx, cy, r_long * 0.54, r_short * 0.60,
            fill=(142, 214, 255, int(205 * core_inten)),
            rot_rad=math.pi * 0.25,
        )
        draw_4pt_star(
            sd, cx, cy, r_long, r_short,
            fill=(255, 255, 255, int(248 * core_inten)),
            rot_rad=0.0,
        )

    # Multi-scale twinkling 4-point Gemini mini stars scattering outward!
    # Active from dt_signed = -0.09 through +0.42 so they sparkle vibrantly right at crossing frames!
    if -0.09 <= dt_signed <= 0.42:
        seed = cr["seam_idx"] * 97 + cr["pass"] * 31 + 17
        rng = np.random.default_rng(seed)
        n_stars = 16
        progress = (dt_signed + 0.09) / 0.51  # 0..1 across full sparkle life

        sparkle_glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sgd = ImageDraw.Draw(sparkle_glow, "RGBA")

        for i in range(n_stars):
            # Deterministic radial spread biased slightly in travel direction + vertical portal fan
            base_ang = (i / n_stars) * (2.0 * math.pi) + float(rng.uniform(-0.20, 0.20))
            speed_r = float(rng.uniform(125.0, 265.0)) * pass_scale
            base_size = float(rng.uniform(8.5, 23.0)) * pass_scale
            delay = float(rng.uniform(0.0, 0.08))
            twinkle_freq = float(rng.uniform(18.0, 32.0))
            twinkle_phase = float(rng.uniform(0.0, 2.0 * math.pi))
            col = SPARKLE_PALETTE[i % len(SPARKLE_PALETTE)]

            life = (progress - delay) / max(0.2, 1.0 - delay)
            if life <= 0.0 or life >= 1.0:
                continue

            # Ease-out burst scatter + gentle upward sky float
            ease_dist = 1.0 - (1.0 - life) ** 2.3
            dist = (32.0 * pass_scale) + speed_r * ease_dist
            dx = math.cos(base_ang) * dist * 1.04 + dir_sign * (26.0 * ease_dist * pass_scale)
            dy = math.sin(base_ang) * dist * 1.08 - (14.0 * life * pass_scale)
            # Gently part stars away from Hakimi's cockpit face zone right above fuselage center
            if -125.0 * pass_scale < dy < -35.0 * pass_scale and abs(dx) < 42.0 * pass_scale:
                dx += (44.0 * pass_scale) if dx >= 0 else (-44.0 * pass_scale)
            sx = cx + dx
            sy = cy + dy

            # Twinkle envelope: pop in briskly, shimmer, fade out cleanly
            env = math.sin(min(1.0, life * 4.8) * (math.pi * 0.5)) * ((1.0 - life) ** 1.12)
            twinkle = 0.65 + 0.35 * math.sin(dt_signed * twinkle_freq + twinkle_phase)
            alpha = max(0.0, min(1.0, env * twinkle))
            if alpha <= 0.05:
                continue

            r_l = base_size * (0.68 + 0.42 * twinkle) * (1.0 - 0.22 * life)
            r_s = max(2.0, r_l * 0.24)

            # Vivid Gemini pastel halo behind each mini star (readable even over bright white clouds!)
            hr = r_l * 0.78
            sgd.ellipse([sx - hr, sy - hr, sx + hr, sy + hr], fill=(*col, int(195 * alpha)))

            # Saturated pastel outer 4-point star + crisp pure-white hot inner star
            draw_4pt_star(sd, sx, sy, r_l * 1.08, r_s * 1.15, fill=(*col, int(242 * alpha)), rot_rad=0.0)
            draw_4pt_star(sd, sx, sy, r_l * 0.62, r_s * 0.60, fill=(255, 255, 255, int(252 * alpha)), rot_rad=0.0)

        sparkle_glow = sparkle_glow.filter(ImageFilter.GaussianBlur(radius=4.2))
        glow_layer = Image.alpha_composite(glow_layer, sparkle_glow)

    out = Image.alpha_composite(canvas_rgba, glow_layer)
    out = Image.alpha_composite(out, crisp_layer)
    return out


_G_SPEC = None
_G_OV = None
_G_ACTIVE_HEADERS = None
_G_OUT_DIR = OUT_DIR


def _init_worker(out_dir):
    global _G_SPEC, _G_OV, _G_ACTIVE_HEADERS, _G_OUT_DIR
    _G_OUT_DIR = out_dir
    with open(SPEC_PATH, "r", encoding="utf-8") as f:
        _G_SPEC = json.load(f)
    _G_OV = build_static_overlay()
    _G_ACTIVE_HEADERS = build_active_header_overlays()


def composite_frame(frame_idx, save_path=None):
    spec = _G_SPEC
    fname = f"frame_{frame_idx:04d}.png"
    p1 = Image.open(os.path.join(RENDERS_DIR, "p1_python", fname)).convert("RGB")
    p2 = Image.open(os.path.join(RENDERS_DIR, "p2_motion", fname)).convert("RGB")
    p3 = Image.open(os.path.join(RENDERS_DIR, "p3_three", fname)).convert("RGB")
    p4 = Image.open(os.path.join(RENDERS_DIR, "p4_blender", fname)).convert("RGB")

    # Exact pixel-locked 480px slices!
    # p1 covers [0..560]     -> crop [0, 0, 480, 1080]
    # p2 covers [420..1020]  -> crop [60, 0, 540, 1080]
    # p3 covers [900..1500]  -> crop [60, 0, 540, 1080]
    # p4 covers [1380..1920] -> crop [60, 0, 540, 1080]
    out = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    out.paste(p1.crop((0, 0, 480, H)), (0, 0))
    out.paste(p2.crop((60, 0, 540, H)), (480, 0))
    out.paste(p3.crop((60, 0, 540, H)), (960, 0))
    out.paste(p4.crop((60, 0, 540, H)), (1440, 0))

    # Static sleek seam dividers + headers + discreet creator watermark
    out = Image.alpha_composite(out, _G_OV)

    # Subtle classy active-engine header highlight tracking Hakimi's current panel!
    fr = spec["frames"][frame_idx]
    weights = compute_active_panel_weights(fr)
    for p_idx, w in enumerate(weights):
        if w > 0.015:
            out = Image.alpha_composite(out, _scale_alpha(_G_ACTIVE_HEADERS[p_idx], w))

    # Dynamic dimensional-morph crossing bursts + twinkling Gemini 4-point mini star sparkles!
    t = fr["t"]
    for cr in spec["seam_crossings"]:
        dt_signed = t - cr["t"]
        if -0.22 <= dt_signed <= 0.42:
            out = draw_crossing_burst(out, cr, dt_signed)

    if save_path is None:
        save_path = os.path.join(_G_OUT_DIR, fname)
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    out.convert("RGB").save(save_path, compress_level=3)
    return frame_idx


def export_deliverables(src_dir=OUT_DIR, dst_dir=DELIVER_DIR):
    """Export the 5 hero stills and the 2x3 progression keyframe sheet from composited frames."""
    os.makedirs(dst_dir, exist_ok=True)

    hero_map = [
        (272, "01-Hero-Cover-BlenderLoop-Closeup.png"),
        (184, "02-Blender-360Loop-InvertedApex.png"),
        (320, "03-SeamMorph-Threejs-to-MotionCanvas.png"),
        (68,  "04-MotionCanvas-easeOutElastic-Pass1.png"),
        (374, "05-Python-Watercolor-ReturnCloseup.png"),
    ]
    for fidx, out_name in hero_map:
        src = os.path.join(src_dir, f"frame_{fidx:04d}.png")
        dst = os.path.join(dst_dir, out_name)
        shutil.copy2(src, dst)
        print(f"  Exported hero still: {out_name} (frame_{fidx:04d})")

    tiles = [
        (26,  "0.87s · Python (Watercolor Takeoff)"),
        (68,  "2.27s · Motion Canvas (easeOutElastic)"),
        (112, "3.73s · Three.js (Bloom + Sparkles)"),
        (184, "6.13s · Blender Cycles (360° Loop Apex)"),
        (272, "9.07s · Blender -> Return Hero Swoop"),
        (320, "10.67s · Live 3D->2D Close-Up Morph"),
    ]
    tw, th = 960, 540
    sheet = Image.new("RGB", (tw * 2, th * 3), (12, 16, 24))
    f_lbl = load_font([
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ], 24)

    for idx, (fidx, label) in enumerate(tiles):
        col = idx % 2
        row = idx // 2
        im = Image.open(os.path.join(src_dir, f"frame_{fidx:04d}.png")).convert("RGBA")
        im = im.resize((tw, th), Image.Resampling.LANCZOS)

        # Clean translucent dark pill caption bottom-left
        ov = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov, "RGBA")
        bbox = od.textbbox((0, 0), label, font=f_lbl)
        lw = bbox[2] - bbox[0]
        od.rounded_rectangle([14, th - 48, min(tw - 14, 14 + lw + 30), th - 12], radius=8, fill=(10, 14, 22, 195))
        od.text((28, th - 44), label, font=f_lbl, fill=(255, 255, 255, 250))
        tile = Image.alpha_composite(im, ov).convert("RGB")
        sheet.paste(tile, (col * tw, row * th))

    # Crisp thin hairline grid borders separating tiles cleanly
    sd = ImageDraw.Draw(sheet)
    sd.line([(tw, 0), (tw, th * 3)], fill=(20, 26, 36), width=2)
    sd.line([(0, th), (tw * 2, th)], fill=(20, 26, 36), width=2)
    sd.line([(0, th * 2), (tw * 2, th * 2)], fill=(20, 26, 36), width=2)

    sheet_path = os.path.join(dst_dir, "B24-4Engines-KeyframeSheet.png")
    sheet.save(sheet_path, optimize=True)
    print(f"  Exported keyframe sheet: {sheet_path} ({sheet.size[0]}x{sheet.size[1]})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=str, default="", help="Comma-separated frame indices to composite")
    parser.add_argument("--out-dir", type=str, default=OUT_DIR, help="Output directory for composited frames")
    parser.add_argument("--export-deliverables", action="store_true", help="Also regenerate hero stills & 2x3 keyframe sheet")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    with open(SPEC_PATH, "r", encoding="utf-8") as f:
        total = json.load(f)["meta"]["total_frames"]

    if args.frames:
        frame_list = [int(x) for x in args.frames.split(",") if x.strip()]
    else:
        frame_list = list(range(total))

    t0 = time.time()
    workers = min(8, os.cpu_count() or 4)
    print(f"Compositing {len(frame_list)} 1920x1080 4-way frames -> {args.out_dir} on {workers} cores...")
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=workers,
        initializer=_init_worker,
        initargs=(args.out_dir,),
    ) as ex:
        done = 0
        for _ in ex.map(composite_frame, frame_list, chunksize=8 if len(frame_list) > 16 else 1):
            done += 1
            if done % 60 == 0 or done == len(frame_list):
                print(f"  Compositor: {done}/{len(frame_list)} ({time.time() - t0:.1f}s)", flush=True)

    if args.export_deliverables:
        export_deliverables(src_dir=args.out_dir, dst_dir=DELIVER_DIR)


if __name__ == "__main__":
    main()
