"""4-view Cycles Gauntlet contact sheet renderer for Glasshouse: The Botanical Conservatory (preset: sunlit_conservatory).

Frames any 6m x 6m botanical specimen bay using its real bounding-box radius,
grounds it on a warm conservatory flagstone floor at Z = lo.z, lights it with
sunlit glasshouse directional sunlight + skylight + soft fill, and writes 4 views
(hero, opposite, low, top) plus a 2x2 contact sheet (gauntlet-contact.jpg).
"""
import json
import math
import pathlib
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
if len(argv) < 2:
    raise SystemExit(
        "Usage: blender --background --python tools/gauntlet_blender.py -- <gltf_path> <out_dir> [preset]"
    )

GLTF_PATH = pathlib.Path(argv[0]).resolve()
OUT_DIR = pathlib.Path(argv[1]).resolve()
PRESET = argv[2] if len(argv) > 2 else "sunlit_conservatory"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def configure_cycles(scene, samples: int = 36, width: int = 800, height: int = 600):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3

    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs is not None:
        try:
            prefs.preferences.compute_device_type = "METAL"
            prefs.preferences.get_devices()
            has_gpu = False
            for dev in prefs.preferences.devices:
                if dev.type == "METAL":
                    dev.use = True
                    has_gpu = True
                else:
                    dev.use = False
            scene.cycles.device = "GPU" if has_gpu else "CPU"
        except Exception:
            scene.cycles.device = "CPU"

    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 90

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.25


def setup_conservatory_lighting(scene, center: Vector, target: Vector, lo_z: float, radius: float):
    """Bright sunlit Victorian glasshouse lighting: crisp sun, cool sky ambient, warm bounce fill."""
    world = bpy.data.worlds.new("ConservatoryWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.58, 0.72, 0.84, 1.0)
    bg.inputs["Strength"].default_value = 0.65
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Warm limestone conservatory floor slab at Z = lo_z
    bpy.ops.mesh.primitive_plane_add(size=max(16.0, radius * 14.0), location=(center.x, center.y, lo_z - 0.002))
    floor = bpy.context.active_object
    floor.name = "ConservatoryFloor"
    fmat = bpy.data.materials.new("ConservatoryStone")
    fmat.use_nodes = True
    fnt = fmat.node_tree
    fnt.nodes.clear()
    fout = fnt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = fnt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.82
    texcoord = fnt.nodes.new("ShaderNodeTexCoord")
    brick = fnt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.5
    brick.inputs["Color1"].default_value = (0.16, 0.15, 0.13, 1.0)
    brick.inputs["Color2"].default_value = (0.19, 0.18, 0.15, 1.0)
    brick.inputs["Mortar"].default_value = (0.08, 0.09, 0.07, 1.0)
    brick.inputs["Scale"].default_value = 1.6
    brick.inputs["Mortar Size"].default_value = 0.015
    fnt.links.new(texcoord.outputs["Object"], brick.inputs["Vector"])
    fnt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    fnt.links.new(bsdf.outputs["BSDF"], fout.inputs["Surface"])
    floor.data.materials.append(fmat)

    # Primary angled glasshouse sun
    sun_d = bpy.data.lights.new("ConservatorySun", "SUN")
    sun_d.energy = 3.6
    sun_d.color = (1.0, 0.95, 0.86)
    sun_d.angle = math.radians(3.5)
    sun = bpy.data.objects.new("ConservatorySun", sun_d)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(50), math.radians(14), math.radians(-38))

    # Scale-invariant cool glass-dome fill + warm rim so foliage silhouettes read clearly from every angle
    d = radius * 3.0
    p_scale = (d / 4.0) ** 2
    for name, offset, energy, color in [
        ("GlassFill", (-d * 1.1, -d * 0.6, d * 0.9), 420.0 * p_scale, (0.82, 0.92, 1.0)),
        ("WarmRim", (-d * 0.4, d * 1.2, d * 1.0), 360.0 * p_scale, (1.0, 0.94, 0.84)),
    ]:
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.color = color
        ld.size = d * 1.1
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = center + Vector(offset)
        lo.rotation_euler = (target - lo.location).to_track_quat("-Z", "Y").to_euler()


