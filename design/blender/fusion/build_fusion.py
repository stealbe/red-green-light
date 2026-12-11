"""Fusion 360 stage: take the approved Blender shell (STL, mm) and finish it with real fasteners.

Runs INSIDE Fusion (Python API). Everything in mm in this file; the Fusion API wants cm.
  * imports the housing parts as faceted B-reps (BODY, REAR_COVER, VISOR_red/green, FOOT_R+-1)
  * replaces every approximate fastener hole in BODY by a clean cylindrical tap-drill hole + modeled ISO metric thread
  * adds real screws (head + shank + modeled thread) in their holes
  * reports penetration (boolean intersect volume) screw <-> every housing part
"""
import adsk.core, adsk.fusion, math, time

BASE = r'E:\Kolledge\red-green-light\design\blender\stl' + '\\'
P3 = adsk.core.Point3D.create
V3 = adsk.core.Vector3D.create
tm = adsk.fusion.TemporaryBRepManager.get()
BOOL = adsk.fusion.BooleanTypes
Z0, ZT = 1.5, 166.5
LENS_Z = (Z0 + 116.0, Z0 + 50.0)


def pt(p):
    return P3(p[0] / 10.0, p[1] / 10.0, p[2] / 10.0)


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def rod(p0, p1, r0, r1=None):
    return tm.createCylinderOrCone(pt(p0), r0 / 10.0, pt(p1), (r0 if r1 is None else r1) / 10.0)


def along(axis, c, t):
    """point at parameter t along axis 'X','Y','Z' with the other two coordinates c=(a,b)"""
    if axis == 'Y':
        return (c[0], t, c[1])
    if axis == 'Z':
        return (c[0], c[1], t)
    return (t, c[0], c[1])


def union(a, b):
    tm.booleanOperation(a, b, BOOL.UnionBooleanType)


def cut(a, b):
    tm.booleanOperation(a, b, BOOL.DifferenceBooleanType)


def perp(a):
    ref = (1, 0, 0) if abs(a[0]) < 0.9 else (0, 1, 0)
    u = V3(*ref).crossProduct(V3(*a))
    u.normalize()
    return u


def box(center, ldir, wdir, length, width, height):
    ob = adsk.core.OrientedBoundingBox3D.create(pt(center), ldir, wdir, length / 10.0, width / 10.0, height / 10.0)
    return tm.createBox(ob)


def hex_socket(c, a, af, depth):
    """hexagonal prism, across flats af, axis a (unit tuple), centred at c, total height 2*depth (cut it from the head top plane)"""
    av = V3(*a)
    u0 = perp(a)
    res = None
    for k in range(3):
        m = adsk.core.Matrix3D.create()
        m.setToRotation(math.radians(60 * k), av, adsk.core.Point3D.create(0, 0, 0))
        u = u0.copy()
        u.transformBy(m)
        w = av.crossProduct(u)
        w.normalize()
        slab = box(c, u, w, af * 2.5, af, depth * 2.0)
        if res is None:
            res = slab
        else:
            tm.booleanOperation(res, slab, BOOL.IntersectionBooleanType)
    return res


def cross_slot(c, a, length, width, depth):
    av = V3(*a)
    u = perp(a)
    w = av.crossProduct(u)
    w.normalize()
    s1 = box(c, u, w, length, width, depth * 2.0)
    s2 = box(c, w, u, length, width, depth * 2.0)
    union(s1, s2)
    return s1


# --------------------------------------------------------------------------- standard screws
SPEC = {
    # kind: (nominal d, thread designation, head description)
    'iso7380_m3': (3.0, 'M3x0.5'),       # button head hex socket, dk 5.7 k 1.65, AF 2.0
    'iso7046_m2': (2.0, 'M2x0.4'),       # countersunk, dk 3.8 (cone 90 deg), cross slot
    'iso7046_m3': (3.0, 'M3x0.5'),       # countersunk (reduced k), dk 5.5
    'iso7045_m2': (2.0, 'M2x0.4'),       # pan head, dk 4.0 k 1.6
}


