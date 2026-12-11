"""RLGL Tower: shared helpers for the live (Blender MCP) build.

Units: 1 BU = 1 mm. World: x across, y depth (rear +27, front -27), z up.
Depth d (0 = rear face, 54 = front face) -> y = 27 - d.  Body bottom z = Z0.
All booleans are evaluated through depsgraph (no bpy.ops needed), so the helpers work from the MCP timer context.
"""
import bpy, bmesh, math, os, glob
from mathutils import Vector, Matrix

ROOT = r'E:\Kolledge\red-green-light\design\blender'
GLB = os.path.join(ROOT, 'glb')
KIT = os.path.expanduser('~/blenderkit_data/materials')

W, D, H = 78.0, 54.0, 165.0
Z0 = 1.5
ZT = Z0 + H
WALL = 5.0
R_OUT = 11.0
Y_FRONT, Y_REAR = -27.0, 27.0
Y_BODY_REAR = 24.0                       # body shell ends 3 mm short of the rear plane, the 3 mm cover fills it
LENS_Z = (Z0 + 116.0, Z0 + 50.0)         # red, green  (66 mm apart: more room between the two lights)
LENS_D, RIM_D = 32.0, 40.0
PIN_X_ABS, PIN_DEPTH, PIN_Z = 32.0, 10.0, ZT - 2.9
GROOVE_W = 6.2


def Y(d):
    return Y_REAR - d


def ctx():
    return bpy.context


# ---------------------------------------------------------------- scene helpers
def coll():
    return bpy.context.scene.collection


def link(ob, parent=None):
    if ob.name not in coll().objects:
        coll().objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def remove(ob):
    if ob is None:
        return
    me = ob.data if ob.type == 'MESH' else None
    bpy.data.objects.remove(ob, do_unlink=True)
    if me is not None and me.users == 0 and not me.use_fake_user:
        bpy.data.meshes.remove(me)


def mesh_from(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)


def bake(ob):
    """Apply every modifier of `ob` into its mesh."""
    if not ob.modifiers:
        return ob
    me = mesh_from(ob)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return ob


