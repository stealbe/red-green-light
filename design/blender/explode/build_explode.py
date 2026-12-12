"""
Builds rlgl_explode.blend: the two web models with their exploded-view animation and the cameras
of the landing page's story.

    blender -b --factory-startup --python build_explode.py

Reads (never writes) ../web/rlgl_rx.blend and ../web/rlgl_tx.blend. Everything here is generated:
to change a move, change the tables below and run the script again (edits made by hand in the
.blend are lost on the next build, except the cameras, which live in the page's cameras.json and
are written back by export_explode.py).

Scenes:
  RX     the receiver. Frame = explode * 100 (fps 100, so one second of the glTF animation is one
         step of the page's "explode" value): 0 assembled, 100 the optics are out, 200 the rear is
         open (the optics are back in place).
  TX     the transmitter, frames 0..100: 0 assembled, 100 taken apart.
  STORY  both devices as collection instances placed like on the page, plus one camera per chapter
         (and a second "_sweep" camera for chapters where the camera moves while you read).

Units: the tables are in millimetres in the page's frame (glTF: x right, y up, z towards the
viewer = the front of the devices). Blender is z-up, see B().
"""

import json
import math
import os
import re

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
WEB = os.path.normpath(os.path.join(HERE, "..", "web"))
OUT_BLEND = os.path.join(HERE, "rlgl_explode.blend")
CAMERAS_JSON = os.path.join(REPO, "apps", "web", "src", "landing", "product", "cameras.json")

FPS = 100
RX_END = 200
TX_END = 100
# where the page puts the transmitter, and how far the receiver steps aside (chapters.ts)
NODE_X = 0.27


def B(x, y, z):
    """glTF millimetres -> Blender metres (z up)."""
    return Vector((x / 1000.0, -z / 1000.0, y / 1000.0))


def GL(v):
    """Blender vector -> glTF millimetres."""
    return (v.x * 1000.0, v.z * 1000.0, -v.y * 1000.0)


# ---------------------------------------------------------------------------------------------
# loading


def append_all(path, scene):
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = list(src.objects)
    coll = bpy.data.collections.new(scene.name + "_device")
    scene.collection.children.link(coll)
    for o in dst.objects:
        if o is not None:
            coll.objects.link(o)
    roots = [o for o in dst.objects if o is not None and o.parent is None]
    assert len(roots) == 1, "expected one root in %s, got %s" % (path, [r.name for r in roots])
    return coll, roots[0]


def child(root, name):
    """The object called `name` under root (names may carry a .001 suffix in this file)."""
    pat = re.compile(r"^%s(\.\d{3})?$" % re.escape(name))
    hits = [o for o in root.children_recursive if pat.match(o.name)]
    assert len(hits) == 1, "%s under %s: %s" % (name, root.name, [h.name for h in hits])
    return hits[0]


# ---------------------------------------------------------------------------------------------
# splitting a merged mesh of screws into one object per screw


