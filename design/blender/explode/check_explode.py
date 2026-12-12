"""
Checks rlgl_explode.blend (read only, nothing is saved):

    blender -b --factory-startup rlgl_explode.blend --python check_explode.py -- [collisions] [visibility] [render] [screws]

  screws      the split screws: axis, the side the head is on (= the way out), length
  collisions  every pair of parts that touches during the animation but did not touch when assembled
              (BVH overlap of the real triangles, every 2nd frame)
  visibility  for each chapter camera: how much of each part is seen (rays through the picture,
              compared with the part alone); lists parts that are hidden
  render      Workbench pictures from the chapter cameras into ./previews (start and end of sweeps)
"""

import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
CAMERAS_JSON = os.path.join(REPO, "apps", "web", "src", "landing", "product", "cameras.json")
PREVIEWS = os.path.join(HERE, "previews")
NODE_X = 0.27
RX_AWAY_X = 0.7

args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
todo = set(args) or {"screws", "collisions", "visibility", "render"}


def B(p):
    return Vector((p[0], -p[2], p[1]))


def GL(v):
    return (v.x * 1000, v.z * 1000, -v.y * 1000)


def scene_depsgraph(scene):
    """The evaluated depsgraph of THIS scene (the context one is always the active scene, RX)."""
    dg = scene.view_layers[0].depsgraph
    dg.update()
    return dg


def meshes(scene):
    return [o for o in scene.objects if o.type == "MESH"]


def world_tris(obj, depsgraph):
    ev = obj.evaluated_get(depsgraph)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(n, 3)
    m = np.array(ev.matrix_world)
    co = co @ m[:3, :3].T + m[:3, 3]
    tris = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", tris)
    ev.to_mesh_clear()
    return co, tris.reshape(-1, 3)


def check_screws():
    for sc in (bpy.data.scenes["RX"], bpy.data.scenes["TX"]):
        print("== screws in", sc.name)
        sc.frame_set(0)
        for o in sorted(meshes(sc), key=lambda o: o.name):
            if "screw_axis" in o:
                out = Vector(o["screw_out"])
                print("   %-28s at gl(%6.1f %6.1f %6.1f) head/out towards gl(%+.0f %+.0f %+.0f)" % (
                    o.name, *GL(o.matrix_world.translation), *GL(out)))


def allowed(a, b):
    """Contacts that are accepted, with the reason; None for a real collision."""
    names = (a.split(".")[0], b.split(".")[0])
    if any(n.startswith(("wire_", "wires_", "wiring_", "led_leads")) for n in names):
        return "a wire: flexible in reality, pushed aside by hand (rigid in the model)"
    pair = set(names)
    if pair & {"lid"} and any(n.startswith("lid_screw") for n in names):
        return "the screw slides out through its own hole in the lid (tight fit of decimated meshes)"
    if "partition_screw_c" in pair and any(n.startswith("board_") for n in names):
        return ("CAD question: the middle partition screw sits under the RX board; once out of the "
                "bulkhead its head cannot pass under the board")
    if "role_ring" in pair and any(n.startswith("board_") for n in names):
        return "CAD question: the board's USB-C passes the end of the role ring's light guide (~1.25 mm)"
    tx_inside = ("battery_", "charger_", "power_")
    if pair & {"sleeve", "inserts"} and any(n.startswith(tx_inside) for n in names):
        return "inside the sleeve (not visible): tight fit of decimated meshes; cell vs insert boss is a CAD question"
    if pair & {"sleeve"} and any(n.startswith("board_") for n in names):
        return "inside the sleeve (not visible): the board's edges slide in the ribs"
    return None


