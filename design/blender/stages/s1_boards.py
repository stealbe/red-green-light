"""Stage 1: boards stand one behind the other (depth), USB end up, connector mouths 1.7 mm below the top face.
Writes layout.json with the real connector footprints for the body stage."""
import sys, importlib, math, json, re
sys.path.insert(0, r'E:\Kolledge\red-green-light\design\blender')
import bpy
from mathutils import Vector, Matrix
import rlgl_lib as L
importlib.reload(L)
L._CACHE.clear()
M = L.materials()


def kill(x):
    for ch in list(x.children):
        kill(ch)
    L.remove(x)


for n in ('RX_BOARD', 'CTRL_BOARD', 'MOD_BOARD'):
    o = bpy.data.objects.get(n)
    if o:
        kill(o)

ZT = L.ZT
TIP_Z = ZT - 0.9                 # connector mouth plane (plug well 0.9 deep)
POCKET_Z = ZT - 1.4              # underside of the 1.4 mm skin above the board ends


# ---------------------------------------------------------------- RX: YD ESP32-S3 (real STEP model), components toward the rear
R_rx = Matrix(((0, 1, 0), (0, 0, 1), (1, 0, 0)))
fr_rx = L.frame('RX_BOARD', (1.5, L.Y(10.4), TIP_Z), R_rx)
L.place('yd_esp32_s3', fr_rx, (0, 0, 0), None, std=False, anchor='yd', label='RX_YD_ESP32S3')


# ---------------------------------------------------------------- CTRL: DevKitC V4 class board from the official WROOM-32E and KiCad parts
def build_ctrl(parent):
    Lb = 54.4
    pcb = L.box('CTRL_PCB', 27.9, Lb, 1.6, (0, 0, -0.8))
    L.give(pcb, M['pcb'])
    L.bevel(pcb, 0.4, 2, 40)
    L.bake(pcb)
    pcb.parent = parent
    yb = lambda yf: -(yf + 20.13)
    xb = lambda xf: 12.7 - xf
    L.place('wroom32e', parent, (xb(3.7), yb(-18.59), 0.0), L.Rz(180), label='CTRL_WROOM32E')
    for sx in (-1, 1):
        L.place('header_1x19', parent, (sx * 12.7, 0.0, 2.5), L.Rx(180), anchor='bbox_xy', label='CTRL_HDR_%d' % sx)
    L.place('usb_micro', parent, (xb(12.7), yb(-44.75), 0.0), L.Rz(180), label='CTRL_USB_MICRO')
    top = [('led0603', 12.76, 19.93), ('r0402', 20.78, 45.82), ('r0402', 11.15, 28.07), ('d_sod323', 21.37, 20.07), ('r0402', 14.9, 22.8),
           ('r0402', 13.26, 25.57), ('tact_tl3342', 18.12, 33.53), ('d_sod523', 16.94, 19.87), ('d_sod523', 8.53, 19.91), ('r0402', 17.39, 25.57),
           ('c0402', 8.77, 25.56), ('r0402', 20.81, 22.76), ('c0402', 4.07, 29.12), ('sot23', 4.92, 42.36), ('r0402', 17.76, 22.79),
           ('sot23', 20.38, 42.42), ('c0402', 4.48, 25.57), ('c0402', 4.47, 22.9), ('tact_tl3342', 7.17, 33.5), ('d_sod523', 4.42, 20.03),
           ('c0402', 11.85, 22.78), ('r0402', 5.1, 45.87), ('r0402', 20.95, 25.57), ('r0402', 14.11, 28.07), ('c0402', 22.4, 28.94), ('c0402', 8.6, 22.82)]
    bottom = [('c0402', 19.0, 21.68), ('qfn28', 12.65, 31.7), ('c0402', 19.1, 24.63), ('sot223', 12.63, 22.99)]
    for n, x, y in top:
        L.place(n, parent, (xb(x), yb(-y), 0.0), L.Rz(180))
    for n, x, y in bottom:
        L.place(n, parent, (xb(x), yb(-y), -1.6), L.Rx(180) @ L.Rz(180))


