"""Fusion stage 10: the WIRING. Every cable (round wires, joints are spheres), the connector pair that lets the front panel come off, and the solder pins / pads.
Routes are chosen in the free corridors found by the sweeps: above the partition (z 101.3), in the 2.3 mm gaps between the battery holders, through the wire slot of the partition.
Runs INSIDE Fusion. mm everywhere."""
import adsk.core, adsk.fusion, math, time

NS10 = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion9.py', encoding='utf-8').read(), NS10)
globals().update({k: v for k, v in NS10.items() if not k.startswith('__')})

WR = 0.5            # wire radius (D1.0 incl. insulation, 22-24 AWG)
COL = {'red': (205, 30, 30), 'black': (28, 28, 30), 'green': (40, 185, 80), 'yellow': (235, 190, 30), 'white': (232, 232, 226), 'blue': (40, 90, 200), 'gold': (212, 175, 55)}

RX_PAD_X = 9.8                     # solder pads on the REAR face of the YD board (y 3.1), column near the right edge, left of the rail
RX_PAD_Y = 3.1
LED_PADS = [(17.0, 'red'), (18.5, 'green'), (20.0, 'black')]      # on the LED board rear face (y -6.4): R, G, GND
JX, JY, JZ = 18.5, 15.8, 101.3     # connector pair of the LED harness (reachable from the rear: this is where the front panel is unplugged)


def wire(name, pts, color, r=WR):
    """tube along a polyline (cylinders + spheres at the bends)"""
    P3 = adsk.core.Point3D.create
    w = rod(pts[0], pts[1], r)
    for i in range(1, len(pts) - 1):
        union(w, tm.createSphere(P3(pts[i][0] / 10.0, pts[i][1] / 10.0, pts[i][2] / 10.0), r / 10.0))
        union(w, rod(pts[i], pts[i + 1], r))
    return name, w, color


def pins(name, pts, color='gold', r=0.45, h=1.2, axis='Y'):
    w = None
    for p in pts:
        q = (p[0], p[1] + h, p[2]) if axis == 'Y' else (p[0], p[1], p[2] + h)
        c = rod(p, q, r)
        if w is None:
            w = c
        else:
            union(w, c)
    return name, w, color