def sharpen(ob, angle=35.0):
    """Smooth shading with sharp edges above `angle` (what auto-smooth used to do)."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(angle)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            try:
                e.smooth = e.calc_face_angle() <= lim
            except Exception:
                pass
        else:
            e.smooth = False
    bm.to_mesh(me)
    bm.free()
    return ob


def poly_ngon(r, n, rot=0.0):
    return [(r * math.cos(rot + 2 * math.pi * i / n), r * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]


def rrect(w, d, r, seg=14, cx=0.0, cy=0.0):
    ix, iy = w / 2 - r, d / 2 - r
    pts = []
    for (ax, ay, a0) in ((ix, iy, 0), (-ix, iy, 90), (-ix, -iy, 180), (ix, -iy, 270)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90.0 * i / seg)
            pts.append((cx + ax + r * math.cos(a), cy + ay + r * math.sin(a)))
    return pts


def prism(name, pts, z0, z1):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z0)) for x, y in pts]
    f = bm.faces.new(vs)
    res = bmesh.ops.extrude_face_region(bm, geom=[f])
    top = [e for e in res['geom'] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, z1 - z0), verts=top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return link(bpy.data.objects.new(name, me))


def box(name, sx, sy, sz, loc, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = rot
    return link(ob)


def cyl(name, r, h, loc, axis='Z', seg=48, r2=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=(r if r2 is None else r2), depth=h)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = {'Z': (0, 0, 0), 'X': (0, math.pi / 2, 0), 'Y': (math.pi / 2, 0, 0)}[axis]
    return link(ob)


def bevel(ob, w, seg=3, angle=40.0):
    m = ob.modifiers.new('bevel', 'BEVEL')
    m.width = w
    m.segments = seg
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    return m


def rbox(name, sx, sy, sz, loc, r, seg=4):
    ob = box(name, sx, sy, sz, loc)
    bevel(ob, r, seg, 30.0)
    return bake(ob)


def _bool(ob, other, op, keep=False, self_=False):
    m = ob.modifiers.new('b', 'BOOLEAN')
    m.operation = op
    m.solver = 'EXACT'
    m.use_self = self_
    m.object = other
    bake(ob)
    if not keep:
        remove(other)
    return ob


def cut(ob, cutter, keep=False, self_=False):
    return _bool(ob, cutter, 'DIFFERENCE', keep, self_)


def add(ob, other, keep=False, self_=False):
    return _bool(ob, other, 'UNION', keep, self_)


def join(name, objs):
    """Merge several objects into one mesh in world space (sources are deleted)."""
    bpy.context.view_layer.update()          # new objects have a stale matrix_world until the depsgraph is updated
    bm = bmesh.new()
    for o in objs:
        me = o.data.copy()
        me.transform(o.matrix_world)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for o in objs:
        remove(o)
    return link(bpy.data.objects.new(name, me))


def cut_all(ob, cutters):
    """Subtract many cutters with a single boolean (they may overlap each other)."""
    if not cutters:
        return ob
    j = join('cutters', cutters)
    return cut(ob, j, self_=True)


def add_all(ob, parts):
    if not parts:
        return ob
    j = join('parts', parts)
    return add(ob, j, self_=True)


def nonmanifold(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    n = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return n


def inter(ob, other, keep=False):
    return _bool(ob, other, 'INTERSECT', keep)


# ---------------------------------------------------------------- 2D path strips (groove / handle share the path)
def strip(path, hw):
    """Closed polygon of the band of half-width hw around a polyline."""
    L, R = [], []
    n = len(path)
    for i, p in enumerate(path):
        a = path[max(i - 1, 0)]
        b = path[min(i + 1, n - 1)]
        t = (b[0] - a[0], b[1] - a[1])
        ln = math.hypot(*t) or 1.0
        t = (t[0] / ln, t[1] / ln)
        nx, ny = -t[1], t[0]
        L.append((p[0] + nx * hw, p[1] + ny * hw))
        R.append((p[0] - nx * hw, p[1] - ny * hw))
    return L + R[::-1]


def u_path(rr=6.0, bar_depth=38.0):
    """Centre line of the U handle in world XY: right leg (x=+32) from the pivot depth 10, corner R6, bar at depth 38, left leg.
    The groove and the handle are generated from THIS path, so they match."""
    x = PIN_X_ABS
    pts = [(x, Y(PIN_DEPTH)), (x, Y(bar_depth - rr))]
    cx, cy = x - rr, Y(bar_depth - rr)
    for i in range(1, 9):
        a = math.pi / 2 * i / 8
        pts.append((cx + rr * math.cos(a), cy - rr * math.sin(a)))
    for i in range(8, 0, -1):
        a = math.pi / 2 * i / 8
        pts.append((-(cx + rr * math.cos(a)), cy - rr * math.sin(a)))
    pts += [(-x, Y(bar_depth - rr)), (-x, Y(PIN_DEPTH))]
    out = [pts[0]]
    for q in pts[1:]:
        if math.hypot(q[0] - out[-1][0], q[1] - out[-1][1]) > 1e-6:
            out.append(q)
    return out


# ---------------------------------------------------------------- lathe (surfaces of revolution about local Z)
def lathe(name, profile, seg=96):
    """profile: list of (r, z); closed polygon. Revolved about the local Z axis."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    vs = [bm.verts.new((r, 0.0, z)) for r, z in profile]
    es = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 0, 1), angle=2 * math.pi, steps=seg, use_merge=False, use_duplicate=False)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return link(bpy.data.objects.new(name, me))


