"""Fusion stage 14: replace the remaining library meshes with native bodies: LED board, control panel, charger module.
PCBs/printed bits = native B-rep built here; library parts = KiCad STEP placed with the Blender placement (verified against the old mesh bboxes). Runs INSIDE Fusion. mm."""
import adsk.core, adsk.fusion, math, time

N11 = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion11.py', encoding='utf-8-sig').read(), N11)
globals().update({k: v for k, v in N11.items() if not k.startswith('__') and k not in ('run',)})

COLS.update({'pcb_black': (25, 27, 29), 'pcb_blue': (20, 70, 150), 'dark': (35, 35, 38), 'amber': (235, 150, 20), 'clear': (225, 235, 240), 'greenled': (40, 205, 85),
             'label': (235, 235, 235), 'chrome': (200, 203, 210)})


def mat_from_axes(origin, xa, ya, za):
    m = adsk.core.Matrix3D.create()
    m.setWithCoordinateSystem(adsk.core.Point3D.create(origin[0] / 10.0, origin[1] / 10.0, origin[2] / 10.0),
                              adsk.core.Vector3D.create(*xa), adsk.core.Vector3D.create(*ya), adsk.core.Vector3D.create(*za))
    return m


def import_step(path, name, matrix, group_occ):
    app = adsk.core.Application.get()
    im = app.importManager
    root = adsk.fusion.Design.cast(app.activeProduct).rootComponent
    im.importToTarget(im.createSTEPImportOptions(path), root)
    o = root.occurrences.item(root.occurrences.count - 1)
    o.transform2 = matrix
    o.component.name = name
    return o.moveToComponent(group_occ)


def clear_group(gocc):
    for m in list(gocc.component.meshBodies):
        m.deleteMe()
    for o in list(gocc.component.occurrences):
        o.deleteMe()
    for b in list(gocc.component.bRepBodies):
        b.deleteMe()


def rbox_y(cx, cz, w, h, y0, y1, rc):
    """rounded rectangle (x width w, z height h) extruded along y from y0..y1, corner radius rc"""
    a = bx_(cx - w / 2, cx + w / 2, y0, y1, cz - h / 2 + rc, cz + h / 2 - rc)
    union(a, bx_(cx - w / 2 + rc, cx + w / 2 - rc, y0, y1, cz - h / 2, cz + h / 2))
    for sx in (-1, 1):
        for sz in (-1, 1):
            union(a, rod((cx + sx * (w / 2 - rc), y0, cz + sz * (h / 2 - rc)), (cx + sx * (w / 2 - rc), y1, cz + sz * (h / 2 - rc)), rc))
    return a


def appearance(col):
    app = adsk.core.Application.get()
    d = adsk.fusion.Design.cast(app.activeProduct)
    nm = 'RL ' + col
    ex = d.appearances.itemByName(nm)
    if ex is None:
        alib = app.materialLibraries.itemByName('Fusion Appearance Library')
        ex = d.appearances.addByCopy(alib.appearances.itemByName('Plastic - Glossy (Grey)'), nm)
        for p in ex.appearanceProperties:
            if p.name == 'Color' and p.objectType == adsk.core.ColorProperty.classType():
                p.value = adsk.core.Color.create(COLS[col][0], COLS[col][1], COLS[col][2], 255)
                break
    return ex


def paint_group(gocc):
    N11['paint_all'](adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct).rootComponent)


