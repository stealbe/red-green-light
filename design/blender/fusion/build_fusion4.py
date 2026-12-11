"""Fusion stage 4: BODY rebuilt NATIVELY from the parameters of the approved Blender shell (exact planes / cylinders instead of ~10k triangles),
handle axle M1.6x14 (tapped in the roof, handle turns on the smooth shank), recess with wider front edge, groove-pit floor closed.
Runs INSIDE Fusion. mm everywhere (API takes cm; helpers convert)."""
import adsk.core, adsk.fusion, math, time, json

NS4 = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion3.py', encoding='utf-8').read(), NS4)
BASE_NS = NS4['BASE_NS']
globals().update({k: v for k, v in NS4.items() if not k.startswith('__')})

XS = 31.0            # cover screw / pad x position (pads 7.5 wide: x 27.25 .. 34.75)
COVER_Z = (105.3, 157.5)   # cover screws: ABOVE the 18650 holders (holders occupy z 6.8 .. 93.2 and pass the rear corners on their way in)
SPEC['iso7046_m16'] = (1.6, 'M1.6x0.35')
_make_screw3 = NS4['make_screw']


def make_screw(kind, s, d, L):
    if kind != 'iso7046_m16':
        return _make_screw3(kind, s, d, L)
    dn = (-d[0], -d[1], -d[2])
    head = rod(s, add(s, mul(d, 0.7)), 1.5, 0.8)                        # countersunk, dk 3.0
    cut(head, cross_slot(s, dn, 1.8, 0.4, 0.5))
    union(head, rod(add(s, mul(d, 0.7)), add(s, mul(d, L)), 0.8))          # shank starts below the slot
    return head


BZX, BZY = 18.5, 8.0      # buzzer position (right of the USB-C column, behind the control row)

# body-fixed rails: (x0, x1, y0, y1, z0, z1, groove (x0, x1, y0, y1))
RAILS = [
    (-34.5, -12.97, 1.0, 4.1, 110.5, 154.0, (-14.57, -12.90, 1.9, 3.2)),      # RX left   (PCB x -14.47 .. 13.47, y 2.0 .. 3.1)
    (11.97, 34.5, 1.0, 4.1, 110.5, 150.0, (11.90, 13.57, 1.9, 3.2)),          # RX right (ends under the buzzer's low entry height)
    (-34.5, -14.75, 8.8, 11.8, 130.0, 154.0, (-16.45, -14.70, 9.6, 11.0)),    # CHG left  (PCB x -16.35 .. 3.65, y 9.7 .. 10.9): directly BEHIND the RX board, same USB-C column
]


def holes():
    H = []
    for sx in (-1, 1):
        for z in COVER_Z:
            H.append(dict(tag='cover', axis='Y', c=(sx * XS, z), plug=None, drill=(18.5, 24.5, 1.25), thr='M3x0.5'))
    for sx in (-1, 1):
        for z in (42.5, 126.5):
            H.append(dict(tag='ledboard', axis='Y', c=(sx * 25.5, z), plug=None, drill=(-14.5, -7.5, 0.8), thr='M2x0.4'))
    for x in (6.4, 25.8):
        H.append(dict(tag='ctrlpcb', axis='Z', c=(x, -0.8), plug=None, drill=(159.0, 164.1, 0.8), thr='M2x0.4'))
    for x in (-20.0, 0.0, 20.0):                                    # removable partition: 3 x M3 into the top of the bulkhead
        H.append(dict(tag='partition', axis='Z', c=(x, -0.2), plug=None, drill=(92.4, 98.6, 1.25), thr='M3x0.5'))
    for sx in (-1, 1):
        H.append(dict(tag='foot', axis='Z', c=(sx * 28.0, 18.0), plug=None, drill=(1.0, 5.5, 1.25), thr='M3x0.5'))
    for sx in (-1, 1):                                              # handle axle: tapped M1.6 in the roof, x 29.0 .. 24.8
        H.append(dict(tag='handle', axis='X', c=(17.0, 163.6), plug=None, drill=(sx * 29.0, sx * 24.8, 0.625), thr='M1.6x0.35'))
    return H