# ---------------------------------------------------------------- materials
def pbr(name, color, rough=0.5, metal=0.0, bump=None, emit=None, emit_k=0.0, trans=0.0, ior=1.45, coat=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    for k, v in (('Transmission Weight', trans), ('IOR', ior), ('Coat Weight', coat), ('Coat Roughness', 0.05 if coat else 0.0)):
        if k in b.inputs:
            b.inputs[k].default_value = v
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = emit_k
    if bump:
        n = nt.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = bump[0]
        n.inputs['Detail'].default_value = 8
        bp = nt.nodes.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump[1]
        bp.inputs['Distance'].default_value = 0.05
        nt.links.new(n.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    m.diffuse_color = (*color, 1)
    return m


def kit_metal(index, fallback):
    dirs = sorted(glob.glob(os.path.join(KIT, 'metal_*')))
    name = 'BK_metal_%d' % index
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    try:
        f = glob.glob(os.path.join(dirs[index], '*.blend'))[0]
        before = set(bpy.data.materials.keys())
        with bpy.data.libraries.load(f, link=False) as (src, dst):
            dst.materials = [n for n in src.materials if n == 'Metal']
        new = [m for m in bpy.data.materials if m.name not in before]
        if new:
            new[0].name = name
            return new[0]
    except Exception as e:
        print('BLENDERKIT fail', index, e)
    return fallback


def materials():
    M = {}
    M['graphite'] = pbr('graphite', (0.020, 0.021, 0.024), 0.46, bump=(420, 0.18))
    M['graphite_lid'] = pbr('graphite_lid', (0.036, 0.037, 0.042), 0.42, bump=(420, 0.14))
    M['hood'] = pbr('hood_black', (0.006, 0.006, 0.007), 0.55, bump=(300, 0.10))
    M['amber'] = pbr('amber_anodized', (0.80, 0.30, 0.012), 0.30, 1.0)
    M['handle'] = pbr('handle_black_anodized', (0.010, 0.010, 0.012), 0.28, 1.0)
    M['rubber'] = pbr('rubber', (0.010, 0.010, 0.011), 0.85, bump=(900, 0.3))
    M['dark'] = pbr('dark', (0.003, 0.003, 0.004), 0.65)
    M['steel'] = kit_metal(0, pbr('steel_fallback', (0.55, 0.56, 0.58), 0.35, 1.0))
    M['steel2'] = kit_metal(1, M['steel'])
    M['chrome'] = pbr('chrome_reflector', (0.92, 0.92, 0.93), 0.04, 1.0)
    M['pcb'] = pbr('pcb_black', (0.010, 0.011, 0.012), 0.5)
    M['pcb_green'] = pbr('pcb_green', (0.01, 0.12, 0.05), 0.5)
    M['pcb_blue'] = pbr('pcb_blue', (0.02, 0.10, 0.30), 0.45)
    M['cell'] = pbr('cell_wrap', (0.03, 0.12, 0.45), 0.4)
    M['holder'] = pbr('holder', (0.05, 0.05, 0.055), 0.6)
    M['label'] = pbr('label_paint', (0.55, 0.56, 0.58), 0.5)
    M['lens_red'] = pbr('lens_red', (0.85, 0.02, 0.01), 0.10, emit=(1.0, 0.03, 0.02), emit_k=1.4, trans=0.55, coat=1.0)
    M['lens_green'] = pbr('lens_green', (0.03, 0.70, 0.08), 0.10, emit=(0.05, 1.0, 0.12), emit_k=1.4, trans=0.55, coat=1.0)
    M['led_amber'] = pbr('led_amber', (0.9, 0.5, 0.0), 0.3, emit=(1.0, 0.45, 0.0), emit_k=3.0)
    M['led_green'] = pbr('led_green', (0.05, 0.8, 0.12), 0.3, emit=(0.05, 1.0, 0.12), emit_k=3.0)
    M['pipe'] = pbr('light_pipe', (0.9, 0.9, 0.9), 0.15, trans=0.8)
    return M


def give(ob, mat, smooth=False):
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    if smooth:
        sharpen(ob)
    return ob


# ---------------------------------------------------------------- real STEP models (glb converted with cascadio)
M_STD = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))
_CACHE = {}


