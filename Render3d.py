"""Renderer klockowych scenek 3D (styl zabawkowy) w Blenderze.

Uruchamiany przez main.py:
    blender -b --factory-startup -noaudio -P render3d.py -- spec.json
spec.json: {"width":720,"height":1280,"samples":24,"scenes":[{...,"out":"/sciezka/img_0.png"}, ...]}
Wszystko jest generowane proceduralnie (bez zewnętrznych assetów), poza PNG-ami twarzy.
"""
import json
import math
import random
import sys

import bpy
from mathutils import Matrix, Vector

COLORS = {
    "red": (225, 50, 50), "blue": (50, 110, 230), "green": (60, 175, 80), "yellow": (250, 215, 60),
    "orange": (250, 140, 40), "purple": (150, 80, 220), "pink": (250, 130, 190), "white": (240, 240, 240),
    "black": (35, 35, 40), "gray": (130, 130, 140), "grey": (130, 130, 140), "brown": (120, 75, 45),
    "teal": (40, 175, 170), "navy": (35, 50, 120), "lime": (160, 225, 60), "beige": (225, 200, 160),
    "cyan": (60, 200, 235), "blonde": (240, 205, 110), "tan": (205, 150, 100),
}
SKINS = {"yellow": (250, 215, 80), "tan": (225, 170, 120), "brown": (150, 100, 70),
         "pale": (245, 215, 190), "light": (245, 215, 190), "dark": (110, 75, 55)}
PASTELS = [(250, 170, 170), (250, 220, 150), (160, 215, 250), (200, 170, 245),
           (170, 235, 190), (255, 190, 220), (250, 240, 170)]

_mats = {}
INTERIOR = ("house", "home", "room", "kitchen", "living_room", "bedroom", "interior", "shop", "store",
            "market", "supermarket", "restaurant", "cafe", "bakery")


def col(name, default=(150, 150, 150)):
    if isinstance(name, (list, tuple)):
        return tuple(name)
    key = str(name or "").lower().strip()
    if key in COLORS:
        return COLORS[key]
    if key in SKINS:
        return SKINS[key]
    if not key:
        return default
    h = sum(ord(ch) for ch in key)  # nieznana nazwa -> stały kolor z hasha
    return PASTELS[h % len(PASTELS)]


def lin(c):
    return tuple((v / 255.0) ** 2.2 for v in c)


def M(rgb, rough=0.5, emit=0.0):
    key = (tuple(rgb), rough, emit)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new("m")
    try:
        m.use_nodes = True
    except Exception:  # noqa: BLE001
        pass
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*lin(rgb), 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        for n_col, n_str in (("Emission Color", "Emission Strength"), ("Emission", "Emission Strength")):
            if n_col in b.inputs:
                b.inputs[n_col].default_value = (*lin(rgb), 1)
                if n_str in b.inputs:
                    b.inputs[n_str].default_value = emit
                break
    _mats[key] = m
    return m


def prim(kind, size, loc, color, rough=0.45, bevel=0.0, parent=None, rot=(0, 0, 0), segs=24, emit=0.0):
    if kind == "box":
        bpy.ops.mesh.primitive_cube_add(size=1)
    elif kind == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=0.5, depth=1)
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=14, radius=0.5)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=segs, radius1=0.5, radius2=0, depth=1)
    else:
        raise ValueError(kind)
    o = bpy.context.active_object
    o.data.transform(Matrix.Diagonal((size[0], size[1], size[2], 1)))
    o.location = loc
    o.rotation_euler = rot
    o.data.materials.append(M(color, rough, emit))
    if bevel:
        mod = o.modifiers.new("bev", "BEVEL")
        mod.width = bevel
        mod.segments = 3
    if parent is not None:
        o.parent = parent
    return o


def empty(loc, parent=None, rot=(0, 0, 0)):
    e = bpy.data.objects.new("e", None)
    bpy.context.scene.collection.objects.link(e)
    e.location = loc
    e.rotation_euler = rot
    if parent is not None:
        e.parent = parent
    return e


