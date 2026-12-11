"""Fusion stage 6: boards without pin headers, stacked compactly (RX in FRONT, CTRL + CHG behind), body-fixed rails, REMOVABLE PARTITION with board supports.
Assembly: remove cover + partition -> each board enters flat from the rear LOW (below its rails) -> is lifted into the open-bottom rail grooves until the USB shell
enters the roof opening -> partition slides in under the boards (supports) and is screwed to the bulkhead -> batteries -> cover.
Runs INSIDE Fusion. mm everywhere."""
import adsk.core, adsk.fusion, math, time, json

NS6 = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion5.py', encoding='utf-8').read(), NS6)
BASE_NS = NS6['BASE_NS']
globals().update({k: v for k, v in NS6.items() if not k.startswith('__')})

# board proxies at the FINAL position (x0, x1, y0, y1, z0, z1)
PROX = {
    'RX_pcb':   (-14.47, 13.47, 2.0, 3.1, 107.82, 164.97),
    'RX_mod':   (-9.5, 8.5, 3.03, 6.16, 101.58, 127.08),
    'RX_conn1': (-10.82, -1.88, 3.05, 6.26, 158.73, 165.6),      # exposed USB-C (UART)
    'CHG':      (-16.35, 3.65, 9.7, 10.9, 130.97, 164.97),
    'CHG_rear': (-13.85, -0.85, 10.9, 13.9, 136.57, 155.57),
    'CHG_con':  (-10.82, -1.88, 9.74, 13.96, 158.73, 165.6),
}
GROUPS = {'RX': ('RX_pcb', 'RX_mod', 'RX_conn1'), 'CHG': ('CHG', 'CHG_rear', 'CHG_con')}
ENTRY_DZ = {'RX': 56.0, 'CHG': 37.0}       # how far BELOW its final height a board enters (its top must clear its own rail bottom)


def partition():
    w = bx(-26.9, 26.9, -3.8, 20.5, 98.4, 100.8)                                   # narrower than the cavity: it has to slide past the cover pads (x 27.25 .. 34.75)
    cut(w, rrect_z(-7.0, 14.5, 6.0, 4.0, 1.2, 98.0, 101.2))                       # wire pass-through to the batteries (between the CHG pillars, in front of the bar)
    cut(w, bx(5.0, 15.0, -4.2, 2.4, 98.0, 101.2))                                 # wire notch over the bulkhead top (RX -> LED board)
    cut(w, bx(-15.0, -5.0, -4.2, 2.4, 98.0, 101.2))
    for (x0, x1, y0, y1, z1) in ((-14.4, -10.4, 1.6, 3.4, 107.7), (9.4, 13.4, 1.6, 3.4, 107.7),          # RX: supports under the PCB bottom edge (outside the module)
                                (-14.5, -11.0, 9.0, 12.2, 130.87), (-3.0, 0.5, 9.0, 12.2, 130.87)):      # CHG (behind the RX board)
        union(w, bx(x0, x1, y0, y1, 100.7, z1))
    for (x, y) in ((-23.25, 16.0), (23.25, 16.0)):                                  # the two screws that hang the cell bar under the partition
        cut(w, rod((x, y, 98.3), (x, y, 100.9), 1.65))
        cut(w, rod((x, y, 100.81), (x, y, 99.55), 2.75, 1.65))
    for x in (-20.0, 0.0, 20.0):
        cut(w, rod((x, -0.2, 98.3), (x, -0.2, 100.9), 1.65))                      # M3 clearance
        cut(w, rod((x, -0.2, 100.81), (x, -0.2, 99.55), 2.75, 1.65))              # countersink for the head (wide at the top)
    return w


def cell_bar():
    """retaining bar behind the three 18650 holders: plate y 18.0 .. 20.4, z 86 .. 98.4 (behind the holder end walls, which end at y 17.9), flanges for the screws"""
    w = bx(-29.8, 29.8, 18.0, 20.4, 86.0, 98.0)                                  # plate stays 0.4 under the pads (z 98.4)
    union(w, bx(20.0, 26.5, 13.5, 20.4, 94.4, 98.4))
    union(w, bx(-26.5, -20.0, 13.5, 20.4, 94.4, 98.4))
    for x in (-23.25, 23.25):
        cut(w, rod((x, 16.0, 94.0), (x, 16.0, 98.5), 1.25))                       # M3 tap, 4 mm
    return w


def stage_parts(r, t0):
    for n in [b.name for b in r.bRepBodies]:
        if n in ('PARTITION', 'CELL_BAR'):
            find_body(r, n).deleteMe()
    pb = r.bRepBodies.add(partition())
    pb.name = 'PARTITION'
    cb = r.bRepBodies.add(cell_bar())
    cb.name = 'CELL_BAR'
    thread(r, [f for f in cyl_faces(cb, 1.25) if f.area * 100.0 > 5.0], 'M3x0.5', True)
    print('CELL_BAR faces', cb.faces.count)
    print('PARTITION faces', pb.faces.count, 'vol cm3', round(pb.physicalProperties.volume, 3))
    print('(boards, cells etc. are imported with their colours by build_fusion7.py)')


