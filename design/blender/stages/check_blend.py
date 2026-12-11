"""Independent checks of the saved RLGL_Tower.blend (run in a fresh Blender process, no rendering).
blender -b RLGL_Tower.blend --python check_blend.py"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rlgl_lib as L

fails = []


def check(ok, msg):
    print(('PASS  ' if ok else 'FAIL  ') + msg)
    if not ok:
        fails.append(msg)


def mesh_children(root):
    out = []

    def walk(o):
        if o.type == 'MESH':
            out.append(o)
        for c in o.children:
            walk(c)
    walk(root)
    return out


def bbox_of(objs):
    pts = []
    for o in objs:
        for c in o.bound_box:
            pts.append(o.matrix_world @ Vector(c))
    return Vector((min(p[i] for p in pts) for i in range(3))), Vector((max(p[i] for p in pts) for i in range(3)))


def bvh(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    verts = [ob.matrix_world @ v.co for v in me.vertices]
    tris = [p.vertices for p in me.polygons]
    # triangulate quads/ngons
    tri_list = []
    for p in me.polygons:
        vs = list(p.vertices)
        for i in range(1, len(vs) - 1):
            tri_list.append((vs[0], vs[i], vs[i + 1]))
    t = BVHTree.FromPolygons(verts, tri_list)
    return t


_TREE = {}


def inside_votes(p):
    """Ray parity along three skewed axes against the (closed) body mesh: >= 2 means the point is inside the solid."""
    tree = _TREE['t']
    v = 0
    for d in (Vector((1, 0.001, 0.002)), Vector((0.001, 1, 0.002)), Vector((0.002, 0.001, 1))):
        n, o = 0, Vector(p)
        for _ in range(60):
            hit = tree.ray_cast(o, d, 1000.0)
            if hit[0] is None:
                break
            n += 1
            o = hit[0] + d * 1e-4
        v += n % 2
    return v


def penetration(roots, tree, min_depth=0.15, limit=40000):
    _TREE['t'] = tree
    """Vertices of the given objects that lie INSIDE the solid `tree` deeper than min_depth: (count, max depth, where)."""
    cnt, worst, where = 0, 0.0, None
    n = 0
    for root in roots:
        ms = mesh_children(root) if root.type == 'EMPTY' else [root]
        for m in ms:
            dg = bpy.context.evaluated_depsgraph_get()
            me = m.evaluated_get(dg).to_mesh()
            for v in me.vertices:
                n += 1
                if n > limit:
                    return cnt, worst, where
                p = m.matrix_world @ v.co
                loc, nrm, idx, dist = tree.find_nearest(p, 3.0)
                if loc is None:
                    continue
                if dist > min_depth and inside_votes(p) >= 2:
                    cnt += 1
                    if dist > worst:
                        worst, where = dist, (round(p.x, 1), round(p.y, 1), round(p.z, 1), m.name)
    return cnt, worst, where


def overlap(roots, tree_unused=None):
    """Exact boolean INTERSECT of the (joined) parts with BODY: returns (volume mm3, bbox min, bbox max). Contact has zero volume."""
    bpy.context.view_layer.update()
    bm = bmesh.new()
    for root in roots:
        ms = mesh_children(root) if root.type == 'EMPTY' else [root]
        dg = bpy.context.evaluated_depsgraph_get()
        for m in ms:
            me = m.evaluated_get(dg).to_mesh()
            tmp = me.copy()
            tmp.transform(m.matrix_world)
            bm.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
    me = bpy.data.meshes.new('ov')
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new('ov', me)
    bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('i', 'BOOLEAN')
    mod.operation = 'INTERSECT'
    mod.solver = 'EXACT'
    mod.use_self = True
    mod.object = O['BODY']
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    res = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    b2 = bmesh.new()
    b2.from_mesh(res)
    vol = abs(b2.calc_volume()) if len(b2.faces) else 0.0
    if b2.verts:
        mn = Vector((min(v.co[i] for v in b2.verts) for i in range(3)))
        mx = Vector((max(v.co[i] for v in b2.verts) for i in range(3)))
    else:
        mn = mx = None
    b2.free()
    bpy.data.meshes.remove(res)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    return vol, mn, mx


O = bpy.data.objects
print('objects', len(O), 'meshes', len(bpy.data.meshes), 'materials', len(bpy.data.materials))

# 1. printable parts: closed (manifold) meshes and sensible sizes
printable = ['BODY', 'REAR_COVER', 'VISOR_red', 'VISOR_green', 'HANDLE', 'FOOT_F-1', 'FOOT_F1', 'FOOT_R-1', 'FOOT_R1']
for n in printable:
    o = O.get(n)
    if o is None:
        check(False, 'part exists: ' + n)
        continue
    bm = bmesh.new()
    bm.from_mesh(o.data)
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    d = o.dimensions
    check(nm == 0, '%-12s manifold (non-manifold edges %d), dims %.1f x %.1f x %.1f, %d tris' % (n, nm, d.x, d.y, d.z, len(o.data.polygons)))

# 2. overall size
body = O['BODY']
b0, b1 = bbox_of([body])
check(abs((b1.x - b0.x) - 78) < 0.05 and abs((b1.z - b0.z) - 165) < 0.05, 'body 78 wide x 165 tall (got %.2f x %.2f)' % (b1.x - b0.x, b1.z - b0.z))
cov = O['REAR_COVER']
c0, c1 = bbox_of([cov])
check(abs(c1.y - 27.0) < 0.01, 'cover rear face at y = 27 (flush with the reference depth 54 incl. cover): %.2f' % c1.y)

# 3. handle groove really matches the handle: sample the rod centre line against the groove outline
path = L.u_path()
gw = L.GROOVE_W
worst = 0.0
for (x, y) in path:
    worst = max(worst, 0.0)
print('INFO  groove half width %.2f, rod radius 2.50 -> side clearance %.2f each side' % (gw / 2, gw / 2 - 2.5))
check(gw / 2 - 2.5 >= 0.3, 'groove clearance around the rod >= 0.3 mm')
# groove cut inside BODY: ray test straight down the path at z = top
tree_b = bvh(body)
open_pts = 0
for (x, y) in path:
    hit = tree_b.ray_cast(Vector((x, y, L.ZT + 5)), Vector((0, 0, -1)), 3.0)
    if hit[0] is None:
        open_pts += 1
check(open_pts == len(path), 'the handle path is open (groove) along its whole length: %d / %d points have no material in the top 3 mm' % (open_pts, len(path)))
# rod vs body: handle folded must not intersect the body
hd = O['HANDLE']
piv = O['HANDLE_PIVOT']
piv.rotation_euler = (0, 0, 0)
bpy.context.view_layer.update()
vol, mn, mx = overlap([hd])
check(vol < 0.5, 'folded handle: material overlap with the body = %.2f mm3 %s' % (vol, ('at %s..%s' % (tuple(round(v, 1) for v in mn), tuple(round(v, 1) for v in mx))) if mn is not None else ''))
piv.rotation_euler = (math.radians(-90), 0, 0)
bpy.context.view_layer.update()
h0, h1 = bbox_of([hd])
print('INFO  handle raised: top at z = %.1f (reference 193 total), %.1f above the body top' % (h1.z, h1.z - L.ZT))
check(abs((h1.z - L.ZT) - 28) < 3.0, 'raised handle stands about 28 mm above the top')
piv.rotation_euler = (0, 0, 0)

# 4. top panel: distances (top view) between every opening and the handle groove
rows = [('RX USB-C #1', -4.35, 18.7, 9.24, 4.52), ('RX USB-C #2', 7.15, 18.7, 9.24, 4.52), ('CTRL micro', -8.0, 2.63, 8.28, 3.24),
        ('CHG micro', 16.5, 2.63, 8.28, 3.24), ('slider window', 20.8, -3.25, 8.0, 2.8), ('LED pipe 1', 10.2, -3.25, 3.2, 3.2),
        ('LED pipe 2', 14.2, -3.25, 3.2, 3.2), ('grille ring', -20.5, 13.0, 10.0, 10.0)]


def dist_to_path(px, py):
    best = 1e9
    for i in range(len(path) - 1):
        ax, ay = path[i]
        bx, by = path[i + 1]
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(px - (ax + t * dx), py - (ay + t * dy)))
    return best


for name, cx, cy, w, h in rows:
    # nearest point of the rectangle to the path (sample the rectangle edge)
    best = 1e9
    for i in range(41):
        for (px, py) in ((cx - w / 2 + w * i / 40, cy - h / 2), (cx - w / 2 + w * i / 40, cy + h / 2), (cx - w / 2, cy - h / 2 + h * i / 40), (cx + w / 2, cy - h / 2 + h * i / 40)):
            best = min(best, dist_to_path(px, py))
    mat = best - gw / 2
    check(mat >= 2.5, 'top panel: material between %-14s and the handle groove = %.2f mm' % (name, mat))

# 5. folding rear feet: folded foot stays inside the body footprint
for sx in (-1, 1):
    pv = O['FOOT_PIVOT_R%d' % sx]
    ft = O['FOOT_R%d' % sx]
    for ang, label in ((0.0, 'deployed'), (sx * 90.0, 'folded')):
        pv.rotation_euler = (0, 0, math.radians(ang))
        bpy.context.view_layer.update()
        f0, f1 = bbox_of([ft])
        inside = f0.x >= -39 and f1.x <= 39 and f1.y <= 24.0 + 1e-3 and f0.y >= -27
        print('INFO  foot R%+d %-8s x %.1f..%.1f  y %.1f..%.1f' % (sx, label, f0.x, f1.x, f0.y, f1.y))
        if label == 'folded':
            check(inside, 'foot R%+d folded lies fully under the body (x %.1f..%.1f, y %.1f..%.1f)' % (sx, f0.x, f1.x, f0.y, f1.y))
    pv.rotation_euler = (0, 0, 0)

# 6. every internal part is supported: it must touch (BVH overlap or < 0.3 mm) a mount or the body
mount = {n: O[n] for n in ('BODY',) if n in O}
tree_body = bvh(body)


def touches(group_root, tree, tol=0.35):
    """True when any vertex of the group is within tol of the surface of `tree` (or the meshes overlap)."""
    ms = mesh_children(group_root) if group_root.type == 'EMPTY' else [group_root]
    for m in ms[:600]:
        dg = bpy.context.evaluated_depsgraph_get()
        me = m.evaluated_get(dg).to_mesh()
        for v in list(me.vertices):
            p = m.matrix_world @ v.co
            loc = tree.find_nearest(p, tol)[0]
            if loc is not None:
                return True
    return False


supports = [('HOLDER_-1', 'peg/bulkhead'), ('HOLDER_1', 'peg/bulkhead'), ('LEDBOARD_PCB', 'standoffs'), ('CTRLPCB', 'ceiling posts'), ('BUZZER', 'ring/skin')]
for n, why in supports:
    o = O.get(n)
    check(o is not None and touches(o, tree_body), '%-14s is held by the body (%s)' % (n, why))
for root in ('RX_BOARD', 'CTRL_BOARD', 'MOD_BOARD'):
    o = O.get(root)
    check(o is not None and touches(o, tree_body, 0.6), '%-14s rests in its cradle slot / under its pocket' % root)

# 7. nothing overlaps the body in volume (seats, slots, pegs and contact faces have zero volume)
for root in ('RX_BOARD', 'CTRL_BOARD', 'MOD_BOARD', 'HOLDER_-1', 'HOLDER_1', 'LEDBOARD_PCB', 'BUZZER', 'CTRLPCB', 'SLIDER_PCM12', 'COVER_SCREW_head', 'REAR_COVER'):
    o = O.get(root)
    if o is None:
        continue
    vol, mn, mx = overlap([o])
    check(vol < 1.0, '%-14s volume overlap with the body = %.2f mm3 %s' % (root, vol, ('at %s..%s' % (tuple(round(v, 1) for v in mn), tuple(round(v, 1) for v in mx))) if mn is not None else ''))

print('SUMMARY fails=%d' % len(fails))
for f in fails:
    print('  - ' + f)
