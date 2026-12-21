"""
Photorealistic Blender 5.3.1 Cycles Metal GPU renderer for Pixel Chop Studio.
Renders 1080x1920 3D glossy polymer-clay/acrylic blocks (1x1 -> 96x128 = 12,288 cubes)
on a procedural honey-oak butcher block with a raytraced brushed-steel Japanese chef knife.
"""
import json
import math
import os
import shutil
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from easter_eggs import create_easter_egg, resolve_easter_egg_config, update_easter_egg

# Parse custom args after "--"
argv = sys.argv
custom_args = argv[argv.index("--") + 1:] if "--" in argv else []
IS_PREVIEW = "--preview" in custom_args
IS_RESUME = "--resume" in custom_args
SAMPLES = 12
if "--samples" in custom_args:
    SAMPLES = int(custom_args[custom_args.index("--samples") + 1])

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if "--episode" in custom_args:
    EP_DIR = os.path.abspath(os.path.join(WORKSPACE, custom_args[custom_args.index("--episode") + 1]))
else:
    EP_DIR = os.path.join(WORKSPACE, "episodes", "01-example")

BUILD_DIR = os.path.join(EP_DIR, "build")
PREVIEW_DIR = os.path.join(BUILD_DIR, "blender_preview")
FRAMES_DIR = os.path.join(BUILD_DIR, "blender_frames")

with open(os.path.join(BUILD_DIR, "plan.json"), "r", encoding="utf-8") as f:
    PLAN = json.load(f)
with open(os.path.join(EP_DIR, "config.json"), "r", encoding="utf-8") as f:
    CONFIG = json.load(f)

SLAB_W = 3.12
SLAB_H = 4.16   # Exact 3:4 portrait
SLAB_D = 0.36   # Tactile 3D clay slab thickness

# =============================================================================
# 1. INTEGRAL IMAGE & EXACT sRGB -> LINEAR CONVERSION
# =============================================================================
def srgb_to_linear(arr):
    arr = np.clip(arr, 0.0, 1.0)
    return np.where(arr <= 0.04045, arr / 12.92, np.power((arr + 0.055) / 1.055, 2.4))


def load_subject_integral(img_path):
    bl_img = bpy.data.images.load(img_path, check_existing=True)
    bl_img.colorspace_settings.name = "sRGB"
    w, h = bl_img.size[0], bl_img.size[1]
    # Blender stores image pixels bottom-to-top in sRGB floats [0..1], RGBA
    raw = np.empty(w * h * 4, dtype=np.float32)
    bl_img.pixels.foreach_get(raw)
    rgba = raw.reshape((h, w, 4))
    # Flip vertically so row 0 = TOP of portrait (matching gridRowToWorldY(0) = +SLAB_H/2)
    rgb_srgb = rgba[::-1, :, :3]
    # Compute mean in sRGB (or linear — linear matches physical Cycles color blend seamlessly!)
    rgb_lin = srgb_to_linear(rgb_srgb).astype(np.float64)

    # Summed-area table (h+1, w+1, 3)
    sat = np.zeros((h + 1, w + 1, 3), dtype=np.float64)
    sat[1:, 1:, :] = np.cumsum(np.cumsum(rgb_lin, axis=0), axis=1)
    return bl_img, sat, w, h


def query_grid_colors(sat, img_w, img_h, row_splits, col_splits, rows_total, cols_total):
    """Vectorized O(1) per-cell mean linear RGB color for all nRows x nCols cells."""
    r0 = np.clip(np.round(np.array(row_splits[:-1]) / rows_total * img_h).astype(np.int32), 0, img_h - 1)
    r1 = np.clip(np.round(np.array(row_splits[1:]) / rows_total * img_h).astype(np.int32), r0 + 1, img_h)
    c0 = np.clip(np.round(np.array(col_splits[:-1]) / cols_total * img_w).astype(np.int32), 0, img_w - 1)
    c1 = np.clip(np.round(np.array(col_splits[1:]) / cols_total * img_w).astype(np.int32), c0 + 1, img_w)

    # 2D broadcast indices (nRows, nCols)
    R0, C0 = np.meshgrid(r0, c0, indexing="ij")
    R1, C1 = np.meshgrid(r1, c1, indexing="ij")
    area = ((R1 - R0) * (C1 - C0))[:, :, None].astype(np.float64)
    sums = sat[R1, C1] - sat[R0, C1] - sat[R1, C0] + sat[R0, C0]
    return (sums / np.maximum(area, 1.0)).reshape(-1, 3).astype(np.float32)