def clusters_of(obj, tol=0.0003):
    """Groups of vertex indices: connected pieces whose boxes touch (head + shaft of one screw)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    seen = set()
    comps = []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, idx = [v], []
        seen.add(v.index)
        while stack:
            x = stack.pop()
            idx.append(x.index)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen:
                    seen.add(y.index)
                    stack.append(y)
        pts = [bm.verts[i].co for i in idx]
        lo = Vector([min(p[k] for p in pts) for k in range(3)])
        hi = Vector([max(p[k] for p in pts) for k in range(3)])
        comps.append([lo, hi, set(idx)])
    bm.free()
    merged = True
    while merged:
        merged = False
        for i in range(len(comps)):
            for j in range(i + 1, len(comps)):
                a, b = comps[i], comps[j]
                if all(a[0][k] <= b[1][k] + tol and b[0][k] <= a[1][k] + tol for k in range(3)):
                    a[0] = Vector([min(a[0][k], b[0][k]) for k in range(3)])
                    a[1] = Vector([max(a[1][k], b[1][k]) for k in range(3)])
                    a[2] |= b[2]
                    comps.pop(j)
                    merged = True
                    break
            if merged:
                break
    return comps


def head_direction(mesh_verts, idx, axis, centre):
    """+axis or -axis: the end of the screw with the wider cross-section (the head)."""
    ts = [(mesh_verts[i] - centre).dot(axis) for i in idx]
    lo, hi = min(ts), max(ts)
    span = hi - lo

    def radius(sel):
        r = 0.0
        for i, t in zip(idx, ts):
            if sel(t):
                d = mesh_verts[i] - centre
                r = max(r, (d - axis * d.dot(axis)).length)
        return r

    r_lo = radius(lambda t: t < lo + 0.2 * span)
    r_hi = radius(lambda t: t > hi - 0.2 * span)
    return axis.copy() if r_hi >= r_lo else -axis


def split_screws(obj, name_of, axis_of):
    """Replaces obj by one object per screw. name_of(centre_gl) -> name; axis_of(name) -> Blender axis
    index (0, 1, 2) of the screw's shaft. Each new object has its origin on the screw's centre, so it
    can turn about its own axis. Returns {name: (object, out_vector_blender)}."""
    comps = clusters_of(obj)
    verts = [v.co.copy() for v in obj.data.vertices]
    made = {}
    for lo, hi, idx in comps:
        centre = (lo + hi) / 2
        name = name_of(GL(centre))
        assert name not in made, "two screws named %s" % name
        k = axis_of(name)
        axis = Vector((1 if k == 0 else 0, 1 if k == 1 else 0, 1 if k == 2 else 0))
        out = head_direction(verts, idx, axis, centre)
        # The turning axis goes through the middle of the head (round); the box of the whole screw
        # is off-centre by the thread, which would make the screw wobble as it turns.
        ts = {i: (verts[i] - centre).dot(out) for i in idx}
        top = max(ts.values())
        span = top - min(ts.values())
        head = [verts[i] for i in idx if ts[i] > top - 0.25 * span]
        for j in range(3):
            if j != k:
                centre[j] = (min(p[j] for p in head) + max(p[j] for p in head)) / 2
        mesh = obj.data.copy()
        mesh.name = name
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in idx], context="VERTS")
        bm.to_mesh(mesh)
        bm.free()
        mesh.transform(Matrix.Translation(-centre))
        new = bpy.data.objects.new(name, mesh)
        for c in obj.users_collection:
            c.objects.link(new)
        new.parent = obj.parent
        new.matrix_parent_inverse = obj.matrix_parent_inverse.copy()
        new.location = obj.location + centre
        new["screw_axis"] = k
        new["screw_out"] = list(out)
        made[name] = (new, out, (hi - lo)[k])
    bpy.data.objects.remove(obj)
    return made


def split_by(obj, name_of):
    """Splits a mesh that the web export merged by material (pieces of different physical parts)
    into objects by name_of(centre of a connected piece, glTF mm) -> new name (or obj's own name
    for the pieces that stay). The pieces keep the object's origin. Returns {name: object}."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    owner = {}
    seen = set()
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, idx = [v], []
        seen.add(v.index)
        while stack:
            x = stack.pop()
            idx.append(x.index)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen:
                    seen.add(y.index)
                    stack.append(y)
        pts = [obj.matrix_world @ bm.verts[i].co for i in idx]
        lo = Vector([min(p[k] for p in pts) for k in range(3)])
        hi = Vector([max(p[k] for p in pts) for k in range(3)])
        name = name_of(GL((lo + hi) / 2))
        for i in idx:
            owner[i] = name
    bm.free()
    base = re.sub(r"\.\d{3}$", "", obj.name)
    made = {}
    for name in sorted(set(owner.values())):
        if name == base:
            target = obj
        else:
            target = bpy.data.objects.new(name, obj.data.copy())
            for c in obj.users_collection:
                c.objects.link(target)
            target.parent = obj.parent
            target.matrix_parent_inverse = obj.matrix_parent_inverse.copy()
            target.matrix_basis = obj.matrix_basis.copy()
        made[name] = target
    # delete from each object the pieces that belong to another
    for name, target in made.items():
        bm = bmesh.new()
        bm.from_mesh(target.data)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if owner[v.index] != name], context="VERTS")
        bm.to_mesh(target.data)
        bm.free()
    return made


# ---------------------------------------------------------------------------------------------
# animation: paths of offsets (glTF mm) and turns, keyed with eased (Bezier, auto clamped) keys