def face_material(path):
    m = bpy.data.materials.new("face")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(path)
    img.alpha_mode = "STRAIGHT"
    tex.image = img
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(tex.outputs["Color"], diff.inputs["Color"])
    nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(diff.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


# ------------------------------------------------------------ postacie ----
# (rx, wychylenie_na_zewnątrz) dla ramion A (lewe na ekranie) i B (prawe); nogi: rx
POSES = {
    "idle": dict(A=(0, 6), B=(0, 6)),
    "wave": dict(A=(0, 6), B=(-10, 150)),
    "point": dict(A=(0, 6), B=(-80, 15)),
    "arms_up": dict(A=(0, 165), B=(0, 165)),
    "cheer": dict(A=(0, 165), B=(0, 165), lift=0.25),
    "jump": dict(A=(0, 150), B=(0, 150), lift=0.7, LA=20, LB=-20),
    "facepalm": dict(A=(0, 6), B=(-125, -5)),
    "cover": dict(A=(-125, -10), B=(-125, -10)),
    "shrug": dict(A=(-20, 45), B=(-20, 45)),
    "run": dict(A=(-45, 0), B=(45, 0), LA=35, LB=-35, lean=0.15),
    "shock": dict(A=(-30, 60), B=(-30, 60)),
    "angry": dict(A=(-35, 5), B=(-35, 5)),
    "dance": dict(A=(0, 120), B=(0, 40), LA=15, LB=-5, tilt=0.12),
    "sad": dict(A=(8, 0), B=(8, 0), lean=0.08),
}
POSE_ALIASES = {"celebrate": "cheer", "happy": "cheer", "scared": "shock", "surprised": "shock",
                "running": "run", "walk": "run", "pointing": "point", "waving": "wave", "panic": "shock",
                "think": "facepalm", "embarrassed": "facepalm", "fight": "angry", "dancing": "dance"}


def make_char(c, x, y, rot_z, scale=1.0):
    root = empty((x, y, 0), rot=(0, 0, rot_z))
    root.scale = (scale, scale, scale)
    skin = col(c.get("skin", "yellow"))
    skin = SKINS.get(str(c.get("skin", "yellow")).lower(), skin)
    shirt, pants = col(c.get("shirt", "blue")), col(c.get("pants", "navy"))
    pose = POSES.get(POSE_ALIASES.get(c.get("pose", "idle"), c.get("pose", "idle")), POSES["idle"])
    lift = pose.get("lift", 0.0)
    body = empty((0, 0, lift), parent=root, rot=(pose.get("lean", 0.0), pose.get("tilt", 0.0), 0))

    for side, sx, key in (("A", -0.26, "LA"), ("B", 0.26, "LB")):
        hip = empty((sx, 0, 1.0), parent=body, rot=(math.radians(pose.get(key, 0)), 0, 0))
        prim("box", (0.5, 0.5, 1.0), (0, 0, -0.5), pants, bevel=0.04, parent=hip)
        prim("box", (0.5, 0.5, 0.2), (0, 0, -0.9), (60, 60, 70), bevel=0.03, parent=hip)  # buty
    prim("box", (1.02, 0.5, 1.0), (0, 0, 1.5), shirt, bevel=0.05, parent=body)
    for side, sx, sign in (("A", -0.77, 1), ("B", 0.77, -1)):
        rx, out = pose[side]
        sh = empty((sx, 0, 1.97), parent=body, rot=(math.radians(rx), math.radians(out * sign), 0))
        prim("box", (0.5, 0.5, 0.78), (0, 0, -0.39), shirt, bevel=0.04, parent=sh)
        prim("box", (0.5, 0.5, 0.26), (0, 0, -0.9), skin, bevel=0.04, parent=sh)  # dłoń

    hz = 2.3
    head = prim("box", (0.62, 0.6, 0.56), (0, 0, hz), skin, rough=0.35, bevel=0.13, parent=body)
    if c.get("face"):
        bpy.ops.mesh.primitive_plane_add(size=0.5)
        f = bpy.context.active_object
        f.location = (0, -0.304, 0)
        f.rotation_euler = (math.radians(90), 0, 0)
        f.data.materials.append(face_material(c["face"]))
        f.parent = head
    hat = str(c.get("hat", "none")).lower()
    if hat.startswith("hair"):
        hc = col(hat.split("_")[-1] if "_" in hat else "brown")
        prim("box", (0.66, 0.64, 0.2), (0, 0.0, hz + 0.3), hc, rough=0.7, bevel=0.06, parent=body)
        prim("box", (0.66, 0.2, 0.5), (0, 0.26, hz + 0.02), hc, rough=0.7, bevel=0.05, parent=body)
    elif hat == "cap":
        hc = col(c.get("hat_color", "red"))
        prim("cyl", (0.7, 0.68, 0.2), (0, 0, hz + 0.32), hc, parent=body)
        prim("box", (0.55, 0.4, 0.05), (0, -0.4, hz + 0.25), hc, bevel=0.02, parent=body)
    elif hat == "tophat":
        prim("cyl", (0.95, 0.95, 0.05), (0, 0, hz + 0.28), (30, 30, 35), parent=body)
        prim("cyl", (0.6, 0.6, 0.55), (0, 0, hz + 0.55), (30, 30, 35), parent=body)
        prim("cyl", (0.62, 0.62, 0.1), (0, 0, hz + 0.37), (200, 40, 40), parent=body)
    elif hat == "crown":
        gold = (250, 205, 50)
        prim("cyl", (0.62, 0.62, 0.22), (0, 0, hz + 0.37), gold, rough=0.25, parent=body)
        for k in range(5):
            a = k * 2 * math.pi / 5
            prim("cone", (0.14, 0.14, 0.22), (0.26 * math.cos(a), 0.26 * math.sin(a), hz + 0.58), gold,
                 rough=0.25, parent=body)
    elif hat == "beanie":
        hc = col(c.get("hat_color", "red"))
        prim("sphere", (0.74, 0.7, 0.5), (0, 0, hz + 0.28), hc, rough=0.8, parent=body)
    return root


# --------------------------------------------------------------- rekwizyty --
def prop(kind, x, y, rnd):
    if kind == "crate":
        for k in range(rnd.randint(1, 3)):
            prim("box", (0.9, 0.9, 0.9), (x + k * 0.95 - 0.4, y, 0.45), (190, 135, 70), bevel=0.05)
    elif kind == "cone":
        prim("box", (0.7, 0.7, 0.06), (x, y, 0.03), (60, 60, 60))
        prim("cone", (0.6, 0.6, 1.0), (x, y, 0.55), (250, 120, 30))
    elif kind == "balloon":
        for k, cname in enumerate(("red", "blue", "yellow")):
            prim("cyl", (0.03, 0.03, 1.6), (x + k * 0.5, y, 0.8), (200, 200, 200))
            prim("sphere", (0.7, 0.7, 0.85), (x + k * 0.5, y, 1.9 + k * 0.2), COLORS[cname], rough=0.2)
    elif kind == "tree":
        prim("cyl", (0.5, 0.5, 1.6), (x, y, 0.8), (110, 70, 40))
        prim("sphere", (2.2, 2.2, 2.0), (x, y, 2.5), (60, 170, 70), rough=0.8)
        prim("sphere", (1.5, 1.5, 1.4), (x + 0.5, y, 3.4), (80, 190, 85), rough=0.8)
    elif kind == "ball":
        prim("sphere", (0.8, 0.8, 0.8), (x, y, 0.4), COLORS[rnd.choice(["red", "blue", "yellow", "green"])], rough=0.2)
    elif kind == "car":
        c = COLORS[rnd.choice(["red", "blue", "yellow", "teal", "orange"])]
        prim("box", (2.6, 1.3, 0.7), (x, y, 0.65), c, bevel=0.12)
        prim("box", (1.4, 1.15, 0.6), (x - 0.1, y, 1.2), (190, 225, 245), bevel=0.1)
        for wx in (-0.85, 0.85):
            for wy in (-0.7, 0.7):
                prim("cyl", (0.5, 0.5, 0.25), (x + wx, y + wy, 0.3), (30, 30, 35), rot=(math.radians(90), 0, 0))
    elif kind == "bench":
        prim("box", (1.8, 0.6, 0.12), (x, y, 0.5), (150, 100, 60), bevel=0.03)
        prim("box", (1.8, 0.1, 0.6), (x, y + 0.3, 0.85), (150, 100, 60), bevel=0.03)
        for lx in (-0.75, 0.75):
            prim("box", (0.1, 0.5, 0.5), (x + lx, y, 0.25), (60, 60, 70))
    elif kind == "lamp":
        prim("cyl", (0.12, 0.12, 3.2), (x, y, 1.6), (50, 50, 60))
        prim("sphere", (0.5, 0.5, 0.5), (x, y, 3.3), (255, 235, 160), emit=8.0)
    elif kind == "umbrella":
        prim("cyl", (0.06, 0.06, 2.0), (x, y, 1.0), (200, 200, 200))
        prim("cone", (2.2, 2.2, 0.6), (x, y, 2.2), COLORS[rnd.choice(["red", "orange", "pink", "teal"])])
    elif kind == "cake":
        prim("cyl", (1.1, 1.1, 0.45), (x, y, 0.23), (250, 200, 220))
        prim("cyl", (0.7, 0.7, 0.35), (x, y, 0.62), (255, 245, 235))
        prim("cyl", (0.06, 0.06, 0.3), (x, y, 0.95), (250, 220, 60))
        prim("sphere", (0.12, 0.12, 0.16), (x, y, 1.13), (255, 160, 40), emit=6.0)
    elif kind == "sign":
        prim("cyl", (0.1, 0.1, 2.0), (x, y, 1.0), (110, 80, 50))
        prim("box", (1.5, 0.1, 0.9), (x, y - 0.05, 2.0), (245, 235, 200), bevel=0.04)
    elif kind == "fence":
        for k in range(6):
            prim("box", (0.18, 0.1, 0.9), (x + k * 0.4, y, 0.45), (245, 245, 245), bevel=0.02)
        prim("box", (2.3, 0.08, 0.1), (x + 1.0, y, 0.65), (245, 245, 245))


PROP_KEYS = {"crate": "crate", "box": "crate", "package": "crate", "cone": "cone", "balloon": "balloon",
             "tree": "tree", "plant": "tree", "ball": "ball", "car": "car", "vehicle": "car", "bus": "car",
             "bench": "bench", "chair": "bench", "lamp": "lamp", "umbrella": "umbrella", "cake": "cake",
             "pizza": "cake", "food": "cake", "donut": "cake", "sign": "sign", "board": "sign",
             "fence": "fence"}


def norm_prop(name):
    n = str(name).lower()
    for k, v in PROP_KEYS.items():
        if k in n:
            return v
    return None


# --------------------------------------------------------------- otoczenie --
def houses(rnd, y, n_range, tall, night):
    x = -16.0
    while x < 16:
        w, d, h = rnd.uniform(3.0, 4.6), 3.0, rnd.uniform(*tall)
        c = rnd.choice(PASTELS)
        prim("box", (w, d, h), (x + w / 2, y, h / 2), c, rough=0.7, bevel=0.06)
        prim("cone", (w * 1.25, w * 1.25, 1.5), (x + w / 2, y, h + 0.75), rnd.choice([(190, 80, 70), (90, 90, 150), (80, 140, 100)]),
             rot=(0, 0, math.radians(45)), segs=4)
        for wy in range(1, int(h - 1), 2):
            for wx in (0.28, 0.72):
                lit = night and rnd.random() < 0.7
                prim("box", (0.7, 0.1, 0.85), (x + w * wx, y - d / 2 - 0.03, wy + 0.6),
                     (255, 225, 140) if lit else (165, 215, 245), rough=0.2, emit=3.0 if lit else 0.0)
        prim("box", (0.8, 0.1, 1.4), (x + w / 2, y - d / 2 - 0.03, 0.7), (110, 70, 45))
        x += w + rnd.uniform(0.2, 1.0)


def clouds(rnd):
    for _ in range(6):
        cx, cy, cz = rnd.uniform(-24, 24), rnd.uniform(25, 40), rnd.uniform(9, 20)
        for k in range(4):
            prim("sphere", (rnd.uniform(4, 6), 3.5, rnd.uniform(2, 3)),
                 (cx + k * 3 - 4.5, cy, cz + rnd.uniform(-0.5, 0.5)), (255, 255, 255), rough=1.0, emit=0.6)


def background_chars(rnd, n, faces):
    for k in range(n):
        c = {"shirt": rnd.choice(list(COLORS)), "pants": rnd.choice(["navy", "gray", "brown", "black"]),
             "skin": rnd.choice(list(SKINS)), "hat": rnd.choice(["none", "hair_brown", "hair_black", "cap"]),
             "pose": rnd.choice(["idle", "wave", "cheer", "idle"]), "face": faces.get("happy")}
        make_char(c, rnd.uniform(-9, 9), rnd.uniform(5.5, 8.5), rnd.uniform(-0.4, 0.4), 0.95)


def build_location(loc, time, rnd, faces):
    night = time == "night"
    grass = (70, 160, 75) if not night else (35, 80, 50)
    loc = (loc or "street").lower()

    def ground(color, size=120):
        prim("box", (size, size, 0.4), (0, 20, -0.2), color, rough=0.9)

    if loc in ("house", "home", "room", "kitchen", "living_room", "bedroom", "interior"):
        ground((150, 105, 65))
        wall = rnd.choice([(235, 200, 170), (170, 205, 230), (205, 180, 230)])
        prim("box", (70, 0.4, 40), (0, 5.5, 20), wall, rough=0.9)
        for sx in (-14, 14):
            prim("box", (0.4, 40, 40), (sx, 5, 20), wall, rough=0.9)
        prim("box", (70, 40, 0.4), (0, 5, 14), (245, 245, 240), rough=0.9)
        prim("box", (3.2, 0.1, 2.4), (-3.5, 5.25, 3.4), (170, 220, 250), rough=0.2, emit=2.5)
        prim("box", (3.4, 0.14, 2.6), (-3.5, 5.3, 3.4), (250, 250, 250))
        prim("box", (6, 3.4, 0.2), (0, 2.4, 0.01), rnd.choice([(220, 90, 90), (90, 150, 220)]), rough=1.0)
        prim("box", (3.0, 1.2, 0.8), (3.6, 4.4, 0.5), (110, 130, 200), bevel=0.15)
        prim("box", (3.0, 0.4, 1.2), (3.6, 4.95, 1.0), (100, 120, 190), bevel=0.15)
        for k, c in enumerate(("red", "yellow", "green")):
            prim("box", (0.9, 0.08, 0.7), (-0.5 + k * 1.2, 5.28, 4.6), COLORS[c], bevel=0.03)
        prim("box", (2.0, 1.0, 0.7), (-0.3, 3.4, 0.4), (150, 100, 60), bevel=0.04)
        return
    if loc in ("shop", "store", "market", "supermarket", "restaurant", "cafe", "bakery"):
        ground((170, 150, 120))
        wall = rnd.choice([(235, 185, 110), (150, 205, 185), (235, 160, 175)])
        prim("box", (70, 0.4, 40), (0, 6.5, 20), wall, rough=0.9)
        for sx in (-14, 14):
            prim("box", (0.4, 40, 40), (sx, 5, 20), wall, rough=0.9)
        prim("box", (70, 40, 0.4), (0, 5, 14), (245, 245, 240), rough=0.9)
        for sx in range(-3, 4):
            for sz in range(3):
                prim("box", (1.8, 0.8, 0.12), (sx * 2.2, 6.0, 1.0 + sz * 1.3), (150, 100, 60))
                for k in range(3):
                    prim("box", (0.45, 0.4, 0.5), (sx * 2.2 - 0.6 + k * 0.6, 6.0, 1.3 + sz * 1.3),
                         rnd.choice(list(COLORS.values())), bevel=0.05)
        prim("box", (5.0, 1.2, 1.2), (3.2, 3.4, 0.6), (140, 95, 60), bevel=0.05)
        prim("box", (5.2, 1.3, 0.12), (3.2, 3.4, 1.25), (200, 190, 170))
        return
    if loc in ("beach", "sea", "island", "pool"):
        ground((245, 225, 160))
        prim("box", (120, 60, 0.3), (0, 40, 0.05), (50, 150, 230), rough=0.1)
        prop("umbrella", -3.5, 3.5, rnd)
        for px in (-7, 8):
            prim("cyl", (0.4, 0.4, 4.5), (px, 6, 2.2), (130, 90, 55))
            for k in range(6):
                a = k * math.pi / 3
                prim("cone", (0.6, 0.6, 2.4), (px + 1.1 * math.cos(a), 6 + 1.1 * math.sin(a), 4.7), (60, 170, 80),
                     rot=(math.sin(a) * 1.2, -math.cos(a) * 1.2, 0))
        clouds(rnd)
        return
    if loc in ("school", "classroom"):
        ground(grass)
        prim("box", (22, 4, 7), (0, 9, 3.5), (230, 120, 100), rough=0.8, bevel=0.06)
        prim("box", (22, 4.2, 0.6), (0, 9, 7.2), (120, 80, 70))
        for wx in range(-9, 10, 3):
            for wz in (2.5, 5.0):
                prim("box", (1.4, 0.1, 1.6), (wx, 6.95, wz), (170, 220, 250), rough=0.2, emit=2.5 if night else 0)
        prim("box", (2.2, 0.15, 3.0), (0, 6.95, 1.5), (110, 75, 50))
        prim("box", (30, 3.0, 0.05), (0, 3.0, 0.02), (215, 200, 170), rough=1.0)
        prim("cyl", (0.12, 0.12, 6.5), (-6, 5, 3.2), (200, 200, 200))
        prim("box", (1.4, 0.05, 0.9), (-5.3, 5, 6.0), (60, 120, 230))
        clouds(rnd)
        return
    if loc in ("park", "forest", "garden", "farm", "playground"):
        ground(grass)
        prim("box", (30, 2.6, 0.05), (0, 3.4, 0.02), (215, 190, 140), rough=1.0)
        for px in (-9, -5, 4.5, 9, -12, 12):
            prop("tree", px, rnd.uniform(6, 10), rnd)
        prop("bench", 6, 5, rnd)
        prop("bench", -7, 5, rnd)
        background_chars(rnd, 3, faces)
        clouds(rnd)
        return
    # domyślnie: ulica / miasto
    ground(grass)
    prim("box", (60, 2.6, 0.08), (0, 3.3, 0.02), (70, 70, 80), rough=0.9)
    for dx in range(-14, 15, 3):
        prim("box", (1.2, 0.2, 0.02), (dx, 3.3, 0.07), (240, 240, 240))
    prim("box", (60, 1.4, 0.15), (0, 5.4, 0.05), (210, 205, 195), rough=1.0)
    tall = (8, 16) if loc in ("city", "downtown", "skyscraper") else (4.5, 8.5)
    houses(rnd, 8.5, None, tall, night)
    for lx in (-6, 6):
        prop("lamp", lx, 5.2, rnd)
    prop("tree", -10, 6.2, rnd)
    prop("tree", 11, 6.2, rnd)
    background_chars(rnd, 2, faces)
    clouds(rnd)


# ------------------------------------------------------------------ scena ---
def setup_world(top, horizon, strength):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    try:
        w.use_nodes = True
    except Exception:  # noqa: BLE001
        pass
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    try:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        mad = nt.nodes.new("ShaderNodeMath")
        mad.operation = "MULTIPLY_ADD"
        mad.inputs[1].default_value = 0.5
        mad.inputs[2].default_value = 0.5
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.5
        ramp.color_ramp.elements[0].color = (*lin(horizon), 1)
        ramp.color_ramp.elements[1].position = 0.8
        ramp.color_ramp.elements[1].color = (*lin(top), 1)
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])
        nt.links.new(sep.outputs["Z"], mad.inputs[0])
        nt.links.new(mad.outputs[0], ramp.inputs[0])
        nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    except Exception:  # noqa: BLE001
        bg.inputs["Color"].default_value = (*lin(top), 1)
    nt.links.new(bg.outputs[0], out.inputs["Surface"])


