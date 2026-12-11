"""Node TX, stage 3: grouped components (shell, lights, RF, fasteners, power), real fasteners with modeled threads, the 18650 + charger module.
The ESP32 board group is kept (and moved forward by BY); everything else is rebuilt. Runs INSIDE Fusion in the transmitter document. mm."""
import adsk.core, adsk.fusion, math, time

NS1 = {}
exec(open(r'E:/Kolledge/red-green-light/design/blender/fusion/build_node1.py', encoding='utf-8-sig').read(), NS1)
globals().update({k: v for k, v in NS1.items() if not k.startswith('__') and k not in ('run_node',)})
COLS.update({'tan': (214, 184, 140), 'accent': (231, 149, 29), 'orange': (255, 104, 0), 'cellblue': (20, 70, 150), 'nickel': (178, 182, 190), 'red': (205, 30, 30), 'black': (28, 28, 30), 'pcb_blue': (20, 70, 150),
             'dark': (35, 35, 38), 'steel': (205, 207, 212), 'brass': (200, 160, 60), 'ring': (235, 235, 228)})

SRC = r'E:/Kolledge/red-green-light/design/fusion/sources/kicad-packages3d/'
G_NAMES = {'shell': 'G Printed shell (base, sleeve, lid)', 'light': 'G Lights (role ring, power LED 3 mm)', 'rf': 'G Antenna and RF (RP-SMA, antenna, pigtail)',
           'fast': 'G Fasteners (screws, bolt, inserts, nut)', 'power': 'G Power (18650, charger module, wiring)'}
BOARD_G = 'G ESP32-S3 board with WROOM-1U (U.FL)'


def tmat(x, y, z):
    m = adsk.core.Matrix3D.create()
    m.translation = adsk.core.Vector3D.create(x / 10.0, y / 10.0, z / 10.0)
    return m


def group(r, key):
    for o in r.occurrences:
        if o.component.name == G_NAMES[key]:
            return o
    o = r.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    o.component.name = G_NAMES[key]
    return o


def clear_groups(r):
    for o in list(r.occurrences):
        if o.component.name != BOARD_G:
            o.deleteMe()
    for b in list(r.bRepBodies):
        b.deleteMe()


def add(comp, name, body, col):
    b = comp.bRepBodies.add(body)
    b.name = name
    b.attributes.add('rlgl', 'color', col)
    return b


def thread_on(comp, body, rad, desig, internal, ttype='ISO Metric profile', tol=0.03):
    """modeled thread on every cylinder face of radius rad (mm) of the body; returns True on success"""
    faces = adsk.core.ObjectCollection.create()
    for f in body.faces:
        g = f.geometry
        if g.surfaceType == adsk.core.SurfaceTypes.CylinderSurfaceType and abs(g.radius * 10.0 - rad) < tol:
            faces.add(f)
    if faces.count == 0:
        print('thread: no face r=%.2f on %s' % (rad, body.name))
        return False
    try:
        tf = comp.features.threadFeatures
        q = tf.threadDataQuery
        classes = list(q.allClasses(internal, ttype, desig))
        cls = classes[0]
        for c in classes:
            if c in ('6H', '2B') and internal:
                cls = c
            if c in ('6g', '2A') and not internal:
                cls = c
        info = tf.createThreadInfo(internal, ttype, desig, cls)
        inp = tf.createInput(faces, info)
        inp.isFullLength = True
        inp.isModeled = True
        tf.add(inp)
        return True
    except Exception as e:
        print('thread FAILED', body.name, desig, str(e)[:90])
        return False


def knurl(ins, x, y, z0, z1, ro):
    """three shallow annular grooves on a heat-set insert"""
    for k in range(3):
        za = z0 + (z1 - z0) * (0.2 + 0.3 * k)
        ring = rod((x, y, za), (x, y, za + 0.5), ro + 0.2)
        cut(ring, rod((x, y, za - 0.1), (x, y, za + 0.6), ro - 0.25))
        cut(ins, ring)


# ----------------------------------------------------------------------------- printed groups
def stage_shell(r):
    g = group(r, 'shell')
    c = g.component
    bs = add(c, 'BASE', base(), 'lidc')
    fillet_top(c, bs, Z_BASE0, 0.30)                                                  # round-over of the bottom edge, same R3 as the lid
    add(c, 'SLEEVE', sleeve(), 'sleeve')
    lb = add(c, 'LID', lid(), 'lidc')
    fillet_top(c, lb, Z_LID1, 0.30)
    gl = group(r, 'light')
    add(gl.component, 'ROLE_RING', ring(), 'accent')
    for nm, bd, col in power_led():
        add(gl.component, nm, bd, col)


