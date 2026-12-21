"""
Procedural 3D Glossy Clay Background Easter-Egg Props for PixelCut (Blender 5.3.1 Cycles).

Adds a tiny, charming, ray-traced 3D prop ("duck", "mushroom", "frog", "ufo", "banana")
that briefly peeks onto the wooden cutting board edge mid-video (~1.5s) as a hidden
"Did you spot it?!" rewatch challenge — driving 140%+ APV and comment engagement!

Usage in episode config.json:
  "easterEgg": "auto"
  OR
  "easterEgg": { "type": "duck", "tStart": 11.4, "duration": 1.65, "side": "right", "y": 1.35 }
"""
import hashlib
import math
import bmesh
import bpy
from mathutils import Euler, Vector

PROP_TYPES = ("duck", "mushroom", "frog", "ufo", "banana", "cat")


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def _smoothstep(e0, e1, x):
    t = _clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _clay_mat(name, rgba, roughness=0.18, coat=0.82, metallic=0.0, emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.07
    if emission > 0.0:
        bsdf.inputs["Emission Color"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def _add_uv_sphere(scene, parent, name, loc, scale, mat, rot=(0.0, 0.0, 0.0), segs=20, rings=12):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    mesh = bpy.data.meshes.new(name + "Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.parent = parent
    obj.location = Vector(loc)
    obj.scale = Vector(scale)
    obj.rotation_euler = Euler(rot, "XYZ")
    obj.data.materials.append(mat)
    scene.collection.objects.link(obj)
    return obj


def _add_cone(scene, parent, name, loc, scale, r1, r2, depth, mat, rot=(0.0, 0.0, 0.0), segs=18):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    mesh = bpy.data.meshes.new(name + "Mesh")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.parent = parent
    obj.location = Vector(loc)
    obj.scale = Vector(scale)
    obj.rotation_euler = Euler(rot, "XYZ")
    obj.data.materials.append(mat)
    scene.collection.objects.link(obj)
    return obj


def _build_duck(scene, root):
    m_yellow = _clay_mat("EggDuckYellow", (0.98, 0.72, 0.02, 1.0), roughness=0.14, coat=0.92)
    m_orange = _clay_mat("EggDuckBeak", (0.94, 0.22, 0.01, 1.0), roughness=0.18, coat=0.80)
    m_eye = _clay_mat("EggBlackEye", (0.01, 0.01, 0.01, 1.0), roughness=0.06, coat=1.0)
    m_white = _clay_mat("EggWhiteSpec", (0.95, 0.95, 0.95, 1.0), roughness=0.08, coat=0.95)

    # Plump glossy rubber-duck body resting flat on z=0
    _add_uv_sphere(scene, root, "DuckBody", (0.0, 0.0, 0.14), (0.20, 0.25, 0.15), m_yellow)
    # Tail flick
    _add_cone(scene, root, "DuckTail", (0.0, -0.22, 0.21), (1.0, 1.0, 1.0), 0.08, 0.01, 0.14, m_yellow, rot=(-0.75, 0.0, 0.0))
    # Cute wings
    _add_uv_sphere(scene, root, "DuckWingL", (-0.17, -0.02, 0.15), (0.06, 0.13, 0.08), m_yellow, rot=(0.0, 0.25, 0.15))
    _add_uv_sphere(scene, root, "DuckWingR", (0.17, -0.02, 0.15), (0.06, 0.13, 0.08), m_yellow, rot=(0.0, -0.25, -0.15))
    # Head
    _add_uv_sphere(scene, root, "DuckHead", (0.0, 0.12, 0.34), (0.145, 0.145, 0.14), m_yellow)
    # Flat duck bill pointing forward (+Y)
    _add_uv_sphere(scene, root, "DuckBeak", (0.0, 0.27, 0.31), (0.085, 0.095, 0.038), m_orange)
    # Glossy cute eyes + specular glint dot
    for sx in (-1.0, 1.0):
        _add_uv_sphere(scene, root, f"DuckEye{sx}", (sx * 0.088, 0.22, 0.385), (0.028, 0.026, 0.028), m_eye, segs=12, rings=8)
        _add_uv_sphere(scene, root, f"DuckGlint{sx}", (sx * 0.092, 0.242, 0.398), (0.009, 0.009, 0.009), m_white, segs=8, rings=6)


def _build_mushroom(scene, root):
    m_stem = _clay_mat("EggShroomStem", (0.88, 0.78, 0.62, 1.0), roughness=0.24, coat=0.65)
    m_cap = _clay_mat("EggShroomCap", (0.86, 0.04, 0.03, 1.0), roughness=0.12, coat=0.95)
    m_spot = _clay_mat("EggShroomSpot", (0.96, 0.95, 0.90, 1.0), roughness=0.14, coat=0.90)
    m_eye = _clay_mat("EggShroomEye", (0.01, 0.01, 0.01, 1.0), roughness=0.06, coat=1.0)

    _add_cone(scene, root, "ShroomStem", (0.0, 0.0, 0.13), (1.0, 1.0, 1.0), 0.115, 0.085, 0.26, m_stem)
    # Plump dome cap
    _add_uv_sphere(scene, root, "ShroomCap", (0.0, 0.0, 0.28), (0.25, 0.25, 0.17), m_cap)
    # Iconic white polka dots visible from overhead 55mm camera!
    spots = [
        (0.0, 0.0, 0.435, 0.068),
        (0.14, 0.10, 0.365, 0.056),
        (-0.15, 0.08, 0.365, 0.054),
        (0.12, -0.13, 0.355, 0.052),
        (-0.12, -0.14, 0.355, 0.055),
        (0.0, 0.19, 0.33, 0.045),
    ]
    for idx, (x, y, z, r) in enumerate(spots):
        _add_uv_sphere(scene, root, f"ShroomSpot{idx}", (x, y, z), (r, r, r * 0.55), m_spot, segs=12, rings=8)
    # Cute tiny eyes on stem
    for sx in (-1.0, 1.0):
        _add_uv_sphere(scene, root, f"ShroomEye{sx}", (sx * 0.042, -0.098, 0.13), (0.018, 0.016, 0.024), m_eye, segs=10, rings=8)


def _build_frog(scene, root):
    m_green = _clay_mat("EggFrogGreen", (0.08, 0.58, 0.10, 1.0), roughness=0.14, coat=0.92)
    m_belly = _clay_mat("EggFrogBelly", (0.65, 0.85, 0.38, 1.0), roughness=0.20, coat=0.75)
    m_white = _clay_mat("EggFrogWhite", (0.96, 0.96, 0.96, 1.0), roughness=0.08, coat=0.95)
    m_eye = _clay_mat("EggFrogPupil", (0.01, 0.01, 0.01, 1.0), roughness=0.05, coat=1.0)
    m_blush = _clay_mat("EggFrogBlush", (0.95, 0.28, 0.38, 1.0), roughness=0.22, coat=0.70)

    _add_uv_sphere(scene, root, "FrogBody", (0.0, 0.0, 0.14), (0.22, 0.21, 0.14), m_green)
    _add_uv_sphere(scene, root, "FrogBelly", (0.0, 0.08, 0.11), (0.14, 0.14, 0.09), m_belly)
    # Cute chubby frog legs
    for sx in (-1.0, 1.0):
        _add_uv_sphere(scene, root, f"FrogLeg{sx}", (sx * 0.19, -0.08, 0.08), (0.09, 0.12, 0.08), m_green)
        # Big googly frog eye bumps on top!
        _add_uv_sphere(scene, root, f"FrogBump{sx}", (sx * 0.11, 0.08, 0.27), (0.075, 0.075, 0.075), m_green)
        _add_uv_sphere(scene, root, f"FrogSclera{sx}", (sx * 0.11, 0.125, 0.285), (0.052, 0.045, 0.052), m_white, segs=12, rings=8)
        _add_uv_sphere(scene, root, f"FrogPupil{sx}", (sx * 0.11, 0.16, 0.292), (0.028, 0.022, 0.028), m_eye, segs=10, rings=8)
        _add_uv_sphere(scene, root, f"FrogBlush{sx}", (sx * 0.15, 0.14, 0.17), (0.036, 0.022, 0.024), m_blush, segs=10, rings=8)


def _build_ufo(scene, root):
    m_metal = _clay_mat("EggUfoMetal", (0.72, 0.76, 0.84, 1.0), roughness=0.12, coat=0.95, metallic=0.92)
    m_dome = _clay_mat("EggUfoDome", (0.12, 0.92, 0.55, 1.0), roughness=0.06, coat=1.0, emission=0.45)
    m_glow = _clay_mat("EggUfoGlow", (0.98, 0.84, 0.12, 1.0), roughness=0.10, coat=0.9, emission=1.6)

    # Classic flying saucer hovering at z=0.35 (casts cool shadow on wood!)
    _add_uv_sphere(scene, root, "UfoSaucer", (0.0, 0.0, 0.34), (0.28, 0.28, 0.075), m_metal)
    _add_uv_sphere(scene, root, "UfoDome", (0.0, 0.0, 0.42), (0.135, 0.135, 0.11), m_dome)
    for k in range(6):
        ang = k * (math.pi * 2.0 / 6.0)
        _add_uv_sphere(
            scene, root, f"UfoLight{k}",
            (math.cos(ang) * 0.21, math.sin(ang) * 0.21, 0.365),
            (0.028, 0.028, 0.022), m_glow, segs=10, rings=6
        )


def _build_banana(scene, root):
    m_yellow = _clay_mat("EggBananaYellow", (0.98, 0.80, 0.04, 1.0), roughness=0.16, coat=0.88)
    m_tip = _clay_mat("EggBananaTip", (0.12, 0.07, 0.02, 1.0), roughness=0.45, coat=0.3)

    # Curved glossy banana built from 7 overlapping smooth spheres along a crescent arc
    pts = [
        (-0.20, -0.10, 0.09, 0.042),
        (-0.14, -0.02, 0.10, 0.062),
        (-0.06,  0.04, 0.105, 0.074),
        ( 0.03,  0.06, 0.105, 0.076),
        ( 0.12,  0.03, 0.10, 0.066),
        ( 0.19, -0.04, 0.09, 0.048),
    ]
    for i, (x, y, z, r) in enumerate(pts):
        _add_uv_sphere(scene, root, f"BanSeg{i}", (x, y, z), (r * 1.15, r, r), m_yellow, segs=14, rings=10)
    _add_uv_sphere(scene, root, "BanTipL", (-0.23, -0.14, 0.09), (0.028, 0.035, 0.028), m_tip, segs=10, rings=8)
    _add_uv_sphere(scene, root, "BanTipR", (0.23, -0.08, 0.09), (0.024, 0.028, 0.024), m_tip, segs=10, rings=8)


def _build_cat(scene, root):
    """Cute glossy obsidian-black clay cat ('Cthulhu' channel lore mascot!) with glowing emerald eyes."""
    m_black = _clay_mat("EggCatBlack", (0.025, 0.024, 0.032, 1.0), roughness=0.14, coat=0.94)
    m_pink = _clay_mat("EggCatPink", (0.94, 0.36, 0.52, 1.0), roughness=0.22, coat=0.75)
    m_eye = _clay_mat("EggCatEye", (0.14, 0.94, 0.36, 1.0), roughness=0.06, coat=1.0, emission=0.85)
    m_pupil = _clay_mat("EggCatPupil", (0.01, 0.01, 0.01, 1.0), roughness=0.04, coat=1.0)
    m_white = _clay_mat("EggCatGlint", (0.98, 0.98, 0.98, 1.0), roughness=0.06, coat=1.0)

    # Plump sitting cat body resting on z=0
    _add_uv_sphere(scene, root, "CatBody", (0.0, -0.02, 0.15), (0.17, 0.21, 0.16), m_black)
    # Cute rounded head facing forward (+Y)
    _add_uv_sphere(scene, root, "CatHead", (0.0, 0.09, 0.34), (0.155, 0.145, 0.135), m_black)
    # Pointy cat ears + pink inner triangles
    for sx in (-1.0, 1.0):
        _add_cone(scene, root, f"CatEar{sx}", (sx * 0.095, 0.08, 0.47), (1.0, 1.0, 1.0), 0.062, 0.008, 0.13, m_black, rot=(0.08, -sx * 0.24, 0.0))
        _add_cone(scene, root, f"CatEarIn{sx}", (sx * 0.092, 0.105, 0.46), (1.0, 1.0, 1.0), 0.034, 0.005, 0.085, m_pink, rot=(0.12, -sx * 0.24, 0.0))
        # Glowing emerald eyes + vertical slit pupils + sparkle dot
        _add_uv_sphere(scene, root, f"CatEye{sx}", (sx * 0.065, 0.215, 0.355), (0.036, 0.024, 0.034), m_eye, segs=12, rings=8)
        _add_uv_sphere(scene, root, f"CatPupil{sx}", (sx * 0.065, 0.236, 0.355), (0.011, 0.012, 0.026), m_pupil, segs=10, rings=8)
        _add_uv_sphere(scene, root, f"CatGlint{sx}", (sx * 0.075, 0.240, 0.370), (0.009, 0.009, 0.009), m_white, segs=8, rings=6)
        # Tiny front paws
        _add_uv_sphere(scene, root, f"CatPaw{sx}", (sx * 0.08, 0.16, 0.055), (0.052, 0.062, 0.045), m_black, segs=12, rings=8)
    # Cute tiny pink nose
    _add_uv_sphere(scene, root, "CatNose", (0.0, 0.236, 0.312), (0.022, 0.016, 0.015), m_pink, segs=10, rings=8)
    # Silky continuous curved glossy tail curving smoothly behind body
    tail_pts = [
        (0.00, -0.18, 0.12, 0.044),
        (0.03, -0.22, 0.15, 0.041),
        (0.06, -0.25, 0.19, 0.039),
        (0.08, -0.26, 0.24, 0.037),
        (0.09, -0.24, 0.29, 0.035),
        (0.08, -0.21, 0.34, 0.032),
    ]
    for i, (tx, ty, tz, tr) in enumerate(tail_pts):
        _add_uv_sphere(scene, root, f"CatTail{i}", (tx, ty, tz), (tr, tr, tr), m_black, segs=10, rings=8)


def resolve_easter_egg_config(config):
    """Return normalized easter egg config dict or None if disabled."""
    raw = config.get("easterEgg")
    if not raw:
        return None
    slug = str(config.get("slug", "pixelcut"))
    h = int(hashlib.md5(slug.encode("utf-8")).hexdigest()[:8], 16)
    if raw is True or raw == "auto":
        prop_type = PROP_TYPES[h % len(PROP_TYPES)]
        # Strictly YouTube Shorts UI-safe corners (never bottom-right under Like/Comment buttons!)
        safe_spots = [
            ("right", 1.45),
            ("left", 1.45),
            ("left", -1.30),
        ]
        side, y_pos = safe_spots[(h >> 4) % len(safe_spots)]
        # Strictly inside vertical-cut passes (Pass 9: 10.91..12.65s, Pass 11: 15.87..18.02s) so horizontal knife never touches prop!
        safe_windows = [
            (10.95, 1.65),
            (16.00, 1.80),
        ]
        t_start, dur = safe_windows[(h >> 8) % len(safe_windows)]
        return {"type": prop_type, "side": side, "y": y_pos, "tStart": t_start, "duration": dur, "scale": 1.08}
    if isinstance(raw, dict):
        prop_type = raw.get("type", PROP_TYPES[h % len(PROP_TYPES)])
        if prop_type not in PROP_TYPES:
            prop_type = "duck"
        return {
            "type": prop_type,
            "side": raw.get("side", "right"),
            "y": float(raw.get("y", 1.40)),
            "tStart": float(raw.get("tStart", 11.4)),
            "duration": float(raw.get("duration", 1.65)),
            "scale": float(raw.get("scale", 1.0)),
        }
    return None


def create_easter_egg(scene, egg_cfg):
    """Create the procedural 3D glossy easter-egg prop root object (hidden outside its window)."""
    if not egg_cfg:
        return None
    root = bpy.data.objects.new("EasterEggRoot", None)
    root.rotation_mode = "ZYX"
    scene.collection.objects.link(root)

    ptype = egg_cfg["type"]
    if ptype == "duck":
        _build_duck(scene, root)
    elif ptype == "mushroom":
        _build_mushroom(scene, root)
    elif ptype == "frog":
        _build_frog(scene, root)
    elif ptype == "ufo":
        _build_ufo(scene, root)
    elif ptype == "cat":
        _build_cat(scene, root)
    else:
        _build_banana(scene, root)

    sc = egg_cfg.get("scale", 1.0)
    root.scale = (sc, sc, sc)
    root.hide_render = True
    for ch in root.children_recursive:
        ch.hide_render = True
    return root


def update_easter_egg(root, egg_cfg, t, preview_force=False):
    """Animate the 3D easter egg peeking onto the oak cutting board edge & scooting back off."""
    if root is None or not egg_cfg:
        return

    t0 = egg_cfg["tStart"]
    dur = egg_cfg["duration"]
    side_sign = 1.0 if egg_cfg.get("side", "right") == "right" else -1.0
    y_base = egg_cfg.get("y", 1.40)
    ptype = egg_cfg["type"]

    if preview_force:
        u = 0.50
        visible = True
    else:
        visible = (t0 <= t <= t0 + dur)
        u = _clamp((t - t0) / max(0.01, dur), 0.0, 1.0)

    root.hide_render = not visible
    for ch in root.children_recursive:
        ch.hide_render = not visible
    if not visible:
        return

    # Peek-in (0.00..0.28) -> Cute wiggle/bob hold (0.28..0.72) -> Scoot-out (0.72..1.00)
    if u < 0.28:
        enter = _smoothstep(0.0, 0.28, u)
    elif u > 0.72:
        enter = 1.0 - _smoothstep(0.72, 1.0, u)
    else:
        enter = 1.0

    # Safe visible edge outside the clay slab (slab ends at |x|=1.56, camera edge is ~|x|=2.42)
    x_hidden = side_sign * 2.88
    x_peek = side_sign * 1.98
    x_now = x_hidden + (x_peek - x_hidden) * enter

    # Playful per-prop motion (cute waddle / hop / hover spin)
    wiggle = math.sin(u * math.pi * 6.0)
    if ptype == "frog":
        hop = abs(math.sin(u * math.pi * 4.0)) * 0.16 * enter
        z_now = hop
        rot_z = (math.pi * 0.5 if side_sign > 0 else -math.pi * 0.5) + wiggle * 0.14
        rot_x = 0.0
    elif ptype == "ufo":
        z_now = 0.08 * math.sin(u * math.pi * 4.0)
        rot_z = u * math.pi * 4.0
        rot_x = 0.12 * math.sin(u * math.pi * 3.0)
    elif ptype == "mushroom":
        # Pops smoothly up from below board surface at corner!
        x_now = side_sign * 2.00
        z_now = -0.48 * (1.0 - enter) + 0.04 * abs(math.sin(u * math.pi * 4.0)) * enter
        rot_z = wiggle * 0.18
        rot_x = wiggle * 0.08
    else:
        # Duck & Banana: smooth playful waddle-peek from edge, facing inward toward clay slab!
        z_now = abs(math.sin(u * math.pi * 5.0)) * 0.045 * enter
        face_inward = math.pi * 0.5 if side_sign > 0 else -math.pi * 0.5
        rot_z = face_inward + wiggle * 0.18
        rot_x = wiggle * 0.07

    root.location = (x_now, y_base, z_now)
    root.rotation_euler = Euler((rot_x, 0.0, rot_z), "ZYX")
