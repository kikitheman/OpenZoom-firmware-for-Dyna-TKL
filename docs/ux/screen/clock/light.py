# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside Blender: turns the flat shapes of faces.py into real relief and lights it.
    blender -b --python light.py -- job.json     job: {size, layers: name -> raw mask, theme, state, out}"""
import json
import math
import sys

import bpy
import numpy as np

job = json.load(open(sys.argv[sys.argv.index("--") + 1]))
W, H, K = 320, 172, job["k"]
w, h = W * K, H * K
M = {n: np.frombuffer(open(f, "rb").read(), np.uint8).reshape(h, w).astype(np.float32) / 255 for n, f in job["layers"].items()}


def edt(inside, reach):
    """Distance to the nearest False pixel, up to `reach` pixels."""
    big = 1e9
    g = np.where(inside, big, 0.).astype(np.float32)
    for i in range(1, h): g[i] = np.minimum(g[i], g[i - 1] + 1)
    for i in range(h - 2, -1, -1): g[i] = np.minimum(g[i], g[i + 1] + 1)
    g = np.minimum(g, reach) ** 2
    out = g.copy()
    for d in range(1, reach + 1):
        out[:, d:] = np.minimum(out[:, d:], g[:, :-d] + d * d)
        out[:, :-d] = np.minimum(out[:, :-d], g[:, d:] + d * d)
    return np.sqrt(out)


def sdf(n, inn=30, out=30):
    """Signed distance in screen pixels, positive inside."""
    m = M[n]
    a = m > .5
    if not a.any():
        return np.full((h, w), -float(out), np.float32)
    s = edt(a, int(inn * K)) - edt(~a, int(out * K))
    edge = (m > .02) & (m < .98)
    s = np.where(edge, m - .5, s - np.sign(s) * .5)
    return blur(s / K, 1).astype(np.float32)


def step(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


rng = np.random.default_rng(7)


def blur(a, r):
    r = int(r)
    if r < 1: return a
    for ax in (0, 1):
        for _ in range(3):
            c = np.cumsum(np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in (0, 1)], mode="reflect"), axis=ax)
            n = a.shape[ax]
            a = (np.take(c, range(2 * r + 1, 2 * r + 1 + n), axis=ax) - np.take(c, range(0, n), axis=ax)) / (2 * r + 1)
    return a


def noise(r, seed=0):
    a = blur(np.random.default_rng(seed).standard_normal((h, w)).astype(np.float32), r)
    return a / a.std()


def rgb(s):
    c = [int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return np.array([x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c], np.float32)


def full(v): return np.full((h, w), v, np.float32)
def paint(c): return np.broadcast_to(rgb(c), (h, w, 3)).copy()
def over(base, top, a): return base + (top - base) * (a[..., None] if base.ndim == 3 else a)


Y, X = np.mgrid[0:h, 0:w].astype(np.float32) / K
z, col, metal, rough, glow, glowc = full(0), paint("#808080"), full(0), full(.5), full(0), paint("#000000")
lights, world, height = [], (0.02, "#ffffff"), 900
exec(open(job["scene"], encoding="utf-8").read())

# ---------------------------------------------------------------- the scene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
me = bpy.data.meshes.new("relief")
co = np.empty((h, w, 3), np.float32)
co[..., 0], co[..., 1], co[..., 2] = X + .5 / K - W / 2, H / 2 - Y - .5 / K, z
idx = np.arange(h * w, dtype=np.int32).reshape(h, w)
q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1)
n = q.size // 4
me.vertices.add(h * w); me.vertices.foreach_set("co", co.reshape(-1))
me.loops.add(q.size); me.loops.foreach_set("vertex_index", q)
me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype=np.int32))
me.update(); me.polygons.foreach_set("use_smooth", np.ones(n, bool))


def attr(name, a):
    if a.ndim == 3:
        t = me.attributes.new(name, "FLOAT_COLOR", "POINT")
        t.data.foreach_set("color", np.concatenate([a, np.ones((h, w, 1), np.float32)], -1).astype(np.float32).reshape(-1))
    else:
        t = me.attributes.new(name, "FLOAT", "POINT"); t.data.foreach_set("value", a.astype(np.float32).reshape(-1))


for name, a in (("col", col), ("metal", metal), ("rough", rough), ("glow", glow), ("glowc", glowc)): attr(name, a)
ob = bpy.data.objects.new("relief", me); sc.collection.objects.link(ob)
mat = bpy.data.materials.new("m"); mat.use_nodes = True
nt = mat.node_tree; bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
for name, sock, out in (("col", "Base Color", "Color"), ("metal", "Metallic", "Fac"), ("rough", "Roughness", "Fac"), ("glow", "Emission Strength", "Fac"), ("glowc", "Emission Color", "Color")):
    a = nt.nodes.new("ShaderNodeAttribute"); a.attribute_name = name; nt.links.new(a.outputs[out], bs.inputs[sock])
me.materials.append(mat)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0, 0, height); cam.data.sensor_width = 36; cam.data.lens = 36 * height / W; cam.data.clip_end = 5000
for (x, y, zz), (sx, sy), power, c in lights:      # area lights looking at the middle
    L = bpy.data.lights.new("l", "AREA"); L.shape = "RECTANGLE"; L.size, L.size_y, L.energy, L.color = sx, sy, power * 1e6, [float(v) for v in rgb(c)]
    o = bpy.data.objects.new("l", L); o.location = (x, y, zz)
    import mathutils
    o.rotation_euler = mathutils.Vector((-x, -y, -zz)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(o)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
bg = next(x for x in wd.node_tree.nodes if x.type == "BACKGROUND"); bg.inputs[0].default_value = (*[float(v) for v in rgb(world[1])], 1); bg.inputs[1].default_value = world[0]
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "HIP"; pr.get_devices()
for d in pr.devices: d.use = "7900 XT" in d.name
sc.cycles.device = "GPU"; sc.cycles.samples = job.get("samples", 160); sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W * 4, H * 4, 100
sc.view_settings.view_transform = "Standard"; sc.render.image_settings.file_format = "PNG"
sc.render.filepath = job["out"]
bpy.ops.render.render(write_still=True)
