"""Fusion stage 3: ONE M3 screw system for lens + reflector/diffuser + visor, smooth visor with rounded edges, whole top panel recessed,
handle pivots closed and threaded. Runs INSIDE Fusion. mm everywhere (the API takes cm; helpers convert)."""
import adsk.core, adsk.fusion, math, time, json

NS3 = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion2.py', encoding='utf-8').read(), NS3)
BASE_NS = NS3['NS']                                  # namespace of build_fusion.py (its stage_screws / stage_threads use it)
globals().update({k: v for k, v in NS3.items() if not k.startswith('__')})

RSC = 23.8            # screw circle radius around each lens axis (45 deg positions)
BEZ_R = 26.8          # visor bezel radius: stays on the flat part of the front face (flat is x +-28, the corners start there)
COLLAR_R = 3.3
SPEC['iso7380_2_m3'] = (3.0, 'M3x0.5')
SPEC['iso7380_m25'] = (2.5, 'M2.5x0.45')      # ISO 7380 button head M2.5: dk 4.7, k 1.5, hex AF 1.5


def make_screw(kind, s, d, L):
    if kind == 'iso7380_m25':
        dn = (-d[0], -d[1], -d[2])
        head = rod(s, add(s, mul(dn, 1.1)), 2.35)
        top = rod(add(s, mul(dn, 1.1)), add(s, mul(dn, 1.5)), 2.35, 1.95)
        union(head, top)
        cut(head, hex_socket(add(s, mul(dn, 1.5)), dn, 1.5, 0.9))
        union(head, rod(s, add(s, mul(d, L)), 1.25))
        return head
    if kind != 'iso7380_2_m3':
        return NS3['make_screw'](kind, s, d, L)
    dn = (-d[0], -d[1], -d[2])
    shank = rod(s, add(s, mul(d, L)), 1.5)
    head = rod(s, add(s, mul(dn, 0.8)), COLLAR_R)                                  # collar 0.8 thick
    dome = rod(add(s, mul(dn, 0.8)), add(s, mul(dn, 1.7)), 2.85)
    top = rod(add(s, mul(dn, 1.7)), add(s, mul(dn, 2.1)), 2.85, 2.3)
    union(head, dome)
    union(head, top)
    cut(head, hex_socket(add(s, mul(dn, 2.1)), dn, 2.0, 1.1))
    union(head, shank)
    return head


def lens_screw_pos(z):
    out = []
    for k in range(4):
        a = math.radians(45 + 90 * k)
        out.append((RSC * math.cos(a), z + RSC * math.sin(a)))
    return out


def holes():
    """tapped holes in BODY (everything that is threaded in the housing itself)"""
    H = []
    for sx in (-1, 1):
        for z in (Z0 + 9.0, ZT - 9.0):
            H.append(dict(tag='cover', axis='Y', c=(sx * 30.0, z), plug=None, drill=(18.5, 24.5, 1.25), thr='M3x0.5'))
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
    for z in LENS_Z:                                  # the single system: bezel (1.4) + front wall (5.0) + reflector flange (4.0)
        for (x, zz) in lens_screw_pos(z):
            S.append(('lens', 'iso7380_2_m3', (x, -28.4, zz), (0, 1, 0), 10.0))
    for sx in (-1, 1):
        for z in (42.5, 126.5):
            S.append(('ledboard', 'iso7045_m2', (sx * 25.5, -6.4, z), (0, -1, 0), 8.0))
    for x in (7.6, 25.8):
        S.append(('ctrlpcb', 'iso7045_m2', (x, -5.45, 157.9), (0, 0, 1), 6.0))
    for sx in (-1, 1):
        S.append(('foot', 'iso7046_m3', (sx * 28.0, 18.0, 0.0), (0, 0, 1), 5.0))
    for sx in (-1, 1):                                # handle pivots: countersunk M3x9 from the outside, 4.5 mm (1.5 d) engaged in the tapped rod, 0.5 mm wall left
        S.append(('handle', 'iso7046_m2', (sx * 39.0, 17.0, 163.6), (-sx, 0, 0), 8.0))
    return S