def screws():
    S = []
    for sx in (-1, 1):
        for z in COVER_Z:
            S.append(('cover', 'iso7380_m3', (sx * XS, 25.2, z), (0, -1, 0), 6.0))
    for z in LENS_Z:
        for (x, zz) in lens_screw_pos(z):
            S.append(('lens', 'iso7380_m25', (x, -28.4, zz), (0, 1, 0), 10.0))
    for sx in (-1, 1):
        for z in (42.5, 126.5):
            S.append(('ledboard', 'iso7045_m2', (sx * 25.5, -6.4, z), (0, -1, 0), 8.0))
    for x in (6.4, 25.8):
        S.append(('ctrlpcb', 'iso7045_m2', (x, -0.8, 157.9), (0, 0, 1), 6.0))
    for sx in (-1, 1):
        S.append(('foot', 'iso7046_m3', (sx * 28.0, 18.0, 0.0), (0, 0, 1), 5.0))
    for x in (-20.0, 0.0, 20.0):                                    # removable partition: countersunk M3x8 into the bulkhead top
        S.append(('partition', 'iso7046_m3', (x, -0.2, 100.8), (0, 0, -1), 8.0))
    for x in (-23.25, 23.25):                                       # cell retaining bar hangs under the partition: countersunk M3x6 into the bar flange
        S.append(('bar', 'iso7046_m3', (x, 16.0, 100.8), (0, 0, -1), 6.0))
    for sx in (-1, 1):                                              # handle axle: M1.6 x 14 countersunk (head dk 3.0) from the outside
        S.append(('handle', 'iso7046_m16', (sx * 39.0, 17.0, 163.6), (-sx, 0, 0), 14.0))
    return S


BASE_NS['holes'] = holes
BASE_NS['screws'] = screws
BASE_NS['make_screw'] = make_screw


# ----------------------------------------------------------------------------- native BODY
def U_strip(hw, z0, z1):
    """band of half-width hw around the U handle path: right leg x=+32 (y 17 .. -5), R6 corner, bar y=-11, left leg (exact arcs)"""
    zc, hz = (z0 + z1) / 2.0, z1 - z0
    a = None

    def add_part(p):
        nonlocal a
        if a is None:
            a = p
        else:
            union(a, p)

    for sx in (-1, 1):
        add_part(_obb((sx * 32.0, 5.9, zc), XV, YV, 2 * hw, 22.2, hz))
        ring = rod((sx * 26.0, -5.0, z0), (sx * 26.0, -5.0, z1), 6.0 + hw)
        cut(ring, rod((sx * 26.0, -5.0, z0 - 1.0), (sx * 26.0, -5.0, z1 + 1.0), 6.0 - hw))
        quad = _obb((sx * 31.5, -11.0, zc), XV, YV, 11.0, 12.0, hz + 2.0)
        tm.booleanOperation(ring, quad, BOOL.IntersectionBooleanType)
        add_part(ring)
    add_part(_obb((0.0, -11.0, zc), XV, YV, 52.4, 2 * hw, hz))
    return a


def bx_(x0, x1, y0, y1, z0, z1):
    return _obb(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), XV, YV, x1 - x0, y1 - y0, z1 - z0)


def filleted_shell(r):
    """78 x 54 R11 outline z 1.5 .. 166.5 (y -27 .. 27) with R1.6 around the top and the bottom -- body AND cover are cut from it"""
    shell = r.bRepBodies.add(rrect_z(0.0, 0.0, 78.0, 54.0, 11.0, Z0, ZT))
    shell.name = 'TMP_SHELL'
    ed = []
    seen = set()
    for f in shell.faces:
        g = f.geometry
        if g.surfaceType == adsk.core.SurfaceTypes.PlaneSurfaceType and abs(g.normal.z) > 0.99:
            for e in f.edges:
                k = e.tempId
                if k not in seen:
                    seen.add(k)
                    ed.append(e)
    col = adsk.core.ObjectCollection.create()
    for e in ed:
        col.add(e)
    fi = r.features.filletFeatures.createInput()
    fi.addConstantRadiusEdgeSet(col, adsk.core.ValueInput.createByReal(0.16), True)
    r.features.filletFeatures.add(fi)
    w = tm.copy(shell)
    shell.deleteMe()
    return w