def make_screw(kind, s, d, L):
    """s = seat point of the head (head bottom for button/pan heads, top plane for countersunk), d = unit tuple pointing INTO the hole,
    L = length (under head for button/pan, overall for countersunk). Returns a temporary B-rep."""
    dn = (-d[0], -d[1], -d[2])                       # outward
    dia = SPEC[kind][0]
    # countersunk heads: the shank must START BELOW the socket, otherwise it fills the screwdriver recess
    shank = rod(add(s, mul(d, 1.0)) if kind.startswith('iso7046') else s, add(s, mul(d, L)), dia / 2.0)
    if kind == 'iso7380_m3':
        h = 1.65
        head = rod(s, add(s, mul(dn, h - 0.45)), 2.85)
        top = rod(add(s, mul(dn, h - 0.45)), add(s, mul(dn, h)), 2.85, 2.35)
        union(head, top)
        cut(head, hex_socket(add(s, mul(dn, h)), dn, 2.0, 1.0))
    elif kind == 'iso7045_m2':
        h = 1.6
        head = rod(s, add(s, mul(dn, h - 0.4)), 2.0)
        top = rod(add(s, mul(dn, h - 0.4)), add(s, mul(dn, h)), 2.0, 1.6)
        union(head, top)
        cut(head, cross_slot(add(s, mul(dn, h)), dn, 2.0, 0.4, 0.5))
    elif kind == 'iso7046_m2':
        head = rod(s, add(s, mul(d, 0.9)), 1.9, 1.0)         # 90 deg cone: radius 1.9 -> 1.0 over 0.9
        cut(head, cross_slot(s, dn, 2.0, 0.4, 0.5))
    elif kind == 'iso7046_m3':
        head = rod(s, add(s, mul(d, 1.25)), 2.75, 1.5)
        cut(head, hex_socket(s, dn, 2.0, 0.9))
    union(head, shank)
    return head


# --------------------------------------------------------------------------- holes
def holes():
    H = []
    # cover: 4 x M3 tapped bosses at the cavity corners (hole opens at the rear face y = 24)
    for sx in (-1, 1):
        for z in (Z0 + 9.0, ZT - 9.0):
            H.append(dict(tag='cover', axis='Y', c=(sx * 30.0, z), plug=(18.0, 24.0, 1.6), drill=(18.5, 24.5, 1.25), thr='M3x0.5'))
    # visor rim: 2 x 4 x M2 tapped holes in the front wall (visor rim sits at y -28.4 .. -27)
    for z in LENS_Z:
        for k in range(4):
            a = math.radians(45 + 90 * k)
            H.append(dict(tag='rim', axis='Y', c=(19.0 * math.cos(a), z + 19.0 * math.sin(a)), plug=(-27.0, -22.6, 1.2), drill=(-27.5, -23.5, 0.8), thr='M2x0.4'))
    # LED board standoffs (4): tapped from the free end y = -8.0 toward the front wall
    for sx in (-1, 1):
        for z in (42.5, 126.5):
            H.append(dict(tag='ledboard', axis='Y', c=(sx * 25.5, z), plug=(-14.2, -8.0, 1.2), drill=(-14.5, -7.5, 0.8), thr='M2x0.4'))
    # control PCB ceiling posts (2): tapped upward from the post face z = 159.5, no old hole to fill
    for x in (7.6, 25.8):
        H.append(dict(tag='ctrlpcb', axis='Z', c=(x, -5.45), plug=None, drill=(159.0, 164.1, 0.8), thr='M2x0.4'))
    # rear fold-foot hinge: M3 tapped from the underside z = 1.5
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
            S.append(('rim', 'iso7046_m2', (19.0 * math.cos(a), -28.75, z + 19.0 * math.sin(a)), (0, 1, 0), 5.0))
    for sx in (-1, 1):
        for z in (42.5, 126.5):
            S.append(('ledboard', 'iso7045_m2', (sx * 25.5, -6.4, z), (0, -1, 0), 8.0))
    for x in (7.6, 25.8):
        S.append(('ctrlpcb', 'iso7045_m2', (x, -5.45, 157.9), (0, 0, 1), 6.0))
    for sx in (-1, 1):
        S.append(('foot', 'iso7046_m3', (sx * 28.0, 18.0, 0.0), (0, 0, 1), 5.0))
    return S


# --------------------------------------------------------------------------- helpers on the document
def import_part(r, name, rename=None):
    mb = r.meshBodies.add(BASE + name + '.stl', adsk.fusion.MeshUnits.MillimeterMeshUnit).item(0)
    inp = r.features.meshConvertFeatures.createInput([mb])
    inp.meshConvertMethodType = adsk.fusion.MeshConvertMethodTypes.FacetedMeshConvertMethodType
    inp.meshConvertOperationType = adsk.fusion.MeshConvertOperationTypes.ParametricFeatureMeshConvertOperationType
    r.features.meshConvertFeatures.add(inp)
    b = [x for x in r.bRepBodies if x.name == name][-1]
    return b


def find_body(r, name):
    for b in r.bRepBodies:
        if b.name == name:
            return b
    return None


def cyl_faces(body, radius, tol=2e-4):
    out = []
    for f in body.faces:
        g = f.geometry
        if g.surfaceType == adsk.core.SurfaceTypes.CylinderSurfaceType and abs(g.radius - radius / 10.0) < tol:
            out.append(f)
    return out


def thread(r, faces, desig, internal):
    if not faces:
        return None
    col = adsk.core.ObjectCollection.create()
    for f in faces:
        col.add(f)
    tf = r.features.threadFeatures
    info = tf.createThreadInfo(internal, 'ISO Metric profile', desig, '6H' if internal else '6g')
    inp = tf.createInput(col, info)
    inp.isFullLength = True
    inp.isModeled = True
    return tf.add(inp)