# =============================================================================
# 2. SCENE, CYCLES METAL GPU, STUDIO SOFTBOX LIGHTING & CAMERA
# =============================================================================
def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"

    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == "METAL")

    scene.cycles.device = "GPU"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.030
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 0
    scene.cycles.volume_bounces = 0
    scene.cycles.transparent_max_bounces = 2
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 8.0
    scene.render.use_persistent_data = True

    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 15

    # Cinema-grade AgX color management (rich glossy rolloff & deep jet-black grooves!)
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.02

    # Dark studio room ambient world -> keeps deep crevices jet-black & metallic knife reflections dramatic!
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.048, 0.042, 0.038, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    # Camera (55mm macro studio lens, tilted ~10.5 deg south to reveal 3D bottom slab wall!)
    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 55.0
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.1
    cam_data.clip_end = 100.0
    cam = bpy.data.objects.new("StudioCam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = Vector((0.0, -2.55, 13.75))
    direction = Vector((0.0, -0.05, 0.14)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    def add_area_light(name, loc, target, energy, size_x, size_y, color=(1.0, 0.99, 0.97), spread=math.radians(95)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = size_x
        ld.size_y = size_y
        ld.energy = energy
        ld.color = color
        ld.spread = spread
        obj = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(obj)
        obj.location = Vector(loc)
        d = Vector(target) - obj.location
        obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return obj

    # 1. Main Overhead Studio Softbox (high & broad -> silky even glossy clay sheen across portrait,
    #    ZERO blown-out forehead hotspot, PLUS crisp upper-left white sparkle dot on ALL 12,288 cubes!)
    add_area_light(
        "KeySoftbox",
        loc=(-3.1, 5.2, 9.4),
        target=(0.0, 0.10, 0.20),
        energy=430.0,
        size_x=7.8,
        size_y=4.8,
        color=(1.0, 0.985, 0.96),
        spread=math.radians(96),
    )

    # 2. Crisp Left Rim Light Strip (highlights rounded corner bevels & bright brushed knife edge!)
    add_area_light(
        "LeftRim",
        loc=(-6.6, 2.4, 4.5),
        target=(0.0, 0.0, 0.20),
        energy=220.0,
        size_x=2.4,
        size_y=7.6,
        color=(1.0, 0.98, 0.95),
        spread=math.radians(92),
    )

    # 3. Soft Right Fill (keeps shadows dimensional and illuminates vertical knife blade face!)
    add_area_light(
        "RightFill",
        loc=(6.4, -1.6, 6.6),
        target=(0.0, 0.0, 0.15),
        energy=135.0,
        size_x=5.6,
        size_y=6.4,
        color=(0.95, 0.97, 1.0),
        spread=math.radians(112),
    )

    # 4. Warm Front-Low Bounce Card (rich golden-silver studio reflection on tilted steel knife!)
    add_area_light(
        "FrontKnifeBounce",
        loc=(0.2, -6.2, 3.6),
        target=(0.0, 0.0, 0.55),
        energy=50.0,
        size_x=7.5,
        size_y=2.4,
        color=(1.0, 0.96, 0.90),
        spread=math.radians(105),
    )

    return scene


# =============================================================================
# 3. PHOTOREALISTIC PROCEDURAL HONEY-OAK CUTTING BOARD
# =============================================================================
def create_cutting_board(scene):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=8.0)
    mesh = bpy.data.meshes.new("CuttingBoard")
    bm.to_mesh(mesh)
    bm.free()

    board = bpy.data.objects.new("CuttingBoard", mesh)
    board.scale = (1.1, 1.8, 1.0)
    board.location = (0.0, 0.0, 0.0)
    scene.collection.objects.link(board)

    mat = bpy.data.materials.new("HoneyOakBoard")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.46
    bsdf.inputs["Coat Weight"].default_value = 0.14
    bsdf.inputs["Coat Roughness"].default_value = 0.28

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    # Smooth natural wide honey-oak vertical grain (matching reference frame_01.png!)
    mapping.inputs["Scale"].default_value = (1.35, 0.28, 1.0)

    # Organic wavy wood rings via Wave texture with gentle Noise distortion
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 1.45
    wave.inputs["Distortion"].default_value = 7.8
    wave.inputs["Detail"].default_value = 4.5
    wave.inputs["Detail Scale"].default_value = 1.4
    wave.inputs["Detail Roughness"].default_value = 0.55

    # Fine subtle vertical oak pores
    fibers = nt.nodes.new("ShaderNodeTexNoise")
    fibers.inputs["Scale"].default_value = 28.0
    fibers.inputs["Detail"].default_value = 6.0
    fibers.inputs["Roughness"].default_value = 0.60

    fiber_map = nt.nodes.new("ShaderNodeMapping")
    fiber_map.inputs["Scale"].default_value = (8.5, 0.45, 1.0)

    mix_grain = nt.nodes.new("ShaderNodeMix")
    mix_grain.data_type = "FLOAT"
    mix_grain.inputs["Factor"].default_value = 0.28

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    elts = ramp.color_ramp.elements
    # Warm sanded honey-oak reference palette (smooth natural contrast, never corrugated!)
    elts[0].position = 0.12
    elts[0].color = (0.25, 0.145, 0.065, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.48)
    e_mid.color = (0.37, 0.235, 0.115, 1.0)
    elts[1].position = 0.88
    elts[1].color = (0.47, 0.320, 0.168, 1.0)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.009
    bump.inputs["Distance"].default_value = 0.004

    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(tex_coord.outputs["Object"], fiber_map.inputs["Vector"])
    nt.links.new(fiber_map.outputs["Vector"], fibers.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], mix_grain.inputs["A"])
    nt.links.new(fibers.outputs["Fac"], mix_grain.inputs["B"])
    nt.links.new(mix_grain.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(mix_grain.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    board.data.materials.append(mat)
    return board


# =============================================================================
# 4. GLOSSY POLYMER-CLAY / ACRYLIC MATERIAL (100% GLOSSY FROM 1 TO 12,288!)
# =============================================================================
def create_blocks_material(bl_img):
    mat = bpy.data.materials.new("GlossyClayBlocks")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    # PERMANENT SILKY-GLOSSY ENAMEL / POLYMER-CLAY FINISH (NEVER TURNS MATTE, ZERO BLOWN-OUT GLARE!)
    bsdf.inputs["Roughness"].default_value = 0.135
    bsdf.inputs["IOR"].default_value = 1.50
    bsdf.inputs["Specular IOR Level"].default_value = 0.58
    bsdf.inputs["Coat Weight"].default_value = 0.88
    bsdf.inputs["Coat Roughness"].default_value = 0.062
    bsdf.inputs["Coat IOR"].default_value = 1.52
    bsdf.inputs["Subsurface Weight"].default_value = 0.055
    bsdf.inputs["Subsurface Scale"].default_value = 0.025

    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "Col"

    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bl_img
    tex.extension = "EXTEND"

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.name = "RevealMix"
    mix_col.inputs["Factor"].default_value = 0.0

    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(attr.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(tex.outputs["Color"], mix_col.inputs["B"])
    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    return mat, mix_col, bsdf


# =============================================================================
# 5. HIGH-DETAIL 3D JAPANESE GYUTO CHEF KNIFE (TRUE RAYTRACED REFLECTIONS!)
# =============================================================================
def create_chef_knife(scene):
    root = bpy.data.objects.new("ChefKnifeRoot", None)
    root.rotation_mode = "ZYX"
    scene.collection.objects.link(root)

    # Inner pivot along exact cutting edge (z=0): tilts broad mirror-like steel face ~20 deg toward camera
    pivot = bpy.data.objects.new("KnifeBladePivot", None)
    pivot.parent = root
    pivot.rotation_euler = Euler((-0.36, 0.0, 0.0), "XYZ")
    scene.collection.objects.link(pivot)

    # --- Sculpted double-bevel Japanese Gyuto/Kiritsuke blade ---
    blade_start_x = -2.30
    edge_t = 0.002
    stations = [
        (blade_start_x + 0.00, 0.00, 0.80, 0.026),
        (blade_start_x + 1.15, 0.00, 0.80, 0.025),
        (blade_start_x + 2.45, 0.00, 0.78, 0.022),
        (blade_start_x + 3.50, 0.01, 0.74, 0.018),
        (blade_start_x + 4.10, 0.08, 0.66, 0.014),
        (blade_start_x + 4.52, 0.24, 0.54, 0.009),
        (blade_start_x + 4.80, 0.42, 0.44, 0.003),
    ]

    bm = bmesh.new()
    rings = []
    for x, e, s, t in stations:
        m = e + (s - e) * 0.20
        tm = t * 0.72
        # 6-vertex cross section ring (CCW viewed from +X)
        ring = [
            bm.verts.new((x, -edge_t, e)),  # 0 edge -Y
            bm.verts.new((x, -tm, m)),      # 1 bevel -Y
            bm.verts.new((x, -t, s)),       # 2 spine -Y
            bm.verts.new((x, +t, s)),       # 3 spine +Y
            bm.verts.new((x, +tm, m)),      # 4 bevel +Y
            bm.verts.new((x, +edge_t, e)),  # 5 edge +Y
        ]
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(6):
            kn = (k + 1) % 6
            bm.faces.new((r0[k], r1[k], r1[kn], r0[kn]))

    # Cap heel & tip
    bm.faces.new(tuple(reversed(rings[0])))
    bm.faces.new(tuple(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    blade_mesh = bpy.data.meshes.new("KnifeBladeMesh")
    bm.to_mesh(blade_mesh)
    bm.free()

    # Keep sharp crisp metallic edge creases (flat faces on bevel transition look super authentic!)
    blade_obj = bpy.data.objects.new("KnifeBlade", blade_mesh)
    blade_obj.parent = pivot
    scene.collection.objects.link(blade_obj)

    # True Cycles Brushed Stainless Steel Material (reflects oak board, glossy blocks, & softboxes!)
    steel = bpy.data.materials.new("JapaneseSteel")
    steel.use_nodes = True
    nt = steel.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.68, 0.70, 0.74, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.97
    bsdf.inputs["Roughness"].default_value = 0.14
    bsdf.inputs["Anisotropic"].default_value = 0.48
    bsdf.inputs["Coat Weight"].default_value = 0.20
    bsdf.inputs["Coat Roughness"].default_value = 0.06

    # Subtle micro-brushed satin roughness texture
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.5, 45.0, 45.0)
    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 28.0
    ns.inputs["Detail"].default_value = 6.0
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.2
    mr.inputs["From Max"].default_value = 0.8
    mr.inputs["To Min"].default_value = 0.11
    mr.inputs["To Max"].default_value = 0.21
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], ns.inputs["Vector"])
    nt.links.new(ns.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    blade_obj.data.materials.append(steel)

    # --- Tang Neck ---
    bm_t = bmesh.new()
    bmesh.ops.create_cube(bm_t, size=1.0)
    tm = bpy.data.meshes.new("KnifeTangMesh")
    bm_t.to_mesh(tm)
    bm_t.free()
    tang = bpy.data.objects.new("KnifeTang", tm)
    tang.parent = pivot
    tang.location = (blade_start_x - 0.12, 0.0, 0.62)
    tang.scale = (0.28, 0.07, 0.28)
    tang.data.materials.append(steel)
    scene.collection.objects.link(tang)

    # --- Dark Ebony Ferrule Collar (Octagonal Wa-Handle) ---
    bm_f = bmesh.new()
    bmesh.ops.create_cone(bm_f, cap_ends=True, cap_tris=False, segments=8, radius1=0.145, radius2=0.132, depth=0.34)
    fm = bpy.data.meshes.new("KnifeFerruleMesh")
    bm_f.to_mesh(fm)
    bm_f.free()
    ferrule = bpy.data.objects.new("KnifeFerrule", fm)
    ferrule.parent = pivot
    ferrule.location = (blade_start_x - 0.40, 0.0, 0.62)
    ferrule.rotation_euler = (0.0, math.pi * 0.5, 0.0)
    ferrule.scale = (1.16, 0.72, 1.0)
    ebony = bpy.data.materials.new("EbonyFerrule")
    ebony.use_nodes = True
    eb = ebony.node_tree.nodes["Principled BSDF"]
    eb.inputs["Base Color"].default_value = (0.025, 0.018, 0.014, 1.0)
    eb.inputs["Roughness"].default_value = 0.32
    ferrule.data.materials.append(ebony)
    scene.collection.objects.link(ferrule)

    # --- Warm Walnut Octagonal Japanese Wa-Handle ---
    bm_h = bmesh.new()
    bmesh.ops.create_cone(bm_h, cap_ends=True, cap_tris=False, segments=8, radius1=0.172, radius2=0.145, depth=1.65)
    hm = bpy.data.meshes.new("KnifeHandleMesh")
    bm_h.to_mesh(hm)
    bm_h.free()
    handle = bpy.data.objects.new("KnifeHandle", hm)
    handle.parent = pivot
    handle.location = (blade_start_x - 1.38, 0.0, 0.62)
    handle.rotation_euler = (0.0, math.pi * 0.5, 0.0)
    handle.scale = (1.18, 0.72, 1.0)
    walnut = bpy.data.materials.new("WalnutHandle")
    walnut.use_nodes = True
    wb = walnut.node_tree.nodes["Principled BSDF"]
    wb.inputs["Base Color"].default_value = (0.14, 0.068, 0.032, 1.0)
    wb.inputs["Roughness"].default_value = 0.45
    wb.inputs["Coat Weight"].default_value = 0.12
    handle.data.materials.append(walnut)
    scene.collection.objects.link(handle)

    return root


# =============================================================================
# 6. PARAMETRIC ROUNDED-BEVEL BLOCK MESH BUILDER (1 -> 12,288 GLOSSY CUBES!)
# =============================================================================
def grid_col_to_x(col_pos):
    return (col_pos / PLAN["cols"] - 0.5) * SLAB_W


def grid_row_to_y(row_pos):
    return (0.5 - row_pos / PLAN["rows"]) * SLAB_H


def get_grid_splits(completed_cuts):
    row_splits = [0, PLAN["rows"]]
    col_splits = [0, PLAN["cols"]]
    for i in range(completed_cuts):
        c = PLAN["cuts"][i]
        if c["axis"] == "H":
            row_splits.append(c["gridPos"])
        else:
            col_splits.append(c["gridPos"])
    row_splits.sort()
    col_splits.sort()
    return row_splits, col_splits


def build_perimeter_template(seg):
    """
    Build unit rounded-rectangle corner perimeter template with exact analytic XY corner normals.
    Each of the 4 quadrants has (seg + 1) points -> P = 4 * (seg + 1) points CCW around +Z.
    Returns:
      sx, sy: (P,) corner quadrant signs in {-1, +1}
      nx, ny: (P,) unit outward XY corner normals
    """
    # Quadrant order CCW: (+,+), (-,+), (-,-), (+,-)
    quads = [
        (+1.0, +1.0, 0.0, math.pi * 0.5),
        (-1.0, +1.0, math.pi * 0.5, math.pi),
        (-1.0, -1.0, math.pi, math.pi * 1.5),
        (+1.0, -1.0, math.pi * 1.5, math.pi * 2.0),
    ]
    sx_l, sy_l, nx_l, ny_l = [], [], [], []
    for qs_x, qs_y, a0, a1 in quads:
        for k in range(seg + 1):
            ang = a0 + (a1 - a0) * (k / seg)
            sx_l.append(qs_x)
            sy_l.append(qs_y)
            nx_l.append(math.cos(ang))
            ny_l.append(math.sin(ang))
    return (
        np.array(sx_l, dtype=np.float32),
        np.array(sy_l, dtype=np.float32),
        np.array(nx_l, dtype=np.float32),
        np.array(ny_l, dtype=np.float32),
    )


PERIM_ULTRA = build_perimeter_template(6)   # P = 28 (CAD-smooth giant corners for 1..16 blocks)
PERIM_SMOOTH = build_perimeter_template(3)  # P = 16 (lush curved corners for 17..1024 blocks)
PERIM_MICRO = build_perimeter_template(1)   # P = 8  (identical bevel profile for 1025..12288 micro-blocks)


def update_blocks_mesh(blocks_obj, sat, img_w, img_h, t, completed_cuts):
    """
    UNIFIED 1..12,288 seamless parametric 4-ring rounded-corner flat-top beveled block builder!
    - ZERO color-space jump (always linear FLOAT_COLOR!)
    - ZERO shading/normal pop (exact analytic custom normals: flat (0,0,1) top + smooth 45deg curved bevel + vertical walls!)
    - ZERO gap/bevel discontinuity across all 222 cuts!
    """
    row_splits, col_splits = get_grid_splits(completed_cuts)
    n_rows = len(row_splits) - 1
    n_cols = len(col_splits) - 1
    total = n_rows * n_cols

    colors = query_grid_colors(sat, img_w, img_h, row_splits, col_splits, PLAN["rows"], PLAN["cols"])

    # Tactile clay/silicone split-recoil pulse right after latest cut
    last_cut = PLAN["cuts"][completed_cuts - 1] if completed_cuts > 0 else None
    recoil = 0.0
    if last_cut is not None:
        age = t - last_cut["time"]
        if 0.0 <= age < 0.18:
            u = age / 0.18
            recoil = math.exp(-u * 5.8) * math.sin(u * math.pi) * min(1.0, 22.0 / max(n_rows, n_cols))

    r_arr = np.array(row_splits, dtype=np.float32)
    c_arr = np.array(col_splits, dtype=np.float32)

    y_tops = (0.5 - r_arr[:-1] / PLAN["rows"]) * SLAB_H
    y_bots = (0.5 - r_arr[1:] / PLAN["rows"]) * SLAB_H
    cell_hs = y_tops - y_bots
    cys = (y_tops + y_bots) * 0.5

    x_lefts = (c_arr[:-1] / PLAN["cols"] - 0.5) * SLAB_W
    x_rights = (c_arr[1:] / PLAN["cols"] - 0.5) * SLAB_W
    cell_ws = x_rights - x_lefts
    cxs = (x_lefts + x_rights) * 0.5

    if recoil > 1e-4 and last_cut is not None:
        if last_cut["axis"] == "H":
            cys = cys + np.where(r_arr[1:] == last_cut["gridPos"], recoil * 0.024, 0.0)
            cys = cys - np.where(r_arr[:-1] == last_cut["gridPos"], recoil * 0.024, 0.0)
        else:
            cxs = cxs - np.where(c_arr[1:] == last_cut["gridPos"], recoil * 0.024, 0.0)
            cxs = cxs + np.where(c_arr[:-1] == last_cut["gridPos"], recoil * 0.024, 0.0)

    CY, CX = np.meshgrid(cys, cxs, indexing="ij")
    CH, CW = np.meshgrid(cell_hs, cell_ws, indexing="ij")

    cx = CX.ravel()
    cy = CY.ravel()
    cw = CW.ravel()
    ch = CH.ravel()

    # Subtle vertical micro-hop on newly split edge blocks
    z_lift = np.zeros(total, dtype=np.float32)
    if recoil > 1e-4 and last_cut is not None:
        if last_cut["axis"] == "H":
            row_hit = (r_arr[1:] == last_cut["gridPos"]) | (r_arr[:-1] == last_cut["gridPos"])
            z_lift = np.repeat(row_hit, n_cols).astype(np.float32) * (recoil * 0.015)
        else:
            col_hit = (c_arr[1:] == last_cut["gridPos"]) | (c_arr[:-1] == last_cut["gridPos"])
            z_lift = np.tile(col_hit, n_rows).astype(np.float32) * (recoil * 0.015)

    # ONE continuous gap & bevel formula from 1 block all the way to 12,288 blocks!
    min_dim = np.minimum(cw, ch)
    gap = np.minimum(min_dim * 0.095, 0.026)
    hw = np.maximum(0.002, (cw - gap) * 0.5)
    hh = np.maximum(0.002, (ch - gap) * 0.5)

    # Generous rounded XY corners on giant blocks tapering seamlessly to crisp micro-bevels on 12,288 cubes!
    r_xy = np.minimum(np.minimum(min_dim * 0.145, 0.34), np.minimum(hw, hh) * 0.48)
    r_z = np.minimum(np.minimum(min_dim * 0.140, 0.092), np.minimum(np.minimum(hw, hh) * 0.40, SLAB_D * 0.28))

    # Inner core half-dimensions for rounded XY corners
    ix = np.maximum(0.0, hw - r_xy)
    iy = np.maximum(0.0, hh - r_xy)

    sx, sy, nx, ny = PERIM_ULTRA if total <= 16 else (PERIM_SMOOTH if total <= 1024 else PERIM_MICRO)
    P = len(sx)

    # Base rounded perimeter XY for all N blocks: shape (N, P)
    px_outer = cx[:, None] + ix[:, None] * sx[None, :] + r_xy[:, None] * nx[None, :]
    py_outer = cy[:, None] + iy[:, None] * sy[None, :] + r_xy[:, None] * ny[None, :]

    # 4 vertical rings forming a razor-clean circular quarter-arc top bevel + true flat top:
    # Ring 0: z = z_lift                        (inset = 0,          normal = (nx, ny, 0))
    # Ring 1: z = z_lift + D - r_z              (inset = 0,          normal = (nx, ny, 0))
    # Ring 2: z = z_lift + D - 0.2929 * r_z     (inset = 0.2929*r_z, normal = (0.7071*nx, 0.7071*ny, 0.7071))
    # Ring 3: z = z_lift + D                    (inset = r_z,        normal = (0, 0, 1) -> TRUE FLAT MIRROR TOP!)
    c45 = 0.70710678
    in2 = 0.29289322 * r_z[:, None]
    in3 = r_z[:, None]

    # Shrink top bevel rings smoothly inward along (nx, ny) while keeping corners strictly inside block
    px_r2 = cx[:, None] + np.maximum(0.0, hw[:, None] - r_xy[:, None] - in2) * sx[None, :] + r_xy[:, None] * nx[None, :]
    py_r2 = cy[:, None] + np.maximum(0.0, hh[:, None] - r_xy[:, None] - in2) * sy[None, :] + r_xy[:, None] * ny[None, :]
    # Exact geometric inset when r_xy >= in2: simply offset along corner normal when small
    small_mask = (hw[:, None] - r_xy[:, None]) < in3
    # Even cleaner & guaranteed non-self-intersecting for ALL aspect ratios:
    # Outer ring has radius r_xy around (ix, iy); inset rings simply reduce (hw, hh) by `inset` and scale r_xy!
    hw2 = np.maximum(0.0005, hw - 0.29289322 * r_z)
    hh2 = np.maximum(0.0005, hh - 0.29289322 * r_z)
    rxy2 = np.minimum(r_xy, np.minimum(hw2, hh2) * 0.92)
    px_r2 = cx[:, None] + (hw2 - rxy2)[:, None] * sx[None, :] + rxy2[:, None] * nx[None, :]
    py_r2 = cy[:, None] + (hh2 - rxy2)[:, None] * sy[None, :] + rxy2[:, None] * ny[None, :]

    hw3 = np.maximum(0.0004, hw - r_z)
    hh3 = np.maximum(0.0004, hh - r_z)
    rxy3 = np.minimum(r_xy, np.minimum(hw3, hh3) * 0.92)
    px_r3 = cx[:, None] + (hw3 - rxy3)[:, None] * sx[None, :] + rxy3[:, None] * nx[None, :]
    py_r3 = cy[:, None] + (hh3 - rxy3)[:, None] * sy[None, :] + rxy3[:, None] * ny[None, :]

    z0 = np.broadcast_to(z_lift[:, None], (total, P))
    z1 = np.broadcast_to((z_lift + SLAB_D - r_z)[:, None], (total, P))
    z2 = np.broadcast_to((z_lift + SLAB_D - 0.29289322 * r_z)[:, None], (total, P))
    z3 = np.broadcast_to((z_lift + SLAB_D)[:, None], (total, P))

    V_PER_BLOCK = 4 * P
    verts = np.empty((total, 4, P, 3), dtype=np.float32)
    verts[:, 0, :, 0] = px_outer; verts[:, 0, :, 1] = py_outer; verts[:, 0, :, 2] = z0
    verts[:, 1, :, 0] = px_outer; verts[:, 1, :, 1] = py_outer; verts[:, 1, :, 2] = z1
    verts[:, 2, :, 0] = px_r2;    verts[:, 2, :, 1] = py_r2;    verts[:, 2, :, 2] = z2
    verts[:, 3, :, 0] = px_r3;    verts[:, 3, :, 1] = py_r3;    verts[:, 3, :, 2] = z3
    verts_flat = verts.reshape(-1, 3)

    # Exact analytic per-vertex normals (IDENTICAL smooth-bevel + razor-flat-top across all 1..12,288 blocks!)
    n_one = np.empty((4, P, 3), dtype=np.float32)
    n_one[0, :, 0] = nx;        n_one[0, :, 1] = ny;        n_one[0, :, 2] = 0.0
    n_one[1, :, 0] = nx;        n_one[1, :, 1] = ny;        n_one[1, :, 2] = 0.0
    n_one[2, :, 0] = c45 * nx;  n_one[2, :, 1] = c45 * ny;  n_one[2, :, 2] = c45
    n_one[3, :, 0] = 0.0;       n_one[3, :, 1] = 0.0;       n_one[3, :, 2] = 1.0
    vert_normals = np.tile(n_one.reshape(V_PER_BLOCK, 3), (total, 1))

    # Build topology for one block: 3*P side/bevel quads + 1 top P-gon!
    k = np.arange(P, dtype=np.int32)
    kn = (k + 1) % P
    q_r01 = np.stack([k, kn, P + kn, P + k], axis=1)
    q_r12 = np.stack([P + k, P + kn, 2 * P + kn, 2 * P + k], axis=1)
    q_r23 = np.stack([2 * P + k, 2 * P + kn, 3 * P + kn, 3 * P + k], axis=1)
    quads_one = np.concatenate([q_r01, q_r12, q_r23], axis=0)  # (3*P, 4)
    top_one = np.arange(3 * P, 4 * P, dtype=np.int32)          # (P,)

    # Broadcast faces across all N blocks cleanly
    block_voff = (np.arange(total, dtype=np.int32) * V_PER_BLOCK)
    all_quads = (quads_one[None, :, :] + block_voff[:, None, None]).reshape(-1)
    all_tops = (top_one[None, :] + block_voff[:, None]).reshape(-1)
    all_loops = np.concatenate([all_quads, all_tops])

    n_quads = total * 3 * P
    n_tops = total
    n_faces = n_quads + n_tops

    loop_totals = np.empty(n_faces, dtype=np.int32)
    loop_totals[:n_quads] = 4
    loop_totals[n_quads:] = P

    loop_starts = np.empty(n_faces, dtype=np.int32)
    loop_starts[:n_quads] = np.arange(0, n_quads * 4, 4, dtype=np.int32)
    loop_starts[n_quads:] = n_quads * 4 + np.arange(0, n_tops * P, P, dtype=np.int32)

    old_mesh = blocks_obj.data
    new_mesh = bpy.data.meshes.new("BlocksMesh")

    new_mesh.vertices.add(len(verts_flat))
    new_mesh.vertices.foreach_set("co", verts_flat.ravel())

    new_mesh.loops.add(len(all_loops))
    new_mesh.loops.foreach_set("vertex_index", all_loops)

    new_mesh.polygons.add(n_faces)
    new_mesh.polygons.foreach_set("loop_start", loop_starts)
    new_mesh.polygons.foreach_set("loop_total", loop_totals)
    new_mesh.polygons.foreach_set("use_smooth", np.ones(n_faces, dtype=bool))

    # Linear FLOAT_COLOR on EVERY frame (ZERO sRGB double-gamma jump!)
    col_attr = new_mesh.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="POINT")
    col_rgba = np.ones((total, 4), dtype=np.float32)
    col_rgba[:, :3] = colors
    vert_cols = np.repeat(col_rgba, V_PER_BLOCK, axis=0)
    col_attr.data.foreach_set("color", vert_cols.ravel())

    # Exact world slab UVMap for seamless portrait reveal
    uv_layer = new_mesh.uv_layers.new(name="UVMap")
    loop_co = verts_flat[all_loops]
    uvs = np.empty((len(all_loops), 2), dtype=np.float32)
    uvs[:, 0] = (loop_co[:, 0] + SLAB_W * 0.5) / SLAB_W
    uvs[:, 1] = (loop_co[:, 1] + SLAB_H * 0.5) / SLAB_H
    uv_layer.data.foreach_set("uv", uvs.ravel())

    new_mesh.update()
    # Apply exact analytic custom normals -> razor-flat glossy top + silky 45-deg curved bevel everywhere!
    new_mesh.normals_split_custom_set_from_vertices(vert_normals)

    if old_mesh and old_mesh.materials:
        for m in old_mesh.materials:
            new_mesh.materials.append(m)
    blocks_obj.data = new_mesh
    if old_mesh and old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)


# =============================================================================
# 7. KNIFE CHOREOGRAPHY (STRICT 14-PASS H<->V ALTERNATION + SMOOTH EXIT)
# =============================================================================
def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def set_hierarchy_visible(root_obj, visible):
    hide = not visible
    root_obj.hide_render = hide
    for child in root_obj.children_recursive:
        child.hide_render = hide


def update_knife(knife_root, t):
    cuts = PLAN["cuts"]
    first = cuts[0]
    last = cuts[-1]
    z_cut = SLAB_D - 0.015

    if t <= first["time"]:
        u = clamp(t / first["time"], 0.0, 1.0)
        drop_phase = smoothstep(0.50, 1.0, u)
        y_pos = grid_row_to_y(first["gridPos"])
        x_pos = lerp(3.4, -0.15, smoothstep(0.0, 0.68, u))
        z_pos = lerp(1.95, z_cut, pow(drop_phase, 2.2))
        set_hierarchy_visible(knife_root, u > 0.05)
        knife_root.location = (x_pos, y_pos, z_pos)
        knife_root.rotation_euler = Euler((0.0, 0.0, 0.0), "ZYX")
        return

    if t >= last["time"]:
        exit_u = clamp((t - last["time"]) / (PLAN["knifeExitEnd"] - last["time"]), 0.0, 1.0)
        if exit_u >= 1.0:
            set_hierarchy_visible(knife_root, False)
            return
        set_hierarchy_visible(knife_root, True)
        start_x = -0.15 if last["axis"] == "H" else grid_col_to_x(last["gridPos"])
        start_y = grid_row_to_y(last["gridPos"]) if last["axis"] == "H" else -0.10
        start_ang = 0.0 if last["axis"] == "H" else math.pi * 0.5
        lift = smoothstep(0.0, 0.45, exit_u)
        slide = smoothstep(0.12, 1.0, exit_u)
        knife_root.location = (
            lerp(start_x, 5.8, slide * slide),
            lerp(start_y, start_y - 0.65, slide),
            lerp(z_cut, 2.8, lift),
        )
        knife_root.rotation_euler = Euler((0.0, -slide * 0.18, start_ang - slide * 0.16), "ZYX")
        return

    set_hierarchy_visible(knife_root, True)
    lo, hi = 0, len(cuts) - 1
    while lo < hi:
        mid = (lo + hi + 1) >> 1
        if cuts[mid]["time"] <= t:
            lo = mid
        else:
            hi = mid - 1

    prev = cuts[lo]
    nxt = cuts[min(lo + 1, len(cuts) - 1)]
    dt = max(0.001, nxt["time"] - prev["time"])
    u = clamp((t - prev["time"]) / dt, 0.0, 1.0)

    prev_ang = 0.0 if prev["axis"] == "H" else math.pi * 0.5
    nxt_ang = 0.0 if nxt["axis"] == "H" else math.pi * 0.5

    prev_x = -0.15 if prev["axis"] == "H" else grid_col_to_x(prev["gridPos"])
    prev_y = grid_row_to_y(prev["gridPos"]) if prev["axis"] == "H" else -0.10
    nxt_x = -0.15 if nxt["axis"] == "H" else grid_col_to_x(nxt["gridPos"])
    nxt_y = grid_row_to_y(nxt["gridPos"]) if nxt["axis"] == "H" else -0.10

    is_rot = prev["axis"] != nxt["axis"]
    travel_u = smoothstep(0.14, 0.80, u)
    pos_x = lerp(prev_x, nxt_x, travel_u)
    pos_y = lerp(prev_y, nxt_y, travel_u)
    rot_z = lerp(prev_ang, nxt_ang, smoothstep(0.12, 0.82, u))

    max_lift = clamp(dt * 2.8, 0.78, 1.35) if is_rot else clamp(dt * 2.5, 0.28, 0.82)
    if u < 0.14:
        z_pos = z_cut
    elif u < 0.62:
        lu = (u - 0.14) / 0.48
        z_pos = lerp(z_cut, z_cut + max_lift, math.sin(lu * math.pi * 0.5))
    else:
        du = (u - 0.62) / 0.38
        z_pos = lerp(z_cut + max_lift, z_cut, pow(du, 2.3))

    pitch_y = math.sin(u * math.pi) * (0.06 if is_rot else 0.04)
    knife_root.location = (pos_x, pos_y, z_pos)
    knife_root.rotation_euler = Euler((0.0, pitch_y, rot_z), "ZYX")


# =============================================================================
# 8. MAIN RENDER DRIVER (PREVIEW OR FULL 830-FRAME ANIMATION)
# =============================================================================
def main():
    scene = setup_scene()
    img_path = os.path.join(EP_DIR, CONFIG["image"])
    bl_img, sat, img_w, img_h = load_subject_integral(img_path)

    create_cutting_board(scene)
    blocks_mat, reveal_mix_node, blocks_bsdf = create_blocks_material(bl_img)

    init_mesh = bpy.data.meshes.new("BlocksInit")
    init_mesh.materials.append(blocks_mat)
    blocks_obj = bpy.data.objects.new("Blocks", init_mesh)
    scene.collection.objects.link(blocks_obj)

    knife_root = create_chef_knife(scene)
    egg_cfg = resolve_easter_egg_config(CONFIG)
    egg_root = create_easter_egg(scene, egg_cfg)

    def set_frame_state(t, preview_egg=False):
        completed = 0
        for i, c in enumerate(PLAN["cuts"]):
            if c["time"] <= t:
                completed = i + 1
            else:
                break

        update_blocks_mesh(blocks_obj, sat, img_w, img_h, t, completed)
        update_knife(knife_root, t)
        update_easter_egg(egg_root, egg_cfg, t, preview_force=preview_egg)

        # Reveal blend: KEEP FULL GLOSSY 3D CLAY/ACRYLIC SPARKLE EVEN AT REVEAL (matches z12.png!)
        if t < PLAN["revealTime"]:
            rev = 0.0
        else:
            rev = smoothstep(0.0, 0.42, t - PLAN["revealTime"])
        reveal_mix_node.inputs["Factor"].default_value = rev
        blocks_bsdf.inputs["Coat Weight"].default_value = lerp(0.88, 0.78, rev)
        blocks_bsdf.inputs["Coat Roughness"].default_value = lerp(0.062, 0.085, rev)
        blocks_bsdf.inputs["Roughness"].default_value = lerp(0.135, 0.160, rev)
        return completed, rev

    if IS_PREVIEW:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        samples = [
            ("01_start_0cuts", 0.0),
            ("02_cut5_vert", PLAN["cuts"][4]["time"] + 0.03),
            ("03_boundary_256", 252 / 30.0),
            ("04_boundary_288", 258 / 30.0),
            ("05_boundary_1024", 386 / 30.0),
            ("06_boundary_1088", 392 / 30.0),
            ("07_cut222_final", PLAN["lastCutTime"] + 0.02),
            ("08_reveal_sharp", PLAN["revealTime"] + 1.0),
        ]
        if egg_cfg:
            samples.append(("09_easter_egg", egg_cfg["tStart"] + egg_cfg["duration"] * 0.5))
        for name, t in samples:
            t0 = time.time()
            set_frame_state(t, preview_egg=(name == "09_easter_egg"))
            out_path = os.path.join(PREVIEW_DIR, f"{name}.png")
            scene.render.filepath = out_path
            bpy.ops.render.render(write_still=True)
            print(f"[PREVIEW] {name}.png (t={t:.2f}s) rendered in {time.time() - t0:.2f}s", flush=True)
        return

    # FULL ANIMATION RENDER (resumable + static hold frame deduplication!)
    os.makedirs(FRAMES_DIR, exist_ok=True)
    total_frames = PLAN["totalFrames"]
    fps = PLAN["fps"]
    static_start_t = PLAN["revealTime"] + 0.48
    static_master_path = None

    t_all = time.time()
    rendered_now = 0
    for f_idx in range(total_frames):
        out_path = os.path.join(FRAMES_DIR, f"frame_{f_idx:04d}.png")
        t = f_idx / fps

        if t >= static_start_t and static_master_path is not None:
            if not (IS_RESUME and os.path.exists(out_path) and os.path.getsize(out_path) > 20000):
                shutil.copyfile(static_master_path, out_path)
            continue

        if IS_RESUME and os.path.exists(out_path) and os.path.getsize(out_path) > 20000:
            if t >= static_start_t and static_master_path is None:
                static_master_path = out_path
            continue

        t0 = time.time()
        completed, rev = set_frame_state(t)
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True)
        dt_f = time.time() - t0
        rendered_now += 1

        if t >= static_start_t and static_master_path is None:
            static_master_path = out_path

        if f_idx % 20 == 0 or f_idx == total_frames - 1 or rendered_now <= 3:
            elapsed = time.time() - t_all
            avg = elapsed / max(rendered_now, 1)
            remaining_unique = max(0, int(round(static_start_t * fps)) - f_idx)
            eta = avg * remaining_unique
            print(
                f"[CYCLES] Frame {f_idx + 1}/{total_frames} (t={t:.2f}s, cuts={completed}) "
                f"| {dt_f:.2f}s | elapsed {elapsed/60:.1f}m | ETA {eta/60:.1f}m",
                flush=True,
            )

    print(f"[DONE] Rendered all {total_frames} Cycles frames in {(time.time() - t_all)/60:.1f}m!", flush=True)


if __name__ == "__main__":
    main()