def native_body(r):
    w = filleted_shell(r)
    cut(w, _obb((0, 27.0, 84.0), XV, YV, 100.0, 6.0, 200.0))
    cut(w, rrect_z(0.0, 4.0, 68.0, 52.0, 6.0, Z0 + 5.0, ZT - 5.0))

    # ---- material
    for sx in (-1, 1):
        union(w, rrect_y(sx * XS, 105.3, 7.5, 13.8, PAD_R, 18.0, 24.0))                      # middle pad: sits on the partition ledge (z 98.4) and on the wall; ABOVE the holders
        union(w, rrect_y(sx * XS, 157.3, 7.5, 8.6, PAD_R, 18.0, 24.0))                       # top pad reaches the ceiling (z 161.6); the groove pit is cut afterwards
    union(w, _obb((0, -0.9, 52.2), XV, YV, 69.0, 5.0, 92.4))                               # battery bulkhead
    for sx in (-1, 1):                                                                      # small side ledges: rear corners of the REMOVABLE partition rest on them
        union(w, bx_(min(sx * 32.0, sx * 34.5), max(sx * 32.0, sx * 34.5), 12.0, 20.0, 94.0, 98.4))
    for (x0, x1, y0, y1, z0, z1, g) in RAILS:                                              # body-fixed rails: boards enter flat from the rear LOW and are lifted into the open-bottom grooves
        union(w, bx_(x0, x1, y0, y1, z0, z1))
    for sx in (-1, 1):
        for z in (42.5, 126.5):
            union(w, rod((sx * 25.5, -22.5, z), (sx * 25.5, -8.0, z), 2.6))                # LED board standoffs
    union(w, U_strip(4.3, ZT - 9.0, ZT - 4.9))                                             # material under the groove
    for sx in (-1, 1):
        union(w, rod((sx * 32.0, 17.0, ZT - 9.0), (sx * 32.0, 17.0, 160.9), 4.4))           # closes the floor under the pit ends of the groove
    for x in (6.4, 25.8):
        union(w, rod((x, -0.8, 159.5), (x, -0.8, 161.6), 1.8))                              # control PCB posts r1.8: 1.0 mm wall around the M2 tap                            # control PCB posts (r1.3: not to be confused with the M3 tap holes)

    # ---- cuts
    for sx in (-1, 0, 1):                                                                   # three 18650 holders
        xh, zh = sx * 23.0, 50.0
        for xs, ys, dd in ((-35.8, 8.0, 1.6), (-27.6, -8.0, 3.6), (27.6, 8.0, 3.6)):
            cut(w, rod((xh + ys, -2.1, zh + xs), (xh + ys, 1.6, zh + xs), (dd + 0.3) / 2.0))  # peg holes, 3.7 deep from the bulkhead face
    for z in LENS_Z:
        cut(w, rod((0, -28.0, z), (0, -21.0, z), 16.0))                                     # lens opening
        cut(w, rod((0, -27.5, z), (0, -25.3, z), 17.2))                                     # flange seat 1.7 deep
        for (x, zz) in lens_screw_pos(z):
            cut(w, rod((x, -27.6, zz), (x, -21.5, zz), 1.4))                                # single screw system: M2.5 clearance
    cut(w, _obb((0, -26.6, Z0 + 17.0), XV, YV, 54.0, 1.0, 1.4))                             # amber accent groove
    for (x0, x1, y0, y1, z0, z1, g) in RAILS:                                              # PCB grooves, open at the bottom (and at the top)
        cut(w, bx_(g[0], g[1], g[2], g[3], z0 - 0.5, z1 + 0.5))
    cut(w, bx_(-15.2, 14.2, 1.5, 7.1, 160.9, 165.1))                                       # pocket over the RX end (RX is the FRONT board)
    cut(w, bx_(-17.2, 4.6, 8.6, 14.6, 160.9, 165.1))                                       # pocket over the CHG end (behind RX)
    cut(w, rrect_z(0.0, 6.0, 53.6, 23.0, 3.0, 165.6, 167.0))                               # whole top panel recessed 0.9: y -5.5 .. 17.5 (covers both USB-C ports + the plug overmolds)
    outl = json.load(open(DESIGN + 'port_outlines_e.json'))
    for o in outl:
        poly = offset_poly(simplify([tuple(p) for p in o['hull']]), 0.12)
        cut(w, poly_tool(r, poly, 161.0, 166.8))                                            # connector-shaped openings
    cut(w, rrect_z(20.0, -3.25, 6.4, 2.8, 0.6, 160.5, 168.5))                               # slider window (2-position switch: knob travel 3.0)
    for x in (10.2, 14.2):
        cut(w, rod((x, -3.25, 160.5), (x, -3.25, 168.5), 1.25))                              # light pipe holes
    cut(w, rod((BZX, BZY, 160.7), (BZX, BZY, 164.7), 6.2))                                   # buzzer pocket (0.9 roof over it)
    for k in range(7):
        a = math.radians(60 * (k - 1))
        rr = 0.0 if k == 0 else 2.6
        cut(w, rod((BZX + rr * math.cos(a), BZY + rr * math.sin(a), 164.6), (BZX + rr * math.cos(a), BZY + rr * math.sin(a), 165.8), 0.5))
    cut(w, U_strip(3.1, ZT - 5.6, ZT + 1.0))                                                # handle groove (same path as the handle)
    for sx in (-1, 1):
        cut(w, rod((sx * 32.0, 17.0, ZT - 5.6), (sx * 32.0, 17.0, ZT + 1.2), 3.1))          # round groove ends at the pivots
        cut(w, rod((sx * 34.5, 17.0, 163.6), (sx * 39.6, 17.0, 163.6), 0.95))               # axle clearance through the side wall
        cut(w, rod((sx * 39.0, 17.0, 163.6), (sx * 38.35, 17.0, 163.6), 1.6, 0.95))           # 90 deg countersink for the M1.6 head
        cut(w, rod((sx * 39.6, 17.0, 163.6), (sx * 39.0, 17.0, 163.6), 1.6))
        cut(w, rod((sx * 28.0, -18.0, 1.4), (sx * 28.0, -18.0, 2.1), 4.7))                  # glued rubber foot pocket
    H = holes()
    for h in H:
        a, b, rd = h['drill']
        cut(w, rod(along(h['axis'], h['c'], a), along(h['axis'], h['c'], b), rd))
    return w