def _hit(tm_, body_tool, others, dy, dz):
    out = []
    t = tm_.copy(body_tool)
    m = adsk.core.Matrix3D.create()
    m.translation = adsk.core.Vector3D.create(0, dy / 10.0, dz / 10.0)
    tm_.transform(t, m)
    for name, o in others:
        c = tm_.copy(t)
        tm_.booleanOperation(c, tm_.copy(o), BOOL.IntersectionBooleanType)
        v = c.volume * 1000.0 if c is not None else 0.0
        if v > 0.01:
            bb = c.boundingBox
            out.append((name, round(v, 2), tuple(round(q * 10, 1) for q in (bb.minPoint.x, bb.maxPoint.x, bb.minPoint.y, bb.maxPoint.y, bb.minPoint.z, bb.maxPoint.z))))
    return out


def stage_check(r, t0):
    body = find_body(r, 'BODY')
    part = find_body(r, 'PARTITION')
    boxes = {k: bx(*v) for k, v in PROX.items()}
    # buzzer proxy: cylinder r6 at (-21.3, 2.0), z 154.7 .. 164.1
    boxes['BUZZER'] = rod((18.5, 8.0, 154.7), (18.5, 8.0, 164.1), 6.0)

    def group(g, cap=1e9):
        a = None
        for k in GROUPS[g]:
            v = PROX[k]
            bb_ = bx(v[0], v[1], v[2], v[3], v[4], min(v[5], cap))
            if a is None:
                a = bb_
            else:
                union(a, bb_)
        return a

    G = {g: group(g) for g in GROUPS}
    GF = {g: group(g, 164.97) for g in GROUPS}          # final pose: connector shells (z > 165) are checked against the opening outlines separately
    print('--- final pose: boards vs BODY (rails / pockets) and vs each other')
    for g in G:
        print(g, 'vs BODY:', _hit(tm, GF[g], [('BODY', body)], 0, 0))
    for g in G:
        others = [(k, GF[k]) for k in G if k != g]
        print(g, 'vs other boards:', _hit(tm, GF[g], others, 0, 0))
    print('BUZZER vs BODY:', _hit(tm, boxes['BUZZER'], [('BODY', body)], 0, 0), ' vs boards:', _hit(tm, boxes['BUZZER'], [(k, GF[k]) for k in G], 0, 0))
    print('--- board assembly: enter flat from the rear LOW, then lift')
    for g in G:
        dz = -ENTRY_DZ[g]
        others = [('BODY', body)] + [(k, G[k]) for k in G if k != g]
        worst = []
        for dy in (30.0, 24.0, 18.0, 12.0, 8.0, 4.0, 0.0):
            h = _hit(tm, G[g], others, dy, dz)
            if h:
                worst.append((dy, h))
        print(g, 'entry along -y at dz=%.0f:' % dz, worst if worst else 'free')
        worst = []
        for k in range(1, 9):
            z = dz * (1 - k / 8.0)
            h = _hit(tm, G[g], others, 0.0, z)
            if h:
                worst.append((round(z, 1), h))
        print(g, 'lift to final:', worst if worst else 'free')
    print('--- partition + cell bar: slides in under the boards, behind the holders (holders + cells are already installed)')
    part_all = tm.copy(part)
    cbar = find_body(r, 'CELL_BAR')
    union(part_all, tm.copy(cbar))
    hold = []
    for cx in (-23.0, 0.0, 23.0):
        hold.append(('HOLDER%d' % cx, bx(cx - 10.33, cx + 10.33, 1.7, 17.9, 6.8, 93.2)))
        hold.append(('CELL%d' % cx, rod((cx, 10.7, 17.5), (cx, 10.7, 83.3), 9.15)))
    others = [('BODY', body)] + [(k, GF[k]) for k in G] + hold
    print('final pose, bar vs holders / cells / body:', _hit(tm, part_all, others, 0.0, 0.0))
    worst = []
    for dy in (30.0, 24.0, 18.0, 12.0, 8.0, 4.0, 2.0, 0.0):
        h = _hit(tm, part_all, others, dy, 0.0)
        if h:
            worst.append((dy, h))
    print('partition entry along -y:', worst if worst else 'free')


def stage_all6(stage='all'):
    t0 = time.time()
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    r = d.rootComponent
    if stage in ('all', 'parts'):
        stage_parts(r, t0)
    if stage in ('all', 'check'):
        stage_check(r, t0)