# ----------------------------------------------------------------------------- RF
def stage_rf(r):
    c = group(r, 'rf').component
    zl = Z_LID1
    sma = rod((0, 0, zl - 14.0), (0, 0, zl), 3.175)                       # thread 1/4-36 through the lid
    union(sma, rod((0, 0, zl - 17.0), (0, 0, zl - 14.0), 2.0))             # rear contact tail
    b = add(c, 'SMA_bulkhead', sma, 'brass')
    thread_on(c, b, 3.175, '1/4-36 UNS', False, 'ANSI Unified Screw Threads')
    nut = hex_socket((0, 0, zl - 13.0), (0, 0, 1), 8.0, 1.0)             # hex nut AF 8, 2 thick, tight against the lid plug (z 114)
    cut(nut, rod((0, 0, zl - 14.5), (0, 0, zl - 11.5), 2.8))
    nb = add(c, 'SMA_nut', nut, 'brass')
    thread_on(c, nb, 2.8, '1/4-36 UNS', True, 'ANSI Unified Screw Threads')
    add(c, 'SMA_collar', rod((0, 0, zl), (0, 0, zl + 9.0), 4.0), 'ant')
    add(c, 'ANT_knuckle', rod((0, 0, zl + 9.0), (0, 0, zl + 23.0), 5.2), 'ant')
    ant = rod((0, 0, zl + 23.0), (0, 0, N0 + 243.0 - 3.4), 5.0, 3.4)
    union(ant, tm.createSphere(pt((0, 0, N0 + 243.0 - 3.4)), 0.34))
    add(c, 'ANT_rod', ant, 'ant')
    # U.FL pigtail (D1.13) from the module's own receptacle (top right corner of the module) with a service loop to the SMA tail
    ux, uzz = BX - 9.0 + 15.2, Z_TIP + 38.5 + 17.7
    pts = [(ux, BY - 3.9, uzz), (ux, -12.0, uzz + 3.0), (ux - 3.0, -12.0, uzz + 9.0), (-6.0, -12.0, uzz + 13.0), (-8.0, -6.0, uzz + 17.0), (-3.0, 3.0, zl - 15.5), (0.0, 0.0, zl - 17.0)]
    w = rod(pts[0], pts[1], 0.565)
    for i in range(1, len(pts) - 1):
        union(w, tm.createSphere(pt(pts[i]), 0.0565))
        union(w, rod(pts[i], pts[i + 1], 0.565))
    add(c, 'PIGTAIL_UFL_RPSMA', w, 'white')


# ----------------------------------------------------------------------------- fasteners
def hex_bolt():
    """1/4-20 UNC hex cap screw: head AF 11.1 x 4.3 (chamfered), shank D6.35 to z 20"""
    zh0, zh1 = 0.6, 4.9
    hexb = hex_socket((0, 0, (zh0 + zh1) / 2), (0, 0, 1), 11.1, (zh1 - zh0) / 2)
    cham = rod((0, 0, zh0), (0, 0, zh1 - 0.9), 6.5)
    union(cham, rod((0, 0, zh1 - 0.9), (0, 0, zh1), 6.5, 5.3))
    tm.booleanOperation(hexb, cham, BOOL.IntersectionBooleanType)
    union(hexb, rod((0, 0, zh1 - 0.1), (0, 0, 20.0), 3.175))
    return hexb


def stage_fasteners(r):
    c = group(r, 'fast').component
    for sx in (-1, 1):
        tag = 'L' if sx < 0 else 'R'
        sc = make_screw('iso7046_m3', (sx * 17.0, 0.0, Z_LID1), (0, 0, -1), 12.0)       # countersunk, hex socket, as on the receiver
        b = add(c, 'SCREW_lid_iso7046_M3x12_' + tag, sc, 'steel')
        thread_on(c, b, 1.5, 'M3x0.5', False)
        ins = rod((sx * 17.0, 0, Z_SL1 - 6.0), (sx * 17.0, 0, Z_SL1), 2.35)
        cut(ins, rod((sx * 17.0, 0, Z_SL1 - 6.1), (sx * 17.0, 0, Z_SL1 + 0.1), 1.25))          # M3 tap drill D2.5
        knurl(ins, sx * 17.0, 0, Z_SL1 - 6.0, Z_SL1, 2.35)
        bi = add(c, 'INSERT_M3_' + tag, ins, 'brass')
        thread_on(c, bi, 1.25, 'M3x0.5', True)


