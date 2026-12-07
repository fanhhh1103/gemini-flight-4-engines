#!/usr/bin/env python3
"""
B24 Bespoke 14.000s Seamless Stereo Soundtrack & Spatial Foley Synthesizer (48kHz PCM WAV).
- Breezy Ghibli-style acoustic felt-piano & celesta melody in F Major (120 BPM, exact 14.000s seamless loop)
- Shimmering concert harp arpeggio glissandos across key transitions & flight phrases
- Warm airy ensemble string-pad swells rising through the Blender 360° loop-de-loop (t = 5.0..7.5s)
- Playful bright flute/woodwind counter-melody dancing through the Close-Up Return Pass (t = 8.6..13.5s)
- Spatial left-to-right vintage biplane propeller purr & silky summer sky breeze tracking Hakimi's 3D path
- Crisp, joyful engine-specific dimensional-morph chimes synced to all 6 seam crossings!
"""
import json
import math
import os
import wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(ROOT, "spec", "flight_spec.json")
WAV_PATH = os.path.join(ROOT, "audio", "b24_master_raw.wav")

SR = 48000


def midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def _pan_gains(pan):
    pan_c = max(-0.92, min(0.92, float(pan)))
    return math.sqrt(0.5 * (1.0 - pan_c)), math.sqrt(0.5 * (1.0 + pan_c))


def wrap_add(buf_l, buf_r, i0, sig_l, sig_r):
    """Add stereo signal into circular loop buffers so tails wrap seamlessly across the 14.000s seam."""
    N = len(buf_l)
    n = len(sig_l)
    if n <= 0:
        return
    start = i0 % N
    end = start + n
    if end <= N:
        buf_l[start:end] += sig_l
        buf_r[start:end] += sig_r
    else:
        first = N - start
        buf_l[start:N] += sig_l[:first]
        buf_r[start:N] += sig_r[:first]
        rem = n - first
        if rem <= N:
            buf_l[:rem] += sig_l[first:]
            buf_r[:rem] += sig_r[first:]
        else:
            # Extremely long tail safety
            idx = np.arange(rem) % N
            np.add.at(buf_l, idx, sig_l[first:])
            np.add.at(buf_r, idx, sig_r[first:])


def add_felt_piano_note(buf_l, buf_r, t0, dur, midi, amp=0.14, pan=0.0):
    i0 = int(round(t0 * SR))
    n = int((dur + 0.70) * SR)
    if n <= 0:
        return
    t = np.arange(n, dtype=np.float64) / SR
    f0 = midi_to_hz(midi)
    # Warm felt-piano harmonic stack with gentle woody thump and natural decay
    sig = (
        1.00 * np.sin(2.0 * np.pi * f0 * t) * np.exp(-t * 2.2)
        + 0.30 * np.sin(2.0 * np.pi * 2.0 * f0 * t) * np.exp(-t * 4.0)
        + 0.10 * np.sin(2.0 * np.pi * 3.0 * f0 * t) * np.exp(-t * 6.5)
        + 0.035 * np.sin(2.0 * np.pi * 4.0 * f0 * t) * np.exp(-t * 9.8)
    )
    attack = 1.0 - np.exp(-t / 0.008)
    rel = np.where(t > dur, np.exp(-(t - dur) * 6.2), 1.0)
    wave_s = sig * attack * rel * amp
    gl, gr = _pan_gains(pan)
    wrap_add(buf_l, buf_r, i0, wave_s * gl, wave_s * gr)


