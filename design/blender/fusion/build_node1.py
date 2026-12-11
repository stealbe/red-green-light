"""Fusion: Node TX (transmitter) enclosure, a SEPARATE document. All mm, z up, ground z = 0, front = -y.
Dimensions from the concept drawing (design/landing_peview 'RLGL - hardware'): sleeve 46 x 32 x ~100, lid to n=112, antenna to n=243, total 257, puck D90.
n = height above the puck top (puck top z = 14).  Runs INSIDE Fusion."""
import adsk.core, adsk.fusion, math, time

N11 = {}
exec(open(r'E:/Kolledge/red-green-light/design/blender/fusion/build_fusion11.py', encoding='utf-8-sig').read(), N11)
globals().update({k: v for k, v in N11.items() if not k.startswith('__') and k not in ('run',)})
COLS.update({'sleeve': (39, 40, 43), 'lidc': (53, 54, 57), 'puck': (28, 28, 31), 'ringc': (60, 200, 255), 'ant': (20, 20, 22), 'brass': (200, 160, 60), 'pcbk': (25, 27, 29),
             'clear': (225, 235, 240), 'white': (232, 232, 226)})

W, D, RC = 46.0, 32.0, 12.0          # sleeve outer, corner radius (plan)
WALL = 1.6
N0 = 14.0                            # puck top
Z_BASE0, Z_SL0, Z_SL1, Z_LID1 = N0, N0 + 4.0, N0 + 104.0, N0 + 112.0      # base 14, sleeve 18..118, lid ..126
Z_TIP = N0 + 20.0                    # USB tip of the board = 34
BX = 5.1                             # board centre x: puts the WS2812 on the node axis
RING_Z = 53.6                        # WS2812 height (board: tip + 19.6)
BY = -8.0                            # the ESP32 board is moved FORWARD by 8 mm to make room for an 18650 and the charger module behind it
CELL_C = (-11.8, 4.6)                # 18650 axis (x, y): 0.3 mm from the left wall, behind the board's rear ribs
CELL_Z0 = 24.7                       # cell bottom (sits on the shelf)
CELL_L = 65.2
MOD_X0, MOD_X1 = -2.4, 17.6          # charger module 20 x 34 (IP5306 class), plate normal along y
MOD_Z0, MOD_Z1 = Z_TIP, Z_TIP + 25.0      # real IP5306 USB-C module: 20 x 25 x 4.5 mm
PORT_X, PORT_Z = 8.0, 28.0          # rear charging socket (USB-C female panel mount) in the rear wall
MOD_PY0 = -2.6                       # module PCB y -2.6 .. -1.4, components toward the front (-y) like the board
DOT_X, DOT_Z = 7.7, RING_Z - 22.0    # power light-pipe dot: over the red LED, 22 mm below the ring (as in the concept image)


def rr(w, d, r, z0, z1, cx=0.0, cy=0.0):
    """rounded rectangle prism (plan w x d, corner radius r), z0..z1"""
    a = bx_(cx - w / 2, cx + w / 2, cy - d / 2 + r, cy + d / 2 - r, z0, z1)
    union(a, bx_(cx - w / 2 + r, cx + w / 2 - r, cy - d / 2, cy + d / 2, z0, z1))
    for sx in (-1, 1):
        for sy in (-1, 1):
            union(a, rod((cx + sx * (w / 2 - r), cy + sy * (d / 2 - r), z0), (cx + sx * (w / 2 - r), cy + sy * (d / 2 - r), z1), r))
    return a


def put(comp, name, body, col):
    b = comp.bRepBodies.add(body)
    b.name = name
    b.attributes.add('rlgl', 'color', col)
    return b


def fillet_top(comp, body, z_top, radius_cm):
    es = adsk.core.ObjectCollection.create()
    for e in body.edges:
        if abs(e.startVertex.geometry.z - z_top / 10.0) < 0.001 and abs(e.endVertex.geometry.z - z_top / 10.0) < 0.001:
            bb = e.boundingBox
            if bb.maxPoint.x > 2.29 or bb.minPoint.x < -2.29 or bb.maxPoint.y > 1.59 or bb.minPoint.y < -1.59:      # outer outline only (not the screw / SMA holes)
                es.add(e)
    fi = comp.features.filletFeatures.createInput()
    fi.addConstantRadiusEdgeSet(es, adsk.core.ValueInput.createByReal(radius_cm), True)
    comp.features.filletFeatures.add(fi)


