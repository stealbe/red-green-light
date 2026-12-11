"""Node TX, stage 2: the ESP32-S3 board (YD clone STEP, headers removed, WROOM-1 module swapped for the WROOM-1U module = U.FL external antenna),
the RP-SMA bulkhead + antenna (D10 -> D6.8, 257 mm overall), the U.FL pigtail, screws and inserts. Runs INSIDE Fusion in the Node TX document."""
import adsk.core, adsk.fusion, math

NS1 = {}
exec(open(r'E:/Kolledge/red-green-light/design/blender/fusion/build_node1.py', encoding='utf-8-sig').read(), NS1)
globals().update({k: v for k, v in NS1.items() if not k.startswith('__') and k not in ('run_node',)})
make_screw = None

SRC2 = r'E:/Kolledge/red-green-light/design/fusion/sources/'


def mat(origin, xa, ya, za):
    m = adsk.core.Matrix3D.create()
    m.setWithCoordinateSystem(adsk.core.Point3D.create(origin[0] / 10.0, origin[1] / 10.0, origin[2] / 10.0), adsk.core.Vector3D.create(*xa), adsk.core.Vector3D.create(*ya), adsk.core.Vector3D.create(*za))
    return m


def import_to_group(r, gocc, path, name, matrix, drop=()):
    """import a STEP at root, set its transform, drop unwanted children, then move it into the group (moveToComponent bakes the transform; setting it on a
    nested child does not persist in Fusion)"""
    app = adsk.core.Application.get()
    im = app.importManager
    im.importToTarget(im.createSTEPImportOptions(path), r)
    o = r.occurrences.item(r.occurrences.count - 1)
    o.transform2 = matrix
    for c in list(o.childOccurrences):
        if drop and c.name.startswith(tuple(drop)):
            c.deleteMe()
    o.component.name = name
    return o.moveToComponent(gocc)


def stage_board(r):
    for o in [o for o in r.occurrences]:
        o.deleteMe()
    gocc = r.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    gocc.component.name = 'G ESP32-S3 board with WROOM-1U (U.FL)'
    # YD board: x_s -> -z (USB tip down), y_s -> -y (components to the front), z_s -> -x ; board centre offset BX so the WS2812 sits on the node axis
    yd = import_to_group(r, gocc, SRC2 + 'yd-esp32-s3/YD-ESP32-S3.step', 'ESP32-S3 board (YD clone, headers removed)',
                         mat((BX, 0.0, Z_TIP + 29.2), (0, 0, -1), (0, -1, 0), (-1, 0, 0)), drop=('22way PCB Header', 'ESP32-S3-WROOM'))
    # WROOM-1U: module local (lx, ly, lz) -> world (BX-9+lx, 0.1-lz, Z_TIP+38.5+ly) ; pad row toward the board interior, free end flush with the board end
    mu = import_to_group(r, gocc, SRC2 + 'espressif-kicad/ESP32-S3-WROOM-1U.STEP', 'ESP32-S3-WROOM-1U (U.FL)',
                         mat((BX - 9.0, 0.1, Z_TIP + 38.5), (1, 0, 0), (0, 0, 1), (0, -1, 0)))
    for o in r.allOccurrences:
        if o.component.name in ('PCB', 'ESP32-S3-WROOM-1U_20220720-2'):
            for bd in o.bRepBodies:
                if bd.volume * 1000 > 1000:
                    x = bd.boundingBox
                    print(o.component.name, bd.name, [round(v * 10, 1) for v in (x.minPoint.x, x.maxPoint.x, x.minPoint.y, x.maxPoint.y, x.minPoint.z, x.maxPoint.z)])
    b = gocc.boundingBox
    print('group bbox', [round(v * 10, 1) for v in (b.minPoint.x, b.maxPoint.x, b.minPoint.y, b.maxPoint.y, b.minPoint.z, b.maxPoint.z)])