def stage_body4(r, t0):
    for n in [b.name for b in r.bRepBodies]:
        if n == 'BODY' or n.startswith('SCREW_') or n.startswith('TMP_'):
            find_body(r, n).deleteMe()
    src = find_body(r, 'BODY_mesh')
    if src:
        src.isLightBulbOn = False
    body = r.bRepBodies.add(native_body(r))
    body.name = 'BODY'
    print('BODY4 native faces', body.faces.count, 'vol cm3', round(body.physicalProperties.volume, 3), round(time.time() - t0, 1), 's')


def _revolved_corner(r, sx, ZC, RR):
    """quarter torus of the handle corner (centre (sx*26, -5), R6) made with a REVOLVE feature (boolean ops with tm.createTorus silently fail)"""
    P3 = adsk.core.Point3D.create
    for off in (-0.5, 0.5):
        pin = r.constructionPlanes.createInput()
        pin.setByOffset(r.xZConstructionPlane, adsk.core.ValueInput.createByReal(off))
        pl = r.constructionPlanes.add(pin)
        if abs(pl.geometry.origin.y * 10.0 + 5.0) < 0.01:
            break
        pl.deleteMe()
    sk = r.sketches.add(pl)
    c = sk.modelToSketchSpace(P3(sx * 3.2, -0.5, ZC / 10.0))
    sk.sketchCurves.sketchCircles.addByCenterRadius(P3(c.x, c.y, 0), RR / 10.0)
    a0 = sk.modelToSketchSpace(P3(sx * 2.6, -0.5, ZC / 10.0 - 1.0))
    a1 = sk.modelToSketchSpace(P3(sx * 2.6, -0.5, ZC / 10.0 + 1.0))
    axis = sk.sketchCurves.sketchLines.addByTwoPoints(P3(a0.x, a0.y, 0), P3(a1.x, a1.y, 0))
    prof = sk.profiles.item(0)
    for ang in (math.pi / 2, -math.pi / 2):
        ri = r.features.revolveFeatures.createInput(prof, axis, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        ri.setAngleExtent(False, adsk.core.ValueInput.createByReal(ang))
        f = r.features.revolveFeatures.add(ri)
        bd = f.bodies.item(0)
        if bd.boundingBox.minPoint.y * 10.0 < -10.0:                      # the quarter reaches y = -11: right direction
            tmp = tm.copy(bd)
            bd.deleteMe()
            for o in (sk, pl):
                try:
                    o.deleteMe()
                except Exception:
                    pass
            return tmp
        bd.deleteMe()
    raise RuntimeError('revolve direction not found')


def stage_handle4(r, t0):
    """HANDLE built natively on the SAME path as the groove: two legs (x +-32, y 17 .. -5), two R6 quarter tori (revolve), the bar (y -11), spheres at the pivots.
    -> planes / cylinders / tori, no triangles"""
    for n in [b.name for b in r.bRepBodies]:
        if n == 'HANDLE':
            find_body(r, n).deleteMe()
    ZC, RR = 163.6, 2.5
    P3 = adsk.core.Point3D.create
    pieces = []
    for sx in (-1, 1):
        pieces.append(rod((sx * 32.0, 17.0, ZC), (sx * 32.0, -5.0, ZC), RR))                   # leg
        pieces.append(_revolved_corner(r, sx, ZC, RR))                                           # R6 corner
        pieces.append(tm.createSphere(P3(sx * 3.2, 1.7, ZC / 10.0), RR / 10.0))                  # round end on the pivot axis
    pieces.append(rod((-26.0, -11.0, ZC), (26.0, -11.0, ZC), RR))                                # bar
    w = pieces[0]
    for pc in pieces[1:]:
        union(w, pc)
    for sx in (-1, 1):
        cut(w, rod((sx * 28.0, 17.0, ZC), (sx * 36.0, 17.0, ZC), 0.95))                          # plain bearing hole d1.9 for the M1.6 shank
    nb = r.bRepBodies.add(w)
    nb.name = 'HANDLE'
    bb = nb.boundingBox
    from collections import Counter
    print('HANDLE native: y %.1f..%.1f x %.1f..%.1f z %.1f..%.1f faces %d %s vol mm3 %.0f lumps %d (expected ~2250)' % (
        bb.minPoint.y * 10, bb.maxPoint.y * 10, bb.minPoint.x * 10, bb.maxPoint.x * 10, bb.minPoint.z * 10, bb.maxPoint.z * 10, nb.faces.count,
        dict(Counter(type(f.geometry).__name__ for f in nb.faces)), nb.physicalProperties.volume * 1000, nb.lumps.count))


def stage_all4(stage='all'):
    t0 = time.time()
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    r = d.rootComponent
    if stage in ('all', 'body'):
        stage_body4(r, t0)
    if stage in ('all', 'handle'):
        stage_handle4(r, t0)
    if stage in ('all', 'threads'):
        BASE_NS['stage_threads'](r, t0)
    if stage in ('all', 'screws'):
        for b in [x.name for x in r.bRepBodies]:
            if b.startswith('SCREW_'):
                find_body(r, b).deleteMe()
        BASE_NS['stage_screws'](r, t0)


