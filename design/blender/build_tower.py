"""RLGL Tower enclosure, built from design/model (reference v2, solution A).

Run:  blender -b --factory-startup --python build_tower.py -- <out_dir> [views...]
Units: 1 Blender unit = 1 mm (scene unit scale 0.001).
Frame: x across, y depth (rear +27, front -27), z up. Body bottom at z = FEET (1.5).
Depth d (as in the drawings, 0 = rear face, 54 = front face) maps to y = 27 - d.
"""
import bpy, bmesh, math, os, sys, glob
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = argv[0] if argv else os.path.abspath('.')
VIEWS = argv[1:] or ['hero_up', 'hero_folded']
HOME = os.path.expanduser('~')
KIT = os.path.join(HOME, 'blenderkit_data', 'materials')
GLB = os.environ.get('RLGL_GLB', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'glb'))           # folder with converted STEP models (optional)
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- parameters (mm)
W, D, H = 78.0, 54.0, 165.0
WALL, FLOOR, CEIL = 5.0, 5.0, 5.0
R_OUT = 11.0
FEET = 1.5
Z0 = FEET                       # body bottom
ZT = Z0 + H                     # body top
LENS_Z = (Z0 + 112.0, Z0 + 54.0)  # red, green
LENS_D, RIM_D, HOOD_L, HOOD_T = 32.0, 40.0, 15.0, 1.4
PIN_D, PIN_Z = 10.0, ZT - 2.5   # hinge pins: depth, height
HANDLE_X, HANDLE_ROD, HANDLE_L = 32.0, 5.0, 28.0
GROOVE_W, GROOVE_DEPTH = 6.2, 5.4

ctx = bpy.context


def Y(d):
    return D / 2 - d


# ---------------------------------------------------------------- helpers
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = ctx.scene
    s.unit_settings.system = 'METRIC'
    s.unit_settings.scale_length = 0.001
    s.unit_settings.length_unit = 'MILLIMETERS'


def link(ob, parent=None):
    if ob.name not in ctx.collection.objects:
        ctx.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def sel(ob):
    ctx.view_layer.update()
    for o in list(ctx.scene.objects):
        if o is not None and o.name in ctx.view_layer.objects:
            o.select_set(False)
    ob.select_set(True)
    ctx.view_layer.objects.active = ob


def smooth(ob):
    sel(ob)
    for fn in ('shade_smooth_by_angle', 'shade_auto_smooth'):
        try:
            getattr(bpy.ops.object, fn)(angle=math.radians(35))
            return
        except Exception:
            pass
    for p in ob.data.polygons:
        p.use_smooth = True


def bevel(ob, w, seg=3, angle=40):
    m = ob.modifiers.new('bevel', 'BEVEL')
    m.width = w
    m.segments = seg
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    return m


def apply_all(ob):
    sel(ob)
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def rrect(w, d, r, seg=14, cx=0.0, cy=0.0):
    pts = []
    ix, iy = w / 2 - r, d / 2 - r
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90.0 * i / seg)
            pts.append((cx + sx * ix + r * math.cos(a) - (0 if sx > 0 else 0),
                        cy + sy * iy + r * math.sin(a) - (0 if sy > 0 else 0)))
    # the loop above offsets by sign twice; rebuild properly
    pts = []
    for (cxs, cys, a0) in ((ix, iy, 0), (-ix, iy, 90), (-ix, -iy, 180), (ix, -iy, 270)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90.0 * i / seg)
            pts.append((cx + cxs + r * math.cos(a), cy + cys + r * math.sin(a)))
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


def cyl(name, r, h, loc, axis='Z', seg=64):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=h)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = {'Z': (0, 0, 0), 'X': (0, math.pi / 2, 0), 'Y': (math.pi / 2, 0, 0)}[axis]
    return link(ob)


def diff(ob, cutter, keep=False):
    m = ob.modifiers.new('cut', 'BOOLEAN')
    m.operation = 'DIFFERENCE'
    m.solver = 'EXACT'
    m.object = cutter
    sel(ob)
    bpy.ops.object.modifier_apply(modifier=m.name)
    if not keep:
        bpy.data.objects.remove(cutter, do_unlink=True)


def union(ob, other):
    m = ob.modifiers.new('add', 'BOOLEAN')
    m.operation = 'UNION'
    m.solver = 'EXACT'
    m.object = other
    sel(ob)
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(other, do_unlink=True)