BASE_NS['holes'] = holes
BASE_NS['screws'] = screws
BASE_NS['make_screw'] = make_screw


# ----------------------------------------------------------------------------- BODY
def stage_body3(r, t0):
    for n in [b.name for b in r.bRepBodies]:
        if n == 'BODY' or n.startswith('SCREW_'):
            find_body(r, n).deleteMe()
    src = find_body(r, 'BODY_mesh')
    work = tm.copy(src)
    # square cover pads
    for sx in (-1, 1):
        union(work, rrect_y(sx * 30.0, Z0 + 9.0, PAD, PAD, PAD_R, 18.0, 24.0))
        union(work, rrect_y(sx * 30.0, 156.75, PAD, 7.5, PAD_R, 18.0, 24.0))        # top pad stops at z 160.5: the handle groove pit floor is at 160.9
    # fill the old connector openings / wells and the buzzer pocket top
    union(work, rrect_z(1.4, 17.7, 25.4, 8.8, 0.5, 165.1, 166.5))
    for cx in (-8.0, 16.5):
        union(work, rrect_z(cx, 2.65, 12.0, 8.4, 0.5, 165.1, 166.5))
    union(work, rod((-20.5, 13.0, 164.7), (-20.5, 13.0, 165.3), 6.5))            # buzzer skin: pocket top lowered 0.6 (recess leaves 0.9 over the grille)
    # old rim screw holes (r19, M2) and old reflector ear holes (x +-21.5) are closed
    for z in LENS_Z:
        for k in range(4):
            a = math.radians(45 + 90 * k)
            union(work, rod((19.0 * math.cos(a), -27.0, z + 19.0 * math.sin(a)), (19.0 * math.cos(a), -22.6, z + 19.0 * math.sin(a)), 1.2))
        for sx in (-1, 1):
            union(work, rod((sx * 21.5, -26.1, z), (sx * 21.5, -22.0, z), 1.2))
    # handle pivots: close the old bore + counterbore in the side wall (x 35.1 .. 39; the groove void is left alone)
    for sx in (-1, 1):
        union(work, rod((sx * 35.4, 17.0, 163.6), (sx * 39.0, 17.0, 163.6), 2.95))
    # --- the whole top panel is recessed 0.9 mm (floor z = 165.6 = connector mouth plane)
    cut(work, rrect_z(0.0, 7.6, 55.2, 28.8, 3.0, 165.6, 167.0))
    # connector-shaped openings (shell outline + 0.12) through the remaining roof
    outl = json.load(open(DESIGN + 'port_outlines.json'))
    for o in outl:
        poly = offset_poly(simplify([tuple(p) for p in o['hull']]), 0.12)
        cut(work, poly_tool(r, poly, 161.0, 166.8))
    # buzzer grille, 7 x D1.0 through the 0.9 roof
    for k in range(7):
        a = math.radians(60 * (k - 1))
        rr = 0.0 if k == 0 else 2.6
        cut(work, rod((-20.5 + rr * math.cos(a), 13.0 + rr * math.sin(a), 164.6), (-20.5 + rr * math.cos(a), 13.0 + rr * math.sin(a), 165.8), 0.5))
    # --- single screw system: M3 clearance through the front wall + countersunk handle pivots
    for z in LENS_Z:
        for (x, zz) in lens_screw_pos(z):
            cut(work, rod((x, -27.6, zz), (x, -21.5, zz), 1.7))
    for sx in (-1, 1):
        cut(work, rod((sx * 33.8, 17.0, 163.6), (sx * 39.5, 17.0, 163.6), 1.15))                  # clearance d2.3 through the wall
        cut(work, rod((sx * 38.99, 17.0, 163.6), (sx * 38.1, 17.0, 163.6), 2.0, 1.15))               # 90 deg countersink for the M2 head (dk 3.8)
        cut(work, rod((sx * 39.6, 17.0, 163.6), (sx * 38.99, 17.0, 163.6), 2.0))
    # tapped holes (cover, LED board, control PCB, foot)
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
    print('BODY3 faces', body.faces.count, 'vol cm3', round(body.physicalProperties.volume, 3), round(time.time() - t0, 1), 's')


