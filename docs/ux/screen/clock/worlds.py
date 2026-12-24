# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside Blender: small worlds in which the time is a real thing. blender -b --python worlds.py -- job.json
job: {scene, glyphs: name -> outlines, out, samples, caps, weather}. Every model here is made by this file; nothing is loaded."""
import json
import math
import random
import sys

import bpy
import numpy as np
from mathutils import Vector

job = json.load(open(sys.argv[sys.argv.index("--") + 1]))
CAPS, G = job.get("caps", False), job["glyphs"]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
rnd = random.Random(4)


def rgb(s, k=1.):
    c = [int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(k * (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for x in c) + (1.,)


# ---------------------------------------------------------------- materials
class Mat:
    """A material with a few of the usual wishes: colour, metal, roughness, bumps, glow, glass."""
    def __init__(self, c="#808080", metal=0., rough=.5, glow=None, power=0., bump=0., scale=8., speck=0., glass=0., coat=0., ior=1.45, detail=8.):
        self.m = bpy.data.materials.new("m"); self.m.use_nodes = True; self.t = self.m.node_tree
        self.b = next(x for x in self.t.nodes if x.type == "BSDF_PRINCIPLED")
        i = self.b.inputs
        i["Base Color"].default_value = rgb(c); i["Metallic"].default_value = metal; i["Roughness"].default_value = rough; i["IOR"].default_value = ior
        i["Transmission Weight"].default_value = glass; i["Coat Weight"].default_value = coat; i["Coat Roughness"].default_value = .06
        if glow:
            i["Emission Color"].default_value = rgb(glow); i["Emission Strength"].default_value = power
        if bump or speck:
            n = self.noise(scale, detail)
            if bump:
                b = self.t.nodes.new("ShaderNodeBump"); b.inputs["Strength"].default_value = 1; b.inputs["Distance"].default_value = bump
                self.t.links.new(n.outputs[0], b.inputs["Height"]); self.t.links.new(b.outputs[0], i["Normal"])
            if speck:
                r = self.ramp([(.3, tuple(v * (1 - speck) for v in rgb(c)[:3]) + (1,)), (.7, tuple(min(1, v * (1 + speck)) for v in rgb(c)[:3]) + (1,))])
                self.t.links.new(n.outputs[0], r.inputs[0]); self.t.links.new(r.outputs[0], i["Base Color"])

    def noise(self, scale, detail=8., kind="ShaderNodeTexNoise", stretch=(1, 1, 1)):
        c = self.t.nodes.new("ShaderNodeTexCoord"); mp = self.t.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch
        n = self.t.nodes.new(kind); n.inputs["Scale"].default_value = scale
        if "Detail" in n.inputs: n.inputs["Detail"].default_value = detail
        self.t.links.new(c.outputs["Object"], mp.inputs[0]); self.t.links.new(mp.outputs[0], n.inputs["Vector"])
        return n

    def ramp(self, stops):
        r = self.t.nodes.new("ShaderNodeValToRGB"); e = r.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for x, (p, c) in zip(e, stops): x.position, x.color = p, c
        return r

    def veins(self, c, power, scale, width=.03):
        """Glowing cracks."""
        v = self.t.nodes.new("ShaderNodeTexVoronoi"); v.feature = "DISTANCE_TO_EDGE"; v.inputs["Scale"].default_value = scale
        co = self.t.nodes.new("ShaderNodeTexCoord"); wob = self.noise(scale * 1.7); mix = self.t.nodes.new("ShaderNodeMixRGB"); mix.inputs[0].default_value = .12
        self.t.links.new(co.outputs["Object"], mix.inputs[1]); self.t.links.new(wob.outputs["Color"], mix.inputs[2]); self.t.links.new(mix.outputs[0], v.inputs["Vector"])
        r = self.ramp([(0, (1, 1, 1, 1)), (width, (0, 0, 0, 1))]); self.t.links.new(v.outputs[0], r.inputs[0])
        k = self.t.nodes.new("ShaderNodeMath"); k.operation = "MULTIPLY"; k.inputs[1].default_value = power
        self.t.links.new(r.outputs[0], k.inputs[0]); self.t.links.new(k.outputs[0], self.b.inputs["Emission Strength"]); self.b.inputs["Emission Color"].default_value = rgb(c)
        return self


def fog(density, c="#ffffff", size=(200, 200, 40), at=(0, 40, 18), aniso=.6):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at); o = bpy.context.object; o.scale = size
    m = bpy.data.materials.new("fog"); m.use_nodes = True; t = m.node_tree; t.nodes.clear()
    out, v = t.nodes.new("ShaderNodeOutputMaterial"), t.nodes.new("ShaderNodeVolumeScatter")
    v.inputs["Color"].default_value = rgb(c); v.inputs["Density"].default_value = density; v.inputs["Anisotropy"].default_value = aniso
    t.links.new(v.outputs[0], out.inputs["Volume"]); o.data.materials.append(m)


# ---------------------------------------------------------------- things
def mesh(name, v, f, m, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, p)) for p in v], [], f); me.update()
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.data.materials.append(m.m if isinstance(m, Mat) else m)
    return o


def cube(x0, y0, z0, x1, y1, z1, m, bevel=0.):
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    o = mesh("cube", v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], m)
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width, b.segments = bevel, 2
    return o


def rod(a, b, r, m, n=24, r2=None):
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cone_add(vertices=n, radius1=r, radius2=r if r2 is None else r2, depth=(b - a).length, location=(a + b) / 2)
    o = bpy.context.object; o.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler(); o.data.materials.append(m.m); bpy.ops.object.shade_auto_smooth()
    return o


def ball(x, y, z, r, m, n=48):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=n, ring_count=n // 2, radius=r, location=(x, y, z)); o = bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.append(m.m)
    return o


def shape(name, m, deep, bevel=0., stand=False, at=(0, 0, 0), k=1.):
    """A flat outline given thickness. stand = upright, facing the viewer; otherwise lying down."""
    cu = bpy.data.curves.new("shape", "CURVE"); cu.dimensions, cu.fill_mode = "2D", "BOTH"
    cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.offset = max(0., deep / 2 - bevel), bevel, 3, -bevel
    for ring in (G[name] if isinstance(name, str) else name):
        s = cu.splines.new("POLY"); s.points.add(len(ring) - 1); s.use_cyclic_u = True
        s.points.foreach_set("co", [c for x, y in ring for c in (x * k, y * k, 0, 1)])
    o = bpy.data.objects.new("shape", cu); sc.collection.objects.link(o); o.location = at; cu.materials.append(m.m if isinstance(m, Mat) else m)
    if stand: o.rotation_euler = (math.pi / 2, 0, 0)
    return o


def land(x0, x1, y0, y1, n, height, m):
    """Ground: height(X, Y) as arrays."""
    X, Y = np.meshgrid(np.linspace(x0, x1, n), np.linspace(y0, y1, n)); Z = height(X, Y)
    v = np.stack([X, Y, Z], -1).reshape(-1, 3); i = np.arange(n * n).reshape(n, n)
    f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    me = bpy.data.meshes.new("land"); me.from_pydata(v.tolist(), [], f.tolist()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new("land", me); sc.collection.objects.link(o); me.materials.append(m.m)
    return o


def waves(seed, octaves=6, base=.05, ridge=False, fall=.5):
    r = np.random.default_rng(seed); ks = []
    for o in range(octaves):
        for _ in range(5):
            a = r.uniform(0, 2 * math.pi); f = base * 2 ** o * r.uniform(.7, 1.4); ks.append((math.cos(a) * f, math.sin(a) * f, r.uniform(0, 6.3), fall ** o))

    def h(X, Y):
        z = 0
        for kx, ky, p, a in ks:
            s = np.sin(2 * math.pi * (kx * X + ky * Y) + p + 1.3 * np.sin(2 * math.pi * (ky * X - kx * Y) * .6 + p))
            z = z + a * ((1 - np.abs(s)) * 2 - 1 if ridge else s)
        return z / 5
    return h


def lamp(kind, at, power, c="#ffffff", size=1., to=None, size_y=None, spot=None):
    L = bpy.data.lights.new("l", kind); L.energy, L.color = power, rgb(c)[:3]
    if kind == "AREA":
        L.size = size
        if size_y: L.shape, L.size_y = "RECTANGLE", size_y
    elif kind == "SUN": L.angle = size
    else: L.shadow_soft_size = size
    if spot: L.spot_size, L.spot_blend = spot, .4
    o = bpy.data.objects.new("l", L); o.location = at; sc.collection.objects.link(o)
    if to is not None: o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    return o


def camera(at, to, lens, focus=None, stop=2.8):
    c = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", c); sc.collection.objects.link(o); sc.camera = o
    o.location = at; o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler(); c.lens, c.clip_end = lens, 4000
    if focus is not None:
        c.dof.use_dof, c.dof.focus_distance, c.dof.aperture_fstop = True, (Vector(focus) - Vector(at)).length, stop
    return o


def sky(low, high, power=1., cloud=None, amount=.5, scale=2.2):
    """The world: a colour at the horizon, one above, and soft clouds."""
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; t = w.node_tree; bg = next(x for x in t.nodes if x.type == "BACKGROUND")
    co, sep = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeSeparateXYZ"); t.links.new(co.outputs["Generated"], sep.inputs[0])
    r = t.nodes.new("ShaderNodeValToRGB"); e = r.color_ramp.elements; e[0].position, e[0].color, e[1].position, e[1].color = 0., rgb(low), .55, rgb(high)
    t.links.new(sep.outputs[2], r.inputs[0]); last = r.outputs[0]
    if cloud:
        mp = t.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 1, 5); n = t.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = 9; n.inputs["Distortion"].default_value = .6
        q = t.nodes.new("ShaderNodeValToRGB"); q.color_ramp.elements[0].position, q.color_ramp.elements[1].position = 1 - amount - .12, 1 - amount + .18
        mx = t.nodes.new("ShaderNodeMixRGB"); mx.inputs[2].default_value = rgb(cloud)
        t.links.new(co.outputs["Generated"], mp.inputs[0]); t.links.new(mp.outputs[0], n.inputs["Vector"]); t.links.new(n.outputs[0], q.inputs[0]); t.links.new(q.outputs[0], mx.inputs[0]); t.links.new(last, mx.inputs[1]); last = mx.outputs[0]
    t.links.new(last, bg.inputs[0]); bg.inputs[1].default_value = power


exec(open(job["scenes"], encoding="utf-8").read())
globals()["scene_" + job["scene"]]()

sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "HIP"; pr.get_devices()
for d in pr.devices: d.use = "7900 XT" in d.name
cy = sc.cycles; cy.device, cy.samples, cy.use_denoising, cy.max_bounces, cy.volume_bounces, cy.transparent_max_bounces = "GPU", job.get("samples", 200), True, 8, 1, 16
cy.sample_clamp_indirect = 6
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1280, 688, 100
sc.view_settings.view_transform = job.get("view", "AgX"); sc.view_settings.look = job.get("look", "AgX - Medium High Contrast"); sc.view_settings.exposure = job.get("exposure", 0)
sc.render.image_settings.file_format, sc.render.filepath = "PNG", job["out"]
bpy.ops.render.render(write_still=True)
