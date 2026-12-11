"""Fusion stage 11 (all native, no Blender meshes): real 18650 cells + holder contacts, bus grooves in the bulkhead, battery bus wiring from the REAL holder pins,
the LED harness with a REAL Dupont header/socket (KiCad STEP) on the rear face of the RX board.
Runs INSIDE Fusion. mm everywhere."""
import adsk.core, adsk.fusion, math, time

NS11 = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion.py', encoding='utf-8').read(), NS11)
globals().update({k: v for k, v in NS11.items() if not k.startswith('__')})

SRC = r'E:\Kolledge\red-green-light\design\fusion\sources\kicad-packages3d' + '\\'
XH = (-23.0, 0.0, 23.0)                 # holder centres (x)
CELL_Y = 11.3                           # cradle axis of the Keystone 1042 (measured: bottom 0.4 + R 9.3 above the holder base at y 1.6)
Z_NEG, Z_POS = 19.3, 84.5               # cell ends: flat (-) end and button (+) end; the (+) button touches the holder's own polarity steps (STEP: world z 84.5..86.3)
PIN_Y = 1.0                             # wire axis inside the bulkhead grooves
ROW_NEG, ROW_POS = 22.4, 77.6           # z of the holder pins: (-) at xh-8, (+) at xh+8
WR = 0.45

COLS = {'wrap': (20, 70, 150), 'steel': (205, 207, 212), 'nickel': (178, 182, 190), 'ring': (235, 235, 228), 'red': (205, 30, 30), 'black': (28, 28, 30),
        'gold': (212, 175, 55), 'white': (232, 232, 226), 'green': (40, 185, 80), 'yellow': (235, 190, 30), 'blue': (40, 90, 200), 'brown': (110, 70, 40)}


def bx_(x0, x1, y0, y1, z0, z1):
    ob = adsk.core.OrientedBoundingBox3D.create(pt(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), V3(1, 0, 0), V3(0, 1, 0), (x1 - x0) / 10.0, (y1 - y0) / 10.0, (z1 - z0) / 10.0)
    return tm.createBox(ob)


def occ(r, key):
    for o in r.occurrences:
        if key in o.name:
            return o
    raise KeyError(key)


def annulus(c, z0, z1, ro, ri):
    a = rod((c[0], c[1], z0), (c[0], c[1], z1), ro)
    cut(a, rod((c[0], c[1], z0 - 0.1), (c[0], c[1], z1 + 0.1), ri))
    return a


def coil(c, z0, z1, rc, rw, turns, seg=14):
    """helical spring: chain of cylinders + spheres"""
    n = int(turns * seg)
    pts = []
    for i in range(n + 1):
        t = i / float(n)
        a = 2 * math.pi * turns * t
        pts.append((c[0] + rc * math.cos(a), c[1] + rc * math.sin(a), z0 + (z1 - z0) * t))
    w = rod(pts[0], pts[1], rw)
    for i in range(1, n):
        union(w, tm.createSphere(pt(pts[i]), rw / 10.0))
        union(w, rod(pts[i], pts[i + 1], rw))
    return w


def cell_bodies(xh):
    c = (xh, CELL_Y)
    out = []
    wrap = rod((c[0], c[1], Z_NEG + 0.3), (c[0], c[1], Z_POS - 0.9), 9.25)
    out.append(('wrap', wrap))
    out.append(('steel', rod((c[0], c[1], Z_NEG), (c[0], c[1], Z_NEG + 0.3), 8.6)))                  # flat (-) end, slightly proud
    out.append(('ring', annulus(c, Z_POS - 0.9, Z_POS - 0.5, 8.7, 4.3)))                              # insulating ring around the button
    out.append(('steel', rod((c[0], c[1], Z_POS - 0.9), (c[0], c[1], Z_POS), 3.9)))                   # (+) button
    for (za, zb) in ((13.6, 14.1),):                                                                  # (-) contact plate (the (+) contact is the holder's own stepped plate), clipped inside the holder
        pl = rod((c[0], c[1], za), (c[0], c[1], zb), 8.4)
        cut(pl, bx_(c[0] - 10, c[0] + 10, 17.0, 25.0, za - 1, zb + 1))
        out.append(('nickel', pl))
    out.append(('steel', coil(c, 14.1, Z_NEG, 3.4, 0.4, 5.5)))                                        # (-) spring
    return out