def build():
    out = []
    # ---- 1. LED harness: LED board (3 wires R / G / GND) -> over the bulkhead -> the connector pair -> RX pads
    rx_led = {'red': 115.0, 'green': 116.5, 'black': 113.5}
    for i, (x, col) in enumerate(LED_PADS):
        y_lane = JY - 3.0 + i * 1.6                                  # three lanes behind the plug
        zc = JZ + 0.6 + i * 0.0
        out.append(wire('WIRE_LED_front_%s' % col, [(x, -6.4, 104.0), (x, -5.4, 104.0), (x, -5.4, zc), (x, JY - 4.0, zc)], col))        # to the plug (panel side: leaves with the panel)
        zr = rx_led[col]
        out.append(wire('WIRE_LED_rear_%s' % col, [(x, JY + 3.0, zc + 3.0), (x, JY + 3.0, zr - 4.0), (x - 0.0, JY + 3.0, zr - 4.0)] if False else
                        [(x, JY + 2.6, JZ + 4.2), (x, JY + 2.6, zr), (RX_PAD_X + 0.0 + (0.0), JY + 2.6, zr), (RX_PAD_X, RX_PAD_Y + 0.5, zr)], col))
    # connector pair (JST-XH 4 pin style): plug on the panel side, header on the rear side
    plug = bx_(JX - 5.0, JX + 5.0, JY - 4.6, JY - 0.4, JZ - 0.2, JZ + 6.8)
    hdr = bx_(JX - 5.0, JX + 5.0, JY + 0.4, JY + 4.6, JZ - 0.2, JZ + 6.8)
    out.append(('CONN_LED_plug', plug, 'white'))
    out.append(('CONN_LED_header', hdr, 'white'))
    out.append(pins('PIN_LED_conn', [(JX - 3.75 + 2.5 * k, JY - 0.4, JZ + 3.5) for k in range(4)], 'gold', r=0.35, h=0.8))
    # ---- 2. battery: three cells in parallel, + on top, - on the bottom, up through the gaps between the holders and the wire slot of the partition
    for cx in (-23.0, 0.0, 23.0):
        out.append(wire('WIRE_BAT_plus_%d' % cx, [(cx, 14.0, 93.4), (cx, 14.0, 96.0 + (0.4 if cx == 0 else 0.0)), (-7.0 + (cx / 60.0), 14.0, 96.0 + (0.4 if cx == 0 else 0.0)),
                                              (-7.0 + (cx / 60.0), 14.3, 129.0), (-1.5, 13.2, 129.0), (-1.5, 13.2, 132.0), (-1.5, 11.0, 132.0)], 'red'))
    for cx, gx in ((-23.0, -11.5), (0.0, -11.5), (23.0, 11.5)):
        out.append(wire('WIRE_BAT_minus_%d' % cx, [(cx, 15.0, 9.4), (gx, 15.0, 9.4), (gx, 15.0, 94.6), (-8.4 + (cx / 80.0), 15.0, 94.6), (-8.4 + (cx / 80.0), 15.0, 129.4),
                                               (-3.0, 13.4, 129.4), (-3.0, 13.4, 132.0), (-3.0, 11.0, 132.0)], 'black'))
    # ---- 3. charger output -> RX 5 V / GND
    out.append(wire('WIRE_5V', [(-12.5, 11.0, 132.0), (-12.5, 15.4, 132.0), (RX_PAD_X, 15.4, 132.0), (RX_PAD_X, 15.4, 112.0), (RX_PAD_X, RX_PAD_Y + 0.5, 112.0)], 'red'))
    out.append(wire('WIRE_GND', [(-11.0, 11.0, 133.0), (-11.0, 16.2, 133.0), (RX_PAD_X, 16.2, 133.0), (RX_PAD_X, 16.2, 110.8), (RX_PAD_X, RX_PAD_Y + 0.5, 110.8)], 'black'))
    # ---- 4. buzzer (leads at the bottom of the can, pitch 7.6) -> RX pads
    out.append(wire('WIRE_BUZZER_1', [(14.7, 8.0, 152.2), (14.7, 8.0, 121.0), (RX_PAD_X, 8.0, 121.0), (RX_PAD_X, RX_PAD_Y + 0.5, 121.0)], 'yellow'))
    out.append(wire('WIRE_BUZZER_2', [(22.3, 8.0, 152.2), (22.3, 8.8, 119.5), (RX_PAD_X, 8.8, 119.5), (RX_PAD_X, RX_PAD_Y + 0.5, 119.5)], 'black'))
    # ---- 5. control panel (slider 2 wires + 2 status LEDs 3 wires) -> RX pads, down in front of the board
    for i, (col, x) in enumerate((('blue', 7.0), ('white', 8.0), ('green', 9.0), ('yellow', 10.0), ('black', 11.0))):
        zr = 124.0 + 1.5 * i
        out.append(wire('WIRE_CTRL_%s' % col, [(x, 0.0, 157.9), (x, 0.0, zr), (RX_PAD_X, 0.0, zr), (RX_PAD_X, 1.4, zr)], col, r=0.4))
    # ---- 6. solder pins on the RX pads (the removed header pins leave the pads; wires are soldered on them)
    pad_z = [110.8, 112.0, 113.5, 115.0, 116.5, 119.5, 121.0, 124.0, 125.5, 127.0, 128.5, 130.0]
    out.append(pins('PIN_RX_rear', [(RX_PAD_X, RX_PAD_Y, z) for z in pad_z], 'gold', r=0.45, h=0.5))
    out.append(pins('PIN_CHG', [(-1.5, 10.9, 132.0), (-3.0, 10.9, 132.0), (-12.5, 10.9, 132.0), (-11.0, 10.9, 133.0)], 'gold', r=0.45, h=0.5))
    return out


def stage_harness(r, t0):
    for n in [b.name for b in r.bRepBodies]:
        if n.startswith('WIRE_') or n.startswith('CONN_') or n.startswith('PIN_'):
            find_body(r, n).deleteMe()
    items = build()
    for name, body, color in items:
        b = r.bRepBodies.add(body)
        b.name = name
        b.attributes.add('rlgl', 'color', color)
    print('wiring bodies', len(items))


def paint(r):
    app = adsk.core.Application.get()
    d = adsk.fusion.Design.cast(app.activeProduct)
    alib = app.materialLibraries.itemByName('Fusion Appearance Library')
    mlib = app.materialLibraries.itemByName('Fusion Material Library')
    mat = d.materials.itemByName('Plastic') or d.materials.addByCopy(mlib.materials.itemByName('Plastic'), 'Plastic')
    cache = {}
    comps = [r] + [o.component for o in r.occurrences]
    for c in comps:
        for b in c.bRepBodies:
            at = b.attributes.itemByName('rlgl', 'color')
            if not at:
                continue
            col = at.value
            if col not in cache:
                nm = 'Wire ' + col
                ex = d.appearances.itemByName(nm)
                if ex is None:
                    ex = d.appearances.addByCopy(alib.appearances.itemByName('Plastic - Matte (Gray)'), nm)
                    for p in ex.appearanceProperties:
                        if p.name == 'Color' and p.objectType == adsk.core.ColorProperty.classType():
                            rgb = COL[col]
                            p.value = adsk.core.Color.create(rgb[0], rgb[1], rgb[2], 255)
                            break
                cache[col] = ex
            b.appearance = cache[col]
            b.material = mat


def stage_all10(stage='all'):
    t0 = time.time()
    d = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct)
    r = d.rootComponent
    if stage in ('all', 'harness'):
        stage_harness(r, t0)
        paint(r)