def sleeve():
    s = rr(W, D, RC, Z_SL0, Z_SL1)
    cut(s, rr(W - 2 * WALL, D - 2 * WALL, RC - WALL, Z_SL0 - 0.1, Z_SL1 + 0.1))
    # board slots: two ribs per side (front/back of the board plane y 0..1), the board edge enters 1.0 mm
    zr0, zr1 = Z_TIP - 4.0, Z_TIP + 66.0
    xl, xr = BX - 14.0, BX + 14.0                     # board edges
    for (x0, x1, zrear) in ((-W / 2 + WALL - 0.2, xl + 1.0, Z_TIP), (xr - 1.0, W / 2 - WALL + 0.2, Z_TIP + 10.0)):
        union(s, bx_(x0, x1, BY - 2.1, BY - 0.1, Z_TIP, zr1))        # front rib
        union(s, bx_(x0, x1, BY + 1.1, BY + 3.1, zrear, zr1))        # rear rib (right one starts 10 mm higher: the supply wires reach the board's holes below it)
    for (x0, x1) in ((-W / 2 + WALL - 0.2, xl + 2.9), (xr - 2.9, W / 2 - WALL + 0.2)):
        union(s, bx_(x0, x1, BY - 2.1, BY + 3.1, zr0, Z_TIP))         # seat blocks under the board's lower corners
    # ---- 18650 bay (left, behind the board): floor shelf, side plate, rear pad, divider web
    cx, cy = CELL_C
    union(s, bx_(-W / 2 + WALL - 0.2, -1.6, -4.5, D / 2 - WALL + 0.2, Z_SL0 + 4.0, CELL_Z0 - 0.15))        # shelf the cell stands on (the nickel tab is 0.15 thick)
    union(s, bx_(-1.8, -0.6, MOD_PY0 + 1.2 + 0.2, D / 2 - WALL + 0.2, Z_SL0 + 4.0, CELL_Z0 + CELL_L - 4.0))  # divider web between the cell and the module (1.2 mm: three perimeters)
    # ---- charger module bay: rear plate behind the module PCB, two edge tabs on the component side, seat blocks under the module
    union(s, bx_(-3.0, W / 2 - WALL + 0.2, MOD_PY0 + 1.2 + 0.2, MOD_PY0 + 1.2 + 1.8, MOD_Z0, MOD_Z1 + 2.0))
    union(s, bx_(MOD_X0 - 1.0, MOD_X0, MOD_PY0 - 3.0, MOD_PY0 + 1.4, MOD_Z0 + 4.0, MOD_Z1 - 4.0))
    union(s, bx_(MOD_X1, MOD_X1 + 1.0, MOD_PY0 - 3.0, MOD_PY0 + 1.4, MOD_Z0 + 4.0, MOD_Z1 - 4.0))
    union(s, bx_(MOD_X0 - 1.0, MOD_X0 + 2.0, MOD_PY0 - 3.0, MOD_PY0 + 1.4 + 1.8, MOD_Z0 - 2.0, MOD_Z0))
    union(s, bx_(MOD_X1 - 2.0, MOD_X1 + 1.0, MOD_PY0 - 3.0, MOD_PY0 + 1.4 + 1.8, MOD_Z0 - 2.0, MOD_Z0))
    # M3 insert bosses at the top (the lid screws)
    for sx in (-1, 1):
        union(s, rod((sx * 17.0, 0.0, Z_SL1 - 12.0), (sx * 17.0, 0.0, Z_SL1), 4.5))
        union(s, rod((sx * 17.0, 0.0, Z_SL1 - 16.5), (sx * 17.0, 0.0, Z_SL1 - 12.0), 0.4, 4.5))                    # 45 deg cone under the boss: prints without support
        union(s, bx_(min(sx * 17.0, sx * 21.8), max(sx * 17.0, sx * 21.8), -3.0, 3.0, Z_SL1 - 12.0, Z_SL1))           # web to the wall (the boss only touched it tangentially)
        cut(s, rod((sx * 17.0, 0.0, Z_SL1 - 6.5), (sx * 17.0, 0.0, Z_SL1 + 0.1), 2.2))        # insert hole D4.4, 6.5 deep
    # openings
    # rear: NO open window any more; one rounded USB-C opening 9.3 x 3.6 for the charging socket
    # the connector shell measured on a section of the model: 8.94 x 3.21 mm, so the opening is 9.30 x 3.60 (0.18 mm clearance), centred on the shell
    pc = bx_(PORT_X - 4.65 + 1.8, PORT_X + 4.65 - 1.8, D / 2 - WALL - 0.2, D / 2 + 0.2, PORT_Z - 1.8, PORT_Z + 1.8)
    union(pc, rod((PORT_X - 4.65 + 1.8, D / 2 - WALL - 0.2, PORT_Z), (PORT_X - 4.65 + 1.8, D / 2 + 0.2, PORT_Z), 1.8))
    union(pc, rod((PORT_X + 4.65 - 1.8, D / 2 - WALL - 0.2, PORT_Z), (PORT_X + 4.65 - 1.8, D / 2 + 0.2, PORT_Z), 1.8))
    cut(s, pc)
    # natural ventilation (no fan): 1.6 x 14 vertical slots in both side walls, a low band (intake, z 44-58) and a high band (exhaust, z 90-104), chimney effect inside the tube
    for sx in (-1, 1):
        for yv in (2.4, 6.4):
            for (za, zb) in ((44.0, 58.0), (90.0, 104.0)):
                cut(s, bx_(min(sx * 18.5, sx * 24.0), max(sx * 18.5, sx * 24.0), yv - 0.8, yv + 0.8, za, zb))
    cut(s, rod((0.0, -D / 2 - 0.1, RING_Z), (0.0, -D / 2 + WALL + 0.1, RING_Z), 9.2))                      # role ring hole D18.4
    union(s, rod((DOT_X, -D / 2 + WALL - 0.4, DOT_Z), (DOT_X, -11.95, DOT_Z), 3.0))                          # boss D6 so the 3 mm LED flange seats on it, dome 0.5 proud
    cut(s, rod((DOT_X, -D / 2 - 0.1, DOT_Z), (DOT_X, -11.8, DOT_Z), 1.55))                                   # hole D3.1 = the LED body D3.0 + 0.1
    # nothing may stick out of the outer outline: the front ribs / seat blocks reach x 21.8 at y -10.1, where the R12 corner is only at x 21.3
    outside = bx_(-30.0, 30.0, -20.0, 20.0, Z_SL0 - 1.0, Z_SL1 + 1.0)
    cut(outside, rr(W, D, RC, Z_SL0 - 2.0, Z_SL1 + 2.0))
    cut(s, outside)
    return s


