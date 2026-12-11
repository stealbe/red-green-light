"""Fusion stage 13: replace library MESHES with the native STEP parts (B-rep, real colours from the STEP): 3 x Keystone 1042 holders, the buzzer.
Placement = the Blender placement used before (verified against the old mesh bounding box). Runs INSIDE Fusion. mm."""
import adsk.core, adsk.fusion

SRC = r'E:\Kolledge\red-green-light\design\fusion\sources\kicad-packages3d' + '\\'


def _m(origin, xa, ya, za):
    m = adsk.core.Matrix3D.create()
    m.setWithCoordinateSystem(adsk.core.Point3D.create(origin[0] / 10.0, origin[1] / 10.0, origin[2] / 10.0),
                              adsk.core.Vector3D.create(*xa), adsk.core.Vector3D.create(*ya), adsk.core.Vector3D.create(*za))
    return m


def place(gocc, fname, name, origin, xa, ya, za):
    app = adsk.core.Application.get()
    im = app.importManager
    root = adsk.fusion.Design.cast(app.activeProduct).rootComponent
    im.importToTarget(im.createSTEPImportOptions(SRC + fname), root)
    o = root.occurrences.item(root.occurrences.count - 1)
    o.transform2 = _m(origin, xa, ya, za)
    o.component.name = name
    return o.moveToComponent(gocc)


def run13(stage='all'):
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    r = d.rootComponent
    out = {}
    if stage in ('all', 'holders'):
        bocc = [o for o in r.occurrences if 'Batteries' in o.name][0]
        bo = bocc.component
        for m in [m for m in bo.meshBodies if m.name.startswith('HOLDERS')]:
            m.deleteMe()
        for o in list(bo.occurrences):
            o.deleteMe()
        for k, xh in enumerate((-23.0, 0.0, 23.0)):
            o = place(bocc, 'Battery.3dshapes__BatteryHolder_Keystone_1042_1x18650.step', 'HOLDER_%d (Keystone 1042)' % k, (xh, 1.6, 50.0), (0, 0, 1), (1, 0, 0), (0, 1, 0))
            bb = o.boundingBox
            print(o.component.name, [round(v * 10, 2) for v in (bb.minPoint.x, bb.maxPoint.x, bb.minPoint.y, bb.maxPoint.y, bb.minPoint.z, bb.maxPoint.z)])
    if stage in ('all', 'rx'):
        app = adsk.core.Application.get()
        im = app.importManager
        rxocc = [o for o in r.occurrences if 'RX board' in o.name][0]
        for m in list(rxocc.component.meshBodies):
            m.deleteMe()
        for o in list(rxocc.component.occurrences):
            o.deleteMe()
        im.importToTarget(im.createSTEPImportOptions(r'E:\Kolledge\red-green-light\design\fusion\sources\yd-esp32-s3\YD-ESP32-S3.step'), r)
        o = r.occurrences.item(r.occurrences.count - 1)
        o.transform2 = _m((-0.5, 3.1, 136.4), (0, 0, 1), (0, 1, 0), (-1, 0, 0))       # x_s -> +z, y_s -> +y, z_s -> -x (board 28 wide in x, USB end toward low z)
        for c in list(o.childOccurrences):
            if c.name.startswith('22way PCB Header') or c.name.startswith('USB Connector Type C female 6pin v3:1'):
                c.deleteMe()                                                                # headers removed (clearance + design), 2nd USB-C removed
        o.component.name = 'YD-ESP32-S3 (STEP, headers + 2nd USB-C removed)'
        o2 = o.moveToComponent(rxocc)
        bb = rxocc.boundingBox
        print('RX', [round(v * 10, 2) for v in (bb.minPoint.x, bb.maxPoint.x, bb.minPoint.y, bb.maxPoint.y, bb.minPoint.z, bb.maxPoint.z)])
    if stage in ('all', 'buzzer'):
        bzocc = [o for o in r.occurrences if 'Buzzer' in o.name][0]
        bz = bzocc.component
        for m in list(bz.meshBodies):
            m.deleteMe()
        for o in [o for o in bz.occurrences]:
            o.deleteMe()
        o = place(bzocc, 'Buzzer_Beeper.3dshapes__Buzzer_12x9.5RM7.6.step', 'BUZZER (KiCad 12x9.5 RM7.6)', (14.7, 8.0, 155.1), (1, 0, 0), (0, 1, 0), (0, 0, 1))
        bb = o.boundingBox
        print(o.component.name, [round(v * 10, 2) for v in (bb.minPoint.x, bb.maxPoint.x, bb.minPoint.y, bb.maxPoint.y, bb.minPoint.z, bb.maxPoint.z)])
