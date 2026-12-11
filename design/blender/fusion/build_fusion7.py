"""Fusion stage 7: import every library / purchased component WITH ITS OWN COLOURS.
Input: stl/mesh_manifest.json written by ../fusion_export_meshes.py (one STL per material, colour / metallic / roughness / alpha per file).
Runs INSIDE Fusion."""
import adsk.core, adsk.fusion, json

BASE = r'E:\Kolledge\red-green-light\design\blender\stl' + '\\'
GROUPS = ('RX_BOARD', 'MOD_BOARD', 'LENS_red', 'LENS_green', 'REFLECTOR_red', 'REFLECTOR_green', 'LEDBOARD_FULL', 'HOLDERS', 'CELLS', 'CTRL_PANEL',
          'BUZZER', 'ACCENT_INLAY', 'FOOT_F-1', 'FOOT_F1')
TRAFFIC = {'LENS_red': (255, 28, 28), 'LENS_green': (30, 230, 80)}       # traffic-light tints of the glass
RUBBER = ('FOOT_F-1', 'FOOT_F1')


def classify(m):
    r, g, b = m['rgb']
    met, rough, alpha = m['metallic'], m['roughness'], m['alpha']
    if m['material'].startswith('mat_') and met >= 0.99 and rough >= 0.99:           # glTF defaults of the STEP conversion: decide by colour
        grey = max(r, g, b) - min(r, g, b) < 22 and (r + g + b) / 3 > 150
        gold = r > 200 and g > 140 and b < 190 and (r - b) > 45
        met, rough = (1.0, 0.35) if (grey or gold) else (0.0, 0.55)
        if not (grey or gold) and (r + g + b) / 3 < 60:
            rough = 0.45
    return met, rough, alpha


def run(_context: str):
    app = adsk.core.Application.get()
    d = adsk.fusion.Design.cast(app.activeProduct)
    r = d.rootComponent
    alib = app.materialLibraries.itemByName('Fusion Appearance Library')
    mlib = app.materialLibraries.itemByName('Fusion Material Library')
    man = json.load(open(BASE + 'mesh_manifest.json'))
    for m in list(r.meshBodies):
        if m.name in GROUPS or m.name.split('#')[0] in GROUPS:
            m.deleteMe()
    cache = {}

    def appearance(rgb, met, rough, alpha, key):
        name = 'RLGL colour %d-%d-%d %s' % (rgb[0], rgb[1], rgb[2], key.replace('_', ' '))
        if name in cache:
            return cache[name]
        try:
            ex = d.appearances.itemByName(name)
        except RuntimeError:
            ex = None
            print('itemByName failed for', repr(name))
        if ex is None:
            if met > 0.5:
                base = 'Chrome' if rough < 0.15 else 'Steel - Satin'
            elif alpha < 0.9:
                base = 'Plastic - Translucent Glossy (Gray)'
            elif rough < 0.4:
                base = 'Plastic - Glossy (Grey)'          # (sic) the library spells it Grey
            else:
                base = 'Plastic - Matte (Gray)'
            ex = d.appearances.addByCopy(alib.appearances.itemByName(base), name)
        for p in ex.appearanceProperties:
            if p.name == 'Color' and p.objectType == adsk.core.ColorProperty.classType():
                p.value = adsk.core.Color.create(rgb[0], rgb[1], rgb[2], 255)
                break
        cache[name] = ex
        return ex

    plastic = d.materials.itemByName('Plastic') or d.materials.addByCopy(mlib.materials.itemByName('Plastic'), 'Plastic')
    glass = d.materials.itemByName('PMMA Plastic') or d.materials.addByCopy(mlib.materials.itemByName('PMMA Plastic'), 'PMMA Plastic')
    rubber = d.materials.itemByName('Rubber, Black') or d.materials.addByCopy(mlib.materials.itemByName('Rubber, Black'), 'Rubber, Black')
    n = 0
    for m in man:
        if m['group'] not in GROUPS:
            continue
        mb = r.meshBodies.add(BASE + m['file'], adsk.fusion.MeshUnits.MillimeterMeshUnit).item(0)
        mb.name = m['name']
        rgb = tuple(m['rgb'])
        met, rough, alpha = classify(m)
        if m['group'] in TRAFFIC:
            rgb, met, rough, alpha = TRAFFIC[m['group']], 0.0, 0.08, 1.0          # saturated glossy tint (translucent looked muddy over the dark reflector)
        mb.appearance = appearance(rgb, met, rough, alpha, 'm%d_r%d_a%d' % (met * 10, rough * 10, alpha * 10))
        mb.material = glass if m['group'] in TRAFFIC else (rubber if m['group'] in RUBBER else plastic)
        mb.displayOverrides.isSuppressFaceGroupColors = True
        mb.displayOverrides.isSuppressTriangleEdges = True
        n += 1
    print('imported', n, 'coloured meshes')