def stage_parts(r):
    for b in [b for b in r.bRepBodies if b.name.startswith(('SMA', 'ANT', 'UFL', 'PIGTAIL', 'SCREW', 'INSERT', 'BOLT'))]:
        b.deleteMe()
    zl = Z_LID1
    # RP-SMA bulkhead: nut under the lid plug, thread through the lid, collar above
    sma = rod((0, 0, zl - 14.0), (0, 0, zl), 3.15)                                  # thread D6.3 through the lid
    union(sma, rod((0, 0, zl - 17.0), (0, 0, zl - 14.0), 2.0))                            # rear contact tail
    put(r, 'SMA_bulkhead', sma, 'brass')
    nut = rod((0, 0, zl - 14.0), (0, 0, zl - 12.0), 4.6)                                  # hex nut approximated by a D9.2 ring, 2 thick, tight against the plug (z 114)
    cut(nut, rod((0, 0, zl - 14.5), (0, 0, zl - 11.5), 3.15))
    put(r, 'SMA_nut', nut, 'brass')
    put(r, 'SMA_collar', rod((0, 0, zl), (0, 0, zl + 9.0), 4.0), 'ant')                   # n 112..121
    # antenna: knuckle D10.4 x 14 (n 121..135), tapered rod D10 -> D6.8 to n 243, round tip
    put(r, 'ANT_knuckle', rod((0, 0, zl + 9.0), (0, 0, zl + 23.0), 5.2), 'ant')
    ant = rod((0, 0, zl + 23.0), (0, 0, N0 + 243.0 - 3.4), 5.0, 3.4)
    union(ant, tm.createSphere(pt((0, 0, N0 + 243.0 - 3.4)), 0.34))
    put(r, 'ANT_rod', ant, 'ant')
    # U.FL receptacle on the module top near its free end, and the pigtail (D1.13) with a service loop to the SMA tail
    uz = Z_TIP + 38.5 + 17.0
    ux, uzz = BX - 9.0 + 15.2, Z_TIP + 38.5 + 17.7           # the module's own U.FL receptacle (top right corner of the module, measured on the render)
    pts = [(ux, -4.0, uzz), (ux, -9.0, uzz + 4.0), (ux - 4.0, -9.0, uzz + 9.0), (-6.0, -9.0, uzz + 12.0), (-8.0, -4.0, uzz + 15.0), (-3.0, 3.0, zl - 15.5), (0.0, 0.0, zl - 17.0)]
    w = rod(pts[0], pts[1], 0.565)
    for i in range(1, len(pts) - 1):
        union(w, tm.createSphere(pt(pts[i]), 0.0565))
        union(w, rod(pts[i], pts[i + 1], 0.565))
    put(r, 'PIGTAIL_UFL_RPSMA', w, 'white')
    # M3 heat-set inserts (top bosses) and the 1/4-20 insert (base); lid screws; the puck bolt
    for sx in (-1, 1):
        ins = rod((sx * 17.0, 0, Z_SL1 - 6.0), (sx * 17.0, 0, Z_SL1), 2.35)
        cut(ins, rod((sx * 17.0, 0, Z_SL1 - 6.1), (sx * 17.0, 0, Z_SL1 + 0.1), 1.5))
        put(r, 'INSERT_M3_%s' % ('L' if sx < 0 else 'R'), ins, 'brass')
        sc = make_screw_c(r, (sx * 17.0, 0.0, Z_LID1), (0, 0, -1), 12.0)
        put(r, 'SCREW_lid_M3x12_%s' % ('L' if sx < 0 else 'R'), sc, 'steel')
    ins2 = rod((0, 0, Z_BASE0 + 0.5), (0, 0, Z_BASE0 + 6.5), 4.5)
    cut(ins2, rod((0, 0, Z_BASE0), (0, 0, Z_BASE0 + 7.0), 3.175))
    put(r, 'INSERT_1_4-20', ins2, 'brass')
    bolt = rod((0, 0, 5.0), (0, 0, Z_BASE0 + 6.0), 3.175)                                # 1/4-20 thread
    union(bolt, rod((0, 0, 0.6), (0, 0, 5.0), 5.5))                                       # head (hex approximated by a D11 cylinder)
    put(r, 'BOLT_1_4-20', bolt, 'steel')


def make_screw_c(r, start, d, L):
    """M3 countersunk: head D6 -> shank D3 over 1.5, then the shank"""
    s = (start[0], start[1], start[2])
    e = (start[0], start[1], start[2] + d[2] * 1.5)
    head = rod(s, e, 3.0, 1.5)
    union(head, rod(e, (start[0], start[1], start[2] + d[2] * L), 1.5))
    return head


def run_node2(stage='all'):
    app = adsk.core.Application.get()
    d = adsk.fusion.Design.cast(app.activeProduct)
    r = d.rootComponent
    if stage in ('all', 'board'):
        stage_board(r)
    if stage in ('all', 'parts'):
        stage_parts(r)
    N11['paint_all'](r)
