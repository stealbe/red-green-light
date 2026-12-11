"""Stage 5: everything that sits on the body mounts. Battery holders on the bulkhead pegs + 18650 cells, buzzer in its ring,
control PCB (slider + 2 LEDs) screwed to the ceiling posts, light pipes, slider knob, engraved-look labels on the top face."""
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


kill_prefix(('HOLDER_', 'CELL_', 'BUZZER', 'CTRLPCB', 'PIPE_', 'SLIDER', 'LABEL', 'TOP_'))

# ------------------------------------------------------------------ battery holders (open to the rear, pegs into the bulkhead) + cells
R_h = Matrix(((0, 1, 0), (0, 0, 1), (1, 0, 0)))
for sx in (-1, 0, 1):                                   # THREE 18650 cells side by side
    xh, zh = sx * 23.0, 50.0
    L.place('holder_18650', None, (xh, 1.6, zh), R_h, label='HOLDER_%d' % sx)
    cell = L.cyl('CELL_%d' % sx, 9.15, 65.0, (xh, Y(16.3), zh), 'Z', 64)
    L.give(cell, M['cell'], smooth=True)
    for dz, nm, rr in ((32.9, 'plus', 3.8), (-32.9, 'minus', 8.8)):
        cap = L.cyl('CELL_%s_%d' % (nm, sx), rr, 0.8, (xh, Y(16.3), zh + dz), 'Z', 40)
        L.give(cap, M['steel'])

# ------------------------------------------------------------------ buzzer in the ring under the grille (top touches the 1.2 mm skin)
# KiCad buzzer: body z 0..9.5, leads z -3..0, body centre 3.8 mm from the origin in x. Body top touches the 1.2 mm skin.
bz = L.place('buzzer', None, (18.5 - 3.8, 8.0, 155.2), None, label='BUZZER')           # body top 164.7 = 0.9 mm roof under the recess floor

# ------------------------------------------------------------------ control PCB hung under the ceiling on two posts (components face up)
zb_top = 159.5
cpcb = L.prism('CTRLPCB', L.rrect(22.0, 7.4, 1.0, seg=8, cx=16.0, cy=-2.95), zb_top - 1.6, zb_top)
L.cut_all(cpcb, [L.cyl('h', 1.0, 3.0, (x, -0.8, zb_top - 0.8), 'Z', 20) for x in (6.4, 25.8)])
L.give(cpcb, M['pcb'])
for x in (6.4, 25.8):
    s = L.cyl('CTRLPCB_screw_head', 1.6, 1.2, (x, -0.8, zb_top - 1.6 - 0.6), 'Z', 24)
    sh = L.cyl('CTRLPCB_screw_shank', 0.9, 6.0, (x, -0.8, zb_top + 0.5), 'Z', 16)
    L.give(s, M['steel'])
    L.give(sh, M['steel'])
# slider (real PCM12 model, lever along x) and two charge/status LEDs 0603 on the board
L.place('switch_pcm12', None, (20.0, -3.25, zb_top), None, anchor='bbox_xy', label='SLIDER_PCM12')
for x, nm in ((10.2, 'green'), (14.2, 'amber')):
    L.place('led0603', None, (x, -3.25, zb_top), None, label='CTRLPCB_LED_' + nm)
# light pipes (clear) from the 0603 LEDs up through the ceiling, domed flush cap with a chrome bezel ring
TP = ZT - 0.9                                            # the whole top panel is recessed 0.9 mm: this is its floor
for x, key in ((10.2, 'green'), (14.2, 'amber')):
    pipe = L.cyl('PIPE_' + key, 1.1, 6.2, (x, -3.25, ZT - 4.3), 'Z', 32)
    cap = L.cyl('PIPE_cap_' + key, 1.1, 0.5, (x, -3.25, ZT - 1.2), 'Z', 32, r2=0.95)
    L.give(pipe, M['pipe'])
    L.give(cap, M['led_' + key])
# ONE stadium bezel around both light pipes (two round rings overlapped each other)
pill = L.cyl('PIPE_bezel', 1.8, 0.5, (10.2, -3.25, TP + 0.25), 'Z', 40)                     # smaller: it used to reach over the recess edge (y -5.5)
pill = L.add(pill, L.cyl('pb2', 1.8, 0.5, (14.2, -3.25, TP + 0.25), 'Z', 40))
pill = L.add(pill, L.box('pb3', 4.0, 3.6, 0.5, (12.2, -3.25, TP + 0.25)))
for x in (10.2, 14.2):
    L.cut(pill, L.cyl('pbi', 1.25, 2.0, (x, -3.25, TP + 0.25), 'Z', 40))
L.give(pill, M['steel2'])
# slider knob: printed amber cap on the lever, stem through the window
stem = L.box('SLIDER_stem', 2.2, 1.6, 3.8, (18.5, -3.25, ZT - 3.9))        # 2-position switch: the knob sits at the OFF end, not in the middle
knob = L.rbox('SLIDER_knob', 4.2, 2.6, 1.4, (18.5, -3.25, ZT - 0.2), 0.5)
L.give(stem, M['amber'])
L.give(knob, M['amber'])

# ------------------------------------------------------------------ labels (raised 0.2 mm paint-look lettering, 1.6 mm high)
labels = [('PC', 1.8, 4.1), ('CHG', 1.8, 11.8), ('PWR', 20.0, 0.2), ('OK', 9.4, 0.2), ('CHG', 14.0, 0.2)]      # text sits on the recess floor
lab_objs = []
for txt, x, y in labels:
    cu = bpy.data.curves.new('lb', 'FONT')
    cu.body = txt
    cu.size = 1.7
    cu.align_x = 'CENTER'
    cu.extrude = 0.1
    ob = bpy.data.objects.new('LABEL_' + txt, cu)
    ob.location = (x, y, ZT - 0.9)
    L.link(ob)
    lab_objs.append(ob)
bpy.context.view_layer.update()
meshes = []
for ob in lab_objs:
    me = L.mesh_from(ob)
    n = bpy.data.objects.new(ob.name + '_m', me)
    n.matrix_world = ob.matrix_world.copy()
    L.link(n)
    meshes.append(n)
    L.remove(ob)
lab = L.join('LABELS', meshes)
L.give(lab, M['label'])
print('LABELS tris', len(lab.data.polygons))

# ------------------------------------------------------------------ a few measurements
bpy.context.view_layer.update()
for nm in ('HOLDER_-1', 'HOLDER_0', 'HOLDER_1', 'BUZZER', 'SLIDER_PCM12'):
    o = bpy.data.objects.get(nm)
    if o:
        b = L.world_bbox(o)
        print('BB', nm, [round(v, 2) for v in b[0]], [round(v, 2) for v in b[1]])