def stage_ledboard(r):
    g = [o for o in r.occurrences if 'LED board' in o.name][0]
    old = g.boundingBox
    clear_group(g)
    Y0 = -8.0
    zc = 84.5
    pcb = rbox_y(0.0, zc, 58.0, 92.0, Y0, Y0 + 1.6, 3.0)
    for sx in (-1, 1):
        for z in (42.5, 126.5):
            cut(pcb, rod((sx * 25.5, Y0 - 0.5, z), (sx * 25.5, Y0 + 2.1, z), 1.1))
    b = g.component.bRepBodies.add(pcb)
    b.name = 'LEDBOARD_PCB'
    b.attributes.add('rlgl', 'color', 'pcb_black')
    ledstep = SRC + 'LED_THT.3dshapes__LED_D5.0mm.step'
    resstep = SRC + 'Resistor_THT.3dshapes__R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal.step'
    for z, nm, col in ((117.5, 'LED_RED_5mm', None), (51.5, 'LED_GREEN_5mm', 'greenled')):
        o = import_step(ledstep, nm, mat_from_axes((-1.47, Y0, z), (1, 0, 0), (0, 0, 1), (0, -1, 0)), g)
        if col:
            lens = max(o.component.bRepBodies, key=lambda x: x.volume)
            lens.appearance = appearance(col)
    for z, sx in ((122.0, 1), (106.0, -1)):
        import_step(resstep, 'RES_0207_%s' % ('a' if sx > 0 else 'b'), mat_from_axes((sx * 18.0 - 3.8, Y0 + 1.6, z), (1, 0, 0), (0, 0, -1), (0, 1, 0)), g)
    bb = g.boundingBox
    print('LED board old', [round(v * 10, 2) for v in (old.minPoint.x, old.maxPoint.x, old.minPoint.y, old.maxPoint.y, old.minPoint.z, old.maxPoint.z)])
    print('LED board new', [round(v * 10, 2) for v in (bb.minPoint.x, bb.maxPoint.x, bb.minPoint.y, bb.maxPoint.y, bb.minPoint.z, bb.maxPoint.z)])


def rbox_z(cx, cy, w, d, z0, z1, rc):
    a = bx_(cx - w / 2, cx + w / 2, cy - d / 2 + rc, cy + d / 2 - rc, z0, z1)
    union(a, bx_(cx - w / 2 + rc, cx + w / 2 - rc, cy - d / 2, cy + d / 2, z0, z1))
    for sx in (-1, 1):
        for sy in (-1, 1):
            union(a, rod((cx + sx * (w / 2 - rc), cy + sy * (d / 2 - rc), z0), (cx + sx * (w / 2 - rc), cy + sy * (d / 2 - rc), z1), rc))
    return a


def add_body(g, name, body, col):
    b = g.component.bRepBodies.add(body)
    b.name = name
    b.attributes.add('rlgl', 'color', col)
    return b


