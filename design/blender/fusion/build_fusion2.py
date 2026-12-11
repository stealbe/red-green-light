"""Fusion stage 2 (builds on build_fusion.py): square cover pads, connector-shaped top openings, native visors with ear screws,
new cover lip with matching rounded-square notches and cell press ribs. Runs INSIDE Fusion. mm everywhere (API converts)."""
import adsk.core, adsk.fusion, math, time, json

NS = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion.py', encoding='utf-8').read(), NS)
globals().update({k: v for k, v in NS.items() if not k.startswith('__') and k not in ('main',)})

DESIGN = r'E:\Kolledge\red-green-light\design\blender' + '\\'
XV = adsk.core.Vector3D.create(1, 0, 0)
YV = adsk.core.Vector3D.create(0, 1, 0)
ZV = adsk.core.Vector3D.create(0, 0, 1)
RS = 22.3                      # rim screw circle radius
PAD = 9.0                      # rounded-square cover pad size
PAD_R = 2.0


# ----------------------------------------------------------------------------- shape helpers
def _obb(center, ld, wd, l, w, h):
    return tm.createBox(adsk.core.OrientedBoundingBox3D.create(pt(center), ld, wd, l / 10.0, w / 10.0, h / 10.0))


def rrect_y(cx, cz, w, h, R, y0, y1):
    """rounded rectangle in the XZ plane, extruded along Y (y0..y1)"""
    yc, hy = (y0 + y1) / 2.0, y1 - y0
    a = _obb((cx, yc, cz), XV, ZV, w, h - 2 * R, hy) if h - 2 * R > 1e-4 else _obb((cx, yc, cz), XV, ZV, w - 2 * R, h, hy)
    if h - 2 * R > 1e-4 and w - 2 * R > 1e-4:
        union(a, _obb((cx, yc, cz), XV, ZV, w - 2 * R, h, hy))
    for sx in ((-1, 1) if w - 2 * R > 1e-4 else (1,)):
        for sz in ((-1, 1) if h - 2 * R > 1e-4 else (1,)):
            p = (cx + sx * (w / 2 - R), 0, cz + sz * (h / 2 - R))
            union(a, rod((p[0], y0, p[2]), (p[0], y1, p[2]), R))
    return a


def rrect_z(cx, cy, w, h, R, z0, z1):
    zc, hz = (z0 + z1) / 2.0, z1 - z0
    a = _obb((cx, cy, zc), XV, YV, w, h - 2 * R, hz)
    union(a, _obb((cx, cy, zc), XV, YV, w - 2 * R, h, hz))
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = (cx + sx * (w / 2 - R), cy + sy * (h / 2 - R))
            union(a, rod((p[0], p[1], z0), (p[0], p[1], z1), R))
    return a