SKY = {"day": ((95, 165, 245), (200, 230, 250), 1.0, (255, 245, 225), 4.5),
       "sunset": ((90, 90, 170), (255, 170, 110), 0.8, (255, 160, 90), 4.0),
       "night": ((8, 12, 40), (30, 40, 90), 0.35, (160, 185, 255), 1.6)}

CAMERAS = {"wide": (9.0, 2.0, 3.4), "medium": (5.6, 1.5, 3.0), "close": (3.7, 1.7, 2.4)}


def render_scene(sc, W, H, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()
    scene = bpy.context.scene
    rnd = random.Random(sc.get("seed", 1))
    time = sc.get("time", "day") if sc.get("time") in SKY else "day"
    top, hor, wstr, sun_col, sun_e = SKY[time]
    setup_world(top, hor, wstr)

    faces = sc.get("faces", {})
    build_location(sc.get("location"), time, rnd, faces)

    chars = sc.get("characters", [])[:4]
    n = len(chars)
    cam_kind = sc.get("camera", "medium") if sc.get("camera") in CAMERAS else "medium"
    spread = {"wide": 2.6, "medium": 1.9, "close": 1.35}[cam_kind]
    xs = {1: [0.0], 2: [-spread * 0.62, spread * 0.62], 3: [-spread, 0, spread],
          4: [-spread * 1.4, -spread * 0.47, spread * 0.47, spread * 1.4]}.get(n, [0.0])
    for k, c in enumerate(chars):
        x = xs[k] if k < len(xs) else 0
        rot = (0.32 if x < -0.1 else -0.32 if x > 0.1 else rnd.uniform(-0.1, 0.1)) + rnd.uniform(-0.08, 0.08)
        make_char(c, x, (0.0 if k % 2 == 0 else 0.5), rot, c.get("scale", 1.0))

    slots = [(-4.2, 1.2), (4.2, 1.4), (-2.6, 2.4), (2.8, 2.4), (-6.5, 3.0), (6.5, 3.0)]
    k = 0
    for name in sc.get("props", [])[:4]:
        kind = norm_prop(name)
        if kind and k < len(slots):
            prop(kind, slots[k][0], slots[k][1], rnd)
            k += 1

    interior = str(sc.get("location", "")).lower() in INTERIOR
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = sun_e * (0.35 if interior else 0.8)
    sun.color = lin(sun_col)
    sun.angle = math.radians(4)
    so = bpy.data.objects.new("sun", sun)
    scene.collection.objects.link(so)
    so.rotation_euler = (math.radians(52), math.radians(8), math.radians(-28))
    if time == "night" or interior:
        fill = bpy.data.lights.new("fill", "AREA")
        fill.energy = 600 if time == "night" else 900
        fill.size = 8
        fo = bpy.data.objects.new("fill", fill)
        scene.collection.objects.link(fo)
        fo.location = (0, -6, 6)
        fo.rotation_euler = (math.radians(60), 0, 0)

    dist, ch, tz = CAMERAS[cam_kind]
    cam = bpy.data.cameras.new("cam")
    cam.lens = 30
    cam.sensor_width = 36
    cam.sensor_fit = "HORIZONTAL"
    co = bpy.data.objects.new("cam", cam)
    scene.collection.objects.link(co)
    co.location = (rnd.uniform(-0.4, 0.4), -dist, ch)
    direction = Vector((0, 0.0, tz)) - co.location
    co.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = co

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False  # wiele buildów Blendera (apt) nie ma OpenImageDenoise
    try:
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.sample_clamp_indirect = 3.0
        scene.cycles.sample_clamp_direct = 8.0
    except Exception:  # noqa: BLE001
        pass
    scene.render.resolution_x, scene.render.resolution_y = W, H
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "Standard"
    except Exception:  # noqa: BLE001
        pass
    scene.render.filepath = sc["out"]
    bpy.ops.render.render(write_still=True)


def main():
    spec = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8"))
    W, H, S = spec.get("width", 720), spec.get("height", 1280), spec.get("samples", 24)
    for sc in spec["scenes"]:
        try:
            render_scene(sc, W, H, S)
            print("RENDER_OK", sc["out"], flush=True)
        except Exception as e:  # noqa: BLE001
            print("RENDER_FAIL", sc.get("out"), repr(e), flush=True)


main()