class Path:
    """Waypoints (time in explode units, offset in glTF mm, turns). Starts at rest at t = 0."""

    def __init__(self):
        self.keys = [(0.0, (0.0, 0.0, 0.0), 0.0)]

    @property
    def last(self):
        return self.keys[-1]

    def hold(self, t):
        _, off, turns = self.last
        return self._add(t, off, turns)

    def to(self, t, dx=0.0, dy=0.0, dz=0.0, turns=0.0):
        """Move BY (dx, dy, dz) and turn BY `turns` between the last key and t."""
        _, off, tr = self.last
        return self._add(t, (off[0] + dx, off[1] + dy, off[2] + dz), tr + turns)

    def back_home(self, t, turns=0.0):
        _, _, tr = self.last
        return self._add(t, (0.0, 0.0, 0.0), tr + turns)

    def _add(self, t, off, turns):
        assert t >= self.last[0] - 1e-9, "keys must go forward in time"
        if abs(t - self.last[0]) < 1e-9:
            self.keys[-1] = (t, off, turns)
        else:
            self.keys.append((t, off, turns))
        return self

    def at(self, t):
        """Offset and turns at t (eased between keys like the Bezier keys, exact at keys)."""
        if t <= self.keys[0][0]:
            return self.keys[0][1], self.keys[0][2]
        for (t0, o0, r0), (t1, o1, r1) in zip(self.keys, self.keys[1:]):
            if t <= t1:
                u = (t - t0) / (t1 - t0)
                u = u * u * (3 - 2 * u)
                return tuple(a + (b - a) * u for a, b in zip(o0, o1)), r0 + (r1 - r0) * u
        return self.keys[-1][1], self.keys[-1][2]

    def times(self):
        return [k[0] for k in self.keys]


def follow(own, part):
    """A screw that, once out, travels with its part: own keys, then own end + part's keys."""
    out = Path()
    out.keys = list(own.keys)
    end_t, end_off, end_turns = own.last
    for t in part.times():
        if t <= end_t + 1e-9:
            continue
        p_off, _ = part.at(t)
        p_end, _ = part.at(end_t)
        out._add(t, tuple(e + (p - q) for e, p, q in zip(end_off, p_off, p_end)), end_turns)
    return out


def key_path(obj, path, end_frame, spin_axis=None, spin_sign=1.0):
    rest_loc = obj.location.copy()
    rest_rot = obj.rotation_euler.copy()
    frames = []
    for t, off, turns in path.keys + [(end_frame / FPS, path.last[1], path.last[2])]:
        f = round(t * FPS)
        if frames and frames[-1] == f:
            continue
        frames.append(f)
        obj.location = rest_loc + B(*off)
        obj.keyframe_insert("location", frame=f)
        if spin_axis is not None:
            rot = rest_rot.copy()
            rot[spin_axis] += spin_sign * turns * 2 * math.pi
            obj.rotation_euler = rot
            obj.keyframe_insert("rotation_euler", frame=f)
    obj.location = rest_loc
    obj.rotation_euler = rest_rot


def key_screw(screw, path, end_frame):
    obj, out, _ = screw
    k = obj["screw_axis"]
    # Loosening a right-hand thread turns the screw counter-clockwise seen from its head, i.e.
    # positively about the vector pointing out of the hole.
    sign = 1.0 if out[k] > 0 else -1.0
    turns = any(abs(key[2]) > 1e-9 for key in path.keys)
    key_path(obj, path, end_frame, spin_axis=k if turns else None, spin_sign=sign)


def gl_dir(v):
    """Blender direction -> the same direction in glTF axes (no change of scale)."""
    return (v.x, v.z, -v.y)


def unscrew(screw, t0, t1, turns, extra_mm=3.0):
    """Turns the screw out of its hole along its own axis: shaft length + a little."""
    _, out, length = screw
    return unscrew_by(screw, t0, t1, turns, length * 1000.0 + extra_mm)


def unscrew_by(screw, t0, t1, turns, mm):
    _, out, _ = screw
    return Path().hold(t0).to(t1, *[c * mm for c in gl_dir(out)], turns=turns)


# ---------------------------------------------------------------------------------------------
# the receiver


