"""Blender (headless): printability scan of a Fusion STL (mm).
Usage: blender -b --python print_check.py -- <stl> [wall_min=1.0] [gap_min=0.8]
For ~60k surface samples it casts a ray INTO the material (wall thickness) and OUT of the surface (distance to the next surface = width of the air gap)
and reports the clusters of thin walls / narrow slits (those are what break in FDM: <2 perimeters or gaps the nozzle bridges over)."""
import bpy, bmesh, sys, math, random
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:]
path = args[0]
WALL_MIN = float(args[1]) if len(args) > 1 else 1.0
GAP_MIN = float(args[2]) if len(args) > 2 else 0.8

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.stl_import(filepath=path)
ob = bpy.context.selected_objects[0]
me = ob.data
bm = bmesh.new()
bm.from_mesh(me)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
bm.faces.ensure_lookup_table()
tree = BVHTree.FromBMesh(bm)
random.seed(3)
faces = bm.faces[:]
areas = np.array([f.calc_area() for f in faces])
prob = areas / areas.sum()
N = 70000
idx = np.random.default_rng(3).choice(len(faces), size=N, p=prob)
thin, slit = [], []
for i in idx:
    f = faces[i]
    # random point inside the triangle
    u, v = random.random(), random.random()
    if u + v > 1:
        u, v = 1 - u, 1 - v
    a, b, c = (l.vert.co for l in f.loops)
    p = a + (b - a) * u + (c - a) * v
    n = f.normal
    eps = 1e-3
    h = tree.ray_cast(p - n * eps, -n, 30.0)                    # into the material
    if h[0] is not None and h[3] < WALL_MIN:
        thin.append((p.x, p.y, p.z, h[3]))
    g = tree.ray_cast(p + n * eps, n, 30.0)                     # out into the air
    if g[0] is not None and g[3] < GAP_MIN:
        # a real slit: the opposite surface faces back at us
        if g[1].dot(n) < -0.5:
            slit.append((p.x, p.y, p.z, g[3]))


def clusters(pts, cell=3.0):
    d = {}
    for x, y, z, t in pts:
        k = (int(x // cell), int(y // cell), int(z // cell))
        e = d.setdefault(k, [0, 9e9, [9e9] * 3, [-9e9] * 3])
        e[0] += 1
        e[1] = min(e[1], t)
        for j, q in enumerate((x, y, z)):
            e[2][j] = min(e[2][j], q)
            e[3][j] = max(e[3][j], q)
    return sorted(d.values(), key=lambda e: -e[0])


print('PCHK file', path.split('\\')[-1], 'tris', len(bm.faces), 'samples', N)
for label, pts, lim in (('THIN WALL < %.2f mm' % WALL_MIN, thin, WALL_MIN), ('NARROW SLIT < %.2f mm' % GAP_MIN, slit, GAP_MIN)):
    cl = clusters(pts)
    print('PCHK ==', label, ':', len(pts), 'samples in', len(cl), 'clusters')
    for e in cl[:14]:
        print('PCHK   n=%4d min %.2f mm  x %.1f..%.1f  y %.1f..%.1f  z %.1f..%.1f' % (e[0], e[1], e[2][0], e[3][0], e[2][1], e[3][1], e[2][2], e[3][2]))