def stage_cells(r, t0):
    bo = occ(r, 'Batteries')
    comp = bo.component
    for m in [m for m in comp.meshBodies if m.name.startswith('CELLS')]:
        m.deleteMe()
    for b in [b for b in comp.bRepBodies if b.name.startswith('CELL')]:
        b.deleteMe()
    for k, xh in enumerate(XH):
        for j, (col, body) in enumerate(cell_bodies(xh)):
            b = comp.bRepBodies.add(body)
            b.name = 'CELL%d_%s_%d' % (k, col, j)
            b.attributes.add('rlgl', 'color', col)
    print('cells done', time.time() - t0)


def stage_grooves(r, t0):
    so = occ(r, 'Printed shell')
    comp = so.component
    body = [b for b in comp.bRepBodies if b.name == 'BODY'][0]
    if body.attributes.itemByName('rlgl', 'grooves'):
        print('grooves already cut')
        return
    for (zc, x0, x1) in ((ROW_NEG, -32.8, 16.8), (ROW_POS, -16.8, 32.8)):
        tool = comp.bRepBodies.add(bx_(x0, x1, 0.4, 2.0, zc - 0.9, zc + 0.9))
        objs = adsk.core.ObjectCollection.create()
        objs.add(tool)
        inp = comp.features.combineFeatures.createInput(body, objs)
        inp.operation = adsk.fusion.FeatureOperations.CutFeatureOperation
        comp.features.combineFeatures.add(inp)
    body.attributes.add('rlgl', 'grooves', '1')
    print('grooves cut', time.time() - t0)


def wire(name, pts, color, r=WR):
    w = rod(pts[0], pts[1], r)
    for i in range(1, len(pts) - 1):
        union(w, tm.createSphere(pt(pts[i]), r / 10.0))
        union(w, rod(pts[i], pts[i + 1], r))
    return name, w, color


def battery_wires():
    out = []
    xr_n, xr_p = -12.0, -11.0
    # minus bus: along x in the z=22.4 groove (pins at xh-8 -> -31, -8, +15), riser in the gap between holders
    out.append(wire('WIRE_BAT_minus_bus', [(-31.0, PIN_Y, ROW_NEG), (15.0, PIN_Y, ROW_NEG)], 'black'))
    out.append(wire('WIRE_BAT_minus_up', [(xr_n, PIN_Y, ROW_NEG), (xr_n, 14.2, ROW_NEG), (xr_n, 14.2, 96.0), (-8.0, 14.2, 96.0), (-8.0, 14.2, 132.6), (-3.0, 11.6, 132.6)], 'black'))
    # plus bus: z=77.6 groove (pins at xh+8 -> -15, +8, +31)
    out.append(wire('WIRE_BAT_plus_bus', [(-15.0, PIN_Y, ROW_POS), (31.0, PIN_Y, ROW_POS)], 'red'))
    out.append(wire('WIRE_BAT_plus_up', [(xr_p, PIN_Y, ROW_POS), (xr_p, 14.2, ROW_POS), (xr_p, 14.2, 94.6), (-6.2, 14.2, 94.6), (-6.2, 14.2, 131.7), (-1.5, 11.6, 131.7)], 'red'))
    return out


def stage_batwires(r, t0):
    for b in [b for b in r.bRepBodies if b.name.startswith('WIRE_BAT')]:
        b.deleteMe()
    for name, body, col in battery_wires():
        b = r.bRepBodies.add(body)
        b.name = name
        b.attributes.add('rlgl', 'color', col)
    print('battery wires', time.time() - t0)


HDR_X, HDR_Z0 = 10.6, 111.5          # header on the REAR face of the RX board (y 3.1), pitch 2.54 along z
RX_PINS_OLD = [110.8, 112.0, 113.5, 115.0, 116.5, 119.5, 121.0, 124.0, 125.5, 127.0, 128.5, 130.0]


