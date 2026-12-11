"""Stage 4: rear cover (plate that follows the rounded body outline + locating lip, 4 counterbored M3 screws, 3 vent slots),
U handle built from the SAME path as the groove (cross holes for the pins), amber pins, glued front feet and folding rear feet,
amber front inlay."""
import sys, importlib, math
sys.path.insert(0, r'E:\Kolledge\red-green-light\design\blender')
import bpy
from mathutils import Vector, Matrix
import rlgl_lib as L
importlib.reload(L)
M = L.materials()
Z0, ZT, Y = L.Z0, L.ZT, L.Y


def kill_prefix(prefixes):
    for o in list(bpy.data.objects):
        if o.parent is None and o.name.startswith(prefixes):
            def k(x):
                for c in list(x.children):
                    k(c)
                L.remove(x)
            k(o)


kill_prefix(('REAR_COVER', 'COVER_SCREW', 'HANDLE', 'PIN_', 'FOOT_', 'ACCENT_', 'FOLDFOOT'))

# ------------------------------------------------------------------ REAR COVER
outline = L.prism('co', L.rrect(78.0, 54.0, 11.0, seg=14), Z0, ZT)           # the body silhouette ...
slab = L.box('cs', 90.0, 3.0, 200.0, (0, 25.5, 84.0))                         # ... cut to the 3 mm slab y 24..27
cover = L.inter(outline, slab)
cover.name = 'REAR_COVER'
# (no bevel: it pinches the four rounded corners where the slab meets the body silhouette)
# locating lip: rectangular ring that enters the 68 x 155 cavity opening (0.2 clearance), notched around the four bosses
lip = L.box('lip', 67.6, 3.5, 154.6, (0, 22.25, 84.0))                      # 3.5 deep: clears the buzzer ring (y <= 20) and the shelf (y <= 20.4)
L.cut(lip, L.box('lip_in', 59.6, 6.0, 146.6, (0, 22.25, 84.0)))
for sx in (-1, 1):
    for z in (Z0 + 9.0, ZT - 9.0):
        L.cut(lip, L.cyl('notch', 4.7, 7.0, (sx * 30.0, 22.25, z), 'Y', 32))
L.add(cover, lip)
cuts = []
for sx in (-1, 1):
    for z in (Z0 + 9.0, ZT - 9.0):
        cuts.append(L.cyl('sh', 1.65, 8.0, (sx * 30.0, 24.0, z), 'Y', 24))           # M3 clearance
        cuts.append(L.cyl('cb', 3.15, 2.2, (sx * 30.0, 27.0 - 0.9, z), 'Y', 32))      # counterbore 1.8 deep
for x in (-8.0, 0.0, 8.0):
    cuts.append(L.rbox('vent', 3.0, 8.0, 36.0, (x, 24.5, Z0 + 92.0), 1.2))
L.cut_all(cover, cuts)
L.give(cover, M['graphite_lid'])
L.sharpen(cover, 35.0)
print('COVER', [round(v, 2) for v in L.world_bbox(cover)[0]], [round(v, 2) for v in L.world_bbox(cover)[1]], 'nm', L.nonmanifold(cover))
for sx in (-1, 1):
    for z in (Z0 + 9.0, ZT - 9.0):
        hd = L.cyl('COVER_SCREW_head', 2.8, 1.6, (sx * 30.0, 27.0 - 1.8 + 0.8, z), 'Y', 32)
        L.cut(hd, L.cyl('hex', 1.5, 1.2, (sx * 30.0, 26.6, z), 'Y', 6))
        sh = L.cyl('COVER_SCREW_shank', 1.5, 6.0, (sx * 30.0, 25.2 - 3.0, z), 'Y', 20)      # M3 x 6
        L.give(hd, M['steel'])
        L.give(sh, M['steel'])

# ------------------------------------------------------------------ HANDLE (rod 5 mm along the groove path, cross holes 2.7 for the pins)
piv_loc = Vector((0.0, Y(L.PIN_DEPTH), L.PIN_Z))
piv = bpy.data.objects.new('HANDLE_PIVOT', None)
piv.empty_display_type = 'ARROWS'
piv.empty_display_size = 6.0
piv.location = piv_loc
L.link(piv)
path = L.u_path()
cu = bpy.data.curves.new('handle_curve', 'CURVE')
cu.dimensions = '3D'
cu.bevel_depth = 2.5
cu.bevel_resolution = 8
cu.use_fill_caps = True
sp = cu.splines.new('POLY')
sp.points.add(len(path) - 1)
for pnt, (x, y) in zip(sp.points, path):
    pnt.co = (x, y - piv_loc.y, 0.0, 1.0)