def check_collisions(scene, step=2, tol_new=0):
    bpy.context.window_manager  # noqa
    names = []
    static_cache = {}
    animated = {o.name for o in meshes(scene) if o.animation_data or (o.parent and o.parent.animation_data)}
    objs = meshes(scene)

    def trees(frame):
        scene.frame_set(frame)
        dg = scene_depsgraph(scene)
        out = {}
        for o in objs:
            if o.name not in animated and o.name in static_cache:
                out[o.name] = static_cache[o.name]
                continue
            co, tris = world_tris(o, dg)
            lo, hi = co.min(0), co.max(0)
            t = (BVHTree.FromPolygons(co.tolist(), tris.tolist(), epsilon=0.0), lo, hi)
            if o.name not in animated:
                static_cache[o.name] = t
            out[o.name] = t
        return out

    def mover(name):
        """The object whose animation moves this one (itself or an ancestor), or None."""
        o = scene.objects[name]
        while o is not None:
            if o.animation_data and o.animation_data.action:
                return o.name
            o = o.parent
        return None

    def pairs(tr, only_animated):
        res = {}
        keys = sorted(tr)
        for i, a in enumerate(keys):
            for b in keys[i + 1 :]:
                if only_animated and a not in animated and b not in animated:
                    continue
                if mover(a) is not None and mover(a) == mover(b):
                    continue  # parts of one rigid group never move against each other
                ta, tb = tr[a], tr[b]
                if np.any(ta[1] > tb[2] + 1e-5) or np.any(tb[1] > ta[2] + 1e-5):
                    continue
                n = len(ta[0].overlap(tb[0]))
                if n:
                    res[(a, b)] = n
        return res

    # proof that this scene is evaluated (not the active one): a moving part at both ends
    probe = sorted(animated)[0]
    for f in (scene.frame_start, scene.frame_end):
        scene.frame_set(f)
        dg = scene_depsgraph(scene)
        print("   sanity: %s at frame %d is at gl(%.1f %.1f %.1f)" % (
            probe, f, *GL(scene.objects[probe].evaluated_get(dg).matrix_world.translation)))
    scene.frame_set(scene.frame_start)
    dg0 = scene_depsgraph(scene)
    rest_m = {o.name: o.evaluated_get(dg0).matrix_world.copy() for o in objs}
    rest = pairs(trees(scene.frame_start), True)
    found = {}
    for f in range(scene.frame_start + step, scene.frame_end + 1, step):
        tr = trees(f)
        dg = scene_depsgraph(scene)
        delta = {o.name: o.evaluated_get(dg).matrix_world @ rest_m[o.name].inverted() for o in objs}
        for pair, n in pairs(tr, True).items():
            da, db = delta[pair[0]], delta[pair[1]]
            if all(abs(da[i][j] - db[i][j]) < 1e-7 for i in range(4) for j in range(4)):
                continue  # moved together: they cannot run into each other
            base = rest.get(pair, 0)
            if n > base * 1.5 + 4:  # new contact, or much deeper than when assembled
                rec = found.setdefault(pair, [f, f, 0, base])
                rec[1] = f
                rec[2] = max(rec[2], n)
    scene.frame_set(0)
    real = {p: r for p, r in found.items() if allowed(*p) is None}
    print("== collisions in %s (frames %d..%d, every %d): %d pairs touching when assembled, %d new: %d real, %d accepted" % (
        scene.name, scene.frame_start, scene.frame_end, step, len(rest), len(found), len(real), len(found) - len(real)))
    for (a, b), (f0, f1, n, base) in sorted(found.items(), key=lambda kv: kv[1][0]):
        why = allowed(a, b)
        print("   %s %-24s x %-24s frames %3d..%3d  max %d triangle pairs (assembled: %d)%s" % (
            "REAL  " if why is None else "accept", a, b, f0, f1, n, base, "" if why is None else "  - " + why))
    return real


def cameras():
    with open(CAMERAS_JSON, encoding="utf-8") as f:
        return json.load(f)


def cam_matrix(pose, offset_x=0.0):
    eye = B(pose["camera"]) - Vector((offset_x, 0, 0))
    look = B(pose["look"]) - Vector((offset_x, 0, 0))
    fwd = (look - eye).normalized()
    up = Vector((0, 0, 1))
    right = fwd.cross(up).normalized()
    up = right.cross(fwd)
    m = Matrix.Identity(4)
    m.col[0][:3] = right
    m.col[1][:3] = up
    m.col[2][:3] = -fwd
    m.col[3][:3] = eye
    return m


# chapter -> (device scene, frame, x offset of the device on the page)
SHOTS = {
    "shell": ("RX", 100, 0.0),
    "inside": ("RX", 200, 0.0),
    "node": ("TX", 100, NODE_X),
}


def ray_pixels(scene, m, w, h, only=None):
    """Which object each ray of a w x h grid hits (a camera like the page's: fov 30 vertical, shift -0.17)."""
    dg = scene_depsgraph(scene)
    tan = math.tan(math.radians(15))
    eye = m.translation
    right, up, back = m.col[0].xyz, m.col[1].xyz, m.col[2].xyz
    aspect = w / h
    hits = {}
    for j in range(h):
        for i in range(w):
            # normalised device coords with the page's view offset (picture moved right by 17 %)
            sx = ((i + 0.5) / w - 0.5 - (-0.17)) * 2  # shift_x -0.17 of the width
            sy = ((j + 0.5) / h - 0.5) * 2
            d = (right * (sx * tan * aspect) + up * (sy * tan) - back).normalized()
            if only is None:
                ok, loc, nor, idx, obj, mat = scene.ray_cast(dg, eye, d)
                if ok:
                    hits[obj.name] = hits.get(obj.name, 0) + 1
            else:
                for o in only:
                    ev = o.evaluated_get(dg)
                    inv = ev.matrix_world.inverted()
                    try:
                        ok, loc, nor, idx = ev.ray_cast(inv @ eye, (inv.to_3x3() @ d).normalized())
                    except RuntimeError:
                        ok = False
                    if ok:
                        hits["alone"] = hits.get("alone", 0) + 1
                        break
    return hits