# ----------------------------------------------------------------------------- VISOR (bezel + hood), REFLECTOR FLANGE
def edge_mid(e):
    p = e.pointOnEdge
    return p.x * 10.0, p.y * 10.0, p.z * 10.0


def fillet(r, body, edges, rad, label):
    if not edges:
        print('fillet', label, 'no edges')
        return False
    for rr in (rad, rad * 0.7, rad * 0.5):
        try:
            col = adsk.core.ObjectCollection.create()
            for e in edges:
                col.add(e)
            fi = r.features.filletFeatures.createInput()
            fi.addConstantRadiusEdgeSet(col, adsk.core.ValueInput.createByReal(rr / 10.0), True)
            r.features.filletFeatures.add(fi)
            print('fillet', label, 'R%.2f ok (%d edges)' % (rr, len(edges)))
            return True
        except Exception as ex:
            print('fillet', label, 'R%.2f failed' % rr, str(ex)[:80])
    return False


def make_visor3(zc):
    FACE = -27.0
    Yf = FACE - 1.4
    bez = rod((0, Yf, zc), (0, FACE, zc), BEZ_R)
    cut(bez, rod((0, Yf - 1.0, zc), (0, FACE + 1.0, zc), 16.2))
    lip = rod((0, FACE, zc), (0, FACE + 0.4, zc), 17.0)
    cut(lip, rod((0, FACE - 1.0, zc), (0, FACE + 1.0, zc), 16.2))
    union(bez, lip)
    ytip = Yf - 13.6
    tube = rod((0, ytip - 0.1, zc), (0, Yf + 0.7, zc), 20.2)
    cut(tube, rod((0, ytip - 1.0, zc), (0, Yf + 2.0, zc), 18.8))
    R = 20.83
    tm.booleanOperation(tube, rod((0, ytip + R, zc - 30.0), (0, ytip + R, zc + 30.0), R), BOOL.IntersectionBooleanType)
    cut(tube, NS3['_obb']((0, Yf - 12.0, zc - 3.5 - 15.0), XV, YV, 60.0, 40.0, 30.0))
    union(bez, tube)
    for (x, zz) in lens_screw_pos(zc):
        cut(bez, rod((x, Yf - 0.5, zz), (x, FACE + 0.3, zz), 1.4))                # M2.5 clearance d2.8 through the bezel
    return bez


def stage_visors3(r, t0):
    for n in [b.name for b in r.bRepBodies]:
        if n.startswith('VISOR_') or n.startswith('REFL_FLANGE'):
            find_body(r, n).deleteMe()
    for key, z in zip(('red', 'green'), LENS_Z):
        b = r.bRepBodies.add(make_visor3(z))
        b.name = 'VISOR_' + key
        Yf = -28.4
        # 1) front edge of the hood (arch end, inner and outer edges, crescent tips): R0.45
        ed = [e for e in b.edges if edge_mid(e)[1] < Yf - 1.0]
        fillet(r, b, ed, 0.45, key + ' hood end')
        # 2) smooth transition hood -> bezel (outer wall R1.5, inner wall R1.0)
        ed = []
        for e in b.edges:
            x, y, zz = edge_mid(e)
            if abs(y - Yf) < 0.06:
                rad = math.hypot(x, zz - z)
                if abs(rad - 20.2) < 0.15 or abs(rad - 18.8) < 0.15:
                    ed.append(e)
        fillet(r, b, ed, 0.8, key + ' hood root')
        # 3) round the front edge of the bezel (outer circle) R0.8
        ed = []
        for e in b.edges:
            x, y, zz = edge_mid(e)
            if abs(y - Yf) < 0.06 and abs(math.hypot(x, zz - z) - BEZ_R) < 0.15:
                ed.append(e)
        fillet(r, b, ed, 0.8, key + ' bezel edge')
        print('VISOR', key, 'faces', b.faces.count, 'vol mm3', round(b.physicalProperties.volume * 1000, 1))
        # reflector mounting flange (the diffuser/reflector part is bonded to it): ring + 4 tabs, tapped M3 through the tabs
        fl = rod((0, -22.0, z), (0, -18.0, z), 21.5)
        cut(fl, rod((0, -23.0, z), (0, -17.0, z), 17.5))
        for (x, zz) in lens_screw_pos(z):
            union(fl, rod((x, -22.0, zz), (x, -18.0, zz), 4.5))
        for (x, zz) in lens_screw_pos(z):
            cut(fl, rod((x, -22.5, zz), (x, -17.5, zz), 1.025))
        fb = r.bRepBodies.add(fl)
        fb.name = 'REFL_FLANGE_' + key
        faces = [f for f in cyl_faces(fb, 1.025) if f.area * 100.0 > 3.0]
        thread(r, faces, 'M2.5x0.45', True)
        print('flange', key, 'threaded faces', len(faces))


