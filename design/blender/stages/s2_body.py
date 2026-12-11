"""Stage 2: BODY (one print). Open rear (cover on 4 screws), battery bulkhead with peg holes, board cradles with PCB slots,
LED-board standoffs, top skin pockets over the board ends, real connector openings, handle groove from the handle path,
hinge bores, feet pockets, rear-foot hinge bores, lens seats and rim screw holes."""
import sys, importlib, json, math, time
sys.path.insert(0, r'E:\Kolledge\red-green-light\design\blender')
import bpy
from mathutils import Vector
import rlgl_lib as L
importlib.reload(L)
M = L.materials()
lay = json.load(open(L.ROOT + r'\layout.json'))
t0 = time.time()


def tick(msg):
    print('%6.1fs  %s' % (time.time() - t0, msg), flush=True)


Z0, ZT, Y = L.Z0, L.ZT, L.Y
TIP, POCK = lay['tip_z'], lay['pocket_z']
for n in ('BODY',):
    o = bpy.data.objects.get(n)
    if o:
        L.remove(o)

# ------------------------------------------------------------------ shell
body = L.prism('BODY', L.rrect(78.0, 54.0, 11.0, seg=14), Z0, ZT)
L.bevel(body, 1.6, 3, 25.0)
L.bake(body)
L.cut(body, L.box('rear_cut', 90, 8, 200, (0, 28.0, 84.0)))                       # body ends at y = 24, the cover fills 24..27
L.cut(body, L.prism('cavity', L.rrect(68.0, 52.0, 6.0, seg=10, cy=4.0), Z0 + 5, ZT - 5))
tick('shell + cavity')

# ------------------------------------------------------------------ unions (material that must exist before the cuts)
U = []
# cover screw bosses (cavity corners, merge with the side wall and floor / ceiling)
for sx in (-1, 1):
    for z in (Z0 + 9.0, ZT - 9.0):
        U.append(L.cyl('boss', 4.2, 6.0, (sx * 30.0, 21.0, z), 'Y', 32))        # 6 long: the battery holders reach y = 17.9
# battery bulkhead (holders sit against its rear face, pegs go into it) with ribs under the board cradles
U.append(L.box('bulkhead', 69.0, 5.0, 92.4, (0, -0.9, 52.2)))
# RX shelf bridging both side walls (above the battery holders)
U.append(L.box('shelf', 69.0, 14.4, 2.4, (0, 13.2, 97.2)))
# cradles: (x0, x1, y0, y1, z_base, z_top)
rx_pcb_bot = lay['boards']['RX']['min'][2] + 6.2           # YD PCB starts 6.2 above the antenna tip
CR = [
    ('RX_a', -14.4, -8.4, 7.6, 20.4, 98.4, 112.0),      # blocks with a channel for each 22-pin header: the headers stand on the channel floor
    ('RX_b', 11.4, 17.4, 7.6, 20.4, 98.4, 112.0),
    ('CTRL_a', -21.6, -17.1, -3.4, 3.4, 98.4, lay['boards']['CTRL']['min'][2] + 2.0),
    ('CTRL_b', 1.4, 5.5, -3.4, 3.4, 98.4, lay['boards']['CTRL']['min'][2] + 2.0),
    ('MOD_a', 7.0, 10.5, -3.4, 3.4, 98.4, lay['boards']['CHG']['min'][2] + 2.0),
    ('MOD_b', 22.5, 26.0, -3.4, 3.4, 98.4, lay['boards']['CHG']['min'][2] + 2.0),
]
for n, x0, x1, y0, y1, zb, zt in CR:
    U.append(L.box('cr_' + n, x1 - x0, y1 - y0, zt - zb, ((x0 + x1) / 2, (y0 + y1) / 2, (zb + zt) / 2)))
# LED board standoffs from the front wall inner face
for sx in (-1, 1):
    for z in (42.5, 126.5):
        U.append(L.cyl('post', 2.6, 14.5, (sx * 25.5, -15.25, z), 'Y', 32))
