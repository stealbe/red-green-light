"""Fusion audit (run INSIDE Fusion): can every part be installed through the rear opening, and can every screw be reached?
Parts are proxies (boxes / cylinders). A part is moved along -y (from y+40 to its final y) at the height it has in the final pose, and the first collision is reported."""
import adsk.core, adsk.fusion, math

NS = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion4.py', encoding='utf-8').read(), NS)
tm, BOOL, bx, rod, find_body = NS['tm'], NS['BOOL'], NS['bx_'], NS['rod'], NS['find_body']
LENS_Z = NS['LENS_Z']


def hit(tool, others, dy=0.0, dz=0.0):
    t = tm.copy(tool)
    m = adsk.core.Matrix3D.create()
    m.translation = adsk.core.Vector3D.create(0, dy / 10.0, dz / 10.0)
    tm.transform(t, m)
    res = []
    for name, o in others:
        c = tm.copy(t)
        tm.booleanOperation(c, tm.copy(o), BOOL.IntersectionBooleanType)
        v = c.volume * 1000.0 if c is not None else 0.0
        if v > 0.05:
            bb = c.boundingBox
            res.append((name, round(v, 1), tuple(round(q * 10, 1) for q in (bb.minPoint.x, bb.maxPoint.x, bb.minPoint.y, bb.maxPoint.y, bb.minPoint.z, bb.maxPoint.z))))
    return res


def first_block(tool, others, dz=0.0, ys=(40, 32, 26, 22, 18, 14, 11, 8, 5, 3, 1, 0)):
    for dy in ys:
        h = hit(tool, others, dy, dz)
        if h:
            return dy, h
    return None


def run(_context: str):
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    r = d.rootComponent
    body = find_body(r, 'BODY')
    part = find_body(r, 'PARTITION')
    bar = find_body(r, 'CELL_BAR')
    O_body = [('BODY', body)]
    print('=== INSTALLATION PATHS (move along -y from the rear opening; dy = distance still outside when it first hits)')
    # LED board 58 x 92 with the lens LEDs
    led = bx(-29.0, 29.0, -8.0, -6.4, 38.5, 130.5)
    print('LED board (plate)         :', first_block(led, O_body))
    # reflector assembly of the upper lens: flange ring r21.5 + tabs, y -22 .. -18 (the cup behind it is smaller)
    for key, z in zip(('red', 'green'), LENS_Z):
        refl = rod((0, -22.0, z), (0, -18.0, z), 28.3)
        print('reflector flange %-5s    :' % key, first_block(refl, O_body))
    # control PCB with slider / LEDs on top
    ctrl = bx(5.0, 27.0, -6.65, 0.75, 157.9, 159.5)                     # the PCB (the posts end on its top face, so it slides in underneath them)
    union_ = tm.copy(ctrl)
    tm.booleanOperation(union_, bx(16.15, 23.85, -5.75, -0.75, 159.5, 161.4), BOOL.UnionBooleanType)   # + the slider body
    print('control PCB + slider      :', first_block(union_, O_body))
    # buzzer: body z 155.2 .. 164.7, enters LOW and is lifted into the roof pocket
    bz = rod((18.5, 8.0, 155.2), (18.5, 8.0, 164.7), 6.0)
    print('buzzer (final height)     :', first_block(bz, O_body))
    print('buzzer (entering 3.5 low) :', first_block(bz, O_body, dz=-3.5))
    # cell holders (pegs into the bulkhead) and the cells, with everything else installed
    for cx in (-23.0, 0.0, 23.0):
        h = bx(cx - 10.33, cx + 10.33, -1.9, 17.9, 6.8, 93.2)
        print('holder x=%+d              :' % cx, first_block(h, O_body, ys=(40, 30, 24, 20, 17, 10, 4, 0)))

    print('=== SCREW ACCESS: free length (mm) in front of the head, toward the outside, counting BODY (+ boards/partition where installed at that stage)')
    parts_late = O_body + [('PARTITION', part), ('CELL_BAR', bar)]
    P = adsk.core.Point3D.create
    from_py = NS['screws']()
    groups = {}
    for tag, kind, s, dv, L in from_py:
        groups.setdefault(tag, []).append((s, dv))
    top_off = {'iso7380_m3': 1.65, 'iso7380_m25': 1.5, 'iso7045_m2': 1.6}
    for tag, lst in groups.items():
        worst = 999.0
        for s, dv in lst:
            dn = (-dv[0], -dv[1], -dv[2])
            free = 0.0
            while free < 40.0:
                p = tuple(s[k] + dn[k] * (free + 2.0) for k in range(3))
                blocked = False
                objs = [body] if tag in ('ledboard', 'ctrlpcb', 'cover', 'lens', 'foot', 'handle') else [body, part, bar]
                for o in objs:
                    if o.pointContainment(P(p[0] / 10, p[1] / 10, p[2] / 10)) == adsk.fusion.PointContainment.PointInsidePointContainment:
                        blocked = True
                        break
                if blocked:
                    break
                free += 1.0
            worst = min(worst, free)
        print('%-10s screws: free length >= %s mm (%d screws)' % (tag, '40+' if worst >= 40 else '%d' % worst, len(lst)))