# ---------------------------------------------------------------- materials
def pbr(name, color, rough=0.5, metal=0.0, coat=0.0, bump=None, emit=None, emit_k=0.0, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    for k, v in (('Coat Weight', coat), ('Specular IOR Level', spec)):
        if k in b.inputs:
            b.inputs[k].default_value = v
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = emit_k
    if bump:                                   # (scale, strength) fine plastic grain
        n = nt.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value = bump[0]
        n.inputs['Detail'].default_value = 8
        bp = nt.nodes.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump[1]
        bp.inputs['Distance'].default_value = 0.05
        nt.links.new(n.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m


def kit_metal(index, fallback):
    """Append the 'Metal' material of the BlenderKit cache entry `index` (0..2); fallback if it fails."""
    dirs = sorted(glob.glob(os.path.join(KIT, 'metal_*')))
    try:
        f = glob.glob(os.path.join(dirs[index], '*.blend'))[0]
        before = set(bpy.data.materials.keys())
        with bpy.data.libraries.load(f, link=False) as (src, dst):
            dst.materials = [n for n in src.materials if n == 'Metal']
        new = [m for m in bpy.data.materials if m.name not in before]
        if new:
            new[0].name = 'BK_metal_%d' % index
            print('BLENDERKIT metal', index, os.path.basename(f))
            return new[0]
    except Exception as e:
        print('BLENDERKIT fail', index, e)
    return fallback


def make_materials():
    M = {}
    M['graphite'] = pbr('graphite', (0.020, 0.021, 0.024), 0.46, bump=(420, 0.18), spec=0.45)
    M['graphite_lid'] = pbr('graphite_lid', (0.036, 0.037, 0.042), 0.42, bump=(420, 0.14))
    M['hood'] = pbr('hood_black', (0.006, 0.006, 0.007), 0.55, bump=(300, 0.10))
    M['amber'] = pbr('amber_anodized', (0.80, 0.30, 0.012), 0.30, 1.0)
    M['handle'] = pbr('handle_black_anodized', (0.010, 0.010, 0.012), 0.28, 1.0)
    M['rubber'] = pbr('rubber', (0.010, 0.010, 0.011), 0.85, bump=(900, 0.3))
    M['dark'] = pbr('dark', (0.003, 0.003, 0.004), 0.65)
    M['steel'] = kit_metal(0, pbr('steel_fallback', (0.55, 0.56, 0.58), 0.35, 1.0))
    M['steel2'] = kit_metal(1, M['steel'])
    M['pcb'] = pbr('pcb_black', (0.010, 0.011, 0.012), 0.5)
    M['pcb_green'] = pbr('pcb_green', (0.01, 0.12, 0.05), 0.5)
    M['cell'] = pbr('cell_wrap', (0.03, 0.12, 0.45), 0.4)
    M['holder'] = pbr('holder', (0.05, 0.05, 0.055), 0.6)
    M['led_red'] = pbr('lens_red', (0.85, 0.02, 0.01), 0.22, emit=(1.0, 0.03, 0.02), emit_k=2.2)
    M['led_green'] = pbr('lens_green', (0.03, 0.70, 0.08), 0.22, emit=(0.05, 1.0, 0.12), emit_k=2.2)
    M['led_amber'] = pbr('led_amber', (0.9, 0.5, 0.0), 0.3, emit=(1.0, 0.45, 0.0), emit_k=3.0)
    M['floor'] = pbr('floor', (0.50, 0.51, 0.53), 0.85)
    # fresnel rings on the lens: concentric bump from a radial gradient through a sine wave
    for key in ('led_red', 'led_green'):
        mat = M[key]
        nt = mat.node_tree
        b = nt.nodes['Principled BSDF']
        tc = nt.nodes.new('ShaderNodeTexCoord')
        gr = nt.nodes.new('ShaderNodeTexGradient')
        gr.gradient_type = 'SPHERICAL'
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Location'].default_value = (0.5, 0.5, 0.5)
        mp.inputs['Scale'].default_value = (1.0, 1.0, 1.0)
        nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
        nt.links.new(mp.outputs['Vector'], gr.inputs['Vector'])
        wv = nt.nodes.new('ShaderNodeTexWave')
        wv.wave_type = 'RINGS'
        wv.inputs['Scale'].default_value = 1.6
        wv.inputs['Distortion'].default_value = 0.0
        nt.links.new(tc.outputs['Object'], wv.inputs['Vector'])
        bp = nt.nodes.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = 0.35
        bp.inputs['Distance'].default_value = 0.02
        nt.links.new(wv.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return M


def give(ob, mat, smooth_it=True):
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    if smooth_it:
        smooth(ob)
    return ob


# ---------------------------------------------------------------- enclosure parts
def build_body(M):
    body = prism('BODY', rrect(W, D, R_OUT), Z0, ZT)
    bevel(body, 1.6, 3, 25)
    apply_all(body)
    cav = prism('cav', rrect(W - 2 * WALL, D - 2 * WALL, 6.0), Z0 + FLOOR, ZT - CEIL)
    diff(body, cav)
    # rear window for the service cover (cover sits flush, 4 screws)
    win = box('win', 62.0, WALL + 2, 144.0, (0, D / 2 - WALL / 2 + 0.5, Z0 + 12 + 72))
    diff(body, win)
    # lens holes and bezel recess
    for z in LENS_Z:
        hole = cyl('hole', LENS_D / 2, WALL + 4, (0, -D / 2 + WALL / 2, z), 'Y')
        diff(body, hole)
        rec = cyl('rec', RIM_D / 2, 1.2, (0, -D / 2 + 0.4, z), 'Y')
        diff(body, rec)
    # amber accent groove on the front, sides and rear at 17 mm
    for sx, sy, loc in ((60.0, 0.9, (0, -D / 2 + 0.3, Z0 + 17.0)),):
        g = box('g', sx + 18, sy, 1.2, loc)
        diff(body, g)
    # top: handle groove U (width 6.2, depth 5.4) + speaker ring groove + panel openings
    for sx in (-HANDLE_X, HANDLE_X):
        leg = box('leg', GROOVE_W, 31.0, GROOVE_DEPTH + 1, (sx, Y(10) - 15.5 + 3.1, ZT - GROOVE_DEPTH / 2 + 0.5))
        diff(body, leg)
    bar = box('bar', 2 * HANDLE_X + GROOVE_W, GROOVE_W, GROOVE_DEPTH + 1, (0, Y(38), ZT - GROOVE_DEPTH / 2 + 0.5))
    diff(body, bar)
    # inner ribs under the groove legs (groove is 0.4 deeper than the ceiling)
    for sx in (-HANDLE_X, HANDLE_X):
        rib = box('rib', 9.0, 34.0, 4.5, (sx, Y(26), ZT - CEIL - 1.5))
        union(body, rib)
    for sx in (-HANDLE_X, HANDLE_X):                  # re-cut the groove through the ribs only to 5.4
        leg = box('leg2', GROOVE_W, 31.0, GROOVE_DEPTH, (sx, Y(10) - 15.5 + 3.1, ZT - GROOVE_DEPTH / 2 + 0.01))
        diff(body, leg)
    # hinge pin bores through the side walls
    for sx in (-1, 1):
        b = cyl('bore', 1.4, WALL + 6, (sx * (W / 2 - WALL / 2 - 1), Y(PIN_D), PIN_Z), 'X')
        diff(body, b)
    # panel sockets (reference top view), depth from rear
    sockets = [(-2.1, 18, 9.2, 3.6), (12.0, 18, 9.4, 2.9), (23.5, 18, 9.4, 2.9)]   # real openings: USB-C 8.9 x 3.3, micro 8.1 x 2.6 (+0.3 clearance)
    for x, d, w, h in sockets:
        c = box('sock', w, h, CEIL + 2, (x, Y(d), ZT - CEIL / 2))
        diff(body, c)
    sw = box('sw', 12.0, 4.4, CEIL + 2, (23.9, Y(31), ZT - CEIL / 2))
    diff(body, sw)
    for x in (6.1, 12.9):
        led = cyl('ledh', 1.7, CEIL + 2, (x, Y(31), ZT - CEIL / 2))
        diff(body, led)
    ring = cyl('ring', 8.5, 0.9, (-16.2, Y(27), ZT - 0.4))
    inner = cyl('ringi', 7.2, 1.2, (-16.2, Y(27), ZT - 0.4))
    diff(ring, inner)
    diff(body, ring)
    for k in range(7):
        a = math.radians(60 * (k - 1))
        r = 0.0 if k == 0 else 4.2
        h = cyl('gr', 1.2, CEIL + 2, (-16.2 + r * math.cos(a), Y(27) + r * math.sin(a), ZT - CEIL / 2), 'Z', 24)
        diff(body, h)
    give(body, M['graphite'])
    return body


def build_cover(M):
    cover = box('REAR_COVER', 62.0 - 0.5, WALL - 0.4, 144.0 - 0.5, (0, D / 2 - (WALL - 0.4) / 2, Z0 + 12 + 72))
    bevel(cover, 0.8, 2, 35)
    apply_all(cover)
    for k in range(3):
        s = box('slot', 3.0, WALL + 2, 36.0, (-8 + 8 * k, D / 2 - 2, Z0 + 12 + 72 + 6))
        diff(cover, s)
    for sx in (-1, 1):
        for sz in (-1, 1):
            h = cyl('sh', 1.7, WALL + 2, (sx * 27.0, D / 2 - 2, Z0 + 12 + 72 + sz * 66.0), 'Y', 24)
            diff(cover, h)
    give(cover, M['graphite_lid'])
    screws = []
    for sx in (-1, 1):
        for sz in (-1, 1):
            hd = cyl('screw', 2.9, 1.4, (sx * 27.0, D / 2 + 0.3, Z0 + 12 + 72 + sz * 66.0), 'Y', 32)
            hd.name = 'SCREW_%d%d' % (sx, sz)
            give(hd, M['steel'])
            screws.append(hd)
    return cover, screws


def build_visors(M):
    parts = []
    for z, key in zip(LENS_Z, ('led_red', 'led_green')):
        y_face = -D / 2
        tube = cyl('hood', RIM_D / 2, HOOD_L + 1.2, (0, y_face - HOOD_L / 2 + 0.6, z), 'Y')
        inn = cyl('hi', RIM_D / 2 - HOOD_T, HOOD_L + 4, (0, y_face - HOOD_L / 2 + 0.6, z), 'Y')
        diff(tube, inn)
        # crescent: remove the lower part, and shorten the sides with a slanted cut
        low = box('low', RIM_D + 6, HOOD_L + 6, RIM_D, (0, y_face - HOOD_L / 2, z - RIM_D / 2 - 1.5))
        diff(tube, low)
        tube.name = 'VISOR_' + key
        bevel(tube, 0.35, 2, 35)
        apply_all(tube)
        give(tube, M['hood'])
        # black rim ring on the front face
        rim = cyl('RIM_' + key, RIM_D / 2 - 0.4, 1.4, (0, y_face + 0.1, z), 'Y')
        hole = cyl('rh', LENS_D / 2 - 0.2, 4, (0, y_face, z), 'Y')
        diff(rim, hole)
        give(rim, M['hood'])
        # diffuser lens (slightly domed disc) with fresnel bump
        bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=24, radius=1, location=(0, y_face + 3.0, z))
        lens = ctx.object
        lens.name = 'LENS_' + key
        lens.scale = (LENS_D / 2 - 0.1, 3.4, LENS_D / 2 - 0.1)
        lens.rotation_euler = (0, 0, 0)
        give(lens, M[key])
        parts += [tube, rim, lens]
    return parts


def build_feet(M):
    feet = []
    for sx in (-1, 1):
        f = cyl('FOOT_F%d' % sx, 4.5, FEET + 0.05, (sx * 28.0, Y(45), FEET / 2), 'Z', 40)
        feet.append(give(f, M['rubber']))
        # rear feet are 6 mm longer toward the back (anti-tip), stadium 9 x 15 behind the body edge
        pts = []
        for i in range(21):
            a = math.pi * i / 20
            pts.append((sx * 28.0 + 4.5 * math.cos(a), Y(-6.0) + 4.5 * math.sin(a)))
        for i in range(21):
            a = math.pi + math.pi * i / 20
            pts.append((sx * 28.0 + 4.5 * math.cos(a), Y(9.0) + 4.5 * math.sin(a)))
        r = prism('FOOT_R%d' % sx, pts, 0, FEET + 0.05)
        feet.append(give(r, M['rubber']))
    return feet


def build_handle(M):
    """U handle: rod 5 mm, legs at x +/-32, pivot on the hinge axis. Local +Y = toward the front when folded."""
    piv = bpy.data.objects.new('HANDLE_PIVOT', None)
    piv.empty_display_type = 'ARROWS'
    piv.location = (0, Y(PIN_D), PIN_Z)
    link(piv)
    cu = bpy.data.curves.new('handle_curve', 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = HANDLE_ROD / 2
    cu.bevel_resolution = 8
    cu.fill_mode = 'FULL'
    sp = cu.splines.new('POLY')
    pts = []
    rr = 6.0
    L = HANDLE_L
    pts.append((-HANDLE_X, 0, 0))
    pts.append((-HANDLE_X, L - rr, 0))
    for i in range(1, 8):
        a = math.pi / 2 * i / 7
        pts.append((-HANDLE_X + rr - rr * math.cos(a), L - rr + rr * math.sin(a), 0))
    pts.append((HANDLE_X - rr, L, 0))
    for i in range(1, 8):
        a = math.pi / 2 * i / 7
        pts.append((HANDLE_X - rr + rr * math.sin(a), L - rr + rr * math.cos(a), 0))
    pts.append((HANDLE_X, 0, 0))
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (c[0], -c[1], c[2], 1)      # the U runs toward -Y (the front) when folded
    ob = bpy.data.objects.new('HANDLE', cu)
    link(ob, piv)
    give(ob, M['handle'], smooth_it=False)
    # amber hinge pins with heads, along X through the side walls
    pins = []
    for sx in (-1, 1):
        shaft = cyl('PIN_%d' % sx, 1.35, 11.2, (sx * 33.6, Y(PIN_D), PIN_Z), 'X', 24)
        shaft.scale = (1, 1, 1)
        head = cyl('PINHEAD_%d' % sx, 2.5, 1.0, (sx * (W / 2 + 0.2), Y(PIN_D), PIN_Z), 'X', 32)
        give(shaft, M['amber'])
        give(head, M['amber'])
        pins += [shaft, head]
    return piv, ob, pins


# ---------------------------------------------------------------- internals (real STEP models via glb, converted with cascadio)
from mathutils import Matrix

M_STD = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))     # Blender-glb coords -> STEP coords (KiCad parts are Z-up in STEP)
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
    ctx.view_layer.update()
    items = [(o.data, o.matrix_world.copy(), o.name) for o in new if o.type == 'MESH']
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


def place(name, parent, pos, R=None, std=True, anchor=None):
    """Instance of a converted model. Local frame = STEP frame (mm). p_parent = pos + R*(S*p - anchor)."""
    c = _load(name)
    if c is None:
        print('MISSING glb', name)
        return None
    items, mn, mx = c
    R = R if R is not None else Matrix.Identity(3)
    Mx = M_STD if std else Matrix.Identity(3)
    cm = (mn + mx) / 2          # the glTF importer already converts to scene units (mm)
    if anchor == 'bbox':
        a = Mx @ cm
    elif anchor == 'bbox_xy':
        a = Mx @ cm
        a.z = 0.0
    elif anchor == 'yd':                       # USB end (+x), centre in y, pcb top (z = 0)
        a = Vector((mx.x, cm.y, 0.0))
    else:
        a = Vector((0, 0, 0))
    A = R @ Mx
    t = Vector(pos) - R @ a
    root = bpy.data.objects.new('P_' + name, None)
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


def Rx180():
    return Matrix(((1, 0, 0), (0, -1, 0), (0, 0, -1)))


def frame(name, origin, R3):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = 'ARROWS'
    m4 = R3.to_4x4()
    m4.translation = Vector(origin)
    link(e)
    e.matrix_world = m4
    return e


def build_ctrl(M, parent_frame):
    """ESP32-DevKitC V4 class board in its own frame: x width, y length (USB end +y), z up, origin = pcb top centre."""
    L = 54.4
    pcb = box('CTRL_PCB', 27.9, L, 1.6, (0, 0, -0.8))
    give(pcb, M['pcb'])
    pcb.parent = parent_frame
    bevel(pcb, 0.4, 2, 40)
    apply_all(pcb)
    # official WROOM-32E: STEP origin at a corner, antenna toward +y; rotate 180 about z so the antenna is at -y
    yb = lambda yf: -(yf + 20.13)
    xb = lambda xf: 12.7 - xf
    place('wroom32e', parent_frame, (xb(3.7), yb(-18.59), 0.0), Rz(180))
    for sx in (-1, 1):                                   # headers: plastic above the board, long pins down
        place('header_1x19', parent_frame, (sx * 12.7, 0.0, 2.5), Rx180(), anchor='bbox_xy')
    place('usb_micro', parent_frame, (xb(12.7), yb(-44.75), 0.0), Rz(180))
    top = [('led0603', 12.76, 19.93), ('r0402', 20.78, 45.82), ('r0402', 11.15, 28.07), ('d_sod323', 21.37, 20.07), ('r0402', 14.9, 22.8),
           ('r0402', 13.26, 25.57), ('tact_tl3342', 18.12, 33.53), ('d_sod523', 16.94, 19.87), ('d_sod523', 8.53, 19.91), ('r0402', 17.39, 25.57),
           ('c0402', 8.77, 25.56), ('r0402', 20.81, 22.76), ('c0402', 4.07, 29.12), ('sot23', 4.92, 42.36), ('r0402', 17.76, 22.79),
           ('sot23', 20.38, 42.42), ('c0402', 4.48, 25.57), ('c0402', 4.47, 22.9), ('tact_tl3342', 7.17, 33.5), ('d_sod523', 4.42, 20.03),
           ('c0402', 11.85, 22.78), ('r0402', 5.1, 45.87), ('r0402', 20.95, 25.57), ('r0402', 14.11, 28.07), ('c0402', 22.4, 28.94), ('c0402', 8.6, 22.82)]
    bottom = [('c0402', 19.0, 21.68), ('qfn28', 12.65, 31.7), ('c0402', 19.1, 24.63), ('sot223', 12.63, 22.99)]
    for n, x, y in top:
        place(n, parent_frame, (xb(x), yb(-y), 0.0), Rz(180))
    for n, x, y in bottom:
        place(n, parent_frame, (xb(x), yb(-y), -1.6), Rx180() @ Rz(180))
    return pcb


def build_internals(M):
    parts = []
    ZB = ZT - CEIL - 0.6                                 # board USB tips stop just below the ceiling
    # RX: YD ESP32-S3 board standing, USB end up, component side to the rear (cover side)
    R_rx = Matrix(((0, 1, 0), (0, 0, 1), (1, 0, 0)))
    fr_rx = frame('RX_BOARD', (-16.0, Y(8.5), ZB), R_rx)
    place('yd_esp32_s3', fr_rx, (0, 0, 0), None, std=False, anchor='yd')
    # CTRL: V4 class board, built from official WROOM-32E and KiCad parts, standing, USB up
    R_ct = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))
    fr_ct = frame('CTRL_BOARD', (16.0, Y(10.0), ZB - 27.2), R_ct)
    build_ctrl(M, fr_ct)
    # batteries: holders open to the rear (cells load through the service cover), pushed toward the rear wall
    R_h = Matrix(((0, 1, 0), (0, 0, 1), (1, 0, 0)))
    for sx in (-1, 1):
        x = sx * 22.7
        zc = Z0 + FLOOR + 0.3 + 43.2
        place('holder_18650', None, (x, Y(25.4), zc), R_h, anchor=None)
        cell = cyl('CELL_%d' % sx, 9.15, 65.0, (x, Y(16.3), zc), 'Z', 64)
        give(cell, M['cell'])
        for dz, nm in ((32.9, 'plus'), (-32.9, 'minus')):
            cap = cyl('CAP_%s_%d' % (nm, sx), 3.8 if dz > 0 else 8.8, 0.8, (x, Y(16.3), zc + dz), 'Z', 40)
            give(cap, M['steel'])
            parts.append(cap)
        parts.append(cell)
    # power module: standing PCB with SOIC, inductor, micro-USB (up), switch and LEDs on the panel
    pm = box('POWER_MODULE_PCB', 20.0, 1.2, 34.0, (14.0, Y(23.5), ZB - 17.0))
    give(pm, pbr('pcb_blue', (0.02, 0.10, 0.30), 0.45))
    bevel(pm, 0.3, 2, 40)
    apply_all(pm)
    place('soic8', None, (14.0 + 2, Y(23.5) + 0.6, ZB - 20.0), Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))))
    ind = box('INDUCTOR', 6.6, 3.0, 6.6, (8.5, Y(23.5) + 2.1, ZB - 11.0))
    give(ind, M['dark'])
    place('usb_micro', None, (14.0, Y(23.5), ZB - 1.0), Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))) @ Rz(0))
    parts += [pm, ind]
    # buzzer under the grille
    place('buzzer', None, (-16.2, Y(27), ZT - CEIL - 6.1), None, anchor='bbox')
    # LED carrier PCB and the two LEDs facing the lenses
    ledp = box('LED_PCB', 60.0, 1.6, 90.0, (0, Y(36.2), Z0 + 83.0))
    give(ledp, M['pcb'])
    parts.append(ledp)
    R_led = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
    for z, key in zip(LENS_Z, ('led_red', 'led_green')):
        r = place('led_5mm', None, (0, Y(37.0), z), R_led, anchor=None)
    # panel sockets and controls in the top plate
    for x, d, w, h in ((-2.1, 18, 9.2, 3.6), (12.0, 18, 9.4, 2.9), (23.5, 18, 9.4, 2.9)):
        sh = box('SOCKET', w - 1.0, h - 1.0, 1.2, (x, Y(d), ZT - CEIL + 0.6))
        give(sh, M['steel2'])
        parts.append(sh)
    sw = box('SLIDER', 8.0, 3.0, 1.2, (23.9, Y(31), ZT - CEIL + 0.6))
    give(sw, M['dark'])
    knob = box('SLIDER_KNOB', 3.6, 2.4, 1.6, (22.0, Y(31), ZT - CEIL + 1.6))
    give(knob, M['amber'])
    for x, key in ((6.1, 'led_green'), (12.9, 'led_amber')):
        l = cyl('TOPLED', 1.4, 1.0, (x, Y(31), ZT - 0.6), 'Z', 24)
        give(l, M[key])
        parts.append(l)
    parts += [sw, knob]
    return parts


