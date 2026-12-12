"""Completeness check of a web model: raw STEP->GLB (everything in the CAD) vs the final GLB (what the page gets).
  blender -b --factory-startup --python check_glb.py -- <tx|rx>
1. every connected piece of the raw model is sampled; the distance of its points to the final surface must be small (else the piece is missing or damaged);
2. every final GLB part is sampled against the STL-derived printed parts: a part that lies on a printed part is a duplicate (z-fighting);
3. the group summary (pieces, size)."""
import bpy, bmesh, sys, os, math, collections, random
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

DEV = sys.argv[sys.argv.index('--') + 1]
HERE = os.path.dirname(os.path.abspath(__file__))
STL_PARTS = {'tx': ['sleeve', 'lid', 'base'],
             'rx': ['body', 'front_panel', 'rear_cover', 'partition', 'handle', 'cell_bar', 'slider_knob', 'pipe_bezel', 'accent_inlay', 'foot_fl', 'foot_fr', 'foot_rl', 'foot_rr',
                    'lens_red', 'reflector_red', 'flange_red', 'visor_red', 'lens_green', 'reflector_green', 'flange_green', 'visor_green']}[DEV]
TOL_MM = 0.6
random.seed(3)


def mm(v):
    return tuple(round(x * 1000, 1) for x in v)


def world_bm(objs, shift=Vector((0, 0, 0))):
    bm = bmesh.new()
    for o in objs:
        me = o.data.copy()
        me.transform(o.matrix_world)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    bmesh.ops.translate(bm, vec=shift, verts=bm.verts)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    return bm


def bvh_of(objs, shift=Vector((0, 0, 0))):
    bm = world_bm(objs, shift)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def pieces_of(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    seen = set()
    out = []
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        stack = [f0]
        seen.add(f0.index)
        vs = {}
        nf = 0
        while stack:
            f = stack.pop()
            nf += 1
            for v in f.verts:
                vs[v.index] = v.co.copy()
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        out.append((nf, list(vs.values())))
    return out


def import_glb(path):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.import_scene.gltf(filepath=path)


# ---------------- raw
bpy.ops.wm.read_factory_settings(use_empty=True)
import_glb(os.path.join(HERE, '_work', '%s_raw.glb' % DEV))
R = Matrix.Rotation(math.radians(-90.0), 4, 'X')
roots = {o.name for o in bpy.data.objects if o.parent is None}
groups = collections.defaultdict(list)
for o in [o for o in bpy.data.objects if o.type == 'MESH']:
    p = o
    while p.parent is not None and p.parent.name not in roots:
        p = p.parent
    g = p.name[:28] if p.name.startswith('G ') else 'root items (wiring)'
    o.data = o.data.copy()
    M = R @ o.matrix_world
    o.parent = None
    o.matrix_world = Matrix.Identity(4)
    o.data.transform(M)
    groups[g].append(o)
raw_pieces = {}
zmin = 1e9
for g, objs in groups.items():
    bm = world_bm(objs)
    ps = pieces_of(bm)
    bm.free()
    raw_pieces[g] = ps
    zmin = min([zmin] + [v.z for _, vs in ps for v in vs])
print('C raw groups (pieces / faces):', {g: (len(ps), sum(n for n, _ in ps)) for g, ps in raw_pieces.items()}, 'zmin mm', round(zmin * 1000, 2))

# ---------------- final
import_glb(os.path.join(HERE, 'rlgl_%s.glb' % DEV))
allm = [o for o in bpy.data.objects if o.type == 'MESH']
fin_groups = collections.defaultdict(list)
for o in allm:
    fin_groups[o.parent.name if o.parent else '-'].append(o)
print('C final groups (parts):', {g: len(v) for g, v in fin_groups.items()})
bvh_all = bvh_of(allm)

# 1. missing / damaged pieces
bad = 0
checked = 0
worst = []
for g, ps in raw_pieces.items():
    for nf, vs in ps:
        if nf < 2:
            continue
        sample = random.sample(vs, min(len(vs), 10))
        d = 0.0
        for v in sample:
            hit = bvh_all.find_nearest(v - Vector((0, 0, zmin)))
            dd = hit[3] if hit and hit[3] is not None else 1e9
            d = max(d, dd)
        checked += 1
        if d * 1000 > TOL_MM:
            bad += 1
            mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
            mx = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
            worst.append((d * 1000, g, nf, mm((mn + mx) / 2), mm(mx - mn)))
print('C raw pieces checked', checked, ' farther than %.1f mm from the final surface:' % TOL_MM, bad)
for w in sorted(worst, reverse=True)[:40]:
    print('C   far %.2f mm  group %-28s faces %5d centre(mm) %s dims(mm) %s' % w)

# 2. duplicates: final GLB-derived parts lying on an STL-derived part
stl = [o for o in allm if o.name.split('.')[0] in STL_PARTS]
glb = [o for o in allm if o.name.split('.')[0] not in STL_PARTS]
dups = 0
for s in stl:
    b = bvh_of([s])
    sb = [Vector(c) for c in s.bound_box]
    for o in glb:
        me = o.data
        vs = [o.matrix_world @ v.co for v in me.vertices]
        if not vs:
            continue
        cand = [v for v in vs if all(True for _ in (0,))]
        sample = random.sample(cand, min(len(cand), 60))
        near = 0
        for v in sample:
            h = b.find_nearest(v)
            if h and h[3] is not None and h[3] * 1000 < 0.08:
                near += 1
        if sample and near / float(len(sample)) > 0.5:
            dups += 1
            print('C   DUPLICATE? %-28s lies on printed part %-14s (%d of %d sample points within 0.08 mm)' % (o.name, s.name, near, len(sample)))
print('C duplicates:', dups)