# What each chapter's text talks about: groups of parts (name prefixes) that must be visible.
SUBJECTS = {
    "shell": {
        "visors": ("visor_",),
        "lenses": ("lens_",),
        "flanges": ("flange_",),
        "reflectors": ("reflector_",),
        "visor screws": ("light_red_screw", "light_green_screw"),
    },
    "inside": {
        "RX board (ESP32-S3)": ("board_",),
        "charge module": ("charger_",),
        "LED board": ("ledboard_",),
        "buzzer": ("buzzer_",),
        "three cells": ("battery_",),
        "rear cover": ("rear_cover",),
        "partition + cell bar": ("partition", "cell_bar"),
    },
    "node": {
        "board (ESP32-S3)": ("board_",),
        "cell": ("battery_",),
        "charge module": ("charger_ic", "charger_pcb", "charger_smd", "power_"),
        "antenna": ("antenna",),
        "lid": ("lid",),
        "lid screws": ("lid_screw",),
        "role ring": ("role_ring",),
        "sleeve": ("sleeve",),
    },
}


def check_visibility(w=256, h=144):
    """For each subject: pixels where it is the nearest surface / pixels it would cover alone."""
    cams = cameras()
    for chapter, (scene_name, frame, ox) in SHOTS.items():
        scene = bpy.data.scenes[scene_name]
        scene.frame_set(frame)
        pose = cams[chapter]
        for label, p in (("start", pose), ("sweep end", pose.get("sweep"))):
            if p is None:
                continue
            m = cam_matrix(p, ox)
            seen = ray_pixels(scene, m, w, h)
            print("== %s, %s (%s frame %d): the model covers %.0f %% of the picture" % (
                chapter, label, scene_name, frame, 100.0 * sum(seen.values()) / (w * h)))
            for subject, prefixes in SUBJECTS[chapter].items():
                parts = [o for o in meshes(scene) if o.name.startswith(prefixes)]
                vis = sum(n for name, n in seen.items() if name.startswith(prefixes))
                alone = ray_pixels(scene, m, w, h, only=parts).get("alone", 0)
                frac = vis / alone if alone else 0.0
                flag = "OK " if frac >= 0.5 else ("LOW" if frac >= 0.2 else "HIDDEN")
                print("   %-6s %-22s %3.0f %% seen (%d of %d px)" % (flag, subject, 100 * frac, vis, alone))
        scene.frame_set(0)


def render_previews():
    os.makedirs(PREVIEWS, exist_ok=True)
    cams = cameras()
    shots = []
    for chapter, (scene_name, frame, ox) in SHOTS.items():
        shots.append((chapter, scene_name, frame, ox, cams[chapter]))
        if "sweep" in cams[chapter]:
            shots.append((chapter + "_sweep", scene_name, frame, ox, cams[chapter]["sweep"]))
    # in-between frames, seen from the chapter camera they lead to
    shots += [
        ("rx_f050", "RX", 50, 0.0, cams["shell"]),
        ("rx_f140", "RX", 140, 0.0, cams["inside"]),
        ("rx_f170", "RX", 170, 0.0, cams["inside"]),
        ("tx_f040", "TX", 40, NODE_X, cams["node"]),
        ("tx_f070", "TX", 70, NODE_X, cams["node"]),
    ]
    for name, scene_name, frame, ox, pose in shots:
        scene = bpy.data.scenes[scene_name]
        cam_data = bpy.data.cameras.new("chk")
        cam_data.sensor_fit = "VERTICAL"
        cam_data.angle_y = math.radians(30)
        cam_data.shift_x = -0.17
        cam_data.clip_start = 0.01
        cam = bpy.data.objects.new("chk", cam_data)
        scene.collection.objects.link(cam)
        cam.matrix_world = cam_matrix(pose, ox)
        scene.camera = cam
        scene.frame_set(frame)
        r = scene.render
        r.engine = "BLENDER_WORKBENCH"
        r.resolution_x, r.resolution_y, r.resolution_percentage = 1280, 720, 100
        r.film_transparent = False
        sh = scene.display.shading
        sh.light = "STUDIO"
        sh.color_type = "MATERIAL"
        sh.show_cavity = True
        sh.show_object_outline = True
        scene.display.render_aa = "8"
        r.filepath = os.path.join(PREVIEWS, name + ".png")
        bpy.ops.render.render(write_still=True, scene=scene.name)
        bpy.data.objects.remove(cam)
        print("RENDER", r.filepath)


if "screws" in todo:
    check_screws()
if "collisions" in todo:
    check_collisions(bpy.data.scenes["RX"])
    check_collisions(bpy.data.scenes["TX"])
if "visibility" in todo:
    check_visibility()
if "render" in todo:
    render_previews()