def add_celesta_note(buf_l, buf_r, t0, midi, amp=0.08, pan=0.0):
    i0 = int(round(t0 * SR))
    n = int(1.25 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f0 = midi_to_hz(midi)
    sig = (
        np.sin(2.0 * np.pi * f0 * t) * np.exp(-t * 3.5)
        + 0.24 * np.sin(2.0 * np.pi * 2.0 * f0 * t) * np.exp(-t * 6.8)
        + 0.08 * np.sin(2.0 * np.pi * 3.98 * f0 * t) * np.exp(-t * 13.5)
    )
    attack = np.minimum(1.0, t / 0.004)
    w = sig * attack * amp
    gl, gr = _pan_gains(pan)
    wrap_add(buf_l, buf_r, i0, w * gl, w * gr)


def add_harp_note(buf_l, buf_r, t0, midi, amp=0.06, pan=0.0):
    """Luminous plucked concert harp note with crisp finger pluck + shimmering nylon resonance."""
    i0 = int(round(t0 * SR))
    n = int(1.65 * SR)
    t = np.arange(n, dtype=np.float64) / SR
    f0 = midi_to_hz(midi)
    # Bright harmonic bloom that warms quickly into pure singing fundamental
    sig = (
        1.00 * np.sin(2.0 * np.pi * f0 * t) * np.exp(-t * 2.35)
        + 0.42 * np.sin(2.0 * np.pi * 2.0 * f0 * t + 0.15) * np.exp(-t * 4.9)
        + 0.22 * np.sin(2.0 * np.pi * 3.0 * f0 * t + 0.35) * np.exp(-t * 8.4)
        + 0.11 * np.sin(2.0 * np.pi * 4.0 * f0 * t) * np.exp(-t * 13.0)
        + 0.05 * np.sin(2.0 * np.pi * 5.0 * f0 * t) * np.exp(-t * 18.5)
    )
    attack = 1.0 - np.exp(-t / 0.0025)
    w = sig * attack * amp
    gl, gr = _pan_gains(pan)
    wrap_add(buf_l, buf_r, i0, w * gl, w * gr)


def add_harp_glissando(buf_l, buf_r, t0, dur, midi_notes, amp=0.055, pan_start=-0.55, pan_end=0.55):
    """Shimmering sweeping harp arpeggio glissando panning smoothly across the stereo field."""
    count = len(midi_notes)
    if count == 0:
        return
    for idx, m in enumerate(midi_notes):
        u = idx / max(1, count - 1)
        # Slight graceful ease-out timing like a real harpist's hand sweep
        t_note = t0 + dur * (u ** 0.92)
        pan = pan_start + (pan_end - pan_start) * u
        # Gentle swell toward upper crystal notes
        a = amp * (0.72 + 0.38 * math.sin(u * math.pi * 0.85))
        add_harp_note(buf_l, buf_r, t_note, m, amp=a, pan=pan)


def add_string_swell(buf_l, buf_r, t0, dur, midi_notes, amp=0.055, peak_pos=0.55, pan_spread=0.55):
    """Warm airy Ghibli string-section ensemble swell (multi-voice detuned bowed harmonics + slow vibrato)."""
    i0 = int(round(t0 * SR))
    n = int(round(dur * SR))
    if n <= 0:
        return
    t = np.arange(n, dtype=np.float64) / SR
    u = t / dur

    # Smooth breathy crescendo -> luminous peak -> airy fade
    ramp_up = np.clip(u / max(1e-4, peak_pos), 0.0, 1.0)
    ramp_dn = np.clip((u - peak_pos) / max(1e-4, 1.0 - peak_pos), 0.0, 1.0)
    env = np.where(
        u < peak_pos,
        np.sin(ramp_up * (np.pi * 0.5)) ** 1.65,
        np.cos(ramp_dn * (np.pi * 0.5)) ** 1.55,
    )

    sig_l = np.zeros(n, dtype=np.float64)
    sig_r = np.zeros(n, dtype=np.float64)
    detunes_cents = (-7.5, -2.5, +2.5, +7.5)
    vib_onset = np.clip((t - 0.25) / 0.55, 0.0, 1.0)

    for idx, m in enumerate(midi_notes):
        f_base = midi_to_hz(m)
        note_pan = -pan_spread + (2.0 * pan_spread) * (idx / max(1, len(midi_notes) - 1))
        # High notes slightly gentler so top never gets piercing
        voice_scale = amp / math.sqrt(len(midi_notes)) * (0.86 if m >= 72 else 1.0)

        for v_idx, cents in enumerate(detunes_cents):
            f_v = f_base * (2.0 ** (cents / 1200.0))
            vib_rate = 4.9 + 0.28 * v_idx + 0.11 * idx
            vib = 1.0 + 0.0032 * vib_onset * np.sin(2.0 * np.pi * vib_rate * t + v_idx * 1.3 + idx)
            ph = 2.0 * np.pi * np.cumsum(f_v * vib) / SR

            # Warm bowed string spectrum (soft filtered saw harmonics, airy & velvety)
            w = (
                1.00 * np.sin(ph)
                + 0.44 * np.sin(2.0 * ph)
                + 0.22 * np.sin(3.0 * ph)
                + 0.11 * np.sin(4.0 * ph)
                + 0.055 * np.sin(5.0 * ph)
                + 0.025 * np.sin(6.0 * ph)
            ) * (voice_scale * 0.26)
            vp = max(-0.85, min(0.85, note_pan + (v_idx - 1.5) * 0.12))
            gl, gr = _pan_gains(vp)
            sig_l += w * gl
            sig_r += w * gr

    # Subtle silky bow air layer (very soft high-mid shimmer)
    rng = np.random.default_rng(int(t0 * 1000) + 404)
    air_raw = rng.normal(0.0, 1.0, n)
    # Band-shape air noise: smooth minus ultra-smooth -> silky breath
    air_lp1 = np.convolve(air_raw, np.ones(10) / 10.0, mode="same")
    air_lp2 = np.convolve(air_raw, np.ones(56) / 56.0, mode="same")
    air = (air_lp1 - air_lp2) * (amp * 0.085)

    sig_l = (sig_l + air) * env
    sig_r = (sig_r - air * 0.85) * env
    wrap_add(buf_l, buf_r, i0, sig_l, sig_r)


def add_flute_note(buf_l, buf_r, t0, dur, midi, amp=0.075, pan=0.0, seed=1):
    """Playful bright Ghibli concert flute/woodwind voice with airy chiff attack and lyrical vibrato."""
    i0 = int(round(t0 * SR))
    tail = 0.14
    n = int(round((dur + tail) * SR))
    if n <= 0:
        return
    t = np.arange(n, dtype=np.float64) / SR
    f0 = midi_to_hz(midi)

    # Expressive vibrato blooming softly after onset
    vib_env = np.clip((t - 0.07) / 0.18, 0.0, 1.0)
    freq_t = f0 * (1.0 + 0.0048 * vib_env * np.sin(2.0 * np.pi * 5.45 * t + seed))
    ph = 2.0 * np.pi * np.cumsum(freq_t) / SR

    # Pure woody-bright flute timbre (strong singing fundamental, sweet 2nd harmonic, delicate 3rd)
    tone = (
        1.00 * np.sin(ph)
        + 0.28 * np.sin(2.0 * ph + 0.2)
        + 0.085 * np.sin(3.0 * ph)
        + 0.025 * np.sin(4.0 * ph)
    )

    # Gentle articulated flute envelope (crisp breathy onset, smooth lyrical body, warm release)
    atk = np.minimum(1.0, t / 0.024) ** 0.85
    body_fade = np.where(t <= dur, 1.0 - 0.14 * (t / max(0.05, dur)), np.exp(-(t - dur) * 18.0))
    env = atk * np.maximum(0.0, body_fade)

    # Subtle airy flute breath chiff on attack + whisper steady breath
    rng = np.random.default_rng(seed * 73 + int(t0 * 1000))
    noise = rng.normal(0.0, 1.0, n)
    n_bp = np.convolve(noise, np.ones(8) / 8.0, mode="same") - np.convolve(noise, np.ones(36) / 36.0, mode="same")
    chiff_env = np.exp(-t / 0.032) * np.minimum(1.0, t / 0.004)
    breath = n_bp * (0.26 * chiff_env + 0.045 * env)

    w = (tone * env + breath) * amp
    gl, gr = _pan_gains(pan)
    wrap_add(buf_l, buf_r, i0, w * gl, w * gr)


def add_seam_whoosh_chime(buf_l, buf_r, t_cross, to_panel, pan):
    """Crisp, joyful engine-specific dimensional-morph chime + airy portal shimmer synced to seam crossing!"""
    dur = 0.52
    pre = 0.13
    i0 = int(round((t_cross - pre) * SR))
    n = int(round((dur + pre) * SR))
    if n <= 0:
        return
    t = np.arange(n, dtype=np.float64) / SR
    env = np.sin(np.pi * np.clip(t / (dur + pre), 0.0, 1.0)) ** 1.55

    # Silky airy portal swish (band-shaped so it's breezy & luminous, never muddy)
    rng = np.random.default_rng(int(t_cross * 1000) + to_panel * 17)
    noise = rng.normal(0.0, 1.0, n)
    swish_bp = (
        np.convolve(noise, np.ones(14) / 14.0, mode="same")
        - np.convolve(noise, np.ones(80) / 80.0, mode="same")
    )
    whoosh = swish_bp * env * 0.105

    t_rel = np.maximum(0.0, t - pre)
    mask = (t >= pre).astype(np.float64)

    # Tiny universal Gemini sparkle ping right at exact seam pierce
    sparkle_ping = (
        np.sin(2.0 * np.pi * 2093.0 * t_rel) * np.exp(-t_rel * 16.0) * 0.042
        + np.sin(2.0 * np.pi * 2637.0 * t_rel) * np.exp(-t_rel * 19.0) * 0.032
    ) * np.minimum(1.0, t_rel / 0.002) * mask

    if to_panel == 1:
        # Motion Canvas: playful crisp elastic upward spring-pluck + bright pop chord!
        freq = 587.33 * (1.0 + 0.26 * np.exp(-t_rel * 17.0) * np.sin(t_rel * 62.0))
        chime = (
            np.sin(2.0 * np.pi * np.cumsum(freq) / SR) * np.exp(-t_rel * 7.5) * 0.125
            + np.sin(2.0 * np.pi * 1174.66 * t_rel) * np.exp(-t_rel * 10.5) * 0.065
        ) * np.minimum(1.0, t_rel / 0.003) * mask
    elif to_panel == 2:
        # Three.js: crystalline staggered WebGL starlight bell arpeggio (C6-E6-G6-C7)!
        chime = np.zeros(n, dtype=np.float64)
        for k, f_hz in enumerate((1046.50, 1318.51, 1567.98, 2093.00)):
            tk = np.maximum(0.0, t_rel - k * 0.026)
            mk = (t_rel >= k * 0.026).astype(np.float64)
            chime += (
                np.sin(2.0 * np.pi * f_hz * tk) * np.exp(-tk * (6.2 + k * 0.8))
                * np.minimum(1.0, tk / 0.002) * mk * (0.068 - k * 0.008)
            )
    elif to_panel == 3:
        # Blender: lush cinematic Fmaj9 orchestral bell-chord swell!
        chime = (
            np.sin(2.0 * np.pi * 349.23 * t_rel) * 0.085
            + np.sin(2.0 * np.pi * 523.25 * t_rel) * 0.075
            + np.sin(2.0 * np.pi * 880.00 * t_rel) * 0.060
            + np.sin(2.0 * np.pi * 1046.50 * t_rel) * 0.048
        ) * (1.0 - np.exp(-t_rel * 22.0)) * np.exp(-t_rel * 3.6) * mask
    else:
        # Python watercolor: organic warm wooden marimba + sunlit droplet fifth (A4-D5-F5-A5)!
        chime = np.zeros(n, dtype=np.float64)
        for k, f_hz in enumerate((440.00, 587.33, 698.46, 880.00)):
            tk = np.maximum(0.0, t_rel - k * 0.022)
            mk = (t_rel >= k * 0.022).astype(np.float64)
            chime += (
                (np.sin(2.0 * np.pi * f_hz * tk) + 0.18 * np.sin(2.0 * np.pi * 4.0 * f_hz * tk) * np.exp(-tk * 35.0))
                * np.exp(-tk * 9.5) * np.minimum(1.0, tk / 0.002) * mk * (0.078 - k * 0.010)
            )

    sig = whoosh + chime + sparkle_ping
    gl, gr = _pan_gains(pan)
    # Slight opposite-ear shimmer gives luxurious stereo width to the portal chime
    sig_l = sig * gl + sparkle_ping * gr * 0.35
    sig_r = sig * gr + sparkle_ping * gl * 0.35
    wrap_add(buf_l, buf_r, i0, sig_l, sig_r)


def apply_warm_hall_reflections(buf_l, buf_r, wet=0.125):
    """Subtle circularly-wrapped stereo early reflections for warm studio depth on the musical bus."""
    N = len(buf_l)
    rev_l = np.zeros(N, dtype=np.float64)
    rev_r = np.zeros(N, dtype=np.float64)
    # Prime-like delay taps in ms with gentle stereo cross-diffusion
    taps = [
        (0.023, 0.34, False),
        (0.041, 0.27, True),
        (0.067, 0.21, False),
        (0.097, 0.15, True),
        (0.139, 0.10, False),
    ]
    for d_sec, gain, swap in taps:
        shift = int(round(d_sec * SR))
        if swap:
            rev_l += np.roll(buf_r, shift) * gain
            rev_r += np.roll(buf_l, shift) * gain
        else:
            rev_l += np.roll(buf_l, shift) * gain
            rev_r += np.roll(buf_r, shift) * gain

    # Warm gentle high-frequency damping on reflections so reverb stays silky, never metallic
    k = np.ones(7, dtype=np.float64) / 7.0
    rev_l = np.convolve(np.concatenate([rev_l[-3:], rev_l, rev_l[:3]]), k, mode="valid")
    rev_r = np.convolve(np.concatenate([rev_r[-3:], rev_r, rev_r[:3]]), k, mode="valid")
    return buf_l + rev_l * wet, buf_r + rev_r * wet


def main():
    with open(SPEC_PATH, "r", encoding="utf-8") as f:
        spec = json.load(f)

    dur = float(spec["meta"]["duration"])  # exact 14.000s
    N = int(round(dur * SR))               # exact 672,000 samples

    # Separate music bus (gets warm studio room sheen) and foley bus (stays crisp & spatial)
    ML = np.zeros(N, dtype=np.float64)
    MR = np.zeros(N, dtype=np.float64)

    # 1. Breezy Ghibli Sky Adventure Chord Progression (120 BPM = 0.5s/beat, 28 beats = 14.000s)
    beat = 0.5
    chords = [
        (0,  [53, 60, 64, 69]),  # Fmaj7  (Python watercolor lift-off)
        (4,  [52, 60, 64, 67]),  # C/E    (Motion Canvas elastic pop)
        (8,  [50, 57, 60, 65]),  # Dm7    (Three.js WebGL bloom)
        (12, [46, 53, 58, 62]),  # Bbmaj7 (Blender 360° loop climb!)
        (16, [48, 55, 60, 65]),  # C9sus4 (Banking turn into return!)
        (20, [53, 60, 64, 69]),  # Fmaj7  (Hero Close-Up Return Swoop!)
        (24, [46, 53, 58, 64]),  # Bbmaj9 (Gliding home through Motion Canvas -> Python)
        (26, [48, 55, 60, 64]),  # C6     (Warm resolution back to Fmaj7 at t=0!)
    ]
    for b_start, notes in chords:
        t_c = b_start * beat
        for idx, m in enumerate(notes):
            add_felt_piano_note(ML, MR, t_c + idx * 0.085, 1.55, m, amp=0.068, pan=-0.26 + idx * 0.17)
        if b_start < 24:
            for idx, m in enumerate(notes[1:]):
                add_felt_piano_note(ML, MR, t_c + 1.0 + idx * 0.115, 0.92, m, amp=0.050, pan=0.22 - idx * 0.16)

    # 2. Joyful Soaring Felt-Piano + Celesta Lead Melody
    melody = [
        # Pass 1: playful ascending flight across Python -> Motion Canvas -> Three.js
        (0.5, 72, 0.45), (1.0, 74, 0.45), (1.5, 77, 0.9),   # C5-D5-F5
        (2.5, 76, 0.45), (3.0, 74, 0.45), (3.5, 72, 0.8),   # E5-D5-C5
        (4.5, 74, 0.45), (5.0, 77, 0.45), (5.5, 81, 0.9),   # D5-F5-A5 (elastic bounce!)
        (6.5, 79, 0.45), (7.0, 77, 0.45), (7.5, 76, 0.8),   # G5-F5-E5
        (8.5, 77, 0.45), (9.0, 79, 0.45), (9.5, 81, 0.9),   # F5-G5-A5 (Three.js shimmer)
        # Blender 360° Loop-de-Loop soaring apex!
        (10.5, 84, 0.5), (11.0, 86, 0.5), (11.5, 89, 1.15), # C6-D6-F6 (loop peak!)
        (12.75, 86, 0.45), (13.25, 84, 0.45), (13.75, 81, 0.8),
        # Banking turn -> Hero Close-Up Return Swoop!
        (15.0, 79, 0.5), (15.5, 81, 0.5), (16.0, 84, 0.9),
        (17.5, 81, 0.45), (18.0, 79, 0.45), (18.5, 77, 0.9),
        (20.0, 81, 0.45), (20.5, 84, 0.45), (21.0, 86, 0.9), # Hero close-up wave!
        (22.5, 84, 0.45), (23.0, 81, 0.45), (23.5, 79, 0.8),
        (24.5, 77, 0.5),  (25.0, 74, 0.5),  (25.5, 72, 0.9), # Gentle sunset glide out!
        (26.5, 74, 0.45), (27.0, 76, 0.55),                  # Clean pickup into beat 0!
    ]
    for b, m, d in melody:
        t_m = b * beat
        add_felt_piano_note(ML, MR, t_m, d * beat, m, amp=0.098, pan=0.08)
        add_celesta_note(ML, MR, t_m, m + 12 if m < 80 else m, amp=0.048, pan=-0.14)

    # 3. Shimmering Concert Harp Arpeggio Glissandos (strictly F Major / pentatonic!)
    # Opening lift-off shimmer (Fmaj9 sweep L->R)
    add_harp_glissando(ML, MR, 0.04, 0.46, [65, 67, 69, 72, 74, 77, 81, 84], amp=0.048, pan_start=-0.62, pan_end=0.35)
    # Three.js sparkle bloom (Dm9 -> Fmaj7 sweep)
    add_harp_glissando(ML, MR, 3.04, 0.44, [62, 65, 69, 72, 74, 77, 81, 84, 86], amp=0.046, pan_start=-0.20, pan_end=0.58)
    # Soaring ascent into Blender 360° loop-de-loop (golden Bbmaj9 -> Fmaj9 sweep!)
    add_harp_glissando(ML, MR, 4.72, 0.62, [58, 62, 65, 69, 72, 74, 77, 81, 84, 86, 89], amp=0.056, pan_start=-0.35, pan_end=0.68)
    # Loop exit & banking turn sparkle cascade (C9sus4 -> Fmaj9 sweep R->L!)
    add_harp_glissando(ML, MR, 7.45, 0.56, [89, 86, 84, 81, 79, 77, 74, 72, 69], amp=0.048, pan_start=0.65, pan_end=-0.25)
    # Hero close-up bloom shimmer
    add_harp_glissando(ML, MR, 9.95, 0.46, [65, 69, 72, 74, 77, 81, 84, 86], amp=0.045, pan_start=0.42, pan_end=-0.42)
    # Seamless loop-home rising mist (resolving smoothly across 14.000s into beat 0!)
    add_harp_glissando(ML, MR, 13.18, 0.62, [60, 64, 67, 69, 72, 74, 76, 79, 81], amp=0.044, pan_start=-0.50, pan_end=0.25)

    # 4. Warm Airy Ensemble String-Pad Swells rising through Blender 360° Loop (t = 5.0..7.5s) + gentle return cushion!
    # Main cinematic swell soaring into the inverted 360° loop apex (t = 6.13s)!
    add_string_swell(ML, MR, 4.75, 2.25, [53, 58, 62, 69, 77], amp=0.072, peak_pos=0.62, pan_spread=0.60)
    # Luminous follow-through swell curving gracefully out of the loop into the banking turn (t = 6.15..8.15s)
    add_string_swell(ML, MR, 6.15, 2.05, [55, 60, 65, 69, 72], amp=0.062, peak_pos=0.38, pan_spread=0.58)
    # Gentle heartwarming string breath under the Hero Return Pass (t = 9.5..12.8s)
    add_string_swell(ML, MR, 9.50, 3.30, [53, 60, 65, 69], amp=0.036, peak_pos=0.45, pan_spread=0.52)

    # 5. Playful Bright Flute / Woodwind Counter-Melody during Close-Up Return Pass (t = 8.6..13.5s)!
    # Strictly diatonic F Major (F=5, G=7, A=9, Bb=10, C=0, D=2, E=4) dancing gracefully in 3rds/6ths around the lead!
    flute_phrase = [
        # (t_start, dur, midi, amp, pan)
        # Playful pickup dancing as Hakimi banks out of Blender toward the camera!
        (8.62, 0.22, 84, 0.068,  0.34),  # C6
        (8.84, 0.22, 86, 0.072,  0.30),  # D6
        (9.08, 0.42, 84, 0.070,  0.26),  # C6
        (9.52, 0.22, 81, 0.066,  0.22),  # A5
        (9.74, 0.22, 84, 0.072,  0.18),  # C6
        # Sparkling upper-register Ghibli answer over hero close-up wave!
        (9.98, 0.24, 89, 0.076,  0.12),  # F6 (joyful leap!)
        (10.24, 0.22, 88, 0.074,  0.06), # E6
        (10.48, 0.34, 86, 0.074,  0.00), # D6
        (10.84, 0.28, 84, 0.070, -0.06), # C6
        # Playful skipping ornament as she morphs from Three.js -> Motion Canvas!
        (11.16, 0.14, 81, 0.068, -0.12), # A5
        (11.30, 0.14, 82, 0.066, -0.15), # Bb5 (diatonic F-major grace!)
        (11.44, 0.22, 81, 0.070, -0.18), # A5
        (11.68, 0.26, 79, 0.068, -0.22), # G5
        (11.96, 0.36, 81, 0.072, -0.26), # A5
        # Sweet sunset gliding cadence back into watercolor Python!
        (12.36, 0.24, 84, 0.068, -0.30), # C6
        (12.62, 0.24, 82, 0.064, -0.34), # Bb5
        (12.88, 0.30, 81, 0.066, -0.38), # A5
        (13.20, 0.36, 79, 0.062, -0.30), # G5 (warm sigh resolving into F5 at loop start!)
    ]
    for idx, (tf, df, mf, af, pf) in enumerate(flute_phrase):
        add_flute_note(ML, MR, tf, df, mf, amp=af, pan=pf, seed=idx + 11)

    # 6. Crisp, Joyful Engine-Specific Seam-Crossing Chimes (on music bus for cohesive studio blend!)
    for cr in spec["seam_crossings"]:
        pan_c = (cr["seam_x"] / 1920.0) * 2.0 - 1.0
        add_seam_whoosh_chime(ML, MR, cr["t"], cr["to_panel"], pan_c)

    # Glue the acoustic Ghibli orchestra with gentle circularly-wrapped early reflections
    ML, MR = apply_warm_hall_reflections(ML, MR, wet=0.125)

    # 7. Spatial Vintage Biplane Propeller Purr & Silky Summer Sky Breeze (tracks Hakimi's X pan & Z depth!)
    t_arr = np.arange(N, dtype=np.float64) / SR
    frames = spec["frames"]
    f_ts = np.array([fr["t"] for fr in frames], dtype=np.float64)
    f_sx = np.array([fr["screen_x"] for fr in frames], dtype=np.float64)
    f_depth = np.array([fr["depth"] for fr in frames], dtype=np.float64)
    f_spd = np.array([fr["speed"] for fr in frames], dtype=np.float64)

    sx_t = np.interp(t_arr, f_ts, f_sx)
    depth_t = np.interp(t_arr, f_ts, f_depth)
    spd_t = np.interp(t_arr, f_ts, f_spd)

    # Smooth proximity curve (warmer & fuller during Close-Up Return Pass, silky fade off-screen!)
    vis_env = np.clip(1.0 - np.maximum(0.0, np.abs(sx_t - 960.0) - 940.0) / 220.0, 0.0, 1.0)
    prox = np.clip((28.0 / np.maximum(14.0, depth_t)) ** 1.30, 0.72, 1.95) * vis_env
    pan_t = np.clip((sx_t / 1920.0) * 2.0 - 1.0, -0.82, 0.82)

    # Warm vintage biplane rotary purr (smooth acoustic presence, zero harsh buzz!)
    prop_freq = 70.0 + spd_t * 1.40 + (28.0 - depth_t) * 0.42
    prop_phase = 2.0 * np.pi * np.cumsum(prop_freq) / SR
    prop_sig = (
        0.58 * np.sin(prop_phase)
        + 0.28 * np.sin(2.0 * prop_phase)
        + 0.11 * np.sin(3.0 * prop_phase)
    ) * (0.038 * prox)

    # Silky summer sky breeze (two-stage triangular-smoothed airy wind, circularly padded!)
    rng = np.random.default_rng(777)
    wind_raw = rng.normal(0.0, 1.0, N)
    k_w = np.ones(45, dtype=np.float64) / 45.0
    w1 = np.convolve(np.concatenate([wind_raw[-22:], wind_raw, wind_raw[:22]]), k_w, mode="valid")
    wind_filt = np.convolve(np.concatenate([w1[-22:], w1, w1[:22]]), k_w, mode="valid")
    # Gentle slow summer breeze swell
    breeze_mod = 1.0 + 0.15 * np.sin(2.0 * np.pi * (t_arr / dur) * 2.0)
    wind_sig = wind_filt * (0.032 + 0.034 * prox) * breeze_mod

    gl_t = np.sqrt(0.5 * (1.0 - pan_t))
    gr_t = np.sqrt(0.5 * (1.0 + pan_t))
    L = ML + (prop_sig + wind_sig) * gl_t
    R = MR + (prop_sig + wind_sig) * gr_t

    # Ultra-clean clickless loop seam micro-fade (18ms cosine taper preserves continuous circular reverb tail!)
    fade_n = int(0.018 * SR)
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, fade_n))
    L[:fade_n] *= ramp
    R[:fade_n] *= ramp
    L[-fade_n:] *= ramp[::-1]
    R[-fade_n:] *= ramp[::-1]

    # Transparent musical soft-saturation & peak normalization cleanly to -1.5 dBFS
    stereo = np.stack([L, R], axis=-1)
    # Remove any sub-Hz DC offset
    stereo -= np.mean(stereo, axis=0, keepdims=True)
    stereo = np.tanh(stereo * 1.12)
    peak = float(np.max(np.abs(stereo)))
    if peak > 1e-6:
        stereo = stereo * (0.84 / peak)

    pcm = np.clip(np.round(stereo * 32767.0), -32767, 32767).astype(np.int16)
    os.makedirs(os.path.dirname(WAV_PATH), exist_ok=True)
    with wave.open(WAV_PATH, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Synthesized {WAV_PATH} ({N/SR:.3f}s stereo {SR}Hz, {os.path.getsize(WAV_PATH)/1024:.0f} KB, peak={peak:.3f})")


if __name__ == "__main__":
    main()
