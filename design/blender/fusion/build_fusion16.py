"""Fusion stage 16: CHG right-edge fork on the removable PARTITION + installation-path sweep.
Install: boards first, then the partition (+ cell bar) is pushed in along -y from the rear, shifted +SHIFT in x so the fork jaws clear the board edge,
then moved -x by SHIFT to engage, then the 3 screws. Removal: unscrew, move +x, pull back. Runs INSIDE Fusion. mm."""
import adsk.core, adsk.fusion, re

N11 = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion11.py', encoding='utf-8-sig').read(), N11)
bx_, rod, cut, union, tm, BOOL = N11['bx_'], N11['rod'], N11['cut'], N11['union'], N11['tm'], N11['BOOL']

SHIFT = 1.6
# fork geometry (final position): post right of the board edge (x 3.65), jaws reach 1.25 mm over the edge
POST = (3.9, 6.9, 8.4, 12.4, 100.0, 148.0)
JAW_F = (2.4, 3.9, 8.4, 9.6, 132.0, 148.0)      # in front of the board (y 9.7 .. 10.9)
JAW_R = (2.4, 3.9, 11.0, 12.4, 132.0, 148.0)    # behind the board


def fork_tools():
    return [bx_(*POST), bx_(*JAW_F), bx_(*JAW_R)]


def add_fork(r):
    so = [o for o in r.occurrences if 'Printed' in o.name][0].component
    part = [b for b in so.bRepBodies if b.name == 'PARTITION'][0]
    if part.attributes.itemByName('rlgl', 'fork'):
        print('fork already present')
        return
    objs = adsk.core.ObjectCollection.create()
    for t in fork_tools():
        objs.add(so.bRepBodies.add(t))
    inp = so.features.combineFeatures.createInput(part, objs)
    inp.operation = adsk.fusion.FeatureOperations.JoinFeatureOperation
    so.features.combineFeatures.add(inp)
    part.attributes.add('rlgl', 'fork', '1')
    print('fork added; PARTITION vol', round(part.volume * 1000), 'lumps', part.lumps.count)


def world_bodies(r, skip=()):
    out = []
    for b in r.bRepBodies:
        out.append((b.name, tm.copy(b)))
    for o in r.allOccurrences:
        for b in o.bRepBodies:
            out.append((b.name, tm.copy(b)))
    return [(n, c) for n, c in out if not n.startswith(skip)]


def sweep(r, dx, label):
    movers = []
    so = [o for o in r.occurrences if 'Printed' in o.name][0]
    for b in so.component.bRepBodies:
        if b.name in ('PARTITION', 'CELL_BAR'):
            movers.append((b.name, b))
    static = [(n, c) for n, c in world_bodies(r, skip=('SCREW_partition', 'SCREW_bar')) if n not in ('PARTITION', 'CELL_BAR')]
    bb = {}
    for n, c in static:
        x = c.boundingBox
        bb[id(c)] = (x.minPoint.x, x.maxPoint.x, x.minPoint.y, x.maxPoint.y, x.minPoint.z, x.maxPoint.z)
    hits = {}
    for dy in [25.0, 22.0, 19.0, 16.0, 13.0, 10.0, 7.0, 4.0, 2.0, 1.0, 0.5, 0.0]:
        for mn, mb in movers:
            m = tm.copy(mb)
            t = adsk.core.Matrix3D.create()
            t.translation = adsk.core.Vector3D.create(dx / 10.0, dy / 10.0, 0)
            tm.transform(m, t)
            x = m.boundingBox
            mbx = (x.minPoint.x, x.maxPoint.x, x.minPoint.y, x.maxPoint.y, x.minPoint.z, x.maxPoint.z)
            for n, c in static:
                s = bb[id(c)]
                if mbx[0] > s[1] or s[0] > mbx[1] or mbx[2] > s[3] or s[2] > mbx[3] or mbx[4] > s[5] or s[4] > mbx[5]:
                    continue
                try:
                    q = tm.copy(m)
                    tm.booleanOperation(q, c, BOOL.IntersectionBooleanType)
                    v = q.volume * 1000
                except Exception:
                    continue
                if v > 0.02:
                    k = (mn, n)
                    if k not in hits or hits[k][0] < v:
                        hits[k] = (round(v, 2), dy)
    print(label, 'dx', dx, 'hits', len(hits))
    for k, v in sorted(hits.items(), key=lambda kv: -kv[1][0]):
        print('  ', k, 'vol', v[0], 'first/worst at dy', v[1])
    return hits


def run16(stage='all'):
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    r = d.rootComponent
    if stage in ('baseline',):
        sweep(r, 0.0, 'BASELINE (no shift)')
        return
    if stage in ('all', 'fork'):
        add_fork(r)
    if stage in ('all', 'sweep'):
        sweep(r, SHIFT, 'FORK path, shifted')
