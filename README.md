# Gemini Flight: 4 Real Code-to-Video Engines

Same 14-second flight path. Same Gemini catgirl in her red biplane. Rendered genuinely by **four completely different code-to-video engines** side by side (`Python` | `Motion Canvas` | `Three.js` | `Blender 5.1 Cycles`) from one shared `spec/flight_spec.json`.

![Hero Cover — 4 Engines Side by Side](assets/hero-cover.jpg)

Inspired by [@aura_uniiiii](https://x.com/aura_uniiiii)'s viral 4-way split-screen demo. Built by [@evanpunk2077](https://x.com/evanpunk2077).

![6-Moment Progression Sheet](assets/keyframe-sheet.jpg)

---

## Why 4 Real Engines (Nothing Faked in One Shader)

Every engine reads the exact same `spec/flight_spec.json` — identical `36°` vertical FOV camera, continuous rolling hill function `hill_height(x, z)`, straddling cumulus cloud coordinates, and 6DoF dual-pass flight spline (Pass 1 left-to-right → 360° upside-down loop in Blender → closer-to-camera return swoop right-to-left).

| Column | Engine | Render Time (420 frames, M1 Pro) | Best For | Key Implementation |
| :--- | :--- | :---: | :--- | :--- |
| **1** | **Python** (`NumPy` + `Pillow`) | `46.7s` | Storybook painterly art, math visuals, total pixel freedom | 3× supersampled gouache watercolor, cold-press paper grain, hillside cottage w/ curling chimney smoke, rotating windmill, wooden rail fence |
| **2** | **Motion Canvas** (`@motion-canvas/core`) | `6.8s` | Clean explainers, kinetic typography, dev tutorials | Bold-outlined union cel clouds, live `easeOutElastic` & `easeInOutCubic` curve cards with `P1`/`P2` Bezier handles, horizon playhead scrubber |
| **3** | **Three.js** (WebGL + `UnrealBloomPass`) | `82.4s` | Real-time browser 3D, interactive demos, bloom & particles | Real rigged GLBs (`hakimi_rigged.glb` + `biplane_red.glb`), live bone posing (head turn + waving arm), `camera.setViewOffset()` strip capture, golden god rays, 16k swaying grass blades |
| **4** | **Blender 5.1** (`bpy` Cycles GPU) | `8m54s` | Cinema lighting, raytraced shadows, sculpted 3D short films | Exact same armature-posed GLBs, cauliflower-sculpted cumulus clouds, ridge cottage, 28k curved grass blades, wispy 3D skywriting loop ribbon, `render.use_border` strip cropping + static-plate caching |

---

## Key Alignment & Speed Tricks

1. **Shared Coordinate Contract**: Canonical Three.js `(x, y, z)` maps cleanly to Blender `(x, -z, y)` with a `24mm` vertical-fit sensor (`lens = 36.9322mm` → exact `36.0°` vertical FOV). Both 3D engines build rotation matrices directly from the precomputed `[right, up, forward]` orthonormal basis so the inverted 360° loop has zero Euler gimbal flip.
2. **Strip-Only Rendering**: Each engine only renders its own `480px` vertical column (+`60px` bleed) via `camera.setViewOffset()` in Three.js and `render.use_border` in Blender (`3.55×` faster Cycles). Off-screen Blender frames reuse one 32-spp hero plate, cutting full Cycles render time by ~42%.
3. **Pure-Python Spatial Soundtrack**: `audio/render_audio.py` synthesizes a `14.000s` seamless loopable 48kHz stereo score (F-major felt piano, celesta, harp glissandos, string swells on the 360° loop, flute on the return pass, spatial left-to-right propeller hum, and 6 per-engine seam-crossing chimes).

---

## Project Structure

```text
.
├── spec/
│   ├── generate_spec.py         # Generates shared camera, hill, clouds & 6DoF flight JSON
│   └── flight_spec.json         # Single source of truth (420 frames @ 30fps)
├── panel1_python/
│   └── render_python.py         # Panel 1: NumPy + Pillow watercolor renderer
├── panel2_motion_canvas/
│   ├── index.html / main.js     # Panel 2: @motion-canvas/core vector scene
│   └── capture_p2.mjs           # Deterministic headless Chrome strip capture
├── panel3_threejs/
│   ├── index.html / main.js     # Panel 3: Three.js WebGL + UnrealBloomPass scene
│   ├── capture_p3.mjs           # Deterministic headless Chrome WebGL capture
│   └── public/assets/models/    # biplane_red.glb + hakimi_rigged.glb
├── panel4_blender/
│   └── render_blender.py        # Panel 4: Blender 4.2+/5.1 Cycles bpy renderer
├── compositor/
│   └── composite_4way.py        # 4-way 1920x1080 compositor + portal stars + header glow
├── audio/
│   └── render_audio.py          # 14.000s seamless stereo score & spatial foley synth
└── assets/                      # README preview images
```

---

## Reproduce Locally

### Prerequisites
- Python 3.10+ (`pip install numpy pillow`)
- Node.js 20+ + Google Chrome / Chromium (`CHROME_PATH` env var optional)
- Blender 4.2+ or 5.1 (`blender` in `PATH`)
- `ffmpeg`

### Quick Run

```bash
# 1. Install JS dependencies
npm install

# 2. (Optional) Regenerate shared flight_spec.json
python3 spec/generate_spec.py

# 3. Render all 4 panels (use --preview on Python/Blender or omit --full on JS to test 3 frames first)
python3 panel1_python/render_python.py --full
node panel2_motion_canvas/capture_p2.mjs --full
node panel3_threejs/capture_p3.mjs --full
blender -b --python panel4_blender/render_blender.py -- --full --spp=14

# 4. Synthesize 14.0s soundtrack & normalize to -14 LUFS
python3 audio/render_audio.py
ffmpeg -y -i audio/b24_master_raw.wav -af "loudnorm=I=-14:TP=-1.5:LRA=9" -ar 48000 -ac 2 audio/b24_master_lufs14.wav

# 5. Composite 420 1920x1080 frames & encode final 1080p30 MP4
python3 compositor/composite_4way.py
ffmpeg -y -framerate 30 -i renders/final/frame_%04d.png -i audio/b24_master_lufs14.wav \
  -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -movflags +faststart \
  -c:a aac -b:a 192k -shortest b24-gemini-4engines-1080p.mp4
```

## License

Code is released under the [MIT License](LICENSE).
3D character (`hakimi_rigged.glb`) & biplane (`biplane_red.glb`) assets are included for non-commercial testing and educational reproduction of this demo.