def base():
    b = rr(W, D, RC, Z_BASE0, Z_BASE0 + 4.0)                                                                 # same outline as the lid; the bottom edge gets the lid's R3 round-over
    union(b, rr(W - 2 * WALL - 0.3, D - 2 * WALL - 0.3, RC - WALL - 0.15, Z_BASE0 + 3.9, Z_BASE0 + 8.0))     # plug pressed into the sleeve
    return b


def lid():
    l = rr(W, D, RC, Z_SL1, Z_LID1)
    union(l, rr(22.0, 18.0, 5.0, Z_SL1 - 4.0, Z_SL1 + 0.1))                                                  # plug (clear of the screw bosses)
    cut(l, rod((0.0, 0.0, Z_SL1 - 4.5), (0.0, 0.0, Z_LID1 + 0.1), 3.3))                                      # RP-SMA bulkhead D6.6
    for sx in (-1, 1):
        cut(l, rod((sx * 17.0, 0.0, Z_SL1 - 0.1), (sx * 17.0, 0.0, Z_LID1 + 0.1), 1.7))                     # M3 clearance
        cut(l, rod((sx * 17.0, 0.0, Z_LID1 - 1.3), (sx * 17.0, 0.0, Z_LID1 + 0.1), 1.65, 3.05))              # 90 deg countersink for the M3 head (dk 5.5, lid top 8.0 mm)
    return l


def puck():
    p = rod((0, 0, 1.0), (0, 0, 13.0), 45.0)
    union(p, rod((0, 0, 0.0), (0, 0, 1.0), 43.8, 45.0))
    union(p, rod((0, 0, 13.0), (0, 0, 14.0), 45.0, 43.8))
    cut(p, rod((0, 0, -0.1), (0, 0, 14.1), 3.4))                                                              # bolt hole D6.8
    cut(p, rod((0, 0, -0.1), (0, 0, 5.0), 6.8))                                                               # head pocket D13.6 x 5
    return p