# ---------------------------------------------------------------- scene
def build(handle_raised):
    reset()
    M = make_materials()
    body = build_body(M)
    cover, screws = build_cover(M)
    visors = build_visors(M)
    feet = build_feet(M)
    piv, handle, pins = build_handle(M)
    piv.rotation_euler = (math.radians(-90) if handle_raised else 0.0, 0, 0)
    internals = build_internals(M)
    # amber accent strips: thin inlay boxes in the groove (front)
    ac = box('ACCENT', 60.0, 0.9, 1.2, (0, -D / 2 + 0.35, Z0 + 17.0))
    give(ac, M['amber'])
    # floor
    bpy.ops.mesh.primitive_plane_add(size=3000, location=(0, 0, 0))
    fl = ctx.object
    fl.name = 'FLOOR'
    give(fl, M['floor'], False)
    return M, dict(body=body, cover=cover, screws=screws, visors=visors, feet=feet, handle=handle, pins=pins, internals=internals, accent=ac, floor=fl)


def world_and_lights():
    w = bpy.data.worlds.new('w')
    ctx.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.60, 0.61, 0.63, 1)
    bg.inputs['Strength'].default_value = 0.8
    spec = (('key', (0, 0, 0), (math.radians(50), 0, math.radians(-40)), 4.0, 8),
            ('fill', (0, 0, 0), (math.radians(75), 0, math.radians(60)), 1.3, 25),
            ('rim', (0, 0, 0), (math.radians(60), 0, math.radians(155)), 2.2, 10))
    for n, loc, rot, e, ang in spec:
        d = bpy.data.lights.new(n, 'SUN')
        d.energy = e
        d.angle = math.radians(ang)
        o = bpy.data.objects.new(n, d)
        o.rotation_euler = rot
        link(o)


