#!/usr/bin/env python3
"""
Panel 4 — Genuine Blender 5.1 Cycles Metal GPU Feature-Film 3D Renderer (bpy).
Renders strip x in [1380, 1920] (540x1080 via render.use_border + use_crop_to_border = 3.55x faster!)
with EXACT camera frustum, shared hill_height(x, z), fluffy cumulus-sculpted Miyazaki/Pixar clouds,
real 3D biplane_red.glb + armature-posed hakimi_rigged.glb (head turn, waving arm, slipstream hair/tail,
curved glass windscreen, brass goggles w/ snug leather strap, crimson scarf, golden Nano Banana + star halo),
picturesque Ghibli hillside cottage & white picket fence, 3-tone dappled stylized trees,
28,000 grass blades (foreground wind-swaying + persistent-BVH midground), multi-color sculpted wildflowers,
5 animated 3D butterflies, and silky 3D skywriting loop ribbon!

Run via Blender 4.2+ / 5.1:
  blender -b --python panel4_blender/render_blender.py -- --preview --spp=14
  blender -b --python panel4_blender/render_blender.py -- --full --spp=14
"""
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import json
import math
import os
import sys
import time
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(ROOT, "spec", "flight_spec.json")
MODELS_DIR = os.path.join(ROOT, "panel3_threejs", "public", "assets", "models")
OUT_DIR = os.path.join(ROOT, "renders", "p4_blender")
PREVIEW_DIR = os.path.join(ROOT, "preview")

STRIP_X0 = 1380  # 1380..1920 -> 540x1080 (60px bleed left of seam x=1440!)
FULL_W = 1920
FULL_H = 1080


def to_bl(p):
    """Canonical Three.js (x, y, z) -> Blender (x, -z, y)."""
    return Vector((float(p[0]), -float(p[2]), float(p[1])))