def rx_screw_name(c):
    x, y, z = c
    side = "l" if x < 0 else "r"
    if y < 3.5:
        return "foot_screw_%s%s" % ("f" if z > 0 else "r", side)
    if y < 6 and z < -10:
        return "rear_cover_screw_" + side
    if y < 6:
        return "front_panel_screw_" + side
    if 30 < y < 140 and abs(x) > 24 and z > 5:
        return "ledboard_screw_%s_%s" % ("low" if y < 80 else "high", side)
    if 90 < y < 102 and z > -5:
        return "partition_screw_" + ("c" if abs(x) < 5 else side)
    if 90 < y < 102:
        return "cell_bar_screw_" + side
    if 155 < y < 162:
        return "controls_screw_" + ("l" if x < 15 else "r")
    if y > 162 and abs(x) > 25:
        return "handle_axle_screw_" + side
    raise ValueError("unknown screw at %s" % (c,))


def rx_axis(name):
    if name.startswith("ledboard") or name.startswith("light_"):
        return 1  # glTF z = Blender y
    if name.startswith("handle"):
        return 0
    return 2  # vertical


def light_screw_name(prefix):
    def name(c):
        x, y, _ = c
        middle = 117.5 if "red" in prefix else 51.5  # the centre of the light (y, mm)
        return "%s_screw_%s_%s" % (prefix, "low" if y < middle else "high", "l" if x < 0 else "r")

    return name


def build_rx(scene):
    coll, root = append_all(os.path.join(WEB, "rlgl_rx.blend"), scene)
    screws = split_screws(child(root, "screws"), rx_screw_name, rx_axis)
    for colour in ("red", "green"):
        screws.update(
            split_screws(child(root, "light_%s_screws" % colour), light_screw_name("light_" + colour), rx_axis)
        )

    # --- 0 -> 1: each light comes apart forward, outermost part first -------------------------
    # The visor is held by four M2.5 screws that clamp the stack (visor, lens, flange, reflector)
    # to the front panel: screws out, then the parts slide forward along the optical axis. The gaps
    # are wide enough that, seen from the side at about 60 degrees, every part shows its face.
    stack = [  # name, start, end, travel (mm, +z)
        ("visor", 0.22, 0.52, 78.0),
        ("lens", 0.36, 0.66, 62.0),
        ("flange", 0.50, 0.80, 48.0),
        ("reflector", 0.64, 0.94, 34.0),
    ]
    out_and_back = {}
    for colour in ("red", "green"):
        for part, t0, t1, mm in stack:
            p = Path().hold(t0).to(t1, dz=mm).hold(1.0)
            out_and_back["%s_%s" % (part, colour)] = p
        for name, sc in screws.items():
            if name.startswith("light_%s_" % colour):
                p = unscrew_by(sc, 0.0, 0.22, 3.0, 12.0).to(0.40, dz=96.0).hold(1.0)
                out_and_back[name] = p

    # --- 1 -> 2: the optics go back in, the rear is opened ------------------------------------
    for name, p in out_and_back.items():
        if "screw" in name:
            p.hold(1.10).back_home(1.28, turns=-3.0)
        else:
            p.back_home(1.20)

    # Rear cover: two M3 from below, then it slides down its rails (the real travel is the whole
    # height of the tower; shown shortened), then it is taken back and set aside.
    cover = Path().hold(1.30).to(1.34, dy=-8.0).to(1.44, dz=-62.0).to(1.54, dx=-118.0, dy=8.0)
    # Partition with the cell bar: five M3, then 1.6 mm to the right (the fork lets go of the
    # charger board), then straight back and up out of the way.
    shelf = Path().hold(1.48).to(1.51, dx=1.6).to(1.62, dz=-66.0).to(1.70, dx=200.0, dy=70.0)
    # Charger board: it sits upright in a groove of the body; once the partition is gone it slides
    # down out of the groove (checked: free after 10 mm), then back and aside.
    charger = Path().hold(1.64).to(1.68, dy=-12.0).to(1.74, dz=-40.0).to(1.80, dx=-50.0, dy=-24.0)
    # Front panel: it slides out of the body DOWN its rails (guide, step 7). Shown the other way
    # round, which is the same movement between the two: the panel (with the lights, the LED board
    # and the front feet) stays on the table and the body is lifted off it by the handle, with
    # everything mounted in it. 135 mm frees the LED board completely (its top is at 130.5 mm).
    lift = Path().hold(1.84).to(1.98, dy=135.0)

    paths = dict(out_and_back)
    paths["rear_cover"] = cover
    paths["partition"] = shelf
    paths["cell_bar"] = shelf
    paths["charger"] = charger
    for name in ("body", "handle", "controls", "batteries", "board", "buzzer", "wiring", "foot_rl", "foot_rr"):
        paths[name] = lift
    for name in ("foot_screw_rl", "foot_screw_rr", "handle_axle_screw_l", "handle_axle_screw_r", "controls_screw_l", "controls_screw_r"):
        paths[name] = lift
    # the two M3 that hold the front panel come out downwards first, then lie in front of it
    for side in ("l", "r"):
        sc = screws["front_panel_screw_" + side]
        paths["front_panel_screw_" + side] = unscrew(sc, 1.74, 1.80, 2.5).to(1.86, dz=40.0).to(1.90, dy=sc[2] * 1000 + 3.0)
    for side in ("l", "r"):
        paths["rear_cover_screw_" + side] = follow(unscrew(screws["rear_cover_screw_" + side], 1.20, 1.30, 3.0), cover)
    # The three partition screws (heads up, threads in the bulkhead below) only need to leave the
    # bulkhead (~5.7 mm of thread) and then ride along in the partition's holes: the middle one sits
    # under the RX board and would touch it after 8 mm.
    for name in ("partition_screw_l", "partition_screw_c", "partition_screw_r"):
        paths[name] = follow(unscrew_by(screws[name], 1.34, 1.48, 2.5, 6.5), shelf)
    for name in ("cell_bar_screw_l", "cell_bar_screw_r"):
        paths[name] = follow(unscrew(screws[name], 1.34, 1.48, 3.5), shelf)

    for name, path in paths.items():
        if name in screws:
            key_screw(screws[name], path, RX_END)
        else:
            key_path(child(root, name), path, RX_END)
    return coll, root, paths


