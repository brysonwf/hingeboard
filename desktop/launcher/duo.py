# SPDX-License-Identifier: GPL-2.0-or-later
"""The launcher's icon: a Surface Duo lying open and flat, Hingeboard on it, seen like the hard drive icon (its edges run to the same
point). Millimetres; x to the right, h up, z towards us, the front edge at z = 0.
  python3 screen.py keys.png; python3 duo.py keys.png render.png [SIZE SAMPLES]   (Blender as a Python module, bpy 5)
  python3 screen.py --finish render.png ../../taskbar/hbtaskbar/launcher.png"""
import math
import os
import sys

import bpy

KEYS, OUT = (os.path.abspath(p) for p in sys.argv[1:3])
SIZE, SAMPLES = (int(a) for a in (sys.argv[3:5] or (1024, 256)))
WIDE, PANEL, GAP, THICK = 145.2, 92.1, 2.4, 6.4             # of the phone; a little thicker than its 5.5, or the edge is lost when small
SCREEN_W, SCREEN_D = 120.2, 85.4
UNIT = .01
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def at(p):
    return p[0] * UNIT, -p[2] * UNIT, p[1] * UNIT


def material(name, color, rough, metal=0, coat=0, shine=.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    b.inputs["Coat Weight"].default_value, b.inputs["Specular IOR Level"].default_value = coat, shine
    return m


def mesh(name, corners, faces, mat, bevel=0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([at(p) for p in corners], [], faces)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments, b.limit_method = bevel * UNIT, 4, "ANGLE"
        for p in me.polygons:
            p.use_smooth = len(p.vertices) == 4
    return o


def slab(name, x0, x1, z0, z1, h0, h1, r, mat, bevel=0):
    """A plate with round corners."""
    ring = []
    for cx, cz, turn in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 1), (x0 + r, z0 + r, 2), (x1 - r, z0 + r, 3)):
        ring += [(cx + r * math.cos((turn + i / 12) * math.pi / 2), cz + r * math.sin((turn + i / 12) * math.pi / 2)) for i in range(13)]
    n = len(ring)
    corners = [(x, h, z) for h in (h0, h1) for x, z in ring]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    faces += [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
    return mesh(name, corners, faces, mat, bevel)


def picture(path):
    m = material("keys", (0, 0, 0), .12, shine=0)
    n, links = m.node_tree.nodes, m.node_tree.links
    t = n.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path)
    b = n["Principled BSDF"]
    links.new(t.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 1
    return m


SHELL = material("shell", (.90, .91, .93), .35, 0, .3)
GLASS = material("glass", (0, 0, 0), .10, shine=.12)              # OLED: black, only a hint of a sheen
OFF = material("off", (0, 0, 0), .10, shine=0)                   # none around the keyboard
STEEL = material("steel", (.75, .77, .80), .25, 1)
DARK = material("dark", (.03, .03, .035), .5)
HALF = WIDE / 2
near, far = (-PANEL, 0), (-2 * PANEL - GAP, -PANEL - GAP)
for name, (back, front) in (("near", near), ("far", far)):
    slab(name, -HALF, HALF, back, front, 0, THICK, 7, SHELL, 1.1)
    slab(name + " glass", -HALF + 2.3, HALF - 2.3, back + 2.3, front - 2.3, THICK - .5, THICK + .12, 5.6, GLASS if name == "near" else OFF, .1)
for x in (-1, 1):                                               # the two hinges
    a, b = sorted((x * (HALF - 5), x * (HALF - 25)))
    slab("hinge", a, b, -PANEL - GAP - 1.2, -PANEL + 1.2, 1, THICK + .5, 1.2, STEEL, .6)
middle = sum(far) / 2                                           # the picture on the far panel
x, d, h = SCREEN_W / 2, SCREEN_D / 2, THICK + .16
screen = mesh("screen", [(-x, h, middle + d), (x, h, middle + d), (x, h, middle - d), (-x, h, middle - d)], [(0, 1, 2, 3)], picture(KEYS))
uv = screen.data.uv_layers.new()
for loop, place in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
    loop.uv = place
slab("speaker", -HALF + 6.2, -HALF + 7.6, middle - 9, middle + 9, THICK, THICK + .2, .6, DARK)      # and its ear piece


def light(power, size, place, aim, color=(1, 1, 1)):
    data = bpy.data.lights.new("l", "AREA")
    data.energy, data.size, data.color = power, size, color
    o = bpy.data.objects.new("l", data)
    scene.collection.objects.link(o)
    o.location = at(place)
    way = bpy.data.objects.new("aim", None)
    scene.collection.objects.link(way)
    way.location = at(aim)
    c = o.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = way, "TRACK_NEGATIVE_Z", "UP_Y"


light(26, 4.5, (-260, 380, -430), (0, 0, -90))                    # behind on the left: the sheen on the glass
light(150, 3, (60, 420, 260), (0, 0, -60))                         # over our shoulder
light(75, 2, (0, 60, 420), (0, 3, 0))                             # the front edge
world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (.55, .62, .78, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = .12

# A camera that looks level, its picture shifted down: what is parallel to us stays so. In the 256 pixel icon the front edge is 216 wide at
# y = 204, and the sides run to (128, -281), as the drive's do.
SCALE, FRONT, HORIZON, AWAY = 216 / WIDE, 204, -281, 383
cam = bpy.data.cameras.new("c")
cam.sensor_width, cam.lens, cam.shift_y = 36, 36 * AWAY * SCALE / 256, (HORIZON - 128) / 256
eye = bpy.data.objects.new("c", cam)
eye.location, eye.rotation_euler = at((0, THICK + (FRONT - HORIZON) / SCALE, AWAY)), (math.pi / 2, 0, 0)
scene.collection.objects.link(eye)
scene.camera = eye

scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = True
            scene.cycles.device = "GPU"
            break
    except TypeError:
        pass
scene.cycles.samples, scene.cycles.use_denoising = SAMPLES, True
scene.render.film_transparent = True
scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGBA"
scene.render.resolution_x = scene.render.resolution_y = SIZE
scene.view_settings.view_transform = "Standard"
scene.render.filepath = OUT
bpy.ops.render.render(write_still=True)
