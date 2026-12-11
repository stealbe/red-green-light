"""Stage 3: front panel. Per lens: curved (shallow convex) fresnel lens, chrome parabolic reflector, rim + arched crescent visor (one part,
4 countersunk screws); one LED board on 4 standoffs with real LED / resistor / header models. Mounting holes are cut into the BODY."""
import sys, importlib, json, math, time
sys.path.insert(0, r'E:\Kolledge\red-green-light\design\blender')
import bpy
from mathutils import Vector, Matrix
import rlgl_lib as L
importlib.reload(L)
M = L.materials()
Z0, ZT, Y = L.Z0, L.ZT, L.Y
YF = -27.0                                   # front face
YI = -22.0                                   # inner face of the front wall
SEAT = -25.4                                 # lens flange seat floor (recess 1.6 deep)
R_front = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))   # STEP z (up) -> world -Y (front), STEP y -> world +Z


def kill_prefix(prefixes):
    for o in list(bpy.data.objects):
        if o.parent is None and o.name.startswith(prefixes):
            def k(x):
                for c in list(x.children):
                    k(c)
                L.remove(x)
            k(o)


kill_prefix(('LENS_', 'REFLECTOR_', 'VISOR_', 'LEDBOARD', 'FRONT_', 'P_led_5mm', 'P_res', 'P_hdr'))


def front_axis(ob, z):
    """Object built around local +Z -> world front (-Y), origin on the lens axis."""
    ob.rotation_euler = (math.pi / 2, 0, 0)
    ob.location = (0, 0, z)
    return ob


# ------------------------------------------------------------------ lens: shallow convex dome with fresnel steps (local z = 0 at the flange back face)
def lens_profile(r_lens=15.9, sag=1.0, rings=10, step=0.28):
    z_base = 1.2
    zd = lambda r: z_base + sag * (1.0 - (r / r_lens) ** 2)
    pts = [(0.0, -3.0), (r_lens, -3.0), (r_lens, 0.0), (17.0, 0.0), (17.0, z_base), (r_lens, z_base)]
    w = r_lens / rings
    for k in range(rings):
        ro, ri = r_lens - w * k, r_lens - w * (k + 1)
        if k == 0:
            pts.append((ro, zd(ro)))
        pts.append((ri, zd(ri) - (step if ri > 0.01 else 0.0)))
        if ri > 0.01:
            pts.append((ri, zd(ri)))
    return pts


# ------------------------------------------------------------------ chrome reflector: paraboloid cup, local z = 0 at the LED hole, z = 11 at the front rim
def reflector_profile(f=5.6, r0=2.9, r1=15.7, flange=18.4, t=1.2, n=26):
    zin = lambda r: r * r / (4 * f)
    inner = [(r0 + (r1 - r0) * i / n, zin(r0 + (r1 - r0) * i / n)) for i in range(n + 1)]
    z1 = zin(r1)
    pts = [(r0, zin(r0) - t)] + [(r, zin(r) - t) for r, _ in inner] + [(r1, z1 - t), (flange, z1 - t), (flange, z1), (r1, z1)]
    pts += [(r, z) for r, z in reversed(inner)]
    return pts