# ---------------------------------------------------------------------------------------------
# the transmitter

# the 18650 cell (with its end caps, split off charger_pcb below)
TX_CELL = ["battery_ring", "battery_steel", "battery_tabs", "battery_wrap", "battery_caps"]
# the IP5306 charge module behind the board, with its own USB-C socket
TX_MODULE = [
    "charger_ic", "charger_pcb", "charger_smd_ceramic", "charger_smd_tin",
    "charger_usbc_shell", "charger_usbc_plastic", "charger_usbc_contacts",
    "power_232326", "power_57ad71", "power_b0a998", "power_dbbc7e", "power_e4e3cf",
]


def build_tx(scene):
    coll, root = append_all(os.path.join(WEB, "rlgl_tx.blend"), scene)
    screws = split_screws(child(root, "screws"), lambda c: "lid_screw_" + ("l" if c[0] < 0 else "r"), lambda n: 2)
    # The web export merged by material: the module's PCB with the two end caps of the cell, and the
    # module's USB-C socket with the panel socket glued into the rear wall. Separate them.
    split_by(child(root, "charger_pcb"), lambda c: "battery_caps" if c[0] < -2.5 else "charger_pcb")
    for n in ("charger_usbc_shell", "charger_usbc_plastic", "charger_usbc_contacts"):
        split_by(child(root, n), lambda c, n=n: n if c[2] > 0 else n.replace("charger_", "panel_"))

    # The antenna turns off its RP-SMA thread (about 2 turns of the 1/4"-36 nut length shown as 4),
    # goes up, then is set down beside the node on the left.
    antenna_obj = child(root, "antenna")
    # origin on the antenna's axis so it turns about itself
    lo = Vector([min((v.co[k] for v in antenna_obj.data.vertices)) for k in range(3)])
    hi = Vector([max((v.co[k] for v in antenna_obj.data.vertices)) for k in range(3)])
    pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    antenna_obj.data.transform(Matrix.Translation(-pivot))
    antenna_obj.location += pivot
    antenna = Path().to(0.16, dy=9.0, turns=4.0).to(0.26, dx=-104.0).to(0.34, dy=-104.0)

    # Everything else leaves through the top, the way the print guide puts it in (steps 3-5):
    # Lid: two M3 x 12 out of the inserts (once the antenna is away), then the lid goes up with the
    # RP-SMA socket and the pigtail that is plugged into the board, and back, out of the way.
    lid = Path().hold(0.40).to(0.50, dy=66.0).to(0.58, dz=-52.0)
    # Board: up out of its slots (edges in the ribs, corners on the stops), then down to the right.
    board = Path().hold(0.56).to(0.66, dy=94.0).to(0.72, dx=58.0).to(0.78, dy=-58.0)
    # Charge module (behind the board): up, then to the right of the board.
    module = Path().hold(0.72).to(0.82, dy=96.0).to(0.88, dx=88.0).to(0.93, dy=-50.0)
    # Cell (left compartment): up, then it stands on the left, between the node and the antenna.
    cell = Path().hold(0.84).to(0.93, dy=96.0).to(0.97, dx=-60.0).to(1.0, dy=-100.0)

    paths = {"antenna": antenna, "lid": lid, "sma_connector": lid, "pigtail": lid, "board": board}
    for name in TX_MODULE:
        paths[name] = module
    for name in TX_CELL:
        paths[name] = cell
    for side in ("l", "r"):
        paths["lid_screw_" + side] = follow(unscrew(screws["lid_screw_" + side], 0.26, 0.40, 3.0, extra_mm=6.0), lid)

    for name, path in paths.items():
        if name in screws:
            key_screw(screws[name], path, TX_END)
        elif name == "antenna":
            key_path(antenna_obj, path, TX_END, spin_axis=2, spin_sign=1.0)
        else:
            key_path(child(root, name), path, TX_END)
    return coll, root, paths


