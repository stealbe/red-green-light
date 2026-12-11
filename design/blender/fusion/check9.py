"""Fusion check for the sliding panels (run INSIDE Fusion): both panels slide DOWN from above on T-slot rails; look for any collision on the way and at the end."""
import adsk.core, adsk.fusion

NS = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion9.py', encoding='utf-8').read(), NS)
tm, BOOL, bx, rod, find_body = NS['tm'], NS['BOOL'], NS['bx_'], NS['rod'], NS['find_body']
LENS_Z = NS['LENS_Z']


def hit(tool, others, dz):
    t = tm.copy(tool)
    m = adsk.core.Matrix3D.create()
    m.translation = adsk.core.Vector3D.create(0, 0, dz / 10.0)
    tm.transform(t, m)
    res = []
    for name, o in others:
        c = tm.copy(t)
        tm.booleanOperation(c, tm.copy(o), BOOL.IntersectionBooleanType)
        v = c.volume * 1000.0 if c is not None else 0.0
        if v > 0.02:
            bb = c.boundingBox
            res.append((name, round(v, 2), tuple(round(q * 10, 1) for q in (bb.minPoint.x, bb.maxPoint.x, bb.minPoint.y, bb.maxPoint.y, bb.minPoint.z, bb.maxPoint.z))))
    return res


def run(_context: str):
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    r = d.rootComponent
    body = find_body(r, 'BODY')
    fp = find_body(r, 'FRONT_PANEL')
    rc = find_body(r, 'REAR_COVER')
    part = find_body(r, 'PARTITION')
    bar = find_body(r, 'CELL_BAR')
    others = [('BODY', body)]
    # everything that hangs on the front panel: LED board, flanges (the reflector cups are behind the flanges, smaller)
    front = tm.copy(fp)
    NS['union'](front, bx(-29.0, 29.0, -8.0, -6.4, 38.5, 130.5))
    NS['union'](front, bx(-24.0, 24.0, -14.0, -8.0, 40.0, 130.0))        # LEDs / reflector cups / resistors region on the panel (generous)
    for z in LENS_Z:
        NS['union'](front, rod((0, -22.0, z), (0, -18.0, z), 28.3))
    print('front panel + LED board + flanges, sliding UP from z-170:')
    for dz in (-170, -120, -80, -40, -20, -10, -5, -2, 0):
        h = hit(front, others + [('PARTITION', part)], dz)
        print('  dz=%3d' % dz, h if h else 'free')
    rear = tm.copy(rc)
    hold = []
    for cx in (-23.0, 0.0, 23.0):
        hold.append(('HOLDER%d' % cx, bx(cx - 10.33, cx + 10.33, 1.7, 17.9, 6.8, 93.2)))
        hold.append(('CELL%d' % cx, rod((cx, 10.7, 17.5), (cx, 10.7, 83.3), 9.15)))
    print('rear cover (+ press ribs), sliding UP from z-170 (holders, cells, partition, bar installed):')
    for dz in (-170, -120, -80, -40, -20, -10, -5, -2, 0):
        h = hit(rear, others + [('PARTITION', part), ('CELL_BAR', bar)] + hold, dz)
        print('  dz=%3d' % dz, h if h else 'free')
    col = adsk.core.ObjectCollection.create()
    names = ('BODY', 'FRONT_PANEL', 'REAR_COVER', 'PARTITION', 'CELL_BAR', 'VISOR_red', 'VISOR_green', 'REFL_FLANGE_red', 'REFL_FLANGE_green', 'FOOT_R1', 'FOOT_R-1', 'HANDLE')
    for b in r.bRepBodies:
        if b.name in names or b.name.startswith('SCREW_'):
            col.add(b)
    res = d.analyzeInterference(d.createInterferenceInput(col))
    rows = []
    if res:
        for i in range(res.count):
            x = res.item(i)
            rows.append((round(x.interferenceBody.volume * 1000, 2), x.entityOne.name.replace('SCREW_', 'S_'), x.entityTwo.name.replace('SCREW_', 'S_')))
    rows.sort(reverse=True)
    print('final pose, non-screw interference pairs:', [x for x in rows if not (x[1].startswith('S_') or x[2].startswith('S_'))])
    print('screw overlaps (thread flanks):', len(rows), 'max', rows[:3])
    mm = adsk.core.Application.get().measureManager
    for a, b in (('FRONT_PANEL', 'BODY'), ('REAR_COVER', 'BODY')):
        A, B = find_body(r, a), find_body(r, b)
        print('gap %s <-> %s: %.3f mm' % (a, b, mm.measureMinimumDistance(A, B).value * 10))