def stage_ctrl(r):
    g = [o for o in r.occurrences if 'Control panel' in o.name][0]
    labels_mesh = [m for m in g.component.meshBodies if m.name == 'CTRL_PANEL#09']
    for m in list(g.component.meshBodies):
        if m.name != 'CTRL_PANEL#09':
            m.deleteMe()
    for o in list(g.component.occurrences):
        o.deleteMe()
    for b in list(g.component.bRepBodies):
        b.deleteMe()
    for s in list(g.component.sketches):
        s.deleteMe()
    for cp in list(g.component.constructionPlanes):
        cp.deleteMe()
    ZT_, TP = 166.5, 165.6
    zb = 159.5
    # PCB (22 x 7.4, r1, 1.6 thick) with two mounting holes
    pcb = rbox_z(16.0, -2.95, 22.0, 7.4, zb - 1.6, zb, 1.0)
    for x in (6.4, 25.8):
        cut(pcb, rod((x, -0.8, zb - 2.5), (x, -0.8, zb + 0.5), 1.0))
    add_body(g, 'CTRLPCB', pcb, 'pcb_black')
    # real parts
    sw = SRC + 'Button_Switch_SMD.3dshapes__SW_SPDT_PCM12.step'
    app = adsk.core.Application.get()
    im = app.importManager
    root = adsk.fusion.Design.cast(app.activeProduct).rootComponent
    im.importToTarget(im.createSTEPImportOptions(sw), root)
    o = root.occurrences.item(root.occurrences.count - 1)
    bb = o.boundingBox
    cx, cy = (bb.minPoint.x + bb.maxPoint.x) / 2 * 10, (bb.minPoint.y + bb.maxPoint.y) / 2 * 10
    o.transform2 = mat_from_axes((20.0 - cx, -3.25 - cy, zb), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    o.component.name = 'SLIDER_PCM12 (KiCad)'
    o.moveToComponent(g)
    for x, nm, col in ((10.2, 'LED_0603_green', 'greenled'), (14.2, 'LED_0603_amber', 'amber')):
        oo = import_step(SRC + 'LED_SMD.3dshapes__LED_0603_1608Metric.step', nm, mat_from_axes((x, -3.25, zb), (1, 0, 0), (0, 1, 0), (0, 0, 1)), g)
        lens = max(oo.component.bRepBodies, key=lambda x_: x_.volume)
        lens.appearance = appearance(col)
    # light pipes (clear) + domed caps + one stadium bezel + slider stem and knob (printed, amber)
    for x, col in ((10.2, 'greenled'), (14.2, 'amber')):
        add_body(g, 'PIPE_' + col, rod((x, -3.25, 160.65), (x, -3.25, 165.05), 1.1), 'clear')
        add_body(g, 'PIPE_cap_' + col, rod((x, -3.25, 165.05), (x, -3.25, 165.55), 1.1, 0.95), col)
    pill = rod((10.2, -3.25, TP), (10.2, -3.25, TP + 0.5), 1.8)
    union(pill, rod((14.2, -3.25, TP), (14.2, -3.25, TP + 0.5), 1.8))
    union(pill, bx_(10.2, 14.2, -3.25 - 1.8, -3.25 + 1.8, TP, TP + 0.5))
    for x in (10.2, 14.2):
        cut(pill, rod((x, -3.25, TP - 0.2), (x, -3.25, TP + 0.7), 1.25))
    add_body(g, 'PIPE_bezel', pill, 'chrome')
    add_body(g, 'SLIDER_stem', bx_(18.5 - 1.1, 18.5 + 1.1, -3.25 - 0.8, -3.25 + 0.8, ZT_ - 3.9 - 1.9, ZT_ - 3.9 + 1.9), 'amber')
    add_body(g, 'SLIDER_knob', rbox_z(18.5, -3.25, 4.2, 2.6, ZT_ - 0.2 - 0.7, ZT_ - 0.2 + 0.7, 0.5), 'amber')
    # labels: raised 0.2 mm lettering on the recess floor (native text)
    labels = [('PC', 1.8, 4.1), ('CHG', 1.8, 11.8), ('PWR', 20.0, 0.2), ('OK', 9.4, 0.2), ('CHG', 14.0, 0.2)]
    ok = True
    try:
        comp = g.component
        pin = comp.constructionPlanes.createInput()
        pin.setByOffset(comp.xYConstructionPlane, adsk.core.ValueInput.createByReal((TP - 0.1) / 10.0))
        pl = comp.constructionPlanes.add(pin)
        sk = comp.sketches.add(pl)
        for txt, x, y in labels:
            ti = sk.sketchTexts.createInput2(txt, 0.17)
            ti.setAsMultiLine(adsk.core.Point3D.create((x - 3.0) / 10.0, y / 10.0, 0), adsk.core.Point3D.create((x + 3.0) / 10.0, (y + 1.7) / 10.0, 0),
                              adsk.core.HorizontalAlignments.CenterHorizontalAlignment, adsk.core.VerticalAlignments.BottomVerticalAlignment, 0)
            sk.sketchTexts.add(ti)
        ext = comp.features.extrudeFeatures
        for tx in list(sk.sketchTexts):
            tx.explode()
        print('text exploded; profiles', sk.profiles.count)
        allp = adsk.core.ObjectCollection.create()
        for i in range(sk.profiles.count):
            allp.add(sk.profiles.item(i))
        inp = ext.createInput(allp, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        inp.setDistanceExtent(False, adsk.core.ValueInput.createByReal(0.02))
        f = ext.add(inp)
        for b in f.bodies:
            b.attributes.add('rlgl', 'color', 'label')
            b.name = 'LABEL'
    except Exception as e:
        ok = False
        import traceback
        print('labels failed', traceback.format_exc()[-400:])
    if ok and labels_mesh:
        labels_mesh[0].deleteMe()
        print('labels native, old label mesh removed')
    bb = g.boundingBox
    print('ctrl new', [round(v * 10, 2) for v in (bb.minPoint.x, bb.maxPoint.x, bb.minPoint.y, bb.maxPoint.y, bb.minPoint.z, bb.maxPoint.z)])


def stage_charger(r):
    g = [o for o in r.occurrences if 'Charger module' in o.name][0]
    clear_group(g)
    ox, oy, oz = -6.4, 10.9, 148.0                      # module frame: world = (ox - x, oy + z, oz + y)
    W = lambda x, y, z: (ox - x, oy + z, oz + y)
    pcb = bx_(-16.4, 3.6, 9.7, 10.9, 131.0, 165.0)
    add_body(g, 'MOD_PCB', pcb, 'pcb_blue')
    ind = bx_(*(lambda c: (c[0] - 3.3, c[0] + 3.3, 10.9, 13.9, c[2] - 3.3, c[2] + 3.3))(W(4.0, -4.0, 0)))
    add_body(g, 'MOD_INDUCTOR', ind, 'dark')
    X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    import_step(SRC + 'Package_SO.3dshapes__SOIC-8_3.9x4.9mm_P1.27mm.step', 'MOD_SOIC8', mat_from_axes(W(-3.0, 4.0, 0), (0, 0, 1), (1, 0, 0), (0, 1, 0)), g)
    for i, (x, y) in enumerate(((4.5, 6.5), (-6.5, -2.0), (-6.5, -7.0), (6.0, 9.0))):
        import_step(SRC + 'Capacitor_SMD.3dshapes__C_0402_1005Metric.step', 'MOD_C%d' % i, mat_from_axes(W(x, y, 0), (-1, 0, 0), (0, 0, 1), (0, 1, 0)), g)
    for i, ((x, y), col) in enumerate((((7.5, -11.0), 'red'), ((4.5, -11.0), 'greenled'))):
        o = import_step(SRC + 'LED_SMD.3dshapes__LED_0603_1608Metric.step', 'MOD_LED%d' % i, mat_from_axes(W(x, y, 0), (-1, 0, 0), (0, 0, 1), (0, 1, 0)), g)
        lens = max(o.component.bRepBodies, key=lambda x_: x_.volume)
        lens.appearance = appearance(col)
    # USB-C: the YD connector, copied 7.7 mm behind (same x column)
    app = adsk.core.Application.get()
    im = app.importManager
    im.importToTarget(im.createSTEPImportOptions(r'E:\Kolledge\red-green-light\design\fusion\sources\yd-esp32-s3\YD-ESP32-S3.step'), r)
    o = r.occurrences.item(r.occurrences.count - 1)
    o.transform2 = mat_from_axes((-0.5, 3.1 + 7.7, 136.4), (0, 0, 1), (0, 1, 0), (-1, 0, 0))
    for c in list(o.childOccurrences):
        if not c.name.startswith('USB Connector Type C female 6pin v3:2'):
            c.deleteMe()
    o.component.name = 'MOD_USB_C (copy of the YD connector)'
    o.moveToComponent(g)
    bb = g.boundingBox
    print('charger new', [round(v * 10, 2) for v in (bb.minPoint.x, bb.maxPoint.x, bb.minPoint.y, bb.maxPoint.y, bb.minPoint.z, bb.maxPoint.z)])


def run14(stage='all'):
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    r = d.rootComponent
    if stage in ('all', 'led'):
        stage_ledboard(r)
        paint_group(None)
    if stage in ('all', 'charger'):
        stage_charger(r)
        paint_group(None)
    if stage in ('all', 'ctrl'):
        stage_ctrl(r)
        paint_group(None)