def place_step(r, fname, name, origin):
    app = adsk.core.Application.get()
    im = app.importManager
    for o in [o for o in r.occurrences if o.name.startswith(name)]:
        o.deleteMe()
    im.importToTarget(im.createSTEPImportOptions(SRC + fname), r)
    o = r.occurrences.item(r.occurrences.count - 1)
    m = adsk.core.Matrix3D.create()
    m.setWithCoordinateSystem(adsk.core.Point3D.create(origin[0] / 10.0, origin[1] / 10.0, origin[2] / 10.0), V3(1, 0, 0), V3(0, 0, -1), V3(0, 1, 0))
    o.transform2 = m
    o.component.name = name
    return o


def stage_led(r, t0):
    for b in [b for b in r.bRepBodies if b.name.startswith(('WIRE_LED', 'CONN_LED', 'PIN_LED', 'PAD_LED', 'WIRE_LEDH'))]:
        b.deleteMe()
    place_step(r, 'Connector_PinHeader_2.54mm.3dshapes__PinHeader_1x03_P2.54mm_Vertical.step', 'HDR_LED_1x03 (KiCad PinHeader)', (HDR_X, 3.1, HDR_Z0))
    place_step(r, 'Connector_PinSocket_2.54mm.3dshapes__PinSocket_1x03_P2.54mm_Vertical.step', 'PLUG_LED_1x03 (KiCad PinSocket, Dupont)', (HDR_X, 3.1 + 2.54, HDR_Z0))
    # pads on the rear face of the LED board (y -6.4), top edge region (board top z 130.5)
    spec = [  # colour, zpin, lane x, pad x, row z (under the RX board: the body ribs at x>=15 block everything higher)
        ('black', HDR_Z0 + 2 * 2.54, 18.0, 10.0, 104.0),
        ('green', HDR_Z0 + 1 * 2.54, 16.9, 8.0, 103.0),
        ('red', HDR_Z0, 15.8, 6.0, 102.0),
    ]
    for col, zp, xl, xp, zr in spec:
        nm = 'WIRE_LED_' + col
        pad = rod((xp, -6.4, zr), (xp, -6.1, zr), 0.9)
        b = r.bRepBodies.add(pad)
        b.name = 'PAD_LED_' + col
        b.attributes.add('rlgl', 'color', 'gold')
        pts = [(xp, -6.4, zr), (xp, -5.0, zr), (xl, -5.0, zr), (xl, 15.0, zr), (xl, 15.0, zp), (HDR_X, 15.0, zp), (HDR_X, 14.0, zp)]
        n, w, c = wire(nm, pts, col)
        b = r.bRepBodies.add(w)
        b.name = n
        b.attributes.add('rlgl', 'color', c)
    # RX pins: drop the three fake gold pins that used to stand for the LED lines (113.5 / 115 / 116.5), keep the rest
    old = find_body(r, 'PIN_RX_rear')
    if old is not None:
        old.deleteMe()
        w = None
        for z in [z for z in RX_PINS_OLD if z not in (113.5, 115.0, 116.5)]:
            c = rod((9.8, 3.1, z), (9.8, 3.6, z), 0.45)
            if w is None:
                w = c
            else:
                union(w, c)
        b = r.bRepBodies.add(w)
        b.name = 'PIN_RX_rear'
        b.attributes.add('rlgl', 'color', 'gold')
    print('led harness', time.time() - t0)


PADS = {'5V': 119.0, 'GND': 120.5, 'BUZ1': 122.0, 'BUZ2': 123.5, 'C1': 125.0, 'C2': 126.5, 'C3': 128.0, 'C4': 129.5, 'C5': 131.0}
PX = 9.8
PXC = 4.6                       # control-panel pads on the FRONT face of the RX board