def _load(name):
    if name in _CACHE:
        return _CACHE[name]
    path = os.path.join(GLB, name + '.glb')
    if not os.path.exists(path):
        _CACHE[name] = None
        return None
    before = set(bpy.data.objects.keys())
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o.name not in before]
    bpy.context.view_layer.update()
    items = [(o.data, o.matrix_world.copy(), o.name) for o in new if o.type == 'MESH']
    for me_, _, _ in items:
        me_.use_fake_user = True
    mn = Vector((1e9,) * 3)
    mx = Vector((-1e9,) * 3)
    for me, mw, _ in items:
        for v in me.vertices:
            w = mw @ v.co
            mn = Vector(map(min, mn, w))
            mx = Vector(map(max, mx, w))
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    _CACHE[name] = (items, mn, mx)
    return _CACHE[name]


def place(name, parent, pos, R=None, std=True, anchor=None, label=None):
    """Instance of a converted model. p_parent = pos + R*(S*p - anchor); S = STEP frame (or the glb frame if std=False)."""
    c = _load(name)
    if c is None:
        print('MISSING glb', name)
        return None
    items, mn, mx = c
    R = R if R is not None else Matrix.Identity(3)
    Mx = M_STD if std else Matrix.Identity(3)
    cm = (mn + mx) / 2
    if anchor == 'bbox':
        a = Mx @ cm
    elif anchor == 'bbox_xy':
        a = Mx @ cm
        a.z = 0.0
    elif anchor == 'yd':
        a = Vector((mx.x, cm.y, 0.0))
    else:
        a = Vector((0, 0, 0))
    A = R @ Mx
    t = Vector(pos) - R @ a
    root = bpy.data.objects.new(label or ('P_' + name), None)
    link(root, parent)
    m4 = A.to_4x4()
    m4.translation = t
    root.matrix_basis = m4
    for me, mw, nm in items:
        o = bpy.data.objects.new(nm, me)
        link(o, root)
        o.matrix_basis = mw
        o.matrix_parent_inverse = Matrix.Identity(4)
    return root


def Rz(deg):
    a = math.radians(deg)
    return Matrix(((math.cos(a), -math.sin(a), 0), (math.sin(a), math.cos(a), 0), (0, 0, 1)))


def Rx(deg):
    a = math.radians(deg)
    return Matrix(((1, 0, 0), (0, math.cos(a), -math.sin(a)), (0, math.sin(a), math.cos(a))))


def frame(name, origin, R3, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = 'ARROWS'
    e.empty_display_size = 5.0
    m4 = R3.to_4x4()
    m4.translation = Vector(origin)
    link(e, parent)
    e.matrix_world = m4
    return e


def world_bbox(ob, include_children=True):
    """World-space bbox (min, max) of an object and its mesh children."""
    pts = []

    def walk(o):
        if o.type == 'MESH':
            for c in o.bound_box:
                pts.append(o.matrix_world @ Vector(c))
        if include_children:
            for ch in o.children:
                walk(ch)
    walk(ob)
    if not pts:
        return None
    mn = Vector((min(p[i] for p in pts) for i in range(3)))
    mx = Vector((max(p[i] for p in pts) for i in range(3)))
    return mn, mx


def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)
    for cu in list(bpy.data.curves):
        if cu.users == 0:
            bpy.data.curves.remove(cu)
    _CACHE.clear()


def view(loc=(0, 0, 85), rot_deg=(75, 0, 35), dist=420, shading='SOLID'):
    """Position the 3D viewport (for MCP screenshots)."""
    for a in bpy.context.screen.areas:
        if a.type == 'VIEW_3D':
            sp = a.spaces.active
            r3 = sp.region_3d
            r3.view_perspective = 'PERSP'
            r3.view_location = Vector(loc)
            r3.view_distance = dist
            r3.view_rotation = (Matrix.Rotation(math.radians(rot_deg[2]), 4, 'Z') @ Matrix.Rotation(math.radians(rot_deg[0]), 4, 'X')).to_quaternion()
            sp.shading.type = shading
            sp.clip_end = 20000
            sp.clip_start = 1.0
            return True
    return False