def poly_tool(r, pts, z0, z1):
    """prism over a polygon (mm, XY) between z0..z1 as a temporary B-rep (made with a sketch + extrude, then copied and removed)"""
    sk = r.sketches.add(r.xYConstructionPlane)
    ls = sk.sketchCurves.sketchLines
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        ls.addByTwoPoints(adsk.core.Point3D.create(a[0] / 10.0, a[1] / 10.0, 0), adsk.core.Point3D.create(b[0] / 10.0, b[1] / 10.0, 0))
    ei = r.features.extrudeFeatures.createInput(sk.profiles.item(0), adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    ei.startExtent = adsk.fusion.OffsetStartDefinition.create(adsk.core.ValueInput.createByReal(z0 / 10.0))
    ei.setDistanceExtent(False, adsk.core.ValueInput.createByReal((z1 - z0) / 10.0))
    f = r.features.extrudeFeatures.add(ei)
    b = f.bodies.item(0)
    tmp = tm.copy(b)
    b.deleteMe()
    sk.deleteMe()
    return tmp


def offset_poly(poly, d):
    """outward offset of a convex counter-clockwise polygon by d"""
    n = len(poly)
    lines = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        L = math.hypot(ex, ey)
        ex, ey = ex / L, ey / L
        lines.append(((a[0] + ey * d, a[1] - ex * d), (ex, ey)))
    out = []
    for i in range(n):
        (p1, e1), (p2, e2) = lines[i - 1], lines[i]
        den = e1[0] * e2[1] - e1[1] * e2[0]
        t = ((p2[0] - p1[0]) * e2[1] - (p2[1] - p1[1]) * e2[0]) / den
        out.append((p1[0] + e1[0] * t, p1[1] + e1[1] * t))
    return out


def simplify(poly, tol=0.02):
    """drop nearly collinear points"""
    out = []
    n = len(poly)
    for i in range(n):
        a, b, c = poly[i - 1], poly[i], poly[(i + 1) % n]
        cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(cr) > tol * 0.05:
            out.append(b)
    return out


# ----------------------------------------------------------------------------- holes (new rim screw circle)
def holes():
    H = []
    for sx in (-1, 1):
        for z in (Z0 + 9.0, ZT - 9.0):
            H.append(dict(tag='cover', axis='Y', c=(sx * 30.0, z), plug=None, drill=(18.5, 24.5, 1.25), thr='M3x0.5'))
    for z in LENS_Z:
        for k in range(4):
            a = math.radians(45 + 90 * k)
            H.append(dict(tag='rim', axis='Y', c=(RS * math.cos(a), z + RS * math.sin(a)), plug=None, drill=(-27.5, -23.5, 0.8), thr='M2x0.4'))
    for sx in (-1, 1):
        for z in (42.5, 126.5):
            H.append(dict(tag='ledboard', axis='Y', c=(sx * 25.5, z), plug=(-14.2, -8.0, 1.2), drill=(-14.5, -7.5, 0.8), thr='M2x0.4'))
    for x in (7.6, 25.8):
        H.append(dict(tag='ctrlpcb', axis='Z', c=(x, -5.45), plug=None, drill=(159.0, 164.1, 0.8), thr='M2x0.4'))
    for sx in (-1, 1):
        H.append(dict(tag='foot', axis='Z', c=(sx * 28.0, 18.0), plug=(1.5, 5.5, 1.9), drill=(1.0, 5.5, 1.25), thr='M3x0.5'))
    return H


def screws():
    S = []
    for sx in (-1, 1):
        for z in (Z0 + 9.0, ZT - 9.0):
            S.append(('cover', 'iso7380_m3', (sx * 30.0, 25.2, z), (0, -1, 0), 6.0))
    for z in LENS_Z:
        for k in range(4):
            a = math.radians(45 + 90 * k)
            S.append(('rim', 'iso7046_m2', (RS * math.cos(a), -28.4, z + RS * math.sin(a)), (0, 1, 0), 4.0))
    for sx in (-1, 1):
        for z in (42.5, 126.5):
            S.append(('ledboard', 'iso7045_m2', (sx * 25.5, -6.4, z), (0, -1, 0), 8.0))
    for x in (7.6, 25.8):
        S.append(('ctrlpcb', 'iso7045_m2', (x, -5.45, 157.9), (0, 0, 1), 6.0))
    for sx in (-1, 1):
        S.append(('foot', 'iso7046_m3', (sx * 28.0, 18.0, 0.0), (0, 0, 1), 5.0))
    return S


# ----------------------------------------------------------------------------- BODY
def stage_body2(r, t0):
    for n in [b.name for b in r.bRepBodies]:
        if n == 'BODY' or n.startswith('SCREW_'):
            find_body(r, n).deleteMe()
    src = find_body(r, 'BODY_mesh')
    work = tm.copy(src)
    # 1) square cover pads (fully embedded in the side wall and in the floor / ceiling), M3 hole drilled later
    for sx in (-1, 1):
        for z in (Z0 + 9.0, ZT - 9.0):
            union(work, rrect_y(sx * 30.0, z, PAD, PAD, PAD_R, 18.0, 24.0))
    # 2) fill the old connector openings + plug wells in the skin (z 165.1 .. 166.5 only)
    union(work, rrect_z(1.4, 17.7, 25.4, 8.8, 0.5, 165.1, 166.5))
    for cx in (-8.0, 16.5):
        union(work, rrect_z(cx, 2.65, 12.0, 8.4, 0.5, 165.1, 166.5))
    # 3) old rim screw holes at r19 (front face y = -27 ... -22.8)
    for z in LENS_Z:
        for k in range(4):
            a = math.radians(45 + 90 * k)
            union(work, rod((19.0 * math.cos(a), -27.0, z + 19.0 * math.sin(a)), (19.0 * math.cos(a), -22.6, z + 19.0 * math.sin(a)), 1.2))
    # 4) connector-shaped openings: outline of each real connector shell (top slice) + 0.12 mm
    outl = json.load(open(DESIGN + 'port_outlines.json'))
    for o in outl:
        poly = [tuple(p) for p in o['hull']]
        poly = simplify(poly)
        poly = offset_poly(poly, 0.12)
        cut(work, poly_tool(r, poly, 161.0, 166.8))
    # 5) plug wells (0.9 deep, mouth plane z = 165.6): RX one well for both USB-C, micro-USB wells
    cut(work, rrect_z(1.4, 17.7, 24.5, 7.6, 0.4, 165.6, 166.8))
    for cx in (-8.0, 16.5):
        cut(work, rrect_z(cx, 2.63, 11.0, 7.4, 0.8, 165.6, 166.8))
    # 6) fastener holes
    H = holes()
    for h in H:
        if h['plug']:
            a, b, rp = h['plug']
            union(work, rod(along(h['axis'], h['c'], a), along(h['axis'], h['c'], b), rp))
    for h in H:
        a, b, rd = h['drill']
        cut(work, rod(along(h['axis'], h['c'], a), along(h['axis'], h['c'], b), rd))
    body = r.bRepBodies.add(work)
    body.name = 'BODY'
    print('BODY2 faces', body.faces.count, 'vol cm3', round(body.physicalProperties.volume, 3), round(time.time() - t0, 1), 's')


# ----------------------------------------------------------------------------- VISORS (native)
def make_visor(zc):
    FACE = -27.0
    Yf = FACE - 1.4                                           # front face of the rim ring
    rim = rod((0, Yf, zc), (0, FACE, zc), 20.2)
    cut(rim, rod((0, Yf - 1.0, zc), (0, FACE + 1.0, zc), 16.2))
    for k in range(4):                                         # ears carrying the screws: they stay OUTSIDE the hood tube
        a = math.radians(45 + 90 * k)
        union(rim, rod((RS * math.cos(a), Yf, zc + RS * math.sin(a)), (RS * math.cos(a), FACE, zc + RS * math.sin(a)), 3.4))
    lip = rod((0, FACE, zc), (0, FACE + 0.4, zc), 17.0)
    cut(lip, rod((0, FACE - 1.0, zc), (0, FACE + 1.0, zc), 16.2))
    union(rim, lip)
    ytip = Yf - 13.6
    tube = rod((0, ytip - 0.1, zc), (0, Yf + 0.7, zc), 20.2)
    cut(tube, rod((0, ytip - 1.0, zc), (0, Yf + 2.0, zc), 18.8))
    R = 20.83
    arch = rod((0, ytip + R, zc - 30.0), (0, ytip + R, zc + 30.0), R)       # vertical cylinder: arched end in plan
    tm.booleanOperation(tube, arch, BOOL.IntersectionBooleanType)
    cut(tube, _obb((0, Yf - 12.0, zc - 3.5 - 15.0), XV, YV, 60.0, 40.0, 30.0))        # crescent: nothing below zc - 3.5
    union(rim, tube)
    for k in range(4):                                         # countersink + clearance for the M2 countersunk head
        a = math.radians(45 + 90 * k)
        px, pz = RS * math.cos(a), zc + RS * math.sin(a)
        cut(rim, rod((px, Yf, pz), (px, Yf + 1.0, pz), 2.05, 1.05))
        cut(rim, rod((px, Yf - 0.5, pz), (px, FACE + 0.3, pz), 1.1))
    return rim


def stage_visors(r, t0):
    for n in [b.name for b in r.bRepBodies]:
        if n.startswith('VISOR_'):
            find_body(r, n).deleteMe()
    for m in list(r.meshBodies):
        if m.name.startswith('VISOR'):
            m.deleteMe()
    for key, z in zip(('red', 'green'), LENS_Z):
        b = r.bRepBodies.add(make_visor(z))
        b.name = 'VISOR_' + key
        print('VISOR', key, 'faces', b.faces.count, 'vol mm3', round(b.physicalProperties.volume * 1000, 1))


# ----------------------------------------------------------------------------- COVER (new lip, square notches, cell press ribs)
def stage_cover2(r, t0):
    cov = find_body(r, 'REAR_COVER')
    w = tm.copy(cov)
    cut(w, _obb((0, 22.0, 84.0), XV, ZV, 90.0, 200.0, 4.0))        # remove the old round-notch lip (y 20 .. 24); plate is y 24 .. 27
    lip = _obb((0, 22.25, 84.0), XV, ZV, 67.6, 154.6, 3.5)
    cut(lip, _obb((0, 22.25, 84.0), XV, ZV, 59.6, 146.6, 6.0))
    for sx in (-1, 1):
        for z in (Z0 + 9.0, ZT - 9.0):
            cut(lip, rrect_y(sx * 30.0, z, PAD + 0.6, PAD + 0.6, PAD_R + 0.3, 20.0, 25.0))
    union(w, lip)
    for sx in (-1, 1):                                              # press ribs against the rear of the 18650 cells (cell back at y = 19.85, 0.35 mm foam gap)
        for z in (30.0, 70.0):
            union(w, rrect_y(sx * 22.7, z, 14.0, 6.0, 2.0, 20.2, 24.0))
    nb = r.bRepBodies.add(w)
    cov.deleteMe()
    nb.name = 'REAR_COVER'
    print('COVER2 faces', nb.faces.count, 'vol cm3', round(nb.physicalProperties.volume, 3))


# ----------------------------------------------------------------------------- run
def stage_all(stage='all'):
    t0 = time.time()
    app = adsk.core.Application.get()
    d = adsk.fusion.Design.cast(app.activeProduct)
    r = d.rootComponent
    if stage in ('all', 'body'):
        stage_body2(r, t0)
    if stage in ('all', 'visors'):
        stage_visors(r, t0)
    if stage in ('all', 'cover'):
        stage_cover2(r, t0)
    if stage in ('all', 'threads'):
        stage_threads(r, t0)
    if stage in ('all', 'screws'):
        for b in [x.name for x in r.bRepBodies]:
            if b.startswith('SCREW_'):
                find_body(r, b).deleteMe()
        stage_screws(r, t0)


NS['holes'] = holes
NS['screws'] = screws