def cam(name, loc, target, lens=70, ortho=None):
    c = bpy.data.cameras.new(name)
    if ortho:
        c.type = 'ORTHO'
        c.ortho_scale = ortho
    else:
        c.lens = lens
    c.clip_end = 20000
    c.sensor_width = 36
    o = bpy.data.objects.new(name, c)
    o.location = loc
    link(o)
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return o


def use_gpu():
    """Cycles on the GPU (OptiX, else CUDA/HIP/oneAPI); the CPU is switched off so it does not slow the render."""
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
        try:
            prefs.compute_device_type = kind
            prefs.refresh_devices() if hasattr(prefs, 'refresh_devices') else prefs.get_devices()
        except Exception:
            continue
        gpus = [d for d in prefs.devices if d.type != 'CPU']
        if gpus:
            for d in prefs.devices:
                d.use = d.type != 'CPU' and (kind != 'OPTIX' or d.type == 'OPTIX')
            ctx.scene.cycles.device = 'GPU'
            print('CYCLES GPU', kind, [d.name for d in prefs.devices if d.use], flush=True)
            return True
    ctx.scene.cycles.device = 'CPU'
    print('CYCLES CPU (no GPU found)', flush=True)
    return False


def render(camera, path, w=1600, h=1200, samples=64, hide=()):
    sc = ctx.scene
    sc.camera = camera
    sc.render.engine = 'CYCLES'                 # EEVEE draws nothing in headless mode (no GPU context)
    use_gpu()
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX' if 'AgX' in [t.identifier for t in sc.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Standard'
    sc.render.filepath = path
    sc.render.image_settings.file_format = 'PNG'
    for o in hide:
        o.hide_render = True
    bpy.ops.render.render(write_still=True)
    for o in hide:
        o.hide_render = False
    print('RENDERED', path, flush=True)