def write_contact_sheet(paths: list[pathlib.Path], out_path: pathlib.Path):
    imgs = [bpy.data.images.load(str(p)) for p in paths]
    try:
        w, h = imgs[0].size[0], imgs[0].size[1]
        sheet_w, sheet_h = w * 2, h * 2
        sheet = bpy.data.images.new("GauntletContact", width=sheet_w, height=sheet_h, alpha=False)
        pix = [0.0] * (sheet_w * sheet_h * 4)
        placements = [(imgs[0], 0, h), (imgs[1], w, h), (imgs[2], 0, 0), (imgs[3], w, 0)]
        for img, ox, oy in placements:
            src = list(img.pixels[:])
            row_stride = w * 4
            dst_stride = sheet_w * 4
            for row in range(h):
                s0 = row * row_stride
                d0 = (oy + row) * dst_stride + ox * 4
                pix[d0 : d0 + row_stride] = src[s0 : s0 + row_stride]
        sheet.pixels.foreach_set(pix)
        sheet.filepath_raw = str(out_path)
        sheet.file_format = "JPEG"
        sheet.save()
        bpy.data.images.remove(sheet)
    finally:
        for img in imgs:
            bpy.data.images.remove(img)


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
configure_cycles(scene, samples=36, width=800, height=600)

bpy.ops.import_scene.gltf(filepath=str(GLTF_PATH))
meshes = [o for o in scene.objects if o.type == "MESH"]
if not meshes:
    raise SystemExit("ERROR: glTF contains no meshes")

lo = Vector((float("inf"),) * 3)
hi = Vector((float("-inf"),) * 3)
for o in meshes:
    for c in o.bound_box:
        p = o.matrix_world @ Vector(c)
        lo = Vector(map(min, lo, p))
        hi = Vector(map(max, hi, p))

center = (lo + hi) * 0.5
extent = hi - lo
radius = max(extent.length * 0.5, 0.5)
target = Vector((center.x, center.y, lo.z + extent.z * 0.45))

setup_conservatory_lighting(scene, center, target, lo.z, radius)

cd = bpy.data.cameras.new("GauntletCam")
cd.lens = 45.0
cd.clip_start = max(0.01, radius * 0.01)
cd.clip_end = max(200.0, radius * 100.0)
cam = bpy.data.objects.new("GauntletCam", cd)
scene.collection.objects.link(cam)
scene.camera = cam

cam_dist = radius * 2.85
views = [
    ("hero", target + Vector((cam_dist * 0.68, -cam_dist * 0.78, cam_dist * 0.42))),
    ("opposite", target + Vector((-cam_dist * 0.68, cam_dist * 0.78, cam_dist * 0.42))),
    ("low", target + Vector((cam_dist * 0.92, -cam_dist * 0.35, max(0.35, extent.z * 0.15) - (target.z - lo.z)))),
    ("top", target + Vector((cam_dist * 0.14, -cam_dist * 0.45, cam_dist * 1.15))),
]
rendered_paths = []
for vname, loc in views:
    cam.location = loc
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    out_file = OUT_DIR / f"gauntlet-{vname}.jpg"
    scene.render.filepath = str(out_file)
    bpy.ops.render.render(write_still=True)
    rendered_paths.append(out_file)

contact_path = OUT_DIR / "gauntlet-contact.jpg"
write_contact_sheet(rendered_paths, contact_path)

print(
    "GAUNTLET_RENDER_JSON:"
    + json.dumps(
        {
            "preset": PRESET,
            "radius_m": round(radius, 4),
            "hero": str(OUT_DIR / "gauntlet-hero.jpg"),
            "contact": str(contact_path),
            "views": [str(p) for p in rendered_paths],
        }
    )
)