# ---------------------------------------------------------------------------------------------
# the story scene: both devices as instances, a camera per chapter


def read_cameras():
    with open(CAMERAS_JSON, encoding="utf-8") as f:
        return json.load(f)


def add_camera(scene, name, pose):
    cam_data = bpy.data.cameras.new(name)
    cam_data.sensor_fit = "VERTICAL"
    cam_data.angle_y = math.radians(30.0)  # the page's camera: fov 30 (vertical)
    cam_data.clip_start = 0.02
    cam_data.clip_end = 6.0
    # the page moves the picture to the right of the text on a wide screen (Framing in ProductScene)
    cam_data.shift_x = -0.17
    cam = bpy.data.objects.new(name, cam_data)
    look = bpy.data.objects.new(name + "_look", None)
    look.empty_display_type = "SPHERE"
    look.empty_display_size = 0.006
    for o in (cam, look):
        scene.collection.objects.link(o)
    cam.location = B(*[v * 1000 for v in pose["camera"]])
    look.location = B(*[v * 1000 for v in pose["look"]])
    con = cam.constraints.new("TRACK_TO")
    con.target = look
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    return cam


def build_story(rx_coll, tx_coll):
    story = bpy.data.scenes.new("STORY")
    story.render.fps = FPS
    story.frame_start, story.frame_end = 0, RX_END
    story.render.resolution_x, story.render.resolution_y = 1600, 900
    for name, coll, x in (("RX_on_page", rx_coll, 0.0), ("TX_on_page", tx_coll, NODE_X)):
        inst = bpy.data.objects.new(name, None)
        inst.instance_type = "COLLECTION"
        inst.instance_collection = coll
        inst.location = (x, 0, 0)
        story.collection.objects.link(inst)
    cams = read_cameras()
    first = None
    for i, (chapter, pose) in enumerate(cams.items()):
        cam = add_camera(story, "cam_%d_%s" % (i, chapter), pose)
        first = first or cam
        if "sweep" in pose:
            add_camera(story, "cam_%d_%s_sweep" % (i, chapter), pose["sweep"])
    story.camera = first
    return story


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rx_scene = bpy.context.scene
    rx_scene.name = "RX"
    tx_scene = bpy.data.scenes.new("TX")
    for sc, end in ((rx_scene, RX_END), (tx_scene, TX_END)):
        sc.render.fps = FPS
        sc.render.fps_base = 1.0
        sc.frame_start, sc.frame_end = 0, end
        sc.unit_settings.length_unit = "MILLIMETERS"
    rx_coll, _, rx_paths = build_rx(rx_scene)
    tx_coll, _, tx_paths = build_tx(tx_scene)
    build_story(rx_coll, tx_coll)
    rx_scene.timeline_markers.new("assembled", frame=0)
    rx_scene.timeline_markers.new("optics out (chapter shell)", frame=100)
    rx_scene.timeline_markers.new("rear open (chapter inside)", frame=200)
    tx_scene.timeline_markers.new("assembled", frame=0)
    tx_scene.timeline_markers.new("taken apart (chapter node)", frame=100)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)
    print("EXPLODE saved", OUT_BLEND, "rx parts", len(rx_paths), "tx parts", len(tx_paths))


main()