def export_stl(folder):
    """One STL per printable part (mm). The handle curve is converted to a mesh on a copy."""
    os.makedirs(folder, exist_ok=True)
    names = ['BODY', 'REAR_COVER', 'VISOR_led_red', 'VISOR_led_green', 'RIM_led_red', 'RIM_led_green',
             'FOOT_F-1', 'FOOT_F1', 'FOOT_R-1', 'FOOT_R1', 'HANDLE']
    for n in names:
        ob = bpy.data.objects.get(n)
        if ob is None:
            print('STL missing', n)
            continue
        if ob.type == 'CURVE':
            ob.parent.rotation_euler = (0, 0, 0)
        dg = ctx.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
        tmp = bpy.data.objects.new('stl_' + n, me)
        link(tmp)
        tmp.matrix_world = ob.matrix_world.copy()
        sel(tmp)
        path = os.path.join(folder, n + '.stl')
        try:
            bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, global_scale=1.0, apply_modifiers=True)
        except Exception:
            bpy.ops.export_mesh.stl(filepath=path, use_selection=True)
        print('STL', path, len(me.polygons), flush=True)
        bpy.data.objects.remove(tmp, do_unlink=True)

def main():
    cz = Z0 + H / 2
    # state A: handle raised
    M, P = build(True)
    world_and_lights()
    blend_path = os.path.join(OUT, 'RLGL_Tower.blend')
    for v in VIEWS:
        if v == 'hero_up':
            c = cam('hero', (330, -380, 300), (0, -8, cz + 12), 60)
            render(c, os.path.join(OUT, '01_hero_handle_up.png'))
        elif v == 'side':
            c = cam('side', (-1400, -4, cz + 14), (0, -4, cz + 14), ortho=240)
            render(c, os.path.join(OUT, '04_side.png'), 900, 1300, hide=(P['floor'],))
        elif v == 'inside':
            c = cam('inside', (260, 330, cz + 40), (0, 0, cz), 60)
            render(c, os.path.join(OUT, '11_inside_rear_cover_off.png'), hide=(P['cover'], *P['screws']))
    if 'hero_folded' in VIEWS or 'front' in VIEWS or 'top' in VIEWS or 'visor' in VIEWS or 'rear' in VIEWS:
        # state B: handle folded
        for o in bpy.data.objects:
            if o.name == 'HANDLE_PIVOT':
                o.rotation_euler = (0, 0, 0)
        for v in VIEWS:
            if v == 'hero_folded':
                c = cam('hero2', (330, -380, 300), (0, -8, cz + 12), 60)
                render(c, os.path.join(OUT, '02_hero_handle_folded.png'))
            elif v == 'front':
                c = cam('front', (0, -1400, cz + 14), (0, 0, cz + 14), ortho=240)
                render(c, os.path.join(OUT, '03_front.png'), 900, 1300, hide=(P['floor'],))
            elif v == 'top':
                c = cam('top', (0, 0, 1600), (0, -5, ZT), ortho=110)
                c.rotation_euler = (0, 0, 0)             # looks down, image up = +Y (rear): front at the bottom, as in the reference drawing
                render(c, os.path.join(OUT, '06_top.png'), 1300, 1000, hide=(P['floor'],))
            elif v == 'rear':
                c = cam('rear', (0, 1400, cz + 14), (0, 0, cz + 14), ortho=240)
                render(c, os.path.join(OUT, '05_rear.png'), 900, 1300, hide=(P['floor'],))
            elif v == 'visor':
                c = cam('visor', (95, -150, LENS_Z[0] + 22), (-6, -D / 2 - 6, LENS_Z[0]), 90)
                render(c, os.path.join(OUT, '07_visor_closeup.png'), 1300, 1000)
    if 'stl' in VIEWS:
        export_stl(os.path.join(OUT, '..', 'stl'))
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print('SAVED', blend_path)


main()