def rx_wires():
    out = []
    # rear side (y lane 6.5), lanes ordered so that no wire crosses another
    out.append(wire('WIRE_5V', [(-12.5, 11.4, 132.0), (-12.5, 13.2, 132.0), (-12.5, 13.2, 126.0), (1.0, 13.2, 126.0), (1.0, 7.4, 126.0), (1.0, 7.4, PADS['5V']), (PX, 7.4, PADS['5V']), (PX, 3.6, PADS['5V'])], 'red'))
    out.append(wire('WIRE_GND', [(-11.0, 11.4, 133.0), (-11.0, 12.9, 133.0), (-11.0, 12.9, 127.5), (2.4, 12.9, 127.5), (2.4, 7.4, 127.5), (2.4, 7.4, PADS['GND']), (PX, 7.4, PADS['GND']), (PX, 3.6, PADS['GND'])], 'black'))
    out.append(wire('WIRE_BUZZER_1', [(14.7, 8.0, 152.2), (14.7, 8.0, 150.0), (13.2, 8.0, 150.0), (13.2, 8.0, PADS['BUZ1']), (PX, 8.0, PADS['BUZ1']), (PX, 3.6, PADS['BUZ1'])], 'yellow'))
    out.append(wire('WIRE_BUZZER_2', [(22.3, 8.0, 152.2), (22.3, 9.6, 148.5), (12.2, 9.6, 148.5), (12.2, 9.6, PADS['BUZ2']), (PX, 9.6, PADS['BUZ2']), (PX, 3.6, PADS['BUZ2'])], 'black'))
    # control panel -> FRONT face of the RX board (y 2.0), lane y 1.0, lower pad = smaller x
    for k, (col, xs) in enumerate((('blue', 11.4), ('white', 10.65), ('green', 9.9), ('yellow', 9.15), ('black', 8.4))):      # lower pad = larger x (no crossings)
        z = PADS['C%d' % (k + 1)]
        out.append(wire('WIRE_CTRL_' + col, [(xs, 0.8, 157.9), (xs, 1.0, 156.9), (xs, 1.0, z), (PXC, 1.0, z), (PXC, 2.0, z)], col, r=0.35))
    return out


def stage_rx(r, t0):
    for b in [b for b in r.bRepBodies if b.name.startswith(('WIRE_5V', 'WIRE_GND', 'WIRE_BUZZER', 'WIRE_CTRL', 'PIN_RX_rear'))]:
        b.deleteMe()
    for name, body, col in rx_wires():
        b = r.bRepBodies.add(body)
        b.name = name
        b.attributes.add('rlgl', 'color', col)
    w = None
    for k, z in PADS.items():
        y0, y1 = (3.1, 3.6) if not k.startswith('C') else (1.6, 3.1)
        c = rod((PX if not k.startswith('C') else PXC, y0, z), (PX if not k.startswith('C') else PXC, y1, z), 0.45)
        if w is None:
            w = c
        else:
            union(w, c)
    b = r.bRepBodies.add(w)
    b.name = 'PIN_RX_rear'
    b.attributes.add('rlgl', 'color', 'gold')
    print('rx wires', time.time() - t0)


def paint_all(r):
    app = adsk.core.Application.get()
    d = adsk.fusion.Design.cast(app.activeProduct)
    alib = app.materialLibraries.itemByName('Fusion Appearance Library')
    cache = {}
    comps = [r] + [o.component for o in r.occurrences]
    for c in comps:
        for b in c.bRepBodies:
            at = b.attributes.itemByName('rlgl', 'color')
            if not at:
                continue
            col = at.value
            if col not in cache:
                nm = 'RL ' + col
                ex = d.appearances.itemByName(nm)
                if ex is None:
                    ex = d.appearances.addByCopy(alib.appearances.itemByName('Plastic - Matte (Gray)'), nm)
                    for p in ex.appearanceProperties:
                        if p.name == 'Color' and p.objectType == adsk.core.ColorProperty.classType():
                            rgb = COLS[col]
                            p.value = adsk.core.Color.create(rgb[0], rgb[1], rgb[2], 255)
                            break
                cache[col] = ex
            b.appearance = cache[col]


def stage_all11(stage='all'):
    t0 = time.time()
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    r = d.rootComponent
    if stage in ('all', 'cells'):
        stage_cells(r, t0)
    if stage in ('all', 'grooves'):
        stage_grooves(r, t0)
    if stage in ('all', 'batwires'):
        stage_batwires(r, t0)
    if stage in ('all', 'led'):
        stage_led(r, t0)
    if stage in ('all', 'rx'):
        stage_rx(r, t0)
    paint_all(r)