def smoothstep(edge0, edge1, x):
    if edge1 == edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / float(edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def hill_height(x, z):
    """Exact shared rolling Ghibli hill height (canonical Y)."""
    ridge = (
        2.35
        + 1.15 * math.sin(0.145 * x + 0.55)
        + 0.55 * math.cos(0.29 * x - 0.65)
        + 0.25 * math.sin(0.07 * x + 1.8)
    )
    z_profile = math.exp(-((z - 1.5) / 14.0) ** 2)
    gentle_slope = 0.22 * math.sin(0.16 * z + 0.3)
    return -0.9 + ridge * (0.45 + 0.72 * z_profile) + gentle_slope


def distant_hill_height(x):
    return (
        3.9
        + 1.25 * math.sin(0.095 * x - 0.7)
        + 0.72 * math.cos(0.21 * x + 1.1)
        + 0.35 * math.sin(0.37 * x)
    )


def enable_metal_gpu():
    """Enable GPU rendering (Metal on Apple Silicon, OPTIX/CUDA on NVIDIA, fallback to CPU)."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == backend]
            if devs:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                if backend == "METAL" and hasattr(prefs, "metalrt"):
                    prefs.metalrt = "ON"
                return True
        except Exception:
            continue
    return False


def setup_render(sc, spp=14, use_gpu=True):
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU" if use_gpu else "CPU"
    sc.cycles.samples = spp
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.045
    sc.cycles.adaptive_min_samples = 6
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.denoising_use_gpu = True
    sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    sc.cycles.denoising_prefilter = "FAST"
    sc.cycles.max_bounces = 3
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 1
    sc.cycles.transmission_bounces = 2
    sc.cycles.volume_bounces = 0
    sc.cycles.transparent_max_bounces = 4
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.sample_clamp_indirect = 3.5
    sc.cycles.use_animated_seed = False  # Fixed seed keeps cloud/grass denoising temporally rock-solid!
    sc.render.use_persistent_data = True
    sc.render.use_motion_blur = False

    sc.render.resolution_x = FULL_W
    sc.render.resolution_y = FULL_H
    sc.render.resolution_percentage = 100
    sc.render.use_border = True
    sc.render.use_crop_to_border = True
    sc.render.border_min_x = STRIP_X0 / FULL_W
    sc.render.border_max_x = 1.0
    sc.render.border_min_y = 0.0
    sc.render.border_max_y = 1.0

    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.compression = 15

    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = 0.05


def setup_world_sky(sc):
    world = bpy.data.worlds.new("GhibliSky")
    sc.world = world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.05

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "B_SPLINE"
    # World Generated.Z is raw ray direction Z: 0.00 at horizon -> ~0.33 at top of 36deg vertical FOV frame!
    el0 = ramp.color_ramp.elements[0]
    el0.position = 0.01
    el0.color = (0.30, 0.58, 0.88, 1.0)  # Luminous airy summer horizon
    el1 = ramp.color_ramp.elements[1]
    el1.position = 0.14
    el1.color = (0.055, 0.25, 0.72, 1.0)  # Vibrant Ghibli cerulean mid-sky
    el2 = ramp.color_ramp.elements.new(0.30)
    el2.color = (0.018, 0.10, 0.46, 1.0)  # Deep rich sapphire zenith (white clouds & 3D loop POP!)

    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def setup_camera_and_lights(sc, spec):
    cam_data = bpy.data.cameras.new("MainCam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = spec["camera"]["blender_sensor_height_mm"]
    cam_data.lens = spec["camera"]["blender_lens_mm"]
    cam_data.clip_start = 0.2
    cam_data.clip_end = 260.0

    cam_obj = bpy.data.objects.new("MainCam", cam_data)
    sc.collection.objects.link(cam_obj)
    cam_pos = to_bl(spec["camera"]["pos"])
    cam_tgt = to_bl(spec["camera"]["target"])
    cam_obj.location = cam_pos
    cam_obj.rotation_euler = (cam_tgt - cam_pos).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam_obj

    # Warm crisp afternoon Ghibli Sun casting rich directional shadows across cumulus clouds & meadow!
    sun_data = bpy.data.lights.new("SunKey", type="SUN")
    sun_data.energy = 4.6
    sun_data.color = (1.0, 0.925, 0.79)
    sun_data.angle = math.radians(2.4)
    sun_obj = bpy.data.objects.new("SunKey", sun_data)
    sc.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = Euler((math.radians(52), math.radians(16), math.radians(-38)), "XYZ")

    # Soft cool sky fill so cloud undersides stay dreamy periwinkle-lavender, never muddy black!
    fill_data = bpy.data.lights.new("SkyFill", type="AREA")
    fill_data.energy = 360.0
    fill_data.color = (0.72, 0.84, 1.0)
    fill_data.size = 24.0
    fill_obj = bpy.data.objects.new("SkyFill", fill_data)
    sc.collection.objects.link(fill_obj)
    fill_obj.location = Vector((12.0, -24.0, 14.0))
    fill_obj.rotation_euler = (Vector((12.0, 0.0, 6.0)) - fill_obj.location).to_track_quat("-Z", "Y").to_euler()


def _fbm3(pts, freq=0.95, octaves=4):
    """Fast vectorized deterministic 3D ridged billow fBm for genuine cauliflower cumulus cloud sculpting."""
    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    val = np.zeros(len(pts), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    f = freq
    for o in range(octaves):
        p1 = o * 1.91 + 0.41
        p2 = o * 2.47 + 1.17
        p3 = o * 1.37 + 2.53
        n = (
            np.sin(x * f + p1) * np.cos(y * f * 1.13 + p2)
            + np.sin(y * f * 0.91 + p2) * np.cos(z * f * 1.07 + p3)
            + np.sin(z * f * 1.21 + p3) * np.cos(x * f * 0.87 + p1)
        ) / 3.0
        # Rounded puffy billow crests + pinched crevices (classic Pixar/Ghibli cumulus!)
        billow = 1.0 - np.abs(n) * 1.65
        val += amp * (0.45 * n + 0.55 * billow)
        norm += amp
        amp *= 0.52
        f *= 2.02
    val = val / max(norm, 1e-6)
    return val - float(np.mean(val))


def make_cloud_material():
    """
    Fluffy Pixar/Miyazaki sculpted cloud shader:
    - Voronoi Smooth F1 billow puffs + multi-octave 3D Noise cotton bump (ZERO smooth plastic clay!)
    - Rich warm cream-peach sunlit top vs soft periwinkle-lavender shadow color ramp
    - Soft subsurface scattering + velvety sheen (fast surface shader, volume_bounces=0!)
    """
    mat = bpy.data.materials.new("SculptedCloudMat")
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    # Fast multi-octave 3D Noise cotton bump (zero slow 27-cell Smooth-F1 Voronoi & zero heavy Random-Walk SSS!)
    bsdf.inputs["Roughness"].default_value = 0.97
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.02
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.68
    if "Sheen Roughness" in bsdf.inputs:
        bsdf.inputs["Sheen Roughness"].default_value = 0.85

    texc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # Sun-direction dot product perturbed by puffy billow noise for warm cream-peach tops vs lavender-periwinkle shadows!
    sun_dot = nt.nodes.new("ShaderNodeVectorMath")
    sun_dot.operation = "DOT_PRODUCT"
    sun_dot.inputs[1].default_value = (0.36, -0.34, 0.87)

    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = 0.72
    noise_macro.inputs["Detail"].default_value = 5.0
    noise_macro.inputs["Roughness"].default_value = 0.65

    noise_mid = nt.nodes.new("ShaderNodeTexNoise")
    noise_mid.inputs["Scale"].default_value = 1.95
    noise_mid.inputs["Detail"].default_value = 5.0
    noise_mid.inputs["Roughness"].default_value = 0.68

    noise_fine = nt.nodes.new("ShaderNodeTexNoise")
    noise_fine.inputs["Scale"].default_value = 5.2
    noise_fine.inputs["Detail"].default_value = 3.0
    noise_fine.inputs["Roughness"].default_value = 0.65

    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = -0.58
    map_r.inputs["From Max"].default_value = 0.90
    map_r.inputs["To Min"].default_value = 0.0
    map_r.inputs["To Max"].default_value = 1.0

    # Combine sun angle + billow lobes to sculpt rich sunlit cream crests & periwinkle crevices!
    n_bias = nt.nodes.new("ShaderNodeMapRange")
    n_bias.inputs["From Min"].default_value = 0.22
    n_bias.inputs["From Max"].default_value = 0.80
    n_bias.inputs["To Min"].default_value = -0.24
    n_bias.inputs["To Max"].default_value = 0.24

    mix_lit = nt.nodes.new("ShaderNodeMath")
    mix_lit.operation = "ADD"

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "B_SPLINE"
    e0 = ramp.color_ramp.elements[0]
    e0.position = 0.08
    e0.color = (0.50, 0.63, 0.94, 1.0)    # Dreamy Miyazaki periwinkle-lavender shadow underside
    e1 = ramp.color_ramp.elements[1]
    e1.position = 0.45
    e1.color = (0.89, 0.93, 0.99, 1.0)    # Cool airy mid-cloud
    e2 = ramp.color_ramp.elements.new(0.72)
    e2.color = (1.0, 0.975, 0.92, 1.0)    # Warm creamy sunlit white
    e3 = ramp.color_ramp.elements.new(0.93)
    e3.color = (1.0, 0.915, 0.78, 1.0)    # Sunlit warm cream-peach Miyazaki crest!

    # Multi-scale tactile cotton bump (macro billows + mid puffs + fine cotton fuzz)
    b_mix1 = nt.nodes.new("ShaderNodeMath")
    b_mix1.operation = "MULTIPLY_ADD"
    b_mix1.inputs[1].default_value = 0.55
    b_mix2 = nt.nodes.new("ShaderNodeMath")
    b_mix2.operation = "MULTIPLY_ADD"
    b_mix2.inputs[1].default_value = 0.26

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.54
    bump.inputs["Distance"].default_value = 0.26

    # Soft airy rim scatter glow (replaces heavy SSS with crisp Ghibli sunlit translucency!)
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.40
    em_ramp = nt.nodes.new("ShaderNodeValToRGB")
    em_ramp.color_ramp.elements[0].position = 0.0
    em_ramp.color_ramp.elements[0].color = (0.64, 0.74, 0.96, 1.0)
    em_ramp.color_ramp.elements[1].position = 1.0
    em_ramp.color_ramp.elements[1].color = (1.0, 0.95, 0.86, 1.0)

    nt.links.new(texc.outputs["Object"], noise_macro.inputs["Vector"])
    nt.links.new(texc.outputs["Object"], noise_mid.inputs["Vector"])
    nt.links.new(texc.outputs["Object"], noise_fine.inputs["Vector"])

    nt.links.new(geom.outputs["Normal"], sun_dot.inputs[0])
    nt.links.new(sun_dot.outputs["Value"], map_r.inputs["Value"])
    nt.links.new(noise_mid.outputs["Fac"], n_bias.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], mix_lit.inputs[0])
    nt.links.new(n_bias.outputs["Result"], mix_lit.inputs[1])
    nt.links.new(mix_lit.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    nt.links.new(noise_mid.outputs["Fac"], b_mix1.inputs[0])
    nt.links.new(noise_macro.outputs["Fac"], b_mix1.inputs[2])
    nt.links.new(noise_fine.outputs["Fac"], b_mix2.inputs[0])
    nt.links.new(b_mix1.outputs["Value"], b_mix2.inputs[2])
    nt.links.new(b_mix2.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    if "Emission Color" in bsdf.inputs:
        nt.links.new(lw.outputs["Facing"], em_ramp.inputs["Fac"])
        nt.links.new(em_ramp.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.14

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def build_sculpted_clouds(sc, spec):
    """
    Build fluffy cauliflower-cumulus 3D clouds aligned to spec['clouds']!
    Adds deterministic clustered cumulus sub-puffs inside each spec puff envelope,
    evaluates Metaballs into real meshes, and sculpts 4-octave ridged billow displacement
    so every cloud silhouette & surface looks genuinely tactile and cinema-fluffy!
    """
    cloud_mat = make_cloud_material()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    rng = np.random.default_rng(7724)

    for c in spec["clouds"]:
        is_ribbon = c["id"] == "cloud_horizon_ribbon"
        puffs = [p for p in c["projected"] if p["world"][0] > 4.0]
        if not puffs:
            continue

        mball = bpy.data.metaballs.new(f"MB_{c['id']}")
        mball.resolution = 0.35 if not is_ribbon else 0.48
        mball.render_resolution = 0.35 if not is_ribbon else 0.48
        mball.threshold = 0.62
        mb_obj = bpy.data.objects.new(f"TempMB_{c['id']}", mball)
        sc.collection.objects.link(mb_obj)

        for p in puffs:
            base_co = to_bl(p["world"])
            r = float(p["radius"]) * 1.02
            el = mball.elements.new(type="ELLIPSOID" if is_ribbon else "BALL")
            el.co = base_co
            el.radius = r
            if is_ribbon:
                el.size_x = 2.35
                el.size_y = 0.95
                el.size_z = 0.58
            el.stiffness = 2.0

            # Cluster 7 smaller cauliflower cumulus sub-puffs around each hero puff (staying inside seam silhouette!)
            if not is_ribbon:
                for k in range(7):
                    ang = k * (2.0 * math.pi / 7.0) + float(rng.uniform(-0.25, 0.25))
                    elev = float(rng.uniform(-0.22, 0.72))  # More billowy crown puffs on top & sides!
                    dist = r * float(rng.uniform(0.38, 0.56))
                    ox = math.cos(ang) * math.cos(elev) * dist
                    oy = math.sin(ang) * math.cos(elev) * dist * 0.65
                    oz = math.sin(elev) * dist
                    sub = mball.elements.new(type="BALL")
                    sub.co = base_co + Vector((ox, oy, oz))
                    sub.radius = r * float(rng.uniform(0.38, 0.56))
                    sub.stiffness = 2.2
            else:
                # Subtle puffy crown ripples along horizon cloud band
                for ox_s in (-0.85, 0.85):
                    sub = mball.elements.new(type="BALL")
                    sub.co = base_co + Vector((ox_s * r * 0.45, 0.0, r * float(rng.uniform(0.18, 0.34))))
                    sub.radius = r * float(rng.uniform(0.45, 0.62))
                    sub.stiffness = 2.0

        depsgraph.update()
        eval_obj = mb_obj.evaluated_get(depsgraph)
        mesh = bpy.data.meshes.new_from_object(eval_obj)
        mesh.name = f"CloudMesh_{c['id']}"
        bpy.data.objects.remove(mb_obj, do_unlink=True)
        bpy.data.metaballs.remove(mball)

        n_verts = len(mesh.vertices)
        if n_verts > 0:
            coords = np.empty(n_verts * 3, dtype=np.float32)
            norms = np.empty(n_verts * 3, dtype=np.float32)
            mesh.vertices.foreach_get("co", coords)
            mesh.vertices.foreach_get("normal", norms)
            coords = coords.reshape(-1, 3)
            norms = norms.reshape(-1, 3)

            amp = 0.42 if not is_ribbon else 0.18
            freq = 1.05 if not is_ribbon else 1.20
            disp = _fbm3(coords, freq=freq, octaves=4) * amp
            top_boost = np.clip(norms[:, 2] * 0.42 + 0.88, 0.52, 1.28)
            coords += norms * (disp * top_boost)[:, None]
            mesh.vertices.foreach_set("co", coords.ravel())
            mesh.update()

        for poly in mesh.polygons:
            poly.use_smooth = True
        mesh.materials.append(cloud_mat)
        cloud_obj = bpy.data.objects.new(f"Cloud_{c['id']}", mesh)
        sc.collection.objects.link(cloud_obj)


def make_foliage_material(name, base_col, sub_col, bump_scale=2.8):
    """Rich 3-tone dappled Ghibli tree foliage shader with fast multi-octave leaf-cluster bump."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.85
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.10

    texc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = bump_scale
    noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Roughness"].default_value = 0.70

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (*sub_col, 1.0)
    ramp.color_ramp.elements[1].position = 0.70
    ramp.color_ramp.elements[1].color = (*base_col, 1.0)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.76
    bump.inputs["Distance"].default_value = 0.16

    nt.links.new(texc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _make_bumpy_cluster(name, radius, loc, scale_xyz, mat, seed, sc):
    """Create an organic bumpy leaf cluster mesh (never a smooth bowling-ball sphere!)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=radius)
    for v in bm.verts:
        p = v.co
        sx, sy, sz = p.x * 2.5 + seed, p.y * 2.5 + seed * 1.7, p.z * 2.5 - seed * 0.9
        n = (math.sin(sx) * math.cos(sy) + math.sin(sy) * math.cos(sz) + math.sin(sz) * math.cos(sx)) / 3.0
        v.co *= (1.0 + 0.18 * n)
        v.co.x *= scale_xyz[0]
        v.co.y *= scale_xyz[1]
        v.co.z *= scale_xyz[2]
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    sc.collection.objects.link(obj)
    return obj


def build_ghibli_cottage_and_fence(sc):
    """
    Build a picturesque, finely proportioned white-walled red-roofed Ghibli hillside cottage
    in charming 3/4 perspective (angled -36° so both sunlit stucco front & gabled side wall read crisply!),
    with warm terracotta shingle roof, dark walnut timber frames & shutters, glowing mullioned windows,
    arched front door, stone chimney, and a clearly visible white wooden picket fence curving across the ridge!
    """
    cx, cz = 16.55, -6.05
    cy = hill_height(cx, cz)
    cottage_root = bpy.data.objects.new("GhibliCottage", None)
    cottage_root.location = to_bl([cx, cy, cz])
    cottage_root.rotation_euler = (0.0, 0.0, math.radians(-36.0))
    cottage_root.scale = (0.78, 0.78, 0.78)
    sc.collection.objects.link(cottage_root)

    # Materials
    stucco_mat = bpy.data.materials.new("CottageStucco")
    nt = stucco_mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.98, 0.95, 0.88, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.88
    texc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 8.0
    ns.inputs["Detail"].default_value = 4.0
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.14
    nt.links.new(texc.outputs["Object"], ns.inputs["Vector"])
    nt.links.new(ns.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])

    roof_mat = bpy.data.materials.new("CottageTerracottaRoof")
    nt = roof_mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.70
    texc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 5.2
    brick.inputs["Mortar Size"].default_value = 0.032
    brick.inputs["Color1"].default_value = (0.76, 0.19, 0.11, 1.0)
    brick.inputs["Color2"].default_value = (0.62, 0.14, 0.09, 1.0)
    brick.inputs["Mortar"].default_value = (0.34, 0.09, 0.06, 1.0)
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.42
    nt.links.new(texc.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(brick.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])

    timber_mat = bpy.data.materials.new("CottageTimber")
    t_b = timber_mat.node_tree.nodes.get("Principled BSDF")
    t_b.inputs["Base Color"].default_value = (0.20, 0.10, 0.055, 1.0)
    t_b.inputs["Roughness"].default_value = 0.78

    shutter_mat = bpy.data.materials.new("CottageShutters")
    sh_b = shutter_mat.node_tree.nodes.get("Principled BSDF")
    sh_b.inputs["Base Color"].default_value = (0.20, 0.44, 0.40, 1.0)
    sh_b.inputs["Roughness"].default_value = 0.72

    stone_mat = bpy.data.materials.new("CottageStone")
    st_b = stone_mat.node_tree.nodes.get("Principled BSDF")
    st_b.inputs["Base Color"].default_value = (0.58, 0.54, 0.48, 1.0)
    st_b.inputs["Roughness"].default_value = 0.92

    win_mat = bpy.data.materials.new("CottageWindowGlass")
    w_b = win_mat.node_tree.nodes.get("Principled BSDF")
    w_b.inputs["Base Color"].default_value = (1.0, 0.88, 0.56, 1.0)
    w_b.inputs["Roughness"].default_value = 0.16
    if "Emission Color" in w_b.inputs:
        w_b.inputs["Emission Color"].default_value = (1.0, 0.86, 0.50, 1.0)
        w_b.inputs["Emission Strength"].default_value = 0.85

    fence_mat = bpy.data.materials.new("PicketFenceWood")
    f_b = fence_mat.node_tree.nodes.get("Principled BSDF")
    f_b.inputs["Base Color"].default_value = (0.96, 0.93, 0.86, 1.0)
    f_b.inputs["Roughness"].default_value = 0.76
    if "Emission Color" in f_b.inputs:
        f_b.inputs["Emission Color"].default_value = (0.96, 0.93, 0.86, 1.0)
        f_b.inputs["Emission Strength"].default_value = 0.08

    def add_box(name, size, loc, mat, rot=(0, 0, 0)):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= size[0]
            v.co.y *= size[1]
            v.co.z *= size[2]
        m = bpy.data.meshes.new(name)
        bm.to_mesh(m)
        bm.free()
        m.materials.append(mat)
        o = bpy.data.objects.new(name, m)
        o.parent = cottage_root
        o.location = loc
        o.rotation_euler = rot
        sc.collection.objects.link(o)
        return o

    # 1. Warm coastal stone foundation plinth sunk into slope (never floats!)
    add_box("CottageBase", (2.50, 1.95, 1.15), (0.0, 0.0, 0.18), stone_mat)
    # 2. Main white-cream stucco walls (wide cozy facade facing -Y toward camera!)
    add_box("CottageWalls", (2.30, 1.72, 1.56), (0.0, 0.0, 1.46), stucco_mat)
    # 3. Gable triangles along X ends
    bm = bmesh.new()
    hw, hd, z0, z1 = 1.15, 0.86, 2.24, 3.28
    for sx_s in (-hw, hw):
        v0 = bm.verts.new((sx_s, -hd, z0))
        v1 = bm.verts.new((sx_s, hd, z0))
        v2 = bm.verts.new((sx_s, 0.0, z1))
        bm.faces.new((v0, v1, v2) if sx_s > 0 else (v1, v0, v2))
    g_m = bpy.data.meshes.new("CottageGables")
    bm.to_mesh(g_m)
    bm.free()
    g_m.materials.append(stucco_mat)
    g_o = bpy.data.objects.new("CottageGables", g_m)
    g_o.parent = cottage_root
    sc.collection.objects.link(g_o)

    # 4. Steep terracotta-red tiled roof with generous overhanging eaves & white bargeboards!
    roof_slope = math.atan2(1.06, 1.00)
    for side in (-1, 1):
        add_box(
            f"CottageRoof_{side}",
            (2.82, 1.66, 0.15),
            (0.0, side * 0.58, 2.72),
            roof_mat,
            rot=(-side * roof_slope, 0.0, 0.0),
        )
        # Dark walnut gable trim bargeboards on visible left (-X) gable
        add_box(
            f"Bargeboard_{side}",
            (0.10, 1.68, 0.14),
            (-1.38, side * 0.58, 2.66),
            timber_mat,
            rot=(-side * roof_slope, 0.0, 0.0),
        )
    add_box("CottageRidgeCap", (2.88, 0.22, 0.18), (0.0, 0.0, 3.30), roof_mat)

    # 5. Cute stone chimney with terracotta collar cap
    add_box("CottageChimney", (0.36, 0.36, 1.15), (0.64, 0.22, 3.24), stone_mat)
    add_box("CottageChimneyCap", (0.48, 0.48, 0.11), (0.64, 0.22, 3.84), roof_mat)

    # 6. Timber corner posts & half-timber eaves beam
    for sx_p in (-1.14, 1.14):
        for sy_p in (-0.85, 0.85):
            add_box(f"TimberPost_{sx_p}_{sy_p}", (0.11, 0.11, 1.58), (sx_p, sy_p, 1.46), timber_mat)
    add_box("TimberBeamFront", (2.36, 0.10, 0.11), (0.0, -0.87, 2.20), timber_mat)
    add_box("TimberBeamSide", (0.10, 1.78, 0.11), (-1.16, 0.0, 2.20), timber_mat)

    # 7. Crisp non-overlapping front timber windows (wx = ±0.66) + glowing panes + sage shutters!
    for wx in (-0.68, 0.68):
        add_box(f"WinFrame_{wx}", (0.48, 0.10, 0.56), (wx, -0.86, 1.64), timber_mat)
        add_box(f"WinGlass_{wx}", (0.38, 0.06, 0.46), (wx, -0.89, 1.64), win_mat)
        add_box(f"WinMullV_{wx}", (0.045, 0.08, 0.48), (wx, -0.91, 1.64), timber_mat)
        add_box(f"WinMullH_{wx}", (0.40, 0.08, 0.045), (wx, -0.91, 1.64), timber_mat)
        add_box(f"WinSill_{wx}", (0.56, 0.16, 0.07), (wx, -0.91, 1.34), timber_mat)
        for sh_s in (-1, 1):
            add_box(f"Shutter_{wx}_{sh_s}", (0.13, 0.06, 0.54), (wx + sh_s * 0.31, -0.88, 1.64), shutter_mat)

    # Cozy dark-timber front door cleanly centered (x=0, ZERO overlap with shutters!) + cute pitched porch awning!
    add_box("DoorFrame", (0.44, 0.10, 0.84), (0.0, -0.86, 1.12), timber_mat)
    add_box("DoorPanel", (0.34, 0.07, 0.78), (0.0, -0.89, 1.11), shutter_mat)
    add_box("DoorAwning", (0.64, 0.36, 0.09), (0.0, -1.00, 1.60), roof_mat, rot=(math.radians(22), 0.0, 0.0))

    # Gable attic window on visible left (-X) side wall!
    add_box("AtticWinFrame", (0.10, 0.44, 0.48), (-1.16, 0.0, 2.58), timber_mat)
    add_box("AtticWinGlass", (0.06, 0.34, 0.38), (-1.19, 0.0, 2.58), win_mat)
    add_box("AtticWinMullV", (0.08, 0.04, 0.40), (-1.20, 0.0, 2.58), timber_mat)
    add_box("AtticWinMullH", (0.08, 0.36, 0.04), (-1.20, 0.0, 2.58), timber_mat)
    # Lower side window on left wall too for extra Ghibli charm!
    add_box("SideWinFrame", (0.10, 0.48, 0.52), (-1.16, -0.05, 1.62), timber_mat)
    add_box("SideWinGlass", (0.06, 0.38, 0.42), (-1.19, -0.05, 1.62), win_mat)
    add_box("SideWinMullV", (0.08, 0.04, 0.44), (-1.20, -0.05, 1.62), timber_mat)
    add_box("SideWinMullH", (0.08, 0.40, 0.04), (-1.20, -0.05, 1.62), timber_mat)

    # 8. Clearly visible charming white wooden picket fence curving along the sunlit crest in front/left of cottage!
    bm = bmesh.new()
    n_pickets = 20
    fence_pts = []
    for i in range(n_pickets):
        u = i / float(n_pickets - 1)
        fx = 12.1 + u * 3.85
        fz = -2.85 - 0.55 * math.sin(u * math.pi)
        fy = hill_height(fx, fz)
        fence_pts.append(to_bl([fx, fy, fz]))

    for i, pt in enumerate(fence_pts):
        p_prev = fence_pts[max(0, i - 1)]
        p_next = fence_pts[min(n_pickets - 1, i + 1)]
        tang = (p_next - p_prev)
        tang.z = 0.0
        yaw_f = math.atan2(tang.y, tang.x) if tang.length > 1e-4 else 0.0
        # Tall crisp white picket post (1.18m high standing clearly over the sunlit ridge crest!)
        m_p = Matrix.Translation(pt + Vector((0, 0, 0.58))) @ Matrix.Rotation(yaw_f, 4, "Z") @ Matrix.Diagonal((0.09, 0.05, 1.18, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m_p)
        if i < n_pickets - 1:
            p2 = fence_pts[i + 1]
            mid = (pt + p2) * 0.5
            seg = p2 - pt
            seg_len = seg.length + 0.04
            seg_yaw = math.atan2(seg.y, seg.x)
            seg_pitch = -math.atan2(seg.z, math.hypot(seg.x, seg.y))
            for rz in (0.46, 0.92):
                m_r = (
                    Matrix.Translation(mid + Vector((0, 0, rz)))
                    @ Matrix.Rotation(seg_yaw, 4, "Z")
                    @ Matrix.Rotation(seg_pitch, 4, "Y")
                    @ Matrix.Diagonal((seg_len, 0.042, 0.072, 1.0))
                )
                bmesh.ops.create_cube(bm, size=1.0, matrix=m_r)

    fence_mesh = bpy.data.meshes.new("WoodenPicketFence")
    bm.to_mesh(fence_mesh)
    bm.free()
    fence_mesh.materials.append(fence_mat)
    sc.collection.objects.link(bpy.data.objects.new("WoodenPicketFence", fence_mesh))

    return (cx, cz)


def build_butterflies(sc):
    """Build 5 dainty, smoothly rounded colorful 3D butterflies hovering gracefully over the Panel 4 meadow (never touching the plane!)."""
    configs = [
        # (canonical x, z, hover_h, scale, wing_col_main, phase, speed)
        (6.0,  9.8, 0.88, 0.15, (1.0, 0.84, 0.12), 0.3, 1.05),   # Swallowtail golden yellow
        (7.7,  8.2, 0.92, 0.16, (0.20, 0.70, 1.0), 1.7, 1.18),   # Morpho vivid sky blue
        (5.2, 12.6, 0.82, 0.14, (1.0, 0.42, 0.16), 3.1, 0.94),   # Monarch coral-orange
        (8.8,  6.8, 0.95, 0.16, (1.0, 0.54, 0.76), 4.4, 1.22),   # Sakura bright pink
        (6.9, 11.5, 0.86, 0.15, (1.0, 0.95, 0.48), 5.3, 1.10),   # Brimstone cream-gold
    ]

    body_mat = bpy.data.materials.new("ButterflyBodyMat")
    body_mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.08, 0.06, 0.05, 1.0)

    butterflies = []
    for idx, (bx, bz, bh, bscale, col_main, phase, spd) in enumerate(configs):
        by = hill_height(bx, bz) + bh
        root = bpy.data.objects.new(f"Butterfly_{idx}", None)
        base_pos = to_bl([bx, by, bz])
        root.location = base_pos
        root.scale = (bscale, bscale, bscale)
        sc.collection.objects.link(root)

        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.14, matrix=Matrix.Diagonal((0.45, 1.7, 0.45, 1.0)))
        bm_mesh = bpy.data.meshes.new(f"BfBody_{idx}")
        bm.to_mesh(bm_mesh)
        bm.free()
        bm_mesh.materials.append(body_mat)
        body_o = bpy.data.objects.new(f"BfBody_{idx}", bm_mesh)
        body_o.parent = root
        sc.collection.objects.link(body_o)

        w_mat = bpy.data.materials.new(f"BfWingMat_{idx}")
        w_b = w_mat.node_tree.nodes.get("Principled BSDF")
        w_b.inputs["Base Color"].default_value = (*col_main, 1.0)
        w_b.inputs["Roughness"].default_value = 0.42
        if "Subsurface Weight" in w_b.inputs:
            w_b.inputs["Subsurface Weight"].default_value = 0.35
        if "Emission Color" in w_b.inputs:
            w_b.inputs["Emission Color"].default_value = (*col_main, 1.0)
            w_b.inputs["Emission Strength"].default_value = 0.38

        wings = []
        for side in (-1, 1):
            bm = bmesh.new()
            s = float(side)
            # Smooth rounded forewing (oval lobe) + graceful rounded hindwing!
            fw_pts = [
                (0.0, 0.10, 0.0),
                (s * 0.28, 0.48, 0.03),
                (s * 0.68, 0.68, 0.04),
                (s * 1.06, 0.60, 0.03),
                (s * 1.18, 0.30, 0.01),
                (s * 0.96, 0.02, 0.0),
                (s * 0.42, -0.06, 0.0),
            ]
            hw_pts = [
                (0.0, 0.02, 0.0),
                (s * 0.46, -0.05, 0.0),
                (s * 0.86, -0.26, -0.01),
                (s * 0.78, -0.60, -0.02),
                (s * 0.42, -0.76, -0.01),
                (s * 0.14, -0.52, 0.0),
                (0.0, -0.22, 0.0),
            ]
            fw_v = [bm.verts.new(p) for p in fw_pts]
            hw_v = [bm.verts.new(p) for p in hw_pts]
            bm.faces.new(fw_v if side > 0 else list(reversed(fw_v)))
            bm.faces.new(hw_v if side > 0 else list(reversed(hw_v)))
            wm = bpy.data.meshes.new(f"BfWing_{idx}_{side}")
            bm.to_mesh(wm)
            bm.free()
            for poly in wm.polygons:
                poly.use_smooth = True
            wm.materials.append(w_mat)
            wo = bpy.data.objects.new(f"BfWing_{idx}_{side}", wm)
            wo.parent = root
            wo.rotation_mode = "XYZ"
            sc.collection.objects.link(wo)
            wings.append((side, wo))

        butterflies.append({
            "root": root,
            "base_pos": base_pos.copy(),
            "wings": wings,
            "phase": phase,
            "speed": spd,
        })
    return butterflies


def _build_grass_mesh(name, gx, gz, bh_scale, rng, mat, sc):
    """Build vectorized curved grass blades mesh and return (mesh, V, phase, bh)."""
    n = len(gx)
    ridge = 2.35 + 1.15 * np.sin(0.145 * gx + 0.55) + 0.55 * np.cos(0.29 * gx - 0.65) + 0.25 * np.sin(0.07 * gx + 1.8)
    z_prof = np.exp(-((gz - 1.5) / 14.0) ** 2)
    gy = -0.9 + ridge * (0.45 + 0.72 * z_prof) + 0.22 * np.sin(0.16 * gz + 0.3) - 0.05

    bw = rng.uniform(0.024, 0.045, n)
    bh = rng.uniform(0.44, 0.94, n) * bh_scale * np.where(gz > 10.0, 0.62, 1.0)
    yaw = rng.uniform(0.0, 2.0 * math.pi, n)
    lean = rng.uniform(0.16, 0.36, n)
    cy, sy = np.cos(yaw), np.sin(yaw)

    bx, by, bz = gx, -gz, gy
    V = np.zeros((n, 4, 3), dtype=np.float32)
    V[:, 0, 0] = bx - cy * bw;          V[:, 0, 1] = by - sy * bw;          V[:, 0, 2] = bz
    V[:, 1, 0] = bx + cy * bw;          V[:, 1, 1] = by + sy * bw;          V[:, 1, 2] = bz
    V[:, 2, 0] = bx + cy * bw * 0.42 - sy * bh * lean * 0.42
    V[:, 2, 1] = by + sy * bw * 0.42 + cy * bh * lean * 0.42
    V[:, 2, 2] = bz + bh * 0.54
    V[:, 3, 0] = bx - sy * bh * lean * 1.15
    V[:, 3, 1] = by + cy * bh * lean * 1.15
    V[:, 3, 2] = bz + bh

    idx_base = np.arange(n, dtype=np.int32) * 4
    F = np.stack([
        np.stack([idx_base + 0, idx_base + 1, idx_base + 2], axis=-1),
        np.stack([idx_base + 0, idx_base + 2, idx_base + 3], axis=-1),
    ], axis=1).reshape(-1, 3)

    g_mesh = bpy.data.meshes.new(name)
    g_mesh.vertices.add(n * 4)
    g_mesh.vertices.foreach_set("co", V.reshape(-1))
    g_mesh.loops.add(F.size)
    g_mesh.loops.foreach_set("vertex_index", F.ravel())
    g_mesh.polygons.add(len(F))
    g_mesh.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32))
    g_mesh.polygons.foreach_set("loop_total", np.full(len(F), 3, dtype=np.int32))
    g_mesh.update()

    h_attr = g_mesh.attributes.new("blade_h", "FLOAT", "POINT")
    blade_var = rng.uniform(-0.08, 0.10, n).astype(np.float32)
    h_vals = np.clip(
        np.tile(np.array([0.0, 0.0, 0.56, 1.0], dtype=np.float32), (n, 1))
        + blade_var[:, None] * np.array([0.0, 0.0, 0.7, 1.0], dtype=np.float32),
        0.0, 1.0
    ).ravel()
    h_attr.data.foreach_set("value", h_vals)

    g_mesh.materials.append(mat)
    sc.collection.objects.link(bpy.data.objects.new(name, g_mesh))
    return {
        "mesh": g_mesh,
        "base_V": V,
        "phase": (bx * 0.42 + by * 0.28).astype(np.float32),
        "bh": bh.astype(np.float32),
    }


def build_landscape_and_grass(sc, spec):
    """
    Exact shared hill_height(x, z) terrain + 28,000 grass blades (20,000 persistent-BVH static midground
    + 8,000 live wind-swaying foreground for blazing-fast MetalRT Cycles!) + rich 3-tone dappled Ghibli trees
    + picturesque hillside cottage & white wooden picket fence + 350 multi-color sculpted wildflowers + 5 butterflies!
    """
    # 1. Distant misty blue mountain ridge at z_three = -34 -> y_bl = +34
    bm = bmesh.new()
    xs = np.linspace(-10.0, 52.0, 96)
    verts_bot, verts_top = [], []
    for x in xs:
        y_top = distant_hill_height(float(x))
        verts_bot.append(bm.verts.new((float(x), 34.0, -5.0)))
        verts_top.append(bm.verts.new((float(x), 34.0, y_top)))
    for i in range(len(xs) - 1):
        bm.faces.new((verts_bot[i], verts_bot[i + 1], verts_top[i + 1], verts_top[i]))
    d_mesh = bpy.data.meshes.new("DistantRidge")
    bm.to_mesh(d_mesh)
    bm.free()
    d_obj = bpy.data.objects.new("DistantRidge", d_mesh)
    sc.collection.objects.link(d_obj)
    d_mat = bpy.data.materials.new("DistantRidgeMat")
    bsdf = d_mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.42, 0.62, 0.78, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (0.36, 0.56, 0.74, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 0.45
    d_mesh.materials.append(d_mat)

    # 2. Main rolling hill terrain mesh (x in [2..32], z_three in [-16..20])
    nx, nz = 64, 64
    xs_t = np.linspace(2.0, 32.0, nx)
    zs_t = np.linspace(-16.0, 20.0, nz)
    bm = bmesh.new()
    grid = []
    for iz, z in enumerate(zs_t):
        row = []
        for ix, x in enumerate(xs_t):
            y = hill_height(float(x), float(z))
            row.append(bm.verts.new((float(x), -float(z), y)))
        grid.append(row)
    for iz in range(nz - 1):
        for ix in range(nx - 1):
            bm.faces.new((grid[iz][ix], grid[iz][ix + 1], grid[iz + 1][ix + 1], grid[iz + 1][ix]))
    t_mesh = bpy.data.meshes.new("GhibliHill")
    bm.to_mesh(t_mesh)
    bm.free()
    for p in t_mesh.polygons:
        p.use_smooth = True
    sc.collection.objects.link(bpy.data.objects.new("GhibliHill", t_mesh))

    t_mat = bpy.data.materials.new("HillMat")
    nt = t_mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.88
    texc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.14
    noise.inputs["Detail"].default_value = 4.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.10, 0.33, 0.08, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.30, 0.57, 0.12, 1.0)
    nt.links.new(texc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    t_mesh.materials.append(t_mat)

    # 3. Charming Ghibli hillside cottage & white wooden picket fence on far-right ridge!
    cot_x, cot_z = build_ghibli_cottage_and_fence(sc)

    # 4. 28,000 slender curved 3D Grass Blades (20,000 persistent-BVH static + 8,000 live swaying foreground!)
    rng = np.random.default_rng(4044)
    g_mat = bpy.data.materials.new("GrassBladeMat")
    nt = g_mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.62
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "blade_h"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.035, 0.15, 0.04, 1.0)
    ramp.color_ramp.elements[1].position = 0.55
    ramp.color_ramp.elements[1].color = (0.16, 0.44, 0.09, 1.0)
    el_tip = ramp.color_ramp.elements.new(1.0)
    el_tip.color = (0.38, 0.70, 0.15, 1.0)
    nt.links.new(attr.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    N_BLADES = 28000
    gx = rng.uniform(1.0, 26.5, N_BLADES)
    gz = rng.uniform(-8.5, 21.5, N_BLADES)
    # Keep blades out of the cottage walls
    in_cot = (np.abs(gx - cot_x) < 1.35) & (np.abs(gz - cot_z) < 1.15)
    gx[in_cot] = rng.uniform(5.0, 13.0, int(in_cot.sum()))
    # Gently trim meadow right around the cottage garden & white picket fence so fence peeks cleanly over ridge!
    near_fence = (gx > 11.4) & (gz < 0.2)
    bh_scale = np.where(near_fence, 0.44, 1.0)

    fg_mask = gz > 6.5
    _build_grass_mesh("LushGrassMid", gx[~fg_mask], gz[~fg_mask], bh_scale[~fg_mask], rng, g_mat, sc)
    grass_anim = _build_grass_mesh("LushGrassWindHero", gx[fg_mask], gz[fg_mask], bh_scale[fg_mask], rng, g_mat, sc)

    # 5. Rich 3-Tone Dappled Sunlit Stylized Ghibli Trees along the Panel 4 ridge!
    tree_mat_deep = make_foliage_material("TreeDeepPine", (0.075, 0.25, 0.085), (0.035, 0.14, 0.055), bump_scale=2.4)
    tree_mat_mid = make_foliage_material("TreeEmeraldMid", (0.14, 0.42, 0.10), (0.085, 0.28, 0.075), bump_scale=2.8)
    tree_mat_sun = make_foliage_material("TreeSunChartreuse", (0.38, 0.65, 0.13), (0.21, 0.47, 0.10), bump_scale=3.2)

    trunk_mat = bpy.data.materials.new("TrunkMat")
    tr_bsdf = trunk_mat.node_tree.nodes.get("Principled BSDF")
    tr_bsdf.inputs["Base Color"].default_value = (0.22, 0.12, 0.06, 1.0)
    tr_bsdf.inputs["Roughness"].default_value = 0.88

    for idx, tr in enumerate(spec["landmarks"]["trees"]):
        wx, wy, wz = tr["world"]
        if wx < 7.0:
            continue
        r = float(tr["radius"])
        bl_pos = to_bl([wx, wy, wz])
        bpy.ops.mesh.primitive_cone_add(
            vertices=10, radius1=r * 0.20, radius2=r * 0.11, depth=r * 0.95,
            location=(bl_pos.x, bl_pos.y, bl_pos.z + r * 0.36)
        )
        trunk = bpy.context.active_object
        trunk.data.materials.append(trunk_mat)

        # 10 organic 3-tone dappled foliage puffs (deep pine base -> lush emerald mid -> golden sunlit crown!)
        clusters = [
            (-r * 0.46,  r * 0.12, r * 0.70, r * 0.54, (1.14, 1.05, 0.84), tree_mat_deep),
            ( r * 0.48, -r * 0.08, r * 0.68, r * 0.52, (1.10, 1.04, 0.82), tree_mat_deep),
            ( 0.00,      r * 0.34, r * 0.75, r * 0.56, (1.06, 1.06, 0.86), tree_mat_deep),
            (-r * 0.18, -r * 0.28, r * 0.78, r * 0.48, (1.08, 1.02, 0.86), tree_mat_deep),
            ( 0.02,     -r * 0.16, r * 0.98, r * 0.64, (1.08, 1.04, 0.90), tree_mat_mid),
            (-r * 0.40, -r * 0.18, r * 1.02, r * 0.50, (1.05, 1.02, 0.90), tree_mat_mid),
            ( r * 0.36,  r * 0.14, r * 1.04, r * 0.50, (1.04, 1.04, 0.90), tree_mat_mid),
            (-r * 0.22, -r * 0.14, r * 1.32, r * 0.48, (1.08, 1.02, 0.86), tree_mat_sun),
            ( r * 0.24, -r * 0.16, r * 1.24, r * 0.42, (1.06, 1.00, 0.85), tree_mat_sun),
            ( 0.02,     -r * 0.06, r * 1.44, r * 0.38, (1.04, 1.02, 0.82), tree_mat_sun),
        ]
        for ci, (ox, oy, oz, cr, sc_xyz, cmat) in enumerate(clusters):
            _make_bumpy_cluster(
                f"TreeCl_{idx}_{ci}",
                cr,
                (bl_pos.x + ox, bl_pos.y + oy, bl_pos.z + oz),
                sc_xyz,
                cmat,
                seed=idx * 13.7 + ci * 3.1,
                sc=sc,
            )

    # 6. Multi-color sculpted 5-petal wildflowers tilted toward camera so petals & golden centers shine!
    def make_flower_mat(name, base_c, emit_c, emit_s=0.36):
        m = bpy.data.materials.new(name)
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (*base_c, 1.0)
        b.inputs["Roughness"].default_value = 0.62
        if "Emission Color" in b.inputs:
            b.inputs["Emission Color"].default_value = (*emit_c, 1.0)
            b.inputs["Emission Strength"].default_value = emit_s
        return m

    mat_white = make_flower_mat("DaisyWhite", (1.0, 0.99, 0.96), (1.0, 0.98, 0.94), 0.38)
    mat_gold = make_flower_mat("ButtercupGold", (1.0, 0.80, 0.10), (1.0, 0.78, 0.10), 0.46)
    mat_pink = make_flower_mat("SakuraPink", (1.0, 0.60, 0.76), (1.0, 0.64, 0.80), 0.38)
    mat_center = make_flower_mat("FlowerCenterGold", (1.0, 0.72, 0.06), (1.0, 0.70, 0.06), 0.52)

    N_FL = 350
    fx = rng.uniform(5.2, 23.0, N_FL)
    fz = rng.uniform(-5.5, 16.5, N_FL)
    fr = 2.35 + 1.15 * np.sin(0.145 * fx + 0.55) + 0.55 * np.cos(0.29 * fx - 0.65) + 0.25 * np.sin(0.07 * fx + 1.8)
    fzp = np.exp(-((fz - 1.5) / 14.0) ** 2)
    fy = -0.9 + fr * (0.45 + 0.72 * fzp) + 0.22 * np.sin(0.16 * fz + 0.3) + rng.uniform(0.30, 0.52, N_FL)

    bm_petals = [bmesh.new(), bmesh.new(), bmesh.new()]
    bm_centers = bmesh.new()
    types = rng.choice([0, 1, 2], size=N_FL, p=[0.44, 0.30, 0.26])

    for i in range(N_FL):
        t_id = int(types[i])
        pos = Vector((float(fx[i]), -float(fz[i]), float(fy[i])))
        fscale = float(rng.uniform(0.095, 0.155))
        # Tilt blossoms slightly forward (-Y toward camera!) so every daisy, buttercup & sakura face reads vividly!
        tilt = Euler((float(rng.uniform(-0.85, -0.35)), float(rng.uniform(-0.28, 0.28)), float(rng.uniform(0, 6.28))), "XYZ").to_matrix().to_4x4()
        base_m = Matrix.Translation(pos) @ tilt

        c_m = base_m @ Matrix.Translation((0, 0, fscale * 0.24)) @ Matrix.Diagonal((fscale * 0.44, fscale * 0.44, fscale * 0.28, 1.0))
        bmesh.ops.create_icosphere(bm_centers, subdivisions=1, radius=1.0, matrix=c_m)

        bm_p = bm_petals[t_id]
        for k in range(5):
            ang = k * (2.0 * math.pi / 5.0)
            px = math.cos(ang) * fscale * 0.78
            py = math.sin(ang) * fscale * 0.78
            pz = fscale * 0.12
            p_m = (
                base_m
                @ Matrix.Translation((px, py, pz))
                @ Matrix.Rotation(ang, 4, "Z")
                @ Matrix.Rotation(math.radians(-16), 4, "Y")
                @ Matrix.Diagonal((fscale * 0.64, fscale * 0.38, fscale * 0.14, 1.0))
            )
            bmesh.ops.create_icosphere(bm_p, subdivisions=1, radius=1.0, matrix=p_m)

    for bm_p, name, mat in zip(bm_petals, ["Daisies", "Buttercups", "SakuraBlooms"], [mat_white, mat_gold, mat_pink]):
        m = bpy.data.meshes.new(name)
        bm_p.to_mesh(m)
        bm_p.free()
        m.materials.append(mat)
        sc.collection.objects.link(bpy.data.objects.new(name, m))

    m_c = bpy.data.meshes.new("FlowerCenters")
    bm_centers.to_mesh(m_c)
    bm_centers.free()
    m_c.materials.append(mat_center)
    sc.collection.objects.link(bpy.data.objects.new("FlowerCenters", m_c))

    # 7. 5 Colorful 3D Butterflies hovering gently above the grass!
    butterflies = build_butterflies(sc)
    return grass_anim, butterflies


def boost_glb_materials(objs, emit_boost=0.08, is_hakimi=False):
    """Give Tripo GLB PBR textures soft matte anime polish + vivid self-illumination so Hakimi shines even upside down!"""
    seen = set()
    for o in objs:
        if o.type != "MESH":
            continue
        for slot in o.material_slots:
            mat = slot.material
            if not mat or mat.name in seen or not mat.node_tree:
                continue
            seen.add(mat.name)
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if not bsdf:
                continue
            bsdf.inputs["Roughness"].default_value = 0.70 if is_hakimi else max(0.48, bsdf.inputs["Roughness"].default_value)
            bsdf.inputs["Metallic"].default_value = 0.02 if is_hakimi else min(0.14, bsdf.inputs["Metallic"].default_value)
            if is_hakimi:
                if "Specular IOR Level" in bsdf.inputs:
                    bsdf.inputs["Specular IOR Level"].default_value = 0.20
                if "Subsurface Weight" in bsdf.inputs:
                    bsdf.inputs["Subsurface Weight"].default_value = 0.14
                if "Subsurface Scale" in bsdf.inputs:
                    bsdf.inputs["Subsurface Scale"].default_value = 0.04
            base_in = bsdf.inputs["Base Color"]
            if base_in.is_linked:
                src_sock = base_in.links[0].from_socket
                if is_hakimi:
                    hsv = nt.nodes.new("ShaderNodeHueSaturation")
                    hsv.inputs["Saturation"].default_value = 1.10
                    hsv.inputs["Value"].default_value = 1.07
                    nt.links.new(src_sock, hsv.inputs["Color"])
                    nt.links.new(hsv.outputs["Color"], base_in)
                    if "Emission Color" in bsdf.inputs:
                        nt.links.new(hsv.outputs["Color"], bsdf.inputs["Emission Color"])
                        bsdf.inputs["Emission Strength"].default_value = emit_boost
                elif "Emission Color" in bsdf.inputs:
                    nt.links.new(src_sock, bsdf.inputs["Emission Color"])
                    bsdf.inputs["Emission Strength"].default_value = emit_boost


def set_bone_arm_rot(arm, bone_name, rx_deg, ry_deg, rz_deg):
    """
    Rotate a pose bone using intuitive Armature-space Euler angles (degrees):
      +X = Hakimi's left, -Y = forward/face, +Z = up.
    Converts cleanly into the bone's local rest coordinate system (immune to Tripo bone roll!).
    """
    pb = arm.pose.bones.get(bone_name)
    if pb is None:
        return
    m_rest = pb.bone.matrix_local.to_3x3()
    r_arm = Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_matrix()
    r_local = m_rest.inverted() @ r_arm @ m_rest
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = r_local.to_quaternion()


def build_biplane_windscreen(sc, fuselage_grp, brass_mat):
    """Add a sleek tinted translucent curved glass aviator windscreen with polished brass trim arch!"""
    glass_mat = bpy.data.materials.new("WindscreenGlassMat")
    nt = glass_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    lp = nt.nodes.new("ShaderNodeLightPath")
    fres = nt.nodes.new("ShaderNodeLayerWeight")
    fres.inputs["Blend"].default_value = 0.36
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    trans.inputs["Color"].default_value = (0.68, 0.89, 1.0, 1.0)
    glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
    glossy.inputs["Color"].default_value = (0.94, 0.98, 1.0, 1.0)
    glossy.inputs["Roughness"].default_value = 0.06
    mix_vis = nt.nodes.new("ShaderNodeMixShader")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    trans_sh = nt.nodes.new("ShaderNodeBsdfTransparent")
    trans_sh.inputs["Color"].default_value = (0.96, 0.98, 1.0, 1.0)

    nt.links.new(fres.outputs["Fresnel"], mix_vis.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix_vis.inputs[1])
    nt.links.new(glossy.outputs["BSDF"], mix_vis.inputs[2])
    nt.links.new(lp.outputs["Is Shadow Ray"], mix_sh.inputs["Fac"])
    nt.links.new(mix_vis.outputs["Shader"], mix_sh.inputs[1])
    nt.links.new(trans_sh.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    # Sleek curved aviator windscreen perched cleanly at front rim of cockpit (+Y front)
    bm = bmesh.new()
    segs = 18
    rad = 0.46
    h = 0.46
    sweep = 0.25
    bot_v, top_v = [], []
    for i in range(segs + 1):
        u = i / float(segs)
        ang = math.radians(-64.0 + 128.0 * u)
        x = math.sin(ang) * rad
        y = math.cos(ang) * rad
        arch = 0.10 * math.cos(ang * 1.1)
        bot_v.append(bm.verts.new((x, y, 0.0)))
        top_v.append(bm.verts.new((x * 0.92, y - sweep, h + arch)))
    for i in range(segs):
        bm.faces.new((bot_v[i], bot_v[i + 1], top_v[i + 1], top_v[i]))
    ws_mesh = bpy.data.meshes.new("BiplaneWindscreen")
    bm.to_mesh(ws_mesh)
    bm.free()
    for p in ws_mesh.polygons:
        p.use_smooth = True
    ws_mesh.materials.append(glass_mat)
    ws_obj = bpy.data.objects.new("BiplaneWindscreen", ws_mesh)
    ws_obj.parent = fuselage_grp
    ws_obj.location = (0.0, 0.22, 2.12)
    sc.collection.objects.link(ws_obj)

    c_data = bpy.data.curves.new("WindscreenFrame", type="CURVE")
    c_data.dimensions = "3D"
    c_data.bevel_depth = 0.025
    c_data.bevel_resolution = 4
    sp = c_data.splines.new("POLY")
    frame_pts = []
    ang0 = math.radians(-64.0)
    frame_pts.append((math.sin(ang0) * rad, math.cos(ang0) * rad, 0.0))
    for i in range(segs + 1):
        u = i / float(segs)
        ang = math.radians(-64.0 + 128.0 * u)
        arch = 0.10 * math.cos(ang * 1.1)
        frame_pts.append((math.sin(ang) * rad * 0.92, math.cos(ang) * rad - sweep, h + arch))
    ang1 = math.radians(64.0)
    frame_pts.append((math.sin(ang1) * rad, math.cos(ang1) * rad, 0.0))
    sp.points.add(len(frame_pts) - 1)
    for i, fp in enumerate(frame_pts):
        sp.points[i].co = (fp[0], fp[1], fp[2], 1.0)
    c_data.materials.append(brass_mat)
    fr_obj = bpy.data.objects.new("WindscreenFrame", c_data)
    fr_obj.parent = ws_obj
    sc.collection.objects.link(fr_obj)


def build_plane_and_hakimi(sc, spec, rib_mat):
    """Import real biplane_red.glb + hakimi_rigged.glb and assemble with armature rig, windscreen, goggles, scarf, exhaust puff & Nano Banana halo!"""
    plane_root = bpy.data.objects.new("PlaneRoot", None)
    plane_root.scale = (spec["meta"]["plane_scale"],) * 3
    sc.collection.objects.link(plane_root)

    fuselage_grp = bpy.data.objects.new("FuselageCenter", None)
    fuselage_grp.parent = plane_root
    fuselage_grp.location = (0.0, 0.0, spec["meta"]["fuselage_y_offset"])  # -1.65
    sc.collection.objects.link(fuselage_grp)

    # 1. Import biplane_red.glb
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS_DIR, "biplane_red.glb"))
    plane_objs = list(set(bpy.data.objects) - before)
    propeller = None
    for o in plane_objs:
        if o.parent is None:
            o.parent = fuselage_grp
        if "propeller" in o.name.lower():
            propeller = o
    boost_glb_materials(plane_objs, emit_boost=0.06, is_hakimi=False)

    # Translucent spinning propeller blur disc
    bpy.ops.mesh.primitive_circle_add(vertices=32, radius=1.02, fill_type="NGON")
    prop_disc = bpy.context.active_object
    prop_disc.name = "PropBlurDisc"
    prop_disc.parent = fuselage_grp
    prop_disc.location = (0.01, 2.26, 1.65)
    prop_disc.rotation_euler = (math.radians(90), 0, 0)
    pd_mat = bpy.data.materials.new("PropBlurMat")
    bsdf = pd_mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (1.0, 0.96, 0.85, 1.0)
    bsdf.inputs["Alpha"].default_value = 0.22
    bsdf.inputs["Roughness"].default_value = 0.35
    prop_disc.data.materials.append(pd_mat)

    # Polished brass material (shared by windscreen arch & pilot goggles)
    brass_mat = bpy.data.materials.new("GoggleBrass")
    b_bsdf = brass_mat.node_tree.nodes.get("Principled BSDF")
    b_bsdf.inputs["Base Color"].default_value = (0.90, 0.64, 0.16, 1.0)
    b_bsdf.inputs["Metallic"].default_value = 0.86
    b_bsdf.inputs["Roughness"].default_value = 0.22

    # Sleek tinted curved glass biplane windscreen!
    build_biplane_windscreen(sc, fuselage_grp, brass_mat)

    # Fluffy wispy tail-exhaust puff cluster hiding the flat NURBS bevel cap where ribbon joins the tail!
    exhaust_grp = bpy.data.objects.new("TailExhaustPuff", None)
    exhaust_grp.parent = fuselage_grp
    exhaust_grp.location = (0.0, -2.38, 1.74)
    sc.collection.objects.link(exhaust_grp)
    for ei, (ex, ey, ez, er) in enumerate([(0.0, 0.0, 0.0, 0.26), (0.08, -0.22, 0.06, 0.34), (-0.07, -0.42, -0.04, 0.38)]):
        ep = _make_bumpy_cluster(f"ExhaustPuff_{ei}", er, (ex, ey, ez), (1.0, 1.15, 1.0), rib_mat, seed=91.3 + ei * 4.2, sc=sc)
        ep.parent = exhaust_grp

    # 2. Import hakimi_rigged.glb at hero cockpit height (2.44, scale 1.55) so face, chest star gem & waving arm clear upper wing cleanly!
    hak_anchor = bpy.data.objects.new("HakimiAnchor", None)
    hak_anchor.parent = fuselage_grp
    hak_anchor.location = (0.0, -0.14, 2.44)
    sc.collection.objects.link(hak_anchor)

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(MODELS_DIR, "hakimi_rigged.glb"))
    hak_objs = list(set(bpy.data.objects) - before)
    hak_arm = None
    for o in hak_objs:
        if o.type == "ARMATURE":
            hak_arm = o
            o.parent = hak_anchor
            o.scale = (1.55, 1.55, 1.55)
            o.rotation_mode = "XYZ"
            o.rotation_euler = (0.0, 0.0, math.pi)
        elif o.parent is None:
            o.hide_render = True
            o.hide_viewport = True
    boost_glb_materials(hak_objs, emit_boost=0.22, is_hakimi=True)

    # 3. Polished Brass Aviator Goggles + Snug Dark-Leather Strap + Specular Glints, parented DIRECTLY to Head bone!
    lens_mat = bpy.data.materials.new("GoggleLens")
    l_bsdf = lens_mat.node_tree.nodes.get("Principled BSDF")
    l_bsdf.inputs["Base Color"].default_value = (0.36, 0.82, 1.0, 1.0)
    l_bsdf.inputs["Roughness"].default_value = 0.08
    if "Emission Color" in l_bsdf.inputs:
        l_bsdf.inputs["Emission Color"].default_value = (0.24, 0.68, 1.0, 1.0)
        l_bsdf.inputs["Emission Strength"].default_value = 0.45

    glint_mat = bpy.data.materials.new("GoggleGlint")
    gl_bsdf = glint_mat.node_tree.nodes.get("Principled BSDF")
    gl_bsdf.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    if "Emission Color" in gl_bsdf.inputs:
        gl_bsdf.inputs["Emission Color"].default_value = (1.0, 0.99, 0.95, 1.0)
        gl_bsdf.inputs["Emission Strength"].default_value = 2.4

    leather_mat = bpy.data.materials.new("GoggleLeather")
    le_bsdf = leather_mat.node_tree.nodes.get("Principled BSDF")
    le_bsdf.inputs["Base Color"].default_value = (0.14, 0.065, 0.032, 1.0)
    le_bsdf.inputs["Roughness"].default_value = 0.72

    goggles_grp = bpy.data.objects.new("Goggles", None)
    sc.collection.objects.link(goggles_grp)
    if hak_arm is not None and "Head" in hak_arm.pose.bones:
        goggles_grp.parent = hak_arm
        goggles_grp.parent_type = "BONE"
        goggles_grp.parent_bone = "Head"
        # Hug forehead snugly (+Y up above Head tail, +Z forward out of forehead)
        goggles_grp.location = (0.0, 0.222, 0.228)
        goggles_grp.rotation_euler = (math.radians(-14.0), 0.0, 0.0)
        goggles_grp.scale = (0.56, 0.56, 0.56)
    else:
        goggles_grp.parent = hak_anchor
        goggles_grp.location = (0.0, 0.36, 1.08)
        goggles_grp.rotation_euler = (math.radians(14.0), 0.0, 0.0)
        goggles_grp.scale = (0.86, 0.86, 0.86)

    for side in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.145, minor_radius=0.032, major_segments=20, minor_segments=10)
        rim = bpy.context.active_object
        rim.parent = goggles_grp
        rim.location = (side * 0.172, 0.0, 0.055)
        rim.rotation_euler = (0.0, side * math.radians(12.0), 0.0)
        rim.data.materials.append(brass_mat)

        bpy.ops.mesh.primitive_cylinder_add(vertices=18, radius=0.132, depth=0.04)
        lens = bpy.context.active_object
        lens.parent = goggles_grp
        lens.location = (side * 0.172, 0.0, 0.050)
        lens.rotation_euler = (0.0, side * math.radians(12.0), 0.0)
        lens.data.materials.append(lens_mat)

        # Tiny specular glint highlight bead on upper edge of each cyan lens!
        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=0.028)
        glint = bpy.context.active_object
        glint.parent = goggles_grp
        glint.location = (side * 0.172 + 0.040, 0.046, 0.076)
        glint.scale = (1.15, 0.85, 0.45)
        glint.data.materials.append(glint_mat)

    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.022, depth=0.10)
    bridge = bpy.context.active_object
    bridge.parent = goggles_grp
    bridge.location = (0.0, 0.015, 0.080)
    bridge.rotation_euler = (0.0, math.radians(90.0), 0.0)
    bridge.data.materials.append(brass_mat)

    # Snug dark-leather goggle strap arcing strictly from right temple (+X) around back (-Z) to left temple (-X) — ZERO poking ends!
    c_strap = bpy.data.curves.new("GoggleStrap", type="CURVE")
    c_strap.dimensions = "3D"
    c_strap.bevel_depth = 0.026
    c_strap.bevel_resolution = 4
    sp_s = c_strap.splines.new("POLY")
    strap_pts = []
    for i in range(19):
        u = i / 18.0
        ang = math.pi * u  # 0 = +X right temple, pi/2 = -Z back of crown, pi = -X left temple
        sx = math.cos(ang) * 0.32
        sz = 0.015 - math.sin(ang) * 0.48
        sy = -0.015 - 0.04 * math.sin(ang)
        strap_pts.append((sx, sy, sz))
    sp_s.points.add(len(strap_pts) - 1)
    for i, pt in enumerate(strap_pts):
        sp_s.points[i].co = (pt[0], pt[1], pt[2], 1.0)
    c_strap.materials.append(leather_mat)
    strap_obj = bpy.data.objects.new("GoggleStrap", c_strap)
    strap_obj.parent = goggles_grp
    sc.collection.objects.link(strap_obj)

    # 4. Sleek crimson scarf trailing behind Hakimi (tucked cleanly around neck/back so chest star gem stays 100% uncovered!)
    scarf_mat = bpy.data.materials.new("ScarfRed")
    s_bsdf = scarf_mat.node_tree.nodes.get("Principled BSDF")
    s_bsdf.inputs["Base Color"].default_value = (0.88, 0.09, 0.11, 1.0)
    s_bsdf.inputs["Roughness"].default_value = 0.62
    if "Sheen Weight" in s_bsdf.inputs:
        s_bsdf.inputs["Sheen Weight"].default_value = 0.55

    segs = 18
    s_len = 2.95
    bm = bmesh.new()
    s_rows = []
    for i in range(segs + 1):
        u = i / float(segs)
        y = -u * s_len
        hw = 0.185 * (1.0 - 0.18 * u + 0.12 * math.sin(u * math.pi))
        v0 = bm.verts.new((-hw, y, 0.0))
        v1 = bm.verts.new((hw, y, 0.0))
        s_rows.append((v0, v1))
    for i in range(segs):
        bm.faces.new((s_rows[i][0], s_rows[i][1], s_rows[i + 1][1], s_rows[i + 1][0]))
    scarf_mesh = bpy.data.meshes.new("ScarfMesh")
    bm.to_mesh(scarf_mesh)
    bm.free()
    for p in scarf_mesh.polygons:
        p.use_smooth = True
    scarf_mesh.materials.append(scarf_mat)
    scarf_obj = bpy.data.objects.new("Scarf", scarf_mesh)
    scarf_obj.parent = hak_anchor
    scarf_obj.location = (0.0, -0.22, 0.44)
    sc.collection.objects.link(scarf_obj)
    scarf_base = np.array([v.co[:] for v in scarf_mesh.vertices], dtype=np.float32)

    # 5. Anti-Gravity Floating Golden Nano Banana + Delicate Glowing Star Halo Ring!
    ban_mat = bpy.data.materials.new("NanoBananaGold")
    bn_bsdf = ban_mat.node_tree.nodes.get("Principled BSDF")
    bn_bsdf.inputs["Base Color"].default_value = (1.0, 0.80, 0.12, 1.0)
    bn_bsdf.inputs["Metallic"].default_value = 0.35
    bn_bsdf.inputs["Roughness"].default_value = 0.22
    if "Emission Color" in bn_bsdf.inputs:
        bn_bsdf.inputs["Emission Color"].default_value = (1.0, 0.78, 0.10, 1.0)
        bn_bsdf.inputs["Emission Strength"].default_value = 0.65

    halo_mat = bpy.data.materials.new("BananaStarHalo")
    h_bsdf = halo_mat.node_tree.nodes.get("Principled BSDF")
    h_bsdf.inputs["Base Color"].default_value = (1.0, 0.88, 0.38, 1.0)
    if "Emission Color" in h_bsdf.inputs:
        h_bsdf.inputs["Emission Color"].default_value = (1.0, 0.86, 0.32, 1.0)
        h_bsdf.inputs["Emission Strength"].default_value = 1.45

    banana_root = bpy.data.objects.new("NanoBananaRoot", None)
    banana_root.parent = fuselage_grp
    banana_root.location = (0.94, -1.68, 2.58)
    sc.collection.objects.link(banana_root)

    c_data = bpy.data.curves.new("BananaCurve", type="CURVE")
    c_data.dimensions = "3D"
    c_data.bevel_depth = 0.112
    c_data.bevel_resolution = 6
    c_data.resolution_u = 14
    c_data.use_fill_caps = True
    sp = c_data.splines.new("NURBS")
    bpts = [
        (-0.22, 0.0, -0.32, 0.36),
        ( 0.02, 0.0, -0.17, 0.96),
        ( 0.13, 0.0,  0.04, 1.06),
        ( 0.06, 0.0,  0.22, 0.86),
        (-0.13, 0.0,  0.35, 0.32),
    ]
    sp.points.add(len(bpts) - 1)
    for idx, (bx, by, bz, brad) in enumerate(bpts):
        sp.points[idx].co = (bx, by, bz, 1.0)
        sp.points[idx].radius = brad
    sp.use_endpoint_u = True
    sp.order_u = 4
    c_data.materials.append(ban_mat)
    banana_mesh_obj = bpy.data.objects.new("NanoBanana", c_data)
    banana_mesh_obj.parent = banana_root
    sc.collection.objects.link(banana_mesh_obj)

    halo_grp = bpy.data.objects.new("BananaHaloGrp", None)
    halo_grp.parent = banana_root
    halo_grp.rotation_euler = (math.radians(24), math.radians(-18), 0.0)
    sc.collection.objects.link(halo_grp)

    bpy.ops.mesh.primitive_torus_add(major_radius=0.40, minor_radius=0.012, major_segments=32, minor_segments=8)
    halo_ring = bpy.context.active_object
    halo_ring.name = "BananaHaloRing"
    halo_ring.parent = halo_grp
    halo_ring.data.materials.append(halo_mat)

    for si in range(4):
        ang = si * math.pi * 0.5
        bm = bmesh.new()
        s_r = 0.056 if si % 2 == 0 else 0.040
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s_r, matrix=Matrix.Diagonal((1.4, 0.35, 1.4, 1.0)))
        sm = bpy.data.meshes.new(f"BananaSparkle_{si}")
        bm.to_mesh(sm)
        bm.free()
        sm.materials.append(halo_mat)
        so = bpy.data.objects.new(f"BananaSparkle_{si}", sm)
        so.parent = halo_grp
        so.location = (math.cos(ang) * 0.40, math.sin(ang) * 0.40, 0.03 * (1 if si % 2 == 0 else -1))
        sc.collection.objects.link(so)

    # 6. Dedicated warm hero face fill + peach-gold hair rim attached to PlaneRoot so Hakimi shines even upside down!
    hl_data = bpy.data.lights.new("HeroFaceFill", type="POINT")
    hl_data.energy = 145.0
    hl_data.color = (1.0, 0.96, 0.89)
    hl_data.shadow_soft_size = 1.8
    hl_obj = bpy.data.objects.new("HeroFaceFill", hl_data)
    hl_obj.parent = plane_root
    hl_obj.location = (-2.0, -3.4, 3.6)
    sc.collection.objects.link(hl_obj)

    rim_data = bpy.data.lights.new("HeroHairRim", type="POINT")
    rim_data.energy = 105.0
    rim_data.color = (1.0, 0.91, 0.72)
    rim_data.shadow_soft_size = 1.4
    rim_obj = bpy.data.objects.new("HeroHairRim", rim_data)
    rim_obj.parent = plane_root
    rim_obj.location = (2.1, -2.6, 4.4)
    sc.collection.objects.link(rim_obj)

    return plane_root, propeller, hak_arm, scarf_mesh, scarf_base, banana_root, halo_grp, exhaust_grp


def build_skywriting_ribbon(sc, spec):
    """
    Build the ICONIC Blender thick white 3D skywriting contrail ribbon
    upgraded with silky procedural wispy cloud-noise bump & soft Fresnel vapor feathering!
    """
    rib_mat = bpy.data.materials.new("SkywritingRibbonMat")
    nt = rib_mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.92
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.03
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.58

    texc = nt.nodes.new("ShaderNodeTexCoord")
    noise1 = nt.nodes.new("ShaderNodeTexNoise")
    noise1.inputs["Scale"].default_value = 2.6
    noise1.inputs["Detail"].default_value = 5.0
    noise1.inputs["Roughness"].default_value = 0.68

    noise2 = nt.nodes.new("ShaderNodeTexNoise")
    noise2.inputs["Scale"].default_value = 7.2
    noise2.inputs["Detail"].default_value = 3.0

    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.22
    cr.color_ramp.elements[0].color = (0.86, 0.92, 1.0, 1.0)
    cr.color_ramp.elements[1].position = 0.72
    cr.color_ramp.elements[1].color = (1.0, 0.99, 0.95, 1.0)

    b_m2 = nt.nodes.new("ShaderNodeMath")
    b_m2.operation = "MULTIPLY_ADD"
    b_m2.inputs[1].default_value = 0.35
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.44
    bump.inputs["Distance"].default_value = 0.16

    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (0.97, 0.985, 1.0, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 0.40

    # Soft Fresnel vapor edge feathering so the 360° loop feels like luminous sculpted vapor!
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    pow_n = nt.nodes.new("ShaderNodeMath")
    pow_n.operation = "POWER"
    pow_n.inputs[1].default_value = 1.75
    mul_f = nt.nodes.new("ShaderNodeMath")
    mul_f.operation = "MULTIPLY"
    mul_f.inputs[1].default_value = 0.66

    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    trans.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    mix_s = nt.nodes.new("ShaderNodeMixShader")

    lp = nt.nodes.new("ShaderNodeLightPath")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    trans_sh = nt.nodes.new("ShaderNodeBsdfTransparent")
    trans_sh.inputs["Color"].default_value = (0.76, 0.80, 0.90, 1.0)

    nt.links.new(texc.outputs["Object"], noise1.inputs["Vector"])
    nt.links.new(texc.outputs["Object"], noise2.inputs["Vector"])
    nt.links.new(noise1.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])

    nt.links.new(noise2.outputs["Fac"], b_m2.inputs[0])
    nt.links.new(noise1.outputs["Fac"], b_m2.inputs[2])
    nt.links.new(b_m2.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(lw.outputs["Facing"], pow_n.inputs[0])
    nt.links.new(pow_n.outputs["Value"], mul_f.inputs[0])
    nt.links.new(mul_f.outputs["Value"], mix_s.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix_s.inputs[1])
    nt.links.new(trans.outputs["BSDF"], mix_s.inputs[2])

    nt.links.new(lp.outputs["Is Shadow Ray"], mix_sh.inputs["Fac"])
    nt.links.new(mix_s.outputs["Shader"], mix_sh.inputs[1])
    nt.links.new(trans_sh.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    # Buttery-smooth NURBS 3D curve across frames f = 118..315
    f_start, f_end = 118, 315
    c_data = bpy.data.curves.new("LoopRibbonCurve", type="CURVE")
    c_data.dimensions = "3D"
    c_data.bevel_depth = 0.28
    c_data.bevel_resolution = 8
    c_data.resolution_u = 12
    c_data.use_fill_caps = True
    c_data.bevel_factor_mapping_start = "SPLINE"
    c_data.bevel_factor_mapping_end = "SPLINE"

    spline = c_data.splines.new("NURBS")
    sub_frames = list(range(f_start, f_end + 1, 2))
    if sub_frames[-1] != f_end:
        sub_frames.append(f_end)
    pts = [to_bl(spec["frames"][f]["tail_smoke"]) for f in sub_frames]
    spline.points.add(len(pts) - 1)
    for i, pt in enumerate(pts):
        f_cur = sub_frames[i]
        spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)
        loop_w = smoothstep(142, 162, f_cur) * (1.0 - smoothstep(218, 240, f_cur))
        puff_mod = 1.0 + 0.14 * math.sin(i * 1.25)
        spline.points[i].radius = (0.76 + 0.38 * loop_w) * puff_mod
    spline.use_endpoint_u = True
    spline.order_u = 4
    c_data.materials.append(rib_mat)
    rib_obj = bpy.data.objects.new("LoopRibbon", c_data)
    sc.collection.objects.link(rib_obj)
    return rib_obj, c_data, rib_mat, f_start, f_end


def apply_frame_pose(
    frame_idx, spec, plane_root, propeller, hak_arm, scarf_mesh, scarf_base,
    banana_root, halo_grp, exhaust_grp, rib_data, rib_f0, rib_f1, grass_anim, butterflies
):
    fr = spec["frames"][frame_idx]
    t = fr["t"]

    # 1. Exact 4x4 transform matrix from canonical [right, fwd, up] -> Blender [X, Y, Z]!
    pos_b = to_bl(fr["pos"])
    col_x = to_bl(fr["right"])
    col_y = to_bl(fr["fwd"])   # Local +Y is nose forward in Blender glTF import!
    col_z = to_bl(fr["up"])
    s = spec["meta"]["plane_scale"]

    mat = Matrix((
        (col_x.x * s, col_y.x * s, col_z.x * s, pos_b.x),
        (col_x.y * s, col_y.y * s, col_z.y * s, pos_b.y),
        (col_x.z * s, col_y.z * s, col_z.z * s, pos_b.z),
        (0.0,         0.0,         0.0,         1.0),
    ))
    plane_root.matrix_world = mat

    # 2. Spin wooden propeller around local Y (nose axis in Blender!)
    if propeller is not None:
        propeller.rotation_mode = "XYZ"
        propeller.rotation_euler = (0.0, fr["prop_angle"], 0.0)

    # 3. Pose Hakimi's Blender Armature bones dynamically per frame!
    if hak_arm is not None:
        p2_w = smoothstep(232, 254, frame_idx) if fr["pass"] == 2 else 0.0
        loop_w = 1.0 if fr["in_loop"] else 0.0

        # Subtle torso turn on Pass 2 so her chest star gem & waving arm open gracefully toward camera!
        set_bone_arm_rot(hak_arm, "Spine", -4.0 * p2_w, 0.0, 6.0 * p2_w)
        set_bone_arm_rot(hak_arm, "Chest", -4.0 * p2_w, 0.0, 6.0 * p2_w)

        # Head & Neck: Pass 1 gazes excitedly forward; Pass 2 turns ~30° (total ~42° w/ torso) toward camera to show BOTH heterochromia eyes!
        head_yaw = -8.0 * (1.0 - p2_w) + 30.0 * p2_w
        head_pitch = (7.0 * loop_w + 2.0) * (1.0 - p2_w) + (-3.0 + 3.0 * math.sin(t * 4.5)) * p2_w
        head_roll = (4.0 * math.sin(t * 5.0)) * (1.0 - p2_w) + (7.5 * math.sin(t * 4.2)) * p2_w
        set_bone_arm_rot(hak_arm, "Neck", head_pitch * 0.25, head_roll * 0.25, head_yaw * 0.28)
        set_bone_arm_rot(hak_arm, "Head", head_pitch * 0.75, head_roll * 0.75, head_yaw * 0.72)

        # Arms: On Pass 2, raise & wave her camera-facing LeftArm happily above the wing!
        l_arm_lift = -18.0 * (1.0 - p2_w) + (-128.0 + 22.0 * math.sin(t * 12.5)) * p2_w
        l_arm_fwd = 8.0 * (1.0 - p2_w) + (-26.0 + 8.0 * math.cos(t * 6.0)) * p2_w
        l_arm_pitch = (-20.0 * p2_w) + 6.0 * math.sin(t * 5.5) * (1.0 - p2_w)
        set_bone_arm_rot(hak_arm, "LeftArm", l_arm_pitch, l_arm_lift, l_arm_fwd)

        r_arm_lift = (24.0 + 12.0 * math.sin(t * 7.0)) * (1.0 - p2_w) + 20.0 * p2_w
        set_bone_arm_rot(hak_arm, "RightArm", 8.0, r_arm_lift, 10.0)

        # Dynamic slipstream sway on hair locks (+X sweeps backward into wind!)
        wind_boost = 1.0 + 0.45 * loop_w
        set_bone_arm_rot(
            hak_arm, "Hair_L",
            (24.0 + 11.0 * math.sin(t * 13.0)) * wind_boost,
            8.0 * math.cos(t * 9.5),
            6.0 * math.sin(t * 8.2),
        )
        set_bone_arm_rot(
            hak_arm, "Hair_R",
            (24.0 + 11.0 * math.sin(t * 13.0 + 1.4)) * wind_boost,
            -8.0 * math.cos(t * 9.5 + 1.1),
            -6.0 * math.sin(t * 8.2 + 0.8),
        )
        set_bone_arm_rot(
            hak_arm, "Hair_Back",
            (30.0 + 12.0 * math.sin(t * 11.5 + 0.6)) * wind_boost,
            6.0 * math.sin(t * 7.8),
            5.0 * math.cos(t * 8.6),
        )

        # Lively happy blue cat tail wagging in slipstream!
        set_bone_arm_rot(
            hak_arm, "Tail",
            14.0 + 10.0 * math.cos(t * 7.2),
            6.0 * math.sin(t * 6.5),
            28.0 * math.sin(t * 9.5),
        )

    # 4. Animate crimson scarf mesh smoothly
    s_len = 2.95
    coords = scarf_base.copy()
    u = np.clip(-coords[:, 1] / s_len, 0.0, 1.0)
    coords[:, 2] += np.sin(t * 15.0 - u * 6.8) * 0.30 * u + 0.08 * u
    coords[:, 0] += np.cos(t * 10.5 - u * 5.4) * 0.32 * u
    scarf_mesh.vertices.foreach_set("co", coords.ravel())
    scarf_mesh.update()

    # 5. Animate floating golden Nano Banana + delicate spinning star halo ring!
    banana_root.location = (0.94, -1.68, 2.58 + math.sin(t * 3.8) * 0.16)
    banana_root.rotation_euler = (0.0, 0.22 + math.sin(t * 2.6) * 0.14, t * 2.0)
    halo_grp.rotation_euler = (math.radians(24) + 0.12 * math.sin(t * 3.0), math.radians(-18), -t * 3.2)

    # 6. Animate thick 3D skywriting ribbon + wispy exhaust puff connecting smoothly to tail!
    if frame_idx <= rib_f0 or frame_idx >= 358:
        rib_data.bevel_factor_start = 0.0
        rib_data.bevel_factor_end = 0.0001
        exhaust_grp.scale = (0.001, 0.001, 0.001)
    else:
        prog_end = min(1.0, (frame_idx - rib_f0) / float(rib_f1 - rib_f0))
        prog_start = 0.0 if frame_idx < 312 else min(prog_end - 0.0005, ((frame_idx - 312) / 45.0) ** 1.25)
        rib_data.bevel_factor_start = max(0.0, prog_start)
        rib_data.bevel_factor_end = max(prog_start + 0.0005, prog_end)
        # Puff visible while ribbon is actively extruding from tail (f=122..312)!
        ex_vis = 1.0 if (122 <= frame_idx <= 312) else 0.001
        ex_pulse = ex_vis * (0.95 + 0.12 * math.sin(t * 16.0))
        exhaust_grp.scale = (ex_pulse, ex_pulse, ex_pulse)
        exhaust_grp.rotation_euler = (0.0, t * 3.5, 0.0)

    # 7. Smooth wind-swaying foreground grass & fluttering 3D butterflies (envelope = 0 at f=0, f<=108, f>=359 -> ZERO jump vs static plate!)
    env = smoothstep(108, 128, frame_idx) * (1.0 - smoothstep(340, 359, frame_idx))
    if grass_anim is not None:
        V_cur = grass_anim["base_V"].copy()
        if env > 1e-4:
            gust = np.sin(t * 2.6 + grass_anim["phase"]) * (0.14 * env) * grass_anim["bh"]
            gust2 = np.cos(t * 1.9 + grass_anim["phase"] * 0.7) * (0.07 * env) * grass_anim["bh"]
            V_cur[:, 2, 0] += gust * 0.45
            V_cur[:, 2, 1] += gust2 * 0.45
            V_cur[:, 3, 0] += gust
            V_cur[:, 3, 1] += gust2
        grass_anim["mesh"].vertices.foreach_set("co", V_cur.ravel())
        grass_anim["mesh"].update()

    for bf in butterflies:
        ph = bf["phase"]
        sp = bf["speed"]
        dx = math.sin(t * 1.35 * sp + ph) * 0.48 * env
        dy = math.cos(t * 0.95 * sp + ph) * 0.28 * env
        dz = math.sin(t * 2.60 * sp + ph) * 0.24 * env
        bf["root"].location = bf["base_pos"] + Vector((dx, dy, dz))
        # Tilt butterflies ~-38° toward camera so their colorful sculpted wings read clearly!
        bf["root"].rotation_euler = (
            math.radians(-38.0 + 10.0 * math.sin(t * 2.0 + ph) * env),
            math.radians(10.0 * math.cos(t * 1.5 + ph) * env),
            math.radians(32.0 * math.cos(t * 1.35 * sp + ph) * env) + (ph - 2.5) * 0.35,
        )
        flap = math.radians(48.0 * math.sin(t * 18.0 * sp + ph) * env + 22.0)
        for side, w_obj in bf["wings"]:
            w_obj.rotation_euler = (0.0, -side * flap, 0.0)


def main():
    import shutil
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = "full" if "--full" in argv else "preview"
    spp = 14
    for a in argv:
        if a.startswith("--spp="):
            spp = int(a.split("=")[1])

    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)

    with open(SPEC_PATH, "r", encoding="utf-8") as f:
        spec = json.load(f)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    has_gpu = enable_metal_gpu()
    sc = bpy.context.scene
    setup_render(sc, spp=spp, use_gpu=has_gpu)
    setup_world_sky(sc)
    setup_camera_and_lights(sc, spec)
    build_sculpted_clouds(sc, spec)
    grass_anim, butterflies = build_landscape_and_grass(sc, spec)
    rib_obj, rib_data, rib_mat, rib_f0, rib_f1 = build_skywriting_ribbon(sc, spec)
    plane_root, propeller, hak_arm, scarf_mesh, scarf_base, banana_root, halo_grp, exhaust_grp = build_plane_and_hakimi(sc, spec, rib_mat)

    t0 = time.time()
    if mode == "preview":
        targets = [
            (135, os.path.join(PREVIEW_DIR, "04_p4_seam3_f135.png")),
            (184, os.path.join(PREVIEW_DIR, "04_p4_loop_apex_f184.png")),
            (272, os.path.join(PREVIEW_DIR, "04_p4_pass2_closeup_f272.png")),
        ]
        for i, (fidx, out_path) in enumerate(targets):
            t_f = time.time()
            apply_frame_pose(
                fidx, spec, plane_root, propeller, hak_arm, scarf_mesh, scarf_base,
                banana_root, halo_grp, exhaust_grp, rib_data, rib_f0, rib_f1, grass_anim, butterflies
            )
            sc.render.filepath = out_path
            bpy.ops.render.render(write_still=True)
            print(f"Panel 4 (Blender Cycles): {i + 1}/{len(targets)} f={fidx:03d} ({time.time() - t_f:.2f}s, total {time.time() - t0:.1f}s)", flush=True)
    else:
        total = spec["meta"]["total_frames"]
        # Smart static-plate caching: for f < 108 or f >= 360, plane & ribbon are completely off-screen from Panel 4!
        # Render ONE crisp high-SPP static plate (frame 0) and reuse it identically for static frames -> cuts render time by 42%!
        plate_path = os.path.join(OUT_DIR, "frame_0000.png")
        sc.cycles.samples = 32
        apply_frame_pose(
            0, spec, plane_root, propeller, hak_arm, scarf_mesh, scarf_base,
            banana_root, halo_grp, exhaust_grp, rib_data, rib_f0, rib_f1, grass_anim, butterflies
        )
        sc.render.filepath = plate_path
        bpy.ops.render.render(write_still=True)
        print(f"Panel 4 static hero plate rendered in {time.time() - t0:.2f}s (32 spp)", flush=True)

        sc.cycles.samples = spp
        active_start, active_end = 108, 359
        for fidx in range(1, total):
            out_path = os.path.join(OUT_DIR, f"frame_{fidx:04d}.png")
            if fidx < active_start or fidx > active_end:
                shutil.copyfile(plate_path, out_path)
                continue
            if os.path.exists(out_path) and os.path.getsize(out_path) > 5000:
                continue
            t_f = time.time()
            apply_frame_pose(
                fidx, spec, plane_root, propeller, hak_arm, scarf_mesh, scarf_base,
                banana_root, halo_grp, exhaust_grp, rib_data, rib_f0, rib_f1, grass_anim, butterflies
            )
            sc.render.filepath = out_path
            bpy.ops.render.render(write_still=True)
            done_a = fidx - active_start + 1
            tot_a = active_end - active_start + 1
            if done_a % 20 == 0 or fidx == active_end:
                print(f"Panel 4 (Blender Cycles): active {done_a}/{tot_a} f={fidx:03d} ({time.time() - t_f:.2f}s, total {time.time() - t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