cobj = bpy.data.objects.new('HANDLE_curve', cu)
L.link(cobj)
me = L.mesh_from(cobj)
L.remove(cobj)
bpy.data.curves.remove(cu)
handle = bpy.data.objects.new('HANDLE', me)
L.link(handle, piv)
holes = [L.cyl('xh', 1.35, 8.0, (sx * 32.0, 0.0, 0.0), 'X', 20) for sx in (-1, 1)]
# local placement: the cutters are built in world space, move them into the pivot frame
for h in holes:
    h.location = (h.location.x, 0.0, 0.0)
L.cut_all(handle, holes)
handle.parent = piv
handle.matrix_parent_inverse = Matrix.Identity(4)
L.give(handle, M['handle'])
L.sharpen(handle, 60.0)
print('HANDLE tris', len(handle.data.polygons), 'nm', L.nonmanifold(handle), 'dims', [round(v, 2) for v in handle.dimensions])
# pins: amber, press fit in the rod, turn in the body bores, head flush in the counterbore
for sx in (-1, 1):
    shaft = L.cyl('PIN_%d' % sx, 1.35, 8.4, (sx * 34.0, Y(L.PIN_DEPTH), L.PIN_Z), 'X', 24)
    head = L.cyl('PINHEAD_%d' % sx, 2.6, 0.8, (sx * 38.6, Y(L.PIN_DEPTH), L.PIN_Z), 'X', 32)
    L.cut(head, L.box('slot', 0.5, 3.6, 0.5, (sx * 38.9, Y(L.PIN_DEPTH), L.PIN_Z)))
    L.give(shaft, M['amber'])
    L.give(head, M['amber'])

# ------------------------------------------------------------------ FEET
for sx in (-1, 1):                               # glued rubber feet D9, 0.7 sunk into the pocket
    f = L.cyl('FOOT_F%d' % sx, 4.5, 2.2, (sx * 24.0, Y(45.0), 1.1), 'Z', 40)
    L.bevel(f, 0.3, 2, 40.0)
    L.bake(f)
    L.give(f, M['rubber'])
for sx in (-1, 1):                               # folding rear feet: stadium 9 wide, tip 6 mm behind the rear face, M3 hinge screw
    pv = bpy.data.objects.new('FOOT_PIVOT_R%d' % sx, None)
    pv.empty_display_type = 'PLAIN_AXES'
    pv.empty_display_size = 4.0
    pv.location = (sx * 28.0, Y(9.0), 0.0)
    L.link(pv)
    pts = []
    for i in range(21):
        a = math.pi * i / 20
        pts.append((4.5 * math.cos(a), 10.5 + 4.5 * math.sin(a)))
    for i in range(21):
        a = math.pi + math.pi * i / 20
        pts.append((4.5 * math.cos(a), 4.5 * math.sin(a)))
    ft = L.prism('FOOT_R%d' % sx, pts, 0.0, 1.5)
    L.cut(ft, L.cyl('fh', 1.65, 3.0, (0, 0, 0.75), 'Z', 24))
    L.cut(ft, L.cyl('fcb', 3.2, 1.0, (0, 0, 0.5), 'Z', 32))
    L.bevel(ft, 0.3, 2, 40.0)
    L.bake(ft)
    ft.parent = pv
    L.give(ft, M['rubber'])
    scr_h = L.cyl('FOOT_SCREW_head_R%d' % sx, 3.0, 0.8, (sx * 28.0, Y(9.0), 0.4), 'Z', 32, r2=2.9)
    scr_s = L.cyl('FOOT_SCREW_shank_R%d' % sx, 1.5, 5.4, (sx * 28.0, Y(9.0), 2.7 + 0.5), 'Z', 20)
    L.give(scr_h, M['steel'])
    L.give(scr_s, M['steel'])
    pv.rotation_euler = (0, 0, 0)               # deployed; folded = (0, 0, +-90 deg), see README

# ------------------------------------------------------------------ amber front inlay (glued into the 1.0 x 1.4 groove)
inl = L.box('ACCENT_INLAY', 53.6, 0.9, 1.2, (0, -27.0 + 0.45, Z0 + 17.0))
L.give(inl, M['amber'])
print('STAGE4 objects', len(bpy.data.objects))
