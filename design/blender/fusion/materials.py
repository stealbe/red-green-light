"""Fusion: physical materials + appearances for the BRep bodies (printed parts and screws). Run after ANY rebuild.
Our palette = the Blender palette (rlgl_lib.materials) converted to sRGB. Library components (boards, cells, ...) are NOT touched here:
build_fusion7.py imports them with their own colours.
Printed parts: ABS Plastic (Fusion has no PLA/PETG entry; pick the real filament in the slicer). Screws: stainless steel."""
import adsk.core, adsk.fusion

GRAPHITE = (39, 40, 43)          # M['graphite']
GRAPHITE_LID = (53, 54, 57)      # M['graphite_lid']  (cover, partition)
HOOD = (18, 18, 19)              # M['hood']
HANDLE = (25, 25, 28)            # M['handle']
RUBBER = (25, 25, 27)
CHROME = (246, 246, 247)


def run(_context: str):
    app = adsk.core.Application.get()
    d = adsk.fusion.Design.cast(app.activeProduct)
    r = d.rootComponent
    alib = app.materialLibraries.itemByName('Fusion Appearance Library')
    mlib = app.materialLibraries.itemByName('Fusion Material Library')
    ca, cm = {}, {}

    def APP(name, base, rgb=None):
        if name not in ca:
            ex = d.appearances.itemByName(name)
            if ex is None:
                ex = d.appearances.addByCopy(alib.appearances.itemByName(base), name)
            if rgb:
                for p in ex.appearanceProperties:
                    if p.name == 'Color' and p.objectType == adsk.core.ColorProperty.classType():
                        p.value = adsk.core.Color.create(rgb[0], rgb[1], rgb[2], 255)
                        break
            ca[name] = ex
        return ca[name]

    def MAT(n):
        if n not in cm:
            ex = d.materials.itemByName(n)
            cm[n] = ex if ex else d.materials.addByCopy(mlib.materials.itemByName(n), n)
        return cm[n]

    PR = 'ABS Plastic'
    a_gr = APP('Graphite (ours)', 'Plastic - Matte (Gray)', GRAPHITE)
    a_gl = APP('Graphite lid (ours)', 'Plastic - Matte (Gray)', GRAPHITE_LID)
    a_hd = APP('Hood black (ours)', 'Plastic - Matte (Gray)', HOOD)
    a_hn = APP('Handle black (ours)', 'Plastic - Matte (Gray)', HANDLE)
    a_ch = APP('Chrome (ours)', 'Chrome', CHROME)
    a_rb = APP('Rubber (ours)', 'Rubber - Soft', RUBBER)
    a_st = APP('Steel screws', 'Stainless Steel - Satin')
    brep = {'BODY': (PR, a_gr), 'FRONT_PANEL': (PR, a_gr), 'REAR_COVER': (PR, a_gl), 'PARTITION': (PR, a_gl), 'CELL_BAR': (PR, a_gl),
            'VISOR_red': (PR, a_hd), 'VISOR_green': (PR, a_hd), 'HANDLE': (PR, a_hn),
            'REFL_FLANGE_red': (PR, a_ch), 'REFL_FLANGE_green': (PR, a_ch),
            'FOOT_R1': ('Rubber, Black', a_rb), 'FOOT_R-1': ('Rubber, Black', a_rb)}
    comps = [r] + [o.component for o in r.occurrences]          # works before AND after grouping
    all_b = [b for c in comps for b in c.bRepBodies]
    all_m = [m for c in comps for m in c.meshBodies]
    for b in all_b:
        if b.name.startswith('SCREW_'):
            b.material, b.appearance = MAT('Stainless Steel'), a_st
        elif b.name in brep:
            mt, ap = brep[b.name]
            b.material, b.appearance = MAT(mt), ap
        b.isLightBulbOn = b.name != 'BODY_mesh'
    for m in all_m:
        m.displayOverrides.isSuppressFaceGroupColors = True
        m.displayOverrides.isSuppressTriangleEdges = True
        m.isLightBulbOn = True
    print('BRep materials assigned')