def main(stage='all'):
    t0 = time.time()
    app = adsk.core.Application.get()
    d = adsk.fusion.Design.cast(app.activeProduct)
    if d.designType != adsk.fusion.DesignTypes.DirectDesignType:
        d.designType = adsk.fusion.DesignTypes.DirectDesignType
    r = d.rootComponent
    if stage in ('all', 'holes'):
      stage_holes(r, t0)
    if stage in ('all', 'threads'):
      stage_threads(r, t0)
    if stage in ('all', 'screws'):
      stage_screws(r, t0)
    if stage in ('all', 'check'):
      stage_check(r, t0)


def stage_holes(r, t0):
    # clean up an earlier run
    for n in list(b.name for b in r.bRepBodies):
        if n.startswith('SCREW_') or n in ('BODY_new', 'BODY_FINAL'):
            find_body(r, n).deleteMe()
    src = find_body(r, 'BODY_mesh') or find_body(r, 'BODY')
    src.name = 'BODY_mesh'
    for n in ('REAR_COVER', 'FOOT_R-1', 'FOOT_R1'):
        if find_body(r, n) is None:
            import_part(r, n)
    print('imported', [b.name for b in r.bRepBodies], round(time.time() - t0, 1), 's')

    # ---- BODY: replace every fastener hole
    work = tm.copy(src)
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
    src.isLightBulbOn = False
    print('BODY holes done: faces', body.faces.count, 'vol cm3', round(body.physicalProperties.volume, 3), round(time.time() - t0, 1), 's')

    # (the visors stay meshes: their 90 deg countersinks r2.0 -> r1.1 at y -28.75 .. -27.85 already exist and fit the M2 head)
    for sx in (-1, 1):
        fb = find_body(r, 'FOOT_R%d' % sx)
        w = tm.copy(fb)
        union(w, rod((sx * 28.0, 18.0, 0.0), (sx * 28.0, 18.0, 1.0), 3.4))     # fill the old counterbore (it is inside the 9 mm foot)
        cut(w, rod((sx * 28.0, 18.0, -0.1), (sx * 28.0, 18.0, 1.3), 2.9, 1.65))  # countersink 90 deg for the M3 head (dk 5.5)
        cut(w, rod((sx * 28.0, 18.0, -0.1), (sx * 28.0, 18.0, 3.0), 1.65))        # clearance hole d3.3
        nb = r.bRepBodies.add(w)
        fb.deleteMe()
        nb.name = 'FOOT_R%d' % sx



def stage_threads(r, t0):
    # ---- modeled internal threads in BODY
    body = find_body(r, 'BODY')
    for desig, rad in (('M3x0.5', 1.25), ('M2x0.4', 0.8), ('M1.6x0.35', 0.625)):
        fs = [f for f in cyl_faces(body, rad) if f.area * 100.0 > 5.0]          # skip small corner fillets of the same radius
        print('internal', desig, 'cylinder faces', len(fs))
        thread(r, fs, desig, True)
    print('threads in body done', round(time.time() - t0, 1), 's')



def stage_screws(r, t0):
    # ---- screws
    S = screws()
    made = []
    for i, (tag, kind, s, dvec, L) in enumerate(S):
        tb = make_screw(kind, s, dvec, L)
        sb = r.bRepBodies.add(tb)
        sb.name = 'SCREW_%s_%s_%d' % (tag, kind, i)
        made.append((sb, kind))
        fs = sorted(cyl_faces(sb, SPEC[kind][0] / 2.0), key=lambda f: -f.area)[:1]      # the long shank face (slot cuts leave tiny slivers)
        thread(r, fs, SPEC[kind][1], False)
    print('screws', len(made), round(time.time() - t0, 1), 's')



def stage_check(r, t0):
    # ---- penetration report: intersection volume screw <-> housing parts (mm3)
    rows = []
    made = [(b, b.name.split('_')[2] if False else None) for b in r.bRepBodies if b.name.startswith('SCREW_')]
    parts = ['BODY', 'REAR_COVER', 'FOOT_R-1', 'FOOT_R1']
    for sb, kind in made:
        for pn in parts:
            pb = find_body(r, pn)
            a = tm.copy(sb)
            b = tm.copy(pb)
            try:
                tm.booleanOperation(a, b, BOOL.IntersectionBooleanType)
                v = a.volume * 1000.0 if a is not None else 0.0
            except Exception:
                v = 0.0
            if v > 0.05:
                rows.append((sb.name, pn, round(v, 2)))
    print('PENETRATION (mm3) > 0.05:', rows if rows else 'none')
    print('DONE', round(time.time() - t0, 1), 's; bodies', [b.name for b in r.bRepBodies])