R_ct = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))
fr_ct = L.frame('CTRL_BOARD', (-8.0, L.Y(25.6), TIP_Z - 27.2 - 1.19), R_ct)
build_ctrl(fr_ct)


# ---------------------------------------------------------------- charge module: IP5306 class 20 x 34 board, micro-USB up
def build_module(parent):
    Lm, Wm = 34.0, 20.0
    pcb = L.box('MOD_PCB', Wm, Lm, 1.2, (0, 0, -0.6))
    L.give(pcb, M['pcb_blue'])
    L.bevel(pcb, 0.3, 2, 40)
    L.bake(pcb)
    pcb.parent = parent
    L.place('usb_micro', parent, (0, Lm / 2 - 2.59, 0.0), L.Rz(180), label='MOD_USB_MICRO')
    L.place('soic8', parent, (-3.0, 4.0, 0.0), L.Rz(90), label='MOD_SOIC8')
    ind = L.box('MOD_INDUCTOR', 6.6, 6.6, 3.0, (4.0, -4.0, 1.5))
    L.bevel(ind, 0.4, 2, 40)
    L.bake(ind)
    L.give(ind, M['dark'])
    ind.parent = parent
    for i, (x, y) in enumerate(((4.5, 6.5), (-6.5, -2.0), (-6.5, -7.0), (6.0, 9.0))):
        L.place('c0402', parent, (x, y, 0.0), None, label='MOD_C%d' % i)
    for i, (x, y) in enumerate(((7.5, -11.0), (4.5, -11.0))):
        L.place('led0603', parent, (x, y, 0.0), None, label='MOD_LED%d' % i)


fr_md = L.frame('MOD_BOARD', (16.5, L.Y(25.6), TIP_Z - 18.2), R_ct)
build_module(fr_md)
bpy.context.view_layer.update()


# ---------------------------------------------------------------- measure the real connector footprints
def meshes_under(root):
    out = []

    def walk(o):
        if o.type == 'MESH':
            out.append(o)
        for c in o.children:
            walk(c)
    walk(root)
    return out


def bbox(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return Vector((min(p[i] for p in pts) for i in range(3))), Vector((max(p[i] for p in pts) for i in range(3)))


ports = []
for label, fr in (('RX', fr_rx), ('CTRL', fr_ct), ('CHG', fr_md)):
    for o in meshes_under(fr):
        if re.search(r'USB', o.name, re.I):
            mn, mx = bbox(o)
            if mx.z > TIP_Z - 2.0:
                ports.append(dict(board=label, name=o.name, x0=round(mn.x, 3), x1=round(mx.x, 3), y0=round(mn.y, 3), y1=round(mx.y, 3), z0=round(mn.z, 3), z1=round(mx.z, 3)))
boards = {}
for label, fr in (('RX', fr_rx), ('CTRL', fr_ct), ('CHG', fr_md)):
    mn = Vector((1e9,) * 3)
    mx = Vector((-1e9,) * 3)
    for o in meshes_under(fr):
        a, b = bbox(o)
        mn = Vector(map(min, mn, a))
        mx = Vector(map(max, mx, b))
    boards[label] = dict(min=[round(v, 3) for v in mn], max=[round(v, 3) for v in mx])
lay = dict(tip_z=TIP_Z, pocket_z=POCKET_Z, ports=ports, boards=boards)
json.dump(lay, open(L.ROOT + r'\layout.json', 'w'), indent=1)
for p in ports:
    print('PORT %-5s %-34s x %7.2f..%7.2f y %6.2f..%6.2f z %7.2f..%7.2f' % (p['board'], p['name'][:34], p['x0'], p['x1'], p['y0'], p['y1'], p['z0'], p['z1']))
for k, v in boards.items():
    print('BOARD', k, v['min'], v['max'])