# handle groove boss (keeps 3.6 mm of material under the groove), buzzer ring, control-board posts
U.append(L.prism('groove_boss', L.strip(L.u_path(), 4.3), ZT - 9.0, ZT - 4.9))
ring = L.cyl('bz_ring', 7.0, 5.6, (-20.5, 13.0, 158.8), 'Z', 48)
L.cut(ring, L.cyl('bz_ring_in', 6.25, 7.0, (-20.5, 13.0, 158.8), 'Z', 48))
U.append(ring)
for x in (7.6, 25.8):
    U.append(L.cyl('cpost', 1.25, 2.1, (x, -5.45, 160.55), 'Z', 24))      # outside the LED / slider band
L.add_all(body, U)
tick('unions (%d parts)' % len(U))

# ------------------------------------------------------------------ cuts
C = []
# --- cradle PCB slots
slots = [('CTRL', -21.6, 5.5, -0.4, 1.6, lay['boards']['CTRL']['min'][2] + 2.0),
         ('MOD', 7.0, 26.0, 0.0, 1.6, lay['boards']['CHG']['min'][2] + 2.0)]
for n, x0, x1, y0, y1, zt in slots:
    C.append(L.box('slot_' + n, x1 - x0 + 2, y1 - y0, 4.2, ((x0 + x1) / 2, (y0 + y1) / 2, zt - 2.0)))
for xc in (-11.2, 14.2):                                  # RX header channels (header 2.55 wide, 0.25 clearance each side)
    C.append(L.box('rx_chan', 3.05, 12.2, 20.0, (xc, 13.5, 108.2 + 10.0)))
C.append(L.box('rx_slot', 29.0, 1.5, 6.5, (1.5, 16.1, 109.75)))      # RX PCB slot through both blocks
# --- cover screw holes (M3 self tapping 2.6)
for sx in (-1, 1):
    for z in (Z0 + 9.0, ZT - 9.0):
        C.append(L.cyl('boss_hole', 1.3, 5.8, (sx * 30.0, 21.7, z), 'Y', 20))     # 5.2 deep, M3 self tapping
# --- battery bulkhead: cable window and peg holes of the two Keystone 1042 holders
C.append(L.rbox('bk_window', 19.0, 7.0, 76.0, (0, -0.9, 52.0), 3.0))
for sx in (-1, 1):
    xh, zh = sx * 22.7, 50.0
    for xs, ys, d in ((-35.8, 8.0, 1.6), (-27.6, -8.0, 3.6), (27.6, 8.0, 3.6)):
        C.append(L.cyl('peg_hole', (d + 0.3) / 2, 4.3, (xh + ys, 0.05, zh + xs), 'Y', 20))      # open at the bulkhead face (y 1.6), 3.7 deep
# --- front lens seats: through hole, flange recess, 4 rim screw holes, reflector clearance
for z in L.LENS_Z:
    C.append(L.cyl('lens_hole', 16.0, 7.0, (0, -24.5, z), 'Y', 64))
    C.append(L.cyl('lens_seat', 17.2, 2.2, (0, -26.4, z), 'Y', 64))
    for k in range(4):
        a = math.radians(45 + 90 * k)
        C.append(L.cyl('rim_screw', 0.9, 4.4, (19.0 * math.cos(a), -25.0, z + 19.0 * math.sin(a)), 'Y', 16))
# LED board standoff screw holes (M2 self tapping)
for sx in (-1, 1):
    for z in (42.5, 126.5):
        C.append(L.cyl('post_hole', 0.9, 6.5, (sx * 25.5, -10.75, z), 'Y', 16))
# front amber accent groove (inlay is a separate part)
C.append(L.box('accent_groove', 54.0, 1.0, 1.4, (0, -27.0 + 0.4, Z0 + 17.0)))
tick('lower/front cuts prepared (%d)' % len(C))

