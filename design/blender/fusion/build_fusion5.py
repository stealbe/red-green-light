"""Fusion stage 5: REAR COVER, native, cut from the SAME bevelled shell as the body (same R1.6 top/bottom edge, R1.0 on the rear edge),
fixed (no slots): 4 round counterbored M3 holes over the rounded-square pads, locating lip with matching rounded-square notches, vents, cell press ribs.
Also imports every remaining component as a mesh at its true position. Runs INSIDE Fusion. mm everywhere."""
import adsk.core, adsk.fusion, math, time, json

NS5 = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion4.py', encoding='utf-8').read(), NS5)
BASE_NS = NS5['BASE_NS']
globals().update({k: v for k, v in NS5.items() if not k.startswith('__')})


def bx(x0, x1, y0, y1, z0, z1):
    return _obb(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), XV, YV, x1 - x0, y1 - y0, z1 - z0)


def stage_cover5(r, t0):
    for n in [b.name for b in r.bRepBodies]:
        if n == 'REAR_COVER':
            find_body(r, n).deleteMe()
    w = filleted_shell(r)                                                             # same bevel as the body
    tm.booleanOperation(w, bx(-50.0, 50.0, 24.0, 27.0, 0.0, 200.0), BOOL.IntersectionBooleanType)
    for x in (-8.0, 0.0, 8.0):
        cut(w, rrect_y(x, Z0 + 92.0, 3.0, 36.0, 1.2, 23.9, 27.1))                    # 3 vent slots
    for sx in (-1, 1):
        for z in COVER_Z:
            cut(w, rod((sx * XS, 23.9, z), (sx * XS, 27.1, z), 1.65))                  # M3 clearance
            cut(w, rod((sx * XS, 25.2, z), (sx * XS, 27.1, z), 3.15))                  # counterbore for the ISO 7380 head
    lip = bx(-33.8, 33.8, 20.5, 24.3, 6.7, 161.3)
    cut(lip, bx(-29.8, 29.8, 20.0, 25.0, 10.7, 157.3))
    for sx in (-1, 1):
        cut(lip, rrect_y(sx * XS, 105.3, 8.1, 14.4, PAD_R + 0.3, 20.0, 25.0))          # notches = pad + 0.3, rounded squares
        cut(lip, rrect_y(sx * XS, 157.3, 8.1, 9.2, PAD_R + 0.3, 20.0, 25.0))
    union(w, lip)
    for cx in (-23.0, 0.0, 23.0):                                                     # press ribs on the rear of the 18650 cells (cell back y = 19.85, 0.35 foam gap)
        for z in (30.0, 70.0):
            union(w, rrect_y(cx, z, 14.0 if cx == 0.0 else 16.0, 6.0, 2.0, 20.2, 24.3))                       # outer ribs run into the lip band (no wedge-shaped slit)
    nb = r.bRepBodies.add(w)
    nb.name = 'REAR_COVER'
    # R1.0 round-over on the outer edge of the rear face
    ed = []
    for f in nb.faces:
        g = f.geometry
        if g.surfaceType == adsk.core.SurfaceTypes.PlaneSurfaceType and g.normal.y > 0.99 and f.boundingBox.minPoint.y * 10 > 26.9:
            for lp in f.loops:
                if lp.isOuter:
                    for e in lp.edges:
                        ed.append(e)
    col = adsk.core.ObjectCollection.create()
    for e in ed:
        col.add(e)
    if ed:
        fi = r.features.filletFeatures.createInput()
        fi.addConstantRadiusEdgeSet(col, adsk.core.ValueInput.createByReal(0.1), True)
        r.features.filletFeatures.add(fi)
    print('COVER5 faces', nb.faces.count, 'vol cm3', round(nb.physicalProperties.volume, 3), 'outer edges rounded:', len(ed))


COMPONENTS = ['LENS_red', 'LENS_green', 'REFLECTOR_red', 'REFLECTOR_green', 'LEDBOARD_FULL', 'HOLDERS', 'CELLS', 'CTRL_PANEL', 'ACCENT_INLAY', 'FOOT_F-1', 'FOOT_F1']


def stage_components(r, t0):
    have = {m.name for m in r.meshBodies}
    for n in COMPONENTS:
        if n in have:
            continue
        mb = r.meshBodies.add(BASE + n + '.stl', adsk.fusion.MeshUnits.MillimeterMeshUnit).item(0)
        mb.name = n
        print('mesh', n, mb.mesh.triangleCount)


def stage_all5(stage='all'):
    t0 = time.time()
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    r = d.rootComponent
    if stage in ('all', 'cover'):
        stage_cover5(r, t0)
    if stage in ('all', 'components'):
        stage_components(r, t0)
