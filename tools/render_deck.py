"""Optional art bake: blender -b -P tools/render_deck.py (Blender 5.x).

The control deck's knob, seen from just above (orthographic, tilted 14 degrees): a knurled black skirt, a glossy black
domed cap and a fine lilac anodised ring in the pedal's colour. Written to tools/chassis/deck_knob.png (RGBA, 288 x 288,
its soft shadow included). make_skin.py turns the engraved white line on it (knob_indent_line.py, house asset). The
build never calls Blender. All geometry and materials are original.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

OUT = Path(__file__).resolve().parent / "chassis"
RES, SCALE, TILT = 288, 2.48, math.radians(14)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 192
scene.cycles.use_denoising = True
prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in () if "--cpu" in sys.argv else ("OPTIX", "CUDA", "HIP", "METAL"):
    try:
        prefs.compute_device_type = backend
        prefs.refresh_devices()
        if any(dev.type == backend for dev in prefs.devices):
            for dev in prefs.devices:
                dev.use = dev.type == backend
            scene.cycles.device = "GPU"
            break
    except (TypeError, RuntimeError):
        continue
scene.render.resolution_x = scene.render.resolution_y = RES
scene.render.film_transparent = True
scene.render.image_settings.color_mode = "RGBA"
scene.world = bpy.data.worlds.new("Soft studio")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.42, 0.44, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.45
scene.view_settings.view_transform = "Standard"


def material(name, color, metal=0.0, rough=0.4, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.07
    return m


skirt_m = material("Knurled black", (0.022, 0.022, 0.025), 0.0, 0.34, 0.3)
cap_m = material("Gloss black", (0.008, 0.008, 0.010), 0.0, 0.24, 0.55)
lilac_m = material("Lilac anodised", (0.36, 0.27, 0.56), 0.85, 0.30)


def obj(name, bm, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def lathe(name, profile, mat, flutes=0, depth=0.0, smooth=True):
    """A turned part from (z, r, flute weight) rings, closed top and bottom."""
    seg = max(160, flutes * 4)
    bm = bmesh.new()
    loops = []
    for z, r, w in profile:
        loop = []
        for i in range(seg):
            a = i * math.tau / seg
            rr = r * (1.0 - depth * w * (0.5 - 0.5 * math.cos(flutes * a))) if flutes else r
            loop.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        loops.append(loop)
    for la, lb in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((la[i], la[j], lb[j], lb[i]))
    bm.faces.new(loops[-1])
    bm.faces.new(list(reversed(loops[0])))
    o = obj(name, bm, mat)
    if smooth:
        o.data.set_sharp_from_angle(angle=math.radians(40))
        for f in o.data.polygons:
            f.use_smooth = True
    return o


# a knurled skirt with a small foot flange, a shoulder, the cap
lathe("Flange", [(0.00, 0.99, 0), (0.05, 1.00, 0), (0.08, 0.96, 0)], skirt_m)
lathe("Skirt", [(0.06, 0.95, 1), (0.40, 0.92, 1), (0.44, 0.88, 0.3)], skirt_m, flutes=40, depth=0.07, smooth=False)
lathe("Anodised ring", [(0.42, 0.80, 0), (0.475, 0.80, 0), (0.49, 0.775, 0)], lilac_m)
lathe("Cap", [(0.44, 0.755, 0), (0.52, 0.745, 0), (0.555, 0.70, 0), (0.575, 0.55, 0), (0.585, 0.30, 0),
              (0.588, 0.05, 0)], cap_m)

bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
bpy.context.object.is_shadow_catcher = True


def area(name, loc, power, color, size):
    bpy.ops.object.light_add(type="AREA", location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = (-ob.location).to_track_quat("-Z", "Y").to_euler()
    ob.data.energy = power
    ob.data.color = color
    ob.data.size = size


area("Key", (-4.0, 3.2, 5.0), 330, (1.0, 0.97, 0.92), 3)
area("Fill", (1.5, -5, 3.5), 100, (1.0, 0.98, 0.95), 4)
area("Rim", (4, 2, 2.5), 130, (0.82, 0.86, 1.0), 2)

bpy.ops.object.camera_add(location=(0, -math.sin(TILT) * 20, math.cos(TILT) * 20))
cam = bpy.context.object
cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type = "ORTHO"
cam.data.ortho_scale = SCALE
scene.camera = cam
scene.render.filepath = str(OUT / "deck_knob.png")
bpy.ops.render.render(write_still=True)
