"""Fusion stage 12: re-import ONLY the LED board and the control panel meshes (green LED fix, smaller light-pipe bezel) into their existing components.
Everything else (native cells, wires, STEP connectors) stays untouched. Runs INSIDE Fusion."""
import adsk.core, adsk.fusion, json

BASE = r'E:\Kolledge\red-green-light\design\blender\stl' + '\\'
TARGETS = {'LEDBOARD_FULL': 'LED board', 'CTRL_PANEL': 'Control panel'}

N7 = {}
exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion\build_fusion7.py', encoding='utf-8').read(), N7)


def run12():
    app = adsk.core.Application.get()
    d = adsk.fusion.Design.cast(app.activeProduct)
    r = d.rootComponent
    alib = app.materialLibraries.itemByName('Fusion Appearance Library')
    mlib = app.materialLibraries.itemByName('Fusion Material Library')
    man = json.load(open(BASE + 'mesh_manifest.json'))
    plastic = d.materials.itemByName('Plastic') or d.materials.addByCopy(mlib.materials.itemByName('Plastic'), 'Plastic')
    cache = {}

    def appearance(rgb, met, rough, alpha, key):
        name = 'RLGL colour %d-%d-%d %s' % (rgb[0], rgb[1], rgb[2], key.replace('_', ' '))
        if name in cache:
            return cache[name]
        ex = d.appearances.itemByName(name)
        if ex is None:
            if met > 0.5:
                base = 'Chrome' if rough < 0.15 else 'Steel - Satin'
            elif alpha < 0.9:
                base = 'Plastic - Translucent Glossy (Gray)'
            elif rough < 0.4:
                base = 'Plastic - Glossy (Grey)'
            else:
                base = 'Plastic - Matte (Gray)'
            ex = d.appearances.addByCopy(alib.appearances.itemByName(base), name)
        for p in ex.appearanceProperties:
            if p.name == 'Color' and p.objectType == adsk.core.ColorProperty.classType():
                p.value = adsk.core.Color.create(rgb[0], rgb[1], rgb[2], 255)
                break
        cache[name] = ex
        return ex

    for grp, key in TARGETS.items():
        o = [o for o in r.occurrences if key in o.name][0]
        comp = o.component
        for m in list(comp.meshBodies):
            m.deleteMe()
        n = 0
        for m in man:
            if m['group'] != grp:
                continue
            mb = comp.meshBodies.add(BASE + m['file'], adsk.fusion.MeshUnits.MillimeterMeshUnit).item(0)
            mb.name = m['name']
            met, rough, alpha = N7['classify'](m)
            rgb = tuple(m['rgb'])
            mb.appearance = appearance(rgb, met, rough, alpha, 'm%d_r%d_a%d' % (met * 10, rough * 10, alpha * 10))
            mb.material = plastic
            mb.displayOverrides.isSuppressFaceGroupColors = True
            mb.displayOverrides.isSuppressTriangleEdges = True
            n += 1
        print(grp, 'meshes', n)