# ----------------------------------------------------------------------------- HANDLE (closed pivots + tapped cross holes)
def stage_handle(r, t0):
    for n in [b.name for b in r.bRepBodies]:
        if n == 'HANDLE':
            find_body(r, n).deleteMe()
    mb = r.meshBodies.add(BASE + 'HANDLE.stl', adsk.fusion.MeshUnits.MillimeterMeshUnit).item(0)
    inp = r.features.meshConvertFeatures.createInput([mb])
    inp.meshConvertMethodType = adsk.fusion.MeshConvertMethodTypes.FacetedMeshConvertMethodType
    inp.meshConvertOperationType = adsk.fusion.MeshConvertOperationTypes.ParametricFeatureMeshConvertOperationType
    r.features.meshConvertFeatures.add(inp)
    hb = [b for b in r.bRepBodies if b.name == 'HANDLE'][-1]
    bb = hb.boundingBox
    print('HANDLE bbox x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f' % tuple(v * 10 for v in (bb.minPoint.x, bb.maxPoint.x, bb.minPoint.y, bb.maxPoint.y, bb.minPoint.z, bb.maxPoint.z)))
    w = tm.copy(hb)
    for sx in (-1, 1):
        union(w, rod((sx * 30.0, 17.0, 163.6), (sx * 34.0, 17.0, 163.6), 1.45))            # old pin cross hole d2.7
        cut(w, rod((sx * 28.0, 17.0, 163.6), (sx * 36.0, 17.0, 163.6), 0.8))              # tap drill d1.6 (M2) through the rod
        cap = tm.createSphere(adsk.core.Point3D.create(sx * 32.0 / 10.0, 17.0 / 10.0, 163.6 / 10.0), 2.5 / 10.0)      # round end on the pivot axis covers the screw
        cut(cap, rod((sx * 28.0, 17.0, 163.6), (sx * 36.0, 17.0, 163.6), 0.8))
        union(w, cap)
    nb = r.bRepBodies.add(w)
    hb.deleteMe()
    nb.name = 'HANDLE'
    faces = [f for f in cyl_faces(nb, 0.8) if f.area * 100.0 > 3.0]
    thread(r, faces, 'M2x0.4', True)
    print('HANDLE faces', nb.faces.count, 'threaded', len(faces))


def stage_all3(stage='all'):
    t0 = time.time()
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    r = d.rootComponent
    if stage in ('all', 'body'):
        stage_body3(r, t0)
    if stage in ('all', 'visors'):
        stage_visors3(r, t0)
    if stage in ('all', 'handle'):
        stage_handle(r, t0)
    if stage in ('all', 'threads'):
        BASE_NS['stage_threads'](r, t0)
    if stage in ('all', 'screws'):
        for b in [x.name for x in r.bRepBodies]:
            if b.startswith('SCREW_'):
                find_body(r, b).deleteMe()
        BASE_NS['stage_screws'](r, t0)