# --- top skin: pockets under the board ends (skin 1.4), RX/CTRL/CHG connector openings and plug wells
C.append(L.box('pocket_ctrl_mod', 49.6, 6.2, 4.2, (2.2, 2.1, 163.0)))
C.append(L.box('pocket_rx', 29.2, 12.4, 4.2, (1.5, 14.4, 163.0)))
for p in lay['ports']:
    cx, cy = (p['x0'] + p['x1']) / 2, (p['y0'] + p['y1']) / 2
    w, h = p['x1'] - p['x0'] + 0.3, p['y1'] - p['y0'] + 0.3
    C.append(L.rbox('port_' + p['board'], w, h, 8.0, (cx, cy, ZT - 1.0), min(1.3, h / 2 - 0.05) if p['board'] == 'RX' else 0.5))
C.append(L.rbox('well_rx', 24.1, 7.4, 2.0, (1.4, 17.7, ZT - 0.9 + 1.0), 1.2))
for x in (-8.0, 16.5):
    C.append(L.rbox('well_micro', 10.0, 5.4, 2.0, (x, 2.63, ZT - 0.9 + 1.0), 1.0))
# control row (hung PCB): slider window, two light pipe holes, all through the 5 mm ceiling
C.append(L.rbox('slider_win', 8.0, 2.8, 8.0, (20.8, -3.25, ZT - 2.0), 0.6))
for x in (10.2, 14.2):
    C.append(L.cyl('pipe_hole', 1.6, 8.0, (x, -3.25, ZT - 2.0), 'Z', 24))
# buzzer pocket (skin 1.2) with the 7 grille holes D1.0 and the decorative ring groove
C.append(L.cyl('bz_pocket', 6.2, 4.6, (-20.5, 13.0, 163.0), 'Z', 48))
gx, gy = -20.5, 13.0
for k in range(7):
    a = math.radians(60 * (k - 1))
    r = 0.0 if k == 0 else 2.6
    C.append(L.cyl('grille', 0.5, 4.0, (gx + r * math.cos(a), gy + r * math.sin(a), ZT - 1.0), 'Z', 16))
ringg = L.cyl('ring_g', 5.0, 1.0, (gx, gy, ZT - 0.25), 'Z', 64)
L.cut(ringg, L.cyl('ring_g_in', 4.6, 2.0, (gx, gy, ZT - 0.25), 'Z', 64))
C.append(ringg)
# --- handle groove from the handle path + round ends at the pivots, hinge bores and pin-head counterbores
C.append(L.prism('groove', L.strip(L.u_path(), L.GROOVE_W / 2), ZT - 5.6, ZT + 1.0))      # 5.6 deep: 0.2 mm under the 5 mm rod
for sx in (-1, 1):
    C.append(L.cyl('groove_end', L.GROOVE_W / 2, 6.8, (sx * L.PIN_X_ABS, Y(L.PIN_DEPTH), ZT - 2.2), 'Z', 32))
    C.append(L.cyl('pin_bore', 1.5, 11.0, (sx * 34.2, Y(L.PIN_DEPTH), L.PIN_Z), 'X', 24))
    C.append(L.cyl('pin_cbore', 2.7, 1.6, (sx * 39.0, Y(L.PIN_DEPTH), L.PIN_Z), 'X', 32))
# --- underside: front foot pockets (glued rubber D9), rear fold-foot hinge bores (M3)
for sx in (-1, 1):
    C.append(L.cyl('foot_pocket', 4.7, 0.7, (sx * 28.0, Y(45.0), Z0 + 0.25), 'Z', 40))
    C.append(L.cyl('hinge_bore', 1.6, 4.2, (sx * 28.0, Y(9.0), Z0 + 1.9), 'Z', 24))
tick('all cutters prepared (%d)' % len(C))
L.cut_all(body, C)
tick('boolean done')

L.give(body, M['graphite'])
L.sharpen(body, 35.0)
mn, mx = L.world_bbox(body)
print('BODY bbox', [round(v, 2) for v in mn], [round(v, 2) for v in mx])
print('BODY tris', len(body.data.polygons), 'non-manifold edges', L.nonmanifold(body))
