"""Fusion stage 15: four identical rubber feet (D9 x 2.1, 0.6 mm sunk into a pocket, 1.5 mm proud) each held by an M3x5 countersunk screw from below.
Front feet: (+-24, -18) into the FRONT_PANEL floor plate; rear feet: (+-28, 18) into the BODY. Runs INSIDE Fusion. mm."""
import adsk.core, adsk.fusion, time

N9 = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion9.py', encoding='utf-8-sig').read(), N9)
N11 = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion11.py', encoding='utf-8-sig').read(), N11)
rod, cut, union, bx_, tm, make_screw = N11['rod'], N11['cut'], N11['union'], N11['bx_'], N11['tm'], N9['make_screw']
N11['COLS']['rubber'] = (25, 25, 27)

FEET = [('FL', -24.0, -18.0, 'front'), ('FR', 24.0, -18.0, 'front'), ('RL', -28.0, 18.0, 'rear'), ('RR', 28.0, 18.0, 'rear')]
H = 2.1          # foot height: z 0 .. 2.1 (top 0.6 above the 1.5 mm underside of the shell, in a pocket)
HEAD_Z = 0.5     # screw head top: recessed 0.5 mm into the rubber


def foot_body(x, y):
    f = rod((x, y, 0.3), (x, y, H), 4.5)
    union(f, rod((x, y, 0.0), (x, y, 0.3), 4.2, 4.5))                        # 0.3 bottom chamfer
    cut(f, rod((x, y, -0.1), (x, y, HEAD_Z), 3.2))                          # head well
    cut(f, rod((x, y, HEAD_Z), (x, y, H), 3.2, 1.6))                        # 90-degree countersink seat
    cut(f, rod((x, y, HEAD_Z), (x, y, H + 0.2), 1.6))                       # shank bore
    return f


def cut_from(comp, body, tools_):
    objs = adsk.core.ObjectCollection.create()
    for t in tools_:
        objs.add(comp.bRepBodies.add(t))
    inp = comp.features.combineFeatures.createInput(body, objs)
    inp.operation = adsk.fusion.FeatureOperations.CutFeatureOperation
    comp.features.combineFeatures.add(inp)


def run15():
    app = adsk.core.Application.get()
    d = adsk.fusion.Design.cast(app.activeProduct)
    r = d.rootComponent
    so = [o for o in r.occurrences if 'Printed' in o.name][0].component
    body = [b for b in so.bRepBodies if b.name == 'BODY'][0]
    fpan = [b for b in so.bRepBodies if b.name == 'FRONT_PANEL'][0]
    if not body.attributes.itemByName('rlgl', 'footpockets'):
        cut_from(so, body, [rod((sx * 28.0, 18.0, 1.3), (sx * 28.0, 18.0, 2.1), 4.7) for sx in (-1, 1)])
        body.attributes.add('rlgl', 'footpockets', '1')
        print('rear pockets cut')
    if not fpan.attributes.itemByName('rlgl', 'footholes'):
        cut_from(so, fpan, [rod((sx * 24.0, -18.0, 1.9), (sx * 24.0, -18.0, 5.7), 1.25) for sx in (-1, 1)])
        fpan.attributes.add('rlgl', 'footholes', '1')
        print('front pilot holes cut')
    # feet
    fo = [o for o in r.occurrences if 'Feet' in o.name][0].component
    for m in [m for m in fo.meshBodies if m.name.startswith('FOOT')]:
        m.deleteMe()
    for b in [b for b in fo.bRepBodies if b.name.startswith('FOOT')]:
        b.deleteMe()
    for tag, x, y, pos in FEET:
        b = fo.bRepBodies.add(foot_body(x, y))
        b.name = 'FOOT_' + tag
        b.attributes.add('rlgl', 'color', 'rubber')
    # screws
    fa = [o for o in r.occurrences if 'Fasteners' in o.name][0].component
    ref = [b for b in fa.bRepBodies if b.name.startswith('SCREW_front')][0]
    for b in [b for b in fa.bRepBodies if b.name.startswith('SCREW_foot')]:
        b.deleteMe()
    for k, (tag, x, y, pos) in enumerate(FEET):
        sc = fa.bRepBodies.add(make_screw('iso7046_m3', (x, y, HEAD_Z), (0, 0, 1), 5.0))
        sc.name = 'SCREW_foot_%s_iso7046_m3_%d' % (tag, 18 + k)
        sc.appearance = ref.appearance
        sc.material = ref.material
    N11['paint_all'](r)
    mat = d.materials.itemByName('Rubber, Black')
    if mat is None:
        mlib = app.materialLibraries.itemByName('Fusion Material Library')
        mat = d.materials.addByCopy(mlib.materials.itemByName('Rubber, Black'), 'Rubber, Black')
    for b in fo.bRepBodies:
        if b.name.startswith('FOOT'):
            b.material = mat
    print('feet + screws done')