lens_pos = {}
for z, key in zip(L.LENS_Z, ('red', 'green')):
    mat = M['lens_' + key]
    # --- lens
    ln = L.lathe('LENS_' + key, lens_profile(), 96)
    ln.rotation_euler = (math.pi / 2, 0, 0)
    ln.location = (0, SEAT, z)
    L.give(ln, mat, smooth=True)
    # --- reflector (LED focus at z = 5.6 above the board)
    rf = L.lathe('REFLECTOR_' + key, reflector_profile(), 96)
    rf.rotation_euler = (math.pi / 2, 0, 0)
    rf.location = (0, -11.0, z)
    L.give(rf, M['chrome'], smooth=True)
    # --- rim + visor (one part)
    face = YF
    rim = L.cyl('rim', 20.2, 1.4, (0, face - 0.7, z), 'Y', 96)
    L.cut(rim, L.cyl('rim_in', 16.2, 6.0, (0, face - 0.7, z), 'Y', 96))
    lip = L.cyl('lip', 17.0, 0.4, (0, face + 0.2, z), 'Y', 96)             # presses the lens flange
    L.cut(lip, L.cyl('lip_in', 16.2, 2.0, (0, face + 0.2, z), 'Y', 96))
    vis_len = 13.6
    ytip = face - 1.4 - vis_len
    tube = L.cyl('tube', 20.2, vis_len + 0.6, (0, face - 1.4 - vis_len / 2 + 0.3, z), 'Y', 96)
    L.cut(tube, L.cyl('tube_in', 18.8, vis_len + 2.0, (0, face - 1.4 - vis_len / 2, z), 'Y', 96))
    # arched taper in plan: keep only what lies inside a circle through the tip (R = 20.83 centred 15 mm behind the tip)
    R = 20.83
    L.inter(tube, L.cyl('arch', R, 60.0, (0, ytip - 1.4 + R + 1.4 - 0.0, z), 'Z', 128))
    # crescent: remove the lower part below z - 3.5 (an arch, not a straight cut: a big cylinder along Y rounds the lower tips)
    low = L.box('low', 60.0, 40.0, 30.0, (0, face - 12.0, z - 3.5 - 15.0))
    L.cut(tube, low)
    vis = L.add(rim, tube)
    L.add(vis, lip)
    # countersunk rim screws M2 (4)
    cuts = []
    for k in range(4):
        a = math.radians(45 + 90 * k)
        px, pz = 19.0 * math.cos(a), z + 19.0 * math.sin(a)
        cuts.append(L.cyl('rs', 1.1, 4.0, (px, face - 0.7, pz), 'Y', 16))
        cuts.append(L.cyl('rsc', 1.1, 0.9, (px, face - 1.3, pz), 'Y', 16, r2=2.0))
    L.cut_all(vis, cuts)
    L.bevel(vis, 0.45, 2, 50.0)
    L.bake(vis)
    vis.name = 'VISOR_' + key
    L.give(vis, M['hood'])
    L.sharpen(vis, 40.0)
    lens_pos[key] = z
    # screws
    for k in range(4):
        a = math.radians(45 + 90 * k)
        px, pz = 19.0 * math.cos(a), z + 19.0 * math.sin(a)
        sh = L.cyl('FRONT_screw_%s_%d' % (key, k), 1.0, 5.0, (px, face + 1.0, pz), 'Y', 16)
        hd = L.cyl('FRONT_screwhead_%s_%d' % (key, k), 1.9, 0.8, (px, face - 1.0, pz), 'Y', 24, r2=1.0)
        L.give(sh, M['steel'])
        L.give(hd, M['steel'])

# ------------------------------------------------------------------ BODY: reflector ears holes (M2) next to each lens
body = bpy.data.objects['BODY']
ear = []
for z in L.LENS_Z:
    for sx in (-1, 1):
        ear.append(L.cyl('ear_hole', 0.9, 4.2, (sx * 21.5, YI - 1.9, z), 'Y', 16))
L.cut_all(body, ear)
L.sharpen(body, 35.0)

# ------------------------------------------------------------------ LED board
zc = (L.LENS_Z[0] + L.LENS_Z[1]) / 2
PCB_Y0 = -8.0                                # front face of the LED board (toward the lenses); it is 1.6 thick toward the rear
pcb = L.rbox('LEDBOARD_PCB', 58.0, 1.6, 92.0, (0, PCB_Y0 + 0.8, zc), 3.0)
holes = [L.cyl('h', 1.1, 3.0, (sx * 25.5, PCB_Y0 + 0.8, z), 'Y', 20) for sx in (-1, 1) for z in (42.5, 126.5)]
L.cut_all(pcb, holes)
L.give(pcb, M['pcb'])
# M2 screws holding the board to the standoffs
for sx in (-1, 1):
    for z in (42.5, 126.5):
        hd = L.cyl('FRONT_pcbscrew_head', 1.9, 1.2, (sx * 25.5, PCB_Y0 + 1.6 + 0.6, z), 'Y', 24)
        sh = L.cyl('FRONT_pcbscrew_shank', 1.0, 7.6, (sx * 25.5, PCB_Y0 + 1.6 - 3.8, z), 'Y', 16)
        L.give(hd, M['steel'])
        L.give(sh, M['steel'])

# real parts: 5 mm LEDs at the reflector focus, two series resistors on the rear side, 4-pin header on the top edge
mn, mx = L._load('led_5mm')[1:]
print('LED glb bbox (glb frame) y_m %.2f..%.2f  -> STEP z %.2f..%.2f' % (mn.y, mx.y, -mx.y, -mn.y))
for z in L.LENS_Z:
    L.place('led_5mm', None, (-1.47, PCB_Y0, z), R_front, label='FRONT_LED')       # LED origin is pin 1: body centre is +1.47
for z, sx in ((122.0, 1), (106.0, -1)):             # above the bulkhead (z > 98.4) so nothing touches it
    L.place('res_0207', None, (sx * 18.0 - 3.8, PCB_Y0 + 1.6, z), Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0))), label='FRONT_RES')
bpy.context.view_layer.update()
for o in bpy.data.objects:
    if o.name.startswith('FRONT_LED') or o.name.startswith('FRONT_RES'):
        b = L.world_bbox(o)
        print(o.name, [round(v, 2) for v in b[0]], [round(v, 2) for v in b[1]])