def ring():
    zc = RING_Z
    r_ = rod((0.0, -D / 2 - 0.6, zc), (0.0, -D / 2 + WALL, zc), 9.0)                                          # visible disc D18, 0.6 proud
    cut(r_, rod((0.0, -D / 2 - 0.7, zc), (0.0, -D / 2 - 0.2, zc), 5.0))                                       # D10 window recess (concept: ring D18 / window D10)
    union(r_, rod((0.0, -D / 2 + WALL, zc), (0.0, -D / 2 + WALL + 1.0, zc), 10.5))                            # flange behind the wall (retention)
    union(r_, rod((0.0, -D / 2 + WALL, zc), (0.0, BY - 2.0, zc), 4.0))                                        # light pipe D8 down to the WS2812 (0.3 above its top)
    return r_


def pwr_pipe():
    r_ = 1.0
    y_out, y_run = -D / 2, -12.4
    w = rod((DOT_X, BY - 0.9, RING_Z), (DOT_X, y_run, RING_Z), r_)
    union(w, tm.createSphere(pt((DOT_X, y_run, RING_Z)), r_ / 10.0))
    union(w, rod((DOT_X, y_run, RING_Z), (DOT_X, y_run, DOT_Z), r_))
    union(w, tm.createSphere(pt((DOT_X, y_run, DOT_Z)), r_ / 10.0))
    union(w, rod((DOT_X, y_run, DOT_Z), (DOT_X, -D / 2 + WALL - 0.6, DOT_Z), r_))
    union(w, rod((DOT_X, -D / 2 + WALL + 0.8, DOT_Z), (DOT_X, -D / 2 + WALL + 0.0, DOT_Z), 2.3))              # retaining flange behind the wall (D4.6)
    union(w, rod((DOT_X, -D / 2 + WALL + 0.1, DOT_Z), (DOT_X, y_out + 0.1, DOT_Z), 1.5))                       # visible lens D3.0 filling the D3.2 hole, 0.1 below the outer face
    return w


def power_led():
    """real 3 mm red LED (body D2.9..3.0, dome R1.45, flange D3.8 x 0.8, 2.54 pitch leads) in a D3.1 hole; 330 ohm resistor in the + lead.
    y grows inward: dome apex -16.5 (0.5 proud), flange front face -11.95 sits on the boss end, flange back -11.15"""
    x, z = DOT_X, DOT_Z
    y_apex, y_dome, y_ff, y_fb = -D / 2 - 0.5, -D / 2 - 0.5 + 1.45, -11.95, -11.15
    body = rod((x, y_dome, z), (x, y_ff, z), 1.45)
    union(body, tm.createSphere(pt((x, y_dome, z)), 1.45 / 10.0))
    union(body, rod((x, y_ff, z), (x, y_fb, z), 1.9))
    xp, xn = x - 1.27, x + 1.27
    zt = 33.9
    out = [('LED_PWR_3mm_red', body, 'red')]
    n, w, c = wire('LED_PWR_lead_minus', [(xn, y_fb - 0.05, z), (xn, -7.5, z), (xn, -7.5, zt)], 'nickel', 0.25)
    out.append((n, w, c))
    n, w, c = wire('LED_PWR_lead_plus_A', [(xp, y_fb - 0.05, z), (xp, -10.95, z)], 'nickel', 0.25)
    out.append((n, w, c))
    n, w, c = wire('LED_PWR_lead_plus_B', [(xp, -7.75, z), (xp, -7.5, z), (xp, -7.5, zt)], 'nickel', 0.25)
    out.append((n, w, c))
    out.append(('LED_PWR_R330', rod((xp, -10.95, z), (xp, -7.75, z), 0.9), 'tan'))
    return out


def stage_printed(r):
    for b in [b for b in r.bRepBodies]:
        b.deleteMe()
    put(r, 'PUCK', puck(), 'puck')
    put(r, 'BASE', base(), 'lidc')
    put(r, 'SLEEVE', sleeve(), 'sleeve')
    lb = put(r, 'LID', lid(), 'lidc')
    fillet_top(r, lb, Z_LID1, 0.30)
    put(r, 'ROLE_RING', ring(), 'ringc')
    for b in r.bRepBodies:
        x = b.boundingBox
        print(b.name, 'vol', round(b.volume * 1000), 'lumps', b.lumps.count, [round(v * 10, 1) for v in (x.minPoint.x, x.maxPoint.x, x.minPoint.y, x.maxPoint.y, x.minPoint.z, x.maxPoint.z)])


def run_node(stage='printed'):
    app = adsk.core.Application.get()
    d = adsk.fusion.Design.cast(app.activeProduct)
    r = d.rootComponent
    if stage == 'printed':
        stage_printed(r)
    N11['paint_all'](r)
