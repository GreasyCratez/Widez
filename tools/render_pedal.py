"""Optional art bake (Blender 5.x), after python tools/face_paint.py and python tools/desk_wood.py --out build/desk:

    blender -b -P tools/render_pedal.py -- --desk      the butcher-block desk alone (chassis/desk.png)
    blender -b -P tools/render_pedal.py                the pedal, keys standing (chassis/pedal.png + anchors.json)
    blender -b -P tools/render_pedal.py -- --down      the same, keys pushed in and boxes lit (chassis/pedal_down.png,
                                                       only the key area is rendered)
    ... -- --draft   quick look        ... -- --dry   print where the box lands and render nothing
    ... -- --cpu     no GPU            ... -- --samples=N

The normal MPC build uses the checked-in results in tools/chassis/ and never calls Blender. pedal.png is 1280 x 628,
RGBA on a transparent film with the pedal's own shadow; make_skin.py lays it over the desk. All geometry, materials and
lighting are original. Positions are in inches (face_geom.py). Same route as Prismz 0.1.1 (handbook
pedal-3d-process.md, desk-and-margins.md).
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import face_geom as G  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "--draft" in ARGS


def arg(name, default):
    return float(next((a.split("=")[1] for a in ARGS if a.startswith("--%s=" % name)), default))

DESK = "--desk" in ARGS
DRY = "--dry" in ARGS
DOWN = "--down" in ARGS
OUT = TOOLS / "chassis"
DESKDIR = TOOLS.parent / "build" / "desk"
SW, SH = 1280, 628


TILT = math.radians(arg("tilt", 13.0))
DIST = arg("dist", 20.65)
LENS = arg("lens", 70.0)
SHX = arg("shx", -0.0095)
SHY = arg("shy", -0.0027)
CAMX = arg("camx", 3.55)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = int(arg("samples", 24 if DRAFT else 224))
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
scene.render.resolution_x, scene.render.resolution_y = SW, SH
scene.render.resolution_percentage = 100
scene.render.film_transparent = not DESK
scene.render.image_settings.color_mode = "RGB" if DESK else "RGBA"
scene.world = bpy.data.worlds.new("Soft studio")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.42, 0.44, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)


def material(name, color, metal=0.0, rough=0.4, coat=0.0, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    p.inputs["Specular IOR Level"].default_value = spec
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.08
    return m


chrome = material("Chrome", (0.50, 0.50, 0.52), 1.0, 0.28)
nickel = material("Satin nickel", (0.55, 0.55, 0.54), 1.0, 0.30)
bronze = material("Dark stud", (0.085, 0.066, 0.055), 1.0, 0.34)
black = material("Black plastic", (0.010, 0.010, 0.011), 0.0, 0.42, 0.2)
slot_black = material("Slot", (0.003, 0.003, 0.003), 0.0, 0.6, spec=0.2)

LILAC = srgb((155, 135, 188))


def nodes(m):
    nt = m.node_tree

    def n(kind, **kw):
        node = nt.nodes.new(kind)
        for k, v in kw.items():
            setattr(node, k, v)
        return node
    return nt, nt.nodes["Principled BSDF"], n


def face_tex(nt, n, tc, name, data=False):
    mp = n("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (0.5, 0.5, 0)
    mp.inputs["Scale"].default_value = (1.0 / G.PED_W, 1.0 / G.PED_L, 1)
    t = n("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(OUT / name), check_existing=True)
    if data:
        t.image.colorspace_settings.name = "Non-Color"
    t.extension = "EXTEND"
    t.interpolation = "Cubic"
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    return t


FACE = "face_down.png" if DOWN else "face.png"


def paint_material(name, rough, coat, flaking=True):
    """The satin lilac enamel: the face print projected down onto whatever looks up (the rolled edges included), plain
    lilac on the walls, bare die-cast metal where the paint has chipped."""
    m = material(name, LILAC, 0.0, rough, coat, 0.14)
    nt, bsdf, n = nodes(m)
    tc = n("ShaderNodeTexCoord")
    tex = face_tex(nt, n, tc, FACE)
    geo = n("ShaderNodeNewGeometry")
    sep = n("ShaderNodeSeparateXYZ")
    top = n("ShaderNodeMapRange")
    top.inputs["From Min"].default_value = 0.20
    top.inputs["From Max"].default_value = 0.45
    mixc = n("ShaderNodeMix", data_type="RGBA")
    mixc.inputs["A"].default_value = (*LILAC, 1)
    nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], top.inputs["Value"])
    nt.links.new(top.outputs["Result"], mixc.inputs["Factor"])
    nt.links.new(tex.outputs["Color"], mixc.inputs["B"])
    nt.links.new(mixc.outputs["Result"], bsdf.inputs["Base Color"])
    if flaking:
        metal = face_tex(nt, n, tc, "face_metal.png", True)
        mm = n("ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(metal.outputs["Color"], mm.inputs[0])
        nt.links.new(top.outputs["Result"], mm.inputs[1])
        mt = n("ShaderNodeMath", operation="MULTIPLY")
        mt.inputs[1].default_value = 0.75
        nt.links.new(mm.outputs["Value"], mt.inputs[0])
        nt.links.new(mt.outputs["Value"], bsdf.inputs["Metallic"])
    nz = n("ShaderNodeTexNoise")                         # the enamel's fine tooth
    nz.inputs["Scale"].default_value = 90
    nz.inputs["Detail"].default_value = 2
    bump = n("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.10
    bump.inputs["Distance"].default_value = 0.006
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def print_material(name, rough, coat, spec, wall):
    """A part whose top carries the face print (the black panel, the rubber pad)."""
    m = material(name, wall, 0.0, rough, coat, spec)
    nt, bsdf, n = nodes(m)
    tc = n("ShaderNodeTexCoord")
    tex = face_tex(nt, n, tc, FACE)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nz = n("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 150
    bump = n("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


paint_mat = paint_material("Lilac enamel", 0.46, 0.04)
panel_mat = print_material("Black panel", 0.40, 0.0, 0.07, srgb((10, 10, 10)))
pad_mat = print_material("Rubber pad", 0.55, 0.0, 0.15, srgb((23, 23, 24)))


# ---- the desk: an oiled butcher-block top (tools/desk_wood.py), 18 x 10 in scaled to this camera's inches --------
TABLE_W, TABLE_H = 18.0 * 0.74, 10.0 * 0.74
wood = bpy.data.materials.new("Butcher block")
wood.use_nodes = True
wn = wood.node_tree
wb = wn.nodes["Principled BSDF"]
if not DRY:
    wtc = wn.nodes.new("ShaderNodeTexCoord")
    wmp = wn.nodes.new("ShaderNodeMapping")
    wmp.inputs["Location"].default_value = (0.5 - CAMX / TABLE_W, 0.5, 0)
    wmp.inputs["Scale"].default_value = (1.0 / TABLE_W, 1.0 / TABLE_H, 1)
    wcol = wn.nodes.new("ShaderNodeTexImage")
    wcol.image = bpy.data.images.load(str(DESKDIR / "desk_albedo.png"))
    wcol.interpolation = "Cubic"
    whgt = wn.nodes.new("ShaderNodeTexImage")
    whgt.image = bpy.data.images.load(str(DESKDIR / "desk_height.png"))
    whgt.image.colorspace_settings.name = "Non-Color"
    wbump = wn.nodes.new("ShaderNodeBump")
    wbump.inputs["Strength"].default_value = 0.22
    wbump.inputs["Distance"].default_value = 0.010
    wrough = wn.nodes.new("ShaderNodeMapRange")
    wrough.inputs["To Min"].default_value = 0.68
    wrough.inputs["To Max"].default_value = 0.50
    wn.links.new(wtc.outputs["Object"], wmp.inputs["Vector"])
    wn.links.new(wmp.outputs["Vector"], wcol.inputs["Vector"])
    wn.links.new(wmp.outputs["Vector"], whgt.inputs["Vector"])
    wn.links.new(wcol.outputs["Color"], wb.inputs["Base Color"])
    wn.links.new(whgt.outputs["Color"], wbump.inputs["Height"])
    wn.links.new(wbump.outputs["Normal"], wb.inputs["Normal"])
    wn.links.new(whgt.outputs["Color"], wrough.inputs["Value"])
    wn.links.new(wrough.outputs["Result"], wb.inputs["Roughness"])
wb.inputs["Coat Weight"].default_value = 0.10
wb.inputs["Coat Roughness"].default_value = 0.34


# ---- geometry ----------------------------------------------------------------------------------------------------
def link(name, bm, mat, smooth=True):
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def round_edges(o, width, segments, weighted=True):
    if width:
        mod = o.modifiers.new("Rolled edge", "BEVEL")
        mod.width = width
        mod.segments = segments
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(50)
        if weighted:
            normal = o.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
            normal.keep_sharp = True
    return o


def slab(name, x0, x1, y0, y1, z0, z1, radius, mat, bevel=0.03, segments=4, weighted=True, smooth=True):
    """A rounded-rectangle prism with its mesh in world coordinates (so the print projects by world x, y)."""
    bm = bmesh.new()
    pts = []
    for cx, cy, a0 in ((x1 - radius, y1 - radius, 0), (x0 + radius, y1 - radius, 90),
                       (x0 + radius, y0 + radius, 180), (x1 - radius, y0 + radius, 270)):
        for k in range(9):
            a = math.radians(a0 + k * 90 / 8)
            pts.append((cx + radius * math.cos(a), cy + radius * math.sin(a)))
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]
    hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.faces.new(hi)
    bm.faces.new(list(reversed(lo)))
    o = link(name, bm, mat, smooth=smooth)
    return round_edges(o, bevel, segments, weighted)


def face_slab(name, u0, v0, u1, v1, z0, z1, radius, mat, **kw):
    xa, ya = G.model_xy(u0, v0)
    xb, yb = G.model_xy(u1, v1)
    return slab(name, xa, xb, yb, ya, z0, z1, radius * G.UNIT, mat, **kw)


def cyl(name, loc, r, h, mat, rot=(0, 0, 0), bevel=0.012, n=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    for f in o.data.polygons:
        f.use_smooth = len(f.vertices) == 4 and n > 12
    o.data.materials.append(mat)
    return round_edges(o, bevel, 4)


def fluted(name, loc, r, h, flutes, depth, mat, rot):
    """A knurled stud: a short prism whose rim waves in and out, turned into the side wall."""
    bm = bmesh.new()
    seg = flutes * 4
    a_, b_ = [], []
    for i in range(seg):
        a = i * math.tau / seg
        rr = r * (1.0 - depth * (0.5 + 0.5 * math.cos(flutes * a)))
        a_.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), -h / 2)))
        b_.append(bm.verts.new((rr * 0.97 * math.cos(a), rr * 0.97 * math.sin(a), h / 2)))
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((a_[i], a_[j], b_[j], b_[i]))
    bm.faces.new(b_)
    bm.faces.new(list(reversed(a_)))
    o = link(name, bm, mat, smooth=False)
    o.location = loc
    o.rotation_euler = rot
    return round_edges(o, 0.008, 2, False)


def cut(obj, cutter):
    mod = obj.modifiers.new("Slot", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    mod.material_mode = "TRANSFER"
    cutter.hide_render = True
    cutter.hide_viewport = True


bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
catcher = bpy.context.object
catcher.name = "Desk"
catcher.data.materials.append(wood)
catcher.is_shadow_catcher = not DESK

U = G.UNIT
H, HU = G.H, G.H_UP
LW, LL = G.PED_W, G.PED_L
y_hood = G.model_xy(0, G.HOOD_V)[1]
ux0, ux1 = G.model_xy(G.UPPER[0], 0)[0], G.model_xy(G.UPPER[1], 0)[0]

slab("Base plate", -LW / 2 + 0.03, LW / 2 - 0.03, -LL / 2 + 0.03, y_hood - 0.03, 0.0, 0.08, 0.12, black, 0.01)
lower = slab("Lower body", -LW / 2, LW / 2, -LL / 2, y_hood, 0.05, H, 0.15, paint_mat, 0.13, 14)
upper = slab("Upper housing", ux0, ux1, y_hood - 0.22, LL / 2, 0.02, HU, 0.14, paint_mat, 0.10, 12, weighted=False)
px0, pv0, px1, pv1 = G.PANEL
panel_o = face_slab("Black panel", px0, pv0, px1, pv1, HU - 0.04, HU + 0.014, 6, panel_mat, bevel=0.006, segments=2,
                    weighted=False, smooth=False)

# the four key slots, cut through the panel into the housing
for k, u in enumerate(G.KEY_CX):
    c = face_slab("Slot cutter %d" % k, u - G.SLOT_W / 2, G.SLOT_V0, u + G.SLOT_W / 2, G.SLOT_V0 + G.SLOT_H,
                  HU - 0.24, HU + 0.3, 3, slot_black, bevel=0, weighted=False)
    cut(upper, c)
    cut(panel_o, c)


def key_material(k):
    cream = material("Cream key %d" % k, srgb((214, 210, 194)), 0.0, 0.30, 0.35)
    nt, bsdf, n = nodes(cream)
    tc = n("ShaderNodeTexCoord")
    mp = n("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (k * 3.7, k * 1.3, 0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    vo = n("ShaderNodeTexNoise")
    vo.inputs["Scale"].default_value = 62
    vo.inputs["Detail"].default_value = 1.0
    nt.links.new(mp.outputs["Vector"], vo.inputs["Vector"])
    ramp = n("ShaderNodeMapRange")                       # the grey-green fleck; the fourth key is the most speckled
    lo = (0.66, 0.68, 0.64, 0.585)[k]
    ramp.inputs["From Min"].default_value = lo
    ramp.inputs["From Max"].default_value = lo + 0.05
    nt.links.new(vo.outputs["Fac"], ramp.inputs["Value"])
    mixc = n("ShaderNodeMix", data_type="RGBA")
    mixc.inputs["A"].default_value = (*srgb((214, 210, 194)), 1)
    mixc.inputs["B"].default_value = (*srgb((92, 110, 100)), 1)
    nt.links.new(ramp.outputs["Result"], mixc.inputs["Factor"])
    nt.links.new(mixc.outputs["Result"], bsdf.inputs["Base Color"])
    return cream


top_z = HU + (G.KEY_DOWN if DOWN else G.KEY_UP)
for k, u in enumerate(G.KEY_CX):
    face_slab("Key %d" % k, u - G.KEY_W / 2, G.KEY_V - G.KEY_H / 2, u + G.KEY_W / 2, G.KEY_V + G.KEY_H / 2,
              HU - 0.22, top_z, 2.2, key_material(k), bevel=0.028, segments=3)

# the CHECK lamp's black bezel with a fine chrome lip (the lens is the skin's own 2D lamp)
lx, ly = G.model_xy(*G.LED)
cyl("Lamp bezel", (lx, ly, HU + 0.020), (G.LED_R + 1.2) * U, 0.020, black, bevel=0.007, n=48)
bpy.ops.mesh.primitive_torus_add(location=(lx, ly, HU + 0.030), major_radius=(G.LED_R + 0.3) * U, minor_radius=0.9 * U,
                                 major_segments=64, minor_segments=12)
ring = bpy.context.object
ring.data.materials.append(nickel)
for f in ring.data.polygons:
    f.use_smooth = True

# ---- the rubber pad: its walls, and a finely gridded top pushed up by face_height.png (lip and moulded mark) ------
PX0, PV0, PX1, PV1 = G.PAD
face_slab("Pad walls", PX0, PV0, PX1, PV1, H - 0.05, H + 0.085, 15, pad_mat, bevel=0.035, segments=6)


def pad_top():
    img = bpy.data.images.load(str(OUT / "face_height.png"))
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    buf = [0.0] * (w * h * img.channels)
    img.pixels.foreach_get(buf)
    ch = img.channels
    inset, R = 3.6, 11.4
    u0, v0, u1, v1 = PX0 + inset, PV0 + inset, PX1 - inset, PV1 - inset
    nx, ny = int((u1 - u0) * 2.2), int((v1 - v0) * 2.2)
    bm = bmesh.new()
    rows = []
    for j in range(ny + 1):
        v = v0 + (v1 - v0) * j / ny
        # pull the row's ends in where the pad's corners are round
        dv = max(0.0, R - min(v - v0, v1 - v))
        pull = R - math.sqrt(max(0.0, R * R - dv * dv))
        row = []
        for i in range(nx + 1):
            u = (u0 + pull) + (u1 - u0 - 2 * pull) * i / nx
            sx = min(w - 1, max(0, int(u / G.FW * w)))
            sy = min(h - 1, max(0, int((1.0 - v / G.FH) * h)))
            val = buf[(sy * w + sx) * ch]
            x, y = G.model_xy(u, v)
            row.append(bm.verts.new((x, y, H + 0.0862 + max(0.0, val - 0.502) * 0.075)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for i in range(nx):
            bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
    link("Pad top", bm, pad_mat, smooth=True)


if not DRY:
    pad_top()

# ---- jacks: chrome on the upper housing (OUTPUT B), two dark knurled studs on the lower body; the thumbscrew ------
jy = G.model_xy(0, G.JACK_UP_V)[1]
rot = (0, -math.pi / 2, 0)
cyl("Jack washer", (ux0 - 0.010, jy, 0.62), 0.205, 0.022, nickel, rot, bevel=0.005)
cyl("Jack nut", (ux0 - 0.052, jy, 0.62), 0.185, 0.066, chrome, rot, bevel=0.012, n=6)
cyl("Jack sleeve", (ux0 - 0.118, jy, 0.62), 0.130, 0.070, chrome, rot, bevel=0.012)
cyl("Jack bore", (ux0 - 0.152, jy, 0.62), 0.085, 0.006, black, rot, bevel=0)
jy = G.model_xy(0, G.JACK_LO_V)[1]
for side in (-1, 1):
    r_ = (0, side * math.pi / 2, 0)
    cyl("Stud washer", (side * (LW / 2 + 0.006), jy, 0.60), 0.200, 0.018, black, r_, bevel=0.004)
    fluted("Stud", (side * (LW / 2 + 0.066), jy, 0.60), 0.178, 0.11, 30, 0.07, bronze, r_)
    cyl("Stud pin", (side * (LW / 2 + 0.128), jy, 0.60), 0.065, 0.02, nickel, r_, bevel=0.006)
fluted("Thumbscrew", (0, -LL / 2 - 0.075, 0.45), 0.17, 0.19, 26, 0.09, black, (math.pi / 2, 0, 0))
cyl("Thumbscrew washer", (0, -LL / 2 + 0.002, 0.45), 0.21, 0.022, nickel, (math.pi / 2, 0, 0), bevel=0.004, n=48)


def area(name, loc, power, color, size, height, aim=(0, 0, 1.0)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = (Vector(aim) - ob.location).to_track_quat("-Z", "Y").to_euler()
    ob.data.energy = power
    ob.data.color = color
    ob.data.shape = "RECTANGLE"
    ob.data.size = size
    ob.data.size_y = height


KEY = arg("key", 1.0)
area("Key softbox", (-7.5, 4.0, 12), 1500 * KEY, (1.0, 0.97, 0.92), 9, 7)
area("Front fill", (1.5, -11, 7.0), 420 * KEY, (1.0, 0.98, 0.95), 10, 3)
area("Right edge", (9, 1, 5.5), 420 * KEY, (0.86, 0.92, 1.0), 4, 6)
area("Back strip", (0, 11, 7.0), 380 * KEY, (1.0, 0.92, 0.82), 10, 1.2)

target = Vector((CAMX, 0.0, H * 0.55))
bpy.ops.object.camera_add(location=target + Vector((0, -math.sin(TILT) * DIST, math.cos(TILT) * DIST)))
cam = bpy.context.object
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type = "PERSP"
cam.data.lens = LENS
cam.data.shift_x = SHX
cam.data.shift_y = SHY
scene.camera = cam
bpy.context.view_layer.update()


def pixel(pos):
    v = world_to_camera_view(scene, cam, Vector(pos))
    return [round(SW * v.x, 2), round(SH * (1 - v.y), 2)]


def at(u, v, z):
    return pixel((*G.model_xy(u, v), z))


def quad(u0, v0, u1, v1, z):
    return [at(u0, v0, z), at(u1, v0, z), at(u1, v1, z), at(u0, v1, z)]


layout = {"keys": []}
for u in G.KEY_CX:
    h = G.BOX_HALF
    layout["keys"].append(dict(
        c=at(u, G.BOX_V, HU + 0.02),
        box=quad(u - h, G.BOX_V - h, u + h, G.BOX_V + h, HU + 0.014),
        slot=quad(u - G.SLOT_W / 2, G.SLOT_V0, u + G.SLOT_W / 2, G.SLOT_V0 + G.SLOT_H, HU + 0.014),
        key=quad(u - G.KEY_W / 2, G.KEY_V - G.KEY_H / 2, u + G.KEY_W / 2, G.KEY_V + G.KEY_H / 2, HU + G.KEY_UP)))
layout["led"] = at(G.LED[0], G.LED[1], HU + 0.045)
pad_pts = quad(PX0, PV0, PX1, PV1, H + 0.085)
layout["pad"] = [min(p[0] for p in pad_pts), min(p[1] for p in pad_pts), max(p[0] for p in pad_pts), max(p[1] for p in pad_pts)]
pts = [pixel((sx * LW / 2, sy, z)) for sx in (-1, 1) for sy in (-LL / 2, y_hood) for z in (0, H)]
pts += [pixel((x, sy, z)) for x in (ux0, ux1) for sy in (y_hood, LL / 2) for z in (0, HU)]
layout["box"] = [min(c[0] for c in pts), min(c[1] for c in pts), max(c[0] for c in pts), max(c[1] for c in pts)]
print("BOX", layout["box"], "KEY PITCH", layout["keys"][1]["c"][0] - layout["keys"][0]["c"][0])
if DRY:
    sys.exit(0)
if DESK:
    for ob in scene.objects:
        if ob.type == "MESH" and ob is not catcher:
            ob.hide_render = True
    name = "desk"
elif DOWN:
    name = "pedal_down"
    ks = [p for k_ in layout["keys"] for q in (k_["box"], k_["slot"], k_["key"]) for p in q]
    scene.render.use_border = True
    scene.render.use_crop_to_border = False
    scene.render.border_min_x = (min(p[0] for p in ks) - 30) / SW
    scene.render.border_max_x = (max(p[0] for p in ks) + 30) / SW
    scene.render.border_min_y = 1 - (max(p[1] for p in ks) + 24) / SH
    scene.render.border_max_y = 1 - max(0, min(p[1] for p in ks) - 20) / SH
else:
    name = "pedal"
    (OUT / "anchors.json").write_text(json.dumps(layout, indent=1) + "\n")
scene.render.filepath = str(OUT / (name + ("_draft.png" if DRAFT else ".png")))
bpy.ops.render.render(write_still=True)