# ----------------------------------------------------------------------------- power: 18650 + charger module
def stage_power(r):
    g = group(r, 'power')
    c = g.component
    cx, cy = CELL_C
    z0 = CELL_Z0
    z1 = z0 + CELL_L
    add(c, 'CELL_wrap', rod((cx, cy, z0 + 0.3), (cx, cy, z1 - 0.9), 9.25), 'cellblue')
    add(c, 'CELL_negative_end', rod((cx, cy, z0), (cx, cy, z0 + 0.3), 8.6), 'steel')
    ring_ = rod((cx, cy, z1 - 0.9), (cx, cy, z1 - 0.5), 8.7)
    cut(ring_, rod((cx, cy, z1 - 1.0), (cx, cy, z1 - 0.4), 4.3))
    add(c, 'CELL_insulator', ring_, 'ring')
    add(c, 'CELL_positive_button', rod((cx, cy, z1 - 0.9), (cx, cy, z1), 3.9), 'steel')
    add(c, 'CELL_tab_plus', rod((cx, cy, z1), (cx, cy, z1 + 0.15), 3.5), 'nickel')
    # (-) nickel strip: a 4 mm strip from the cell axis at 45 degrees toward the rear-right, 0.15 thick, sticks out of the cell footprint
    strip = bx_(0.0, 11.0, -2.0, 2.0, z0 - 0.15, z0)
    rot = adsk.core.Matrix3D.create()
    rot.setToRotation(math.radians(45.0), adsk.core.Vector3D.create(0, 0, 1), adsk.core.Point3D.create(0, 0, 0))
    tm.transform(strip, rot)
    tr = adsk.core.Matrix3D.create(); tr.translation = adsk.core.Vector3D.create(cx / 10.0, cy / 10.0, 0.0)
    tm.transform(strip, tr)
    add(c, 'CELL_tab_minus', strip, 'nickel')
    # charger module (IP5306 class 20 x 34, USB-C at the bottom edge, components toward the front like the ESP32 board)
    mx0, mx1, mz0, mz1 = MOD_X0, MOD_X1, MOD_Z0, MOD_Z1
    add(c, 'MOD_PCB', bx_(mx0, mx1, MOD_PY0, MOD_PY0 + 1.2, mz0, mz1), 'pcb_blue')
    add(c, 'MOD_inductor', bx_(mx0 + 3.0, mx0 + 9.6, MOD_PY0 - 3.0, MOD_PY0, mz0 + 10.0, mz0 + 16.6), 'dark')
    # SOIC-8 and passives: real KiCad parts
    app = adsk.core.Application.get()
    im = app.importManager

    def place(fname, name, origin, ax, ay, az):
        im.importToTarget(im.createSTEPImportOptions(SRC + fname), r)
        o = r.occurrences.item(r.occurrences.count - 1)
        m = adsk.core.Matrix3D.create()
        m.setWithCoordinateSystem(adsk.core.Point3D.create(origin[0] / 10.0, origin[1] / 10.0, origin[2] / 10.0), adsk.core.Vector3D.create(*ax), adsk.core.Vector3D.create(*ay), adsk.core.Vector3D.create(*az))
        o.transform2 = m
        o.component.name = name
        return o.moveToComponent(g)
    # components on the front face (y < PCB): module local (x, y_up, z) -> world (x, MOD_PY0 - h, z), mounting axis = -y
    place('Package_SO.3dshapes__SOIC-8_3.9x4.9mm_P1.27mm.step', 'MOD_SOIC8', (mx0 + 13.0, MOD_PY0, mz0 + 13.0), (0, 0, 1), (-1, 0, 0), (0, -1, 0))
    for i, (dx, dz) in enumerate(((4.0, 20.0), (12.0, 19.0), (16.0, 20.0), (3.0, 10.0))):
        place('Capacitor_SMD.3dshapes__C_0402_1005Metric.step', 'MOD_C%d' % i, (mx0 + dx, MOD_PY0, mz0 + dz), (1, 0, 0), (0, 0, 1), (0, -1, 0))
    for i, (col, dx) in enumerate((('red', 6.0), ('greenled', 8.5))):
        o = place('LED_SMD.3dshapes__LED_0603_1608Metric.step', 'MOD_LED%d' % i, (mx0 + dx, MOD_PY0, mz0 + 21.5), (1, 0, 0), (0, 0, 1), (0, -1, 0))
    # wires: B+ (top of the cell) / B- (bottom, along the cell) to the module's BAT pads (top edge), 5V / GND to the board's through-holes
    padz = mz1 - 2.0
    py = MOD_PY0 - 1.5
    wp = [('WIRE_BAT_plus', [(cx, cy, z1 + 0.15), (cx, cy, z1 + 3.0), (-0.4, cy, z1 + 3.0), (-0.4, py, z1 + 3.0), (-0.4, py, padz)], 'red'),
          ('WIRE_BAT_minus', [(cx + 7.0, cy + 7.0, z0 + 0.4), (cx + 7.0, cy + 7.0, z1 + 1.5), (1.6, cy + 7.0, z1 + 1.5), (1.6, py, z1 + 1.5), (1.6, py, padz)], 'black'),
          ('WIRE_5V', [(mx1 - 2.4, py, mz0 + 3.5), (mx1 + 0.5, py - 2.0, mz0 + 3.5), (BX + 13.0, BY + 1.1 + 0.6, mz0 + 3.0)], 'red'),
          ('WIRE_GND', [(mx1 - 4.4, py, mz0 + 3.5), (mx1 - 0.5, py - 3.0, mz0 + 6.0), (BX + 13.0, BY + 1.1 + 0.6, mz0 + 5.5)], 'black')]
    for nm, pts, col in wp:
        n, w, cc = wire(nm, pts, col, 0.4)
        add(c, nm, w, cc)
    # USB-C on the module: the board's connector bodies copied by their world geometry and moved onto the module (x centre 7.6, PCB face y -2.6)
    board = [o for o in r.occurrences if o.component.name == BOARD_G][0]
    yd = [cc for cc in board.childOccurrences if cc.component.name.startswith('ESP32-S3 board')][0]
    usb = [cc for cc in yd.childOccurrences if cc.name.startswith('USB Connector')]
    usb.sort(key=lambda cc: -max(bb.boundingBox.maxPoint.x for bb in cc.bRepBodies))
    T = adsk.core.Matrix3D.create()
    T.translation = adsk.core.Vector3D.create((7.6 - 10.75) / 10.0, (MOD_PY0 - (BY - 0.1)) / 10.0, 0.0)
    for k, bsrc in enumerate(usb[0].bRepBodies):
        cp = tm.copy(bsrc)
        tm.transform(cp, T)
        nb = c.bRepBodies.add(cp)
        nb.name = 'MOD_USBC_%02d' % k
        try:
            nb.appearance = bsrc.appearance
        except Exception:
            pass
    # ---- rear charging socket: the board's USB-C connector geometry rotated so its mouth faces +y, flush with the rear wall; short USB-C extension cable to a plug on the module
    rot = adsk.core.Matrix3D.create()
    rot.setWithCoordinateSystem(adsk.core.Point3D.create(0, 0, 0), adsk.core.Vector3D.create(1, 0, 0), adsk.core.Vector3D.create(0, 0, 1), adsk.core.Vector3D.create(0, -1, 0))   # (x, y, z) -> (x, -z, y)
    cps = []
    for bsrc in usb[0].bRepBodies:
        cp = tm.copy(bsrc)
        tm.transform(cp, rot)
        cps.append((cp, bsrc))
    mnx = min(cp.boundingBox.minPoint.x for cp, _ in cps) * 10.0
    mxx = max(cp.boundingBox.maxPoint.x for cp, _ in cps) * 10.0
    mxy = max(cp.boundingBox.maxPoint.y for cp, _ in cps) * 10.0
    mnz = min(cp.boundingBox.minPoint.z for cp, _ in cps) * 10.0
    mxz = max(cp.boundingBox.maxPoint.z for cp, _ in cps) * 10.0
    T2 = adsk.core.Matrix3D.create()
    T2.translation = adsk.core.Vector3D.create((PORT_X - (mnx + mxx) / 2.0) / 10.0, (D / 2 - 0.2 - mxy) / 10.0, (PORT_Z + 0.51 - (mnz + mxz) / 2.0) / 10.0)
    for k, (cp, bsrc) in enumerate(cps):
        tm.transform(cp, T2)
        nb = c.bRepBodies.add(cp)
        nb.name = 'PORT_USBC_%02d' % k
        try:
            nb.appearance = bsrc.appearance
        except Exception:
            pass
    plug = bx_(7.6 - 6.0, 7.6 + 6.0, MOD_PY0 - 4.25, MOD_PY0 + 2.25, 23.0, Z_TIP)                                # right-angle USB-C plug body on the module connector (overmold 12 x 6.5 x 11)
    add(c, 'PLUG_USBC_module', plug, 'black')
    n_, w_, c_ = wire('CABLE_USBC_ext', [(7.6, MOD_PY0 + 2.25, 27.0), (7.6, 4.0, 27.0), (PORT_X, 9.0, PORT_Z)], 'black', 1.5)
    add(c, 'CABLE_USBC_extension', w_, 'black')
    return g


def run3(stage='all'):
    app = adsk.core.Application.get()
    d = adsk.fusion.Design.cast(app.activeProduct)
    r = d.rootComponent
    if stage == 'reset':
        clear_groups(r)
        # NOTE: the board group is NOT moved here. It was moved forward by BY once (+8 mm correction after an accidental double move); the final PCB y is -8.0 .. -7.0
    if stage == 'shell':
        stage_shell(r)
    if stage == 'rf':
        stage_rf(r)
    if stage == 'fasteners':
        stage_fasteners(r)
    if stage == 'power':
        stage_power(r)
    N11['paint_all'](r)
    print('stage', stage, 'done; groups:', [o.component.name[:22] for o in r.occurrences])
