"""Blender (run headless on RLGL_Tower.blend):  python-free colour export for Fusion.
Every purchased / library component keeps its own colours: the meshes of each group are exported ONE STL PER MATERIAL
(world space, mm) and `stl/mesh_manifest.json` lists the colour / metallic / roughness / alpha of each file.
Board placement used in the Fusion model is applied here (RX front, charger behind in the same USB-C column, no pin headers,
unused 2nd USB-C of the YD board removed, USB-C of the charger copied from the YD connector).
"""
import bpy, os, json, math
from mathutils import Vector, Matrix

OUT = r'E:\Kolledge\red-green-light\design\blender'
O = bpy.data.objects


def kids(o):
    r = []
    for c in o.children:
        r += kids(c)
        if c.type == 'MESH':
            r.append(c)
    if o.type == 'MESH':
        r.append(o)
    return list(dict.fromkeys(r))


def lin2srgb(c):
    c = max(0.0, min(1.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055


def mat_info(mat):
    """(r, g, b 0..255, metallic, roughness, alpha, emissive)"""
    col, met, rough, alpha, emit = None, 0.0, 0.5, 1.0, False
    if mat and mat.use_nodes:
        for n in mat.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED':
                bc = n.inputs['Base Color']
                col = tuple(bc.default_value[:3])
                met = n.inputs['Metallic'].default_value
                rough = n.inputs['Roughness'].default_value
                alpha = n.inputs['Alpha'].default_value
                try:
                    tr = n.inputs['Transmission Weight'].default_value
                    alpha = min(alpha, 1.0 - 0.6 * tr)
                except KeyError:
                    pass
                break
    if col is None:
        col = tuple(mat.diffuse_color[:3]) if mat else (0.5, 0.5, 0.5)
    return tuple(int(round(255 * lin2srgb(c))) for c in col), float(met), float(rough), float(alpha)


def export_group(group, objs, manifest):
    by = {}
    for o in objs:
        m = o.data.materials[0] if o.data.materials else None
        tag = ''
        if group == 'LEDBOARD_FULL':                                   # both 5 mm LEDs come from the same (red) library model: the one at the green lens must be green
            root = o
            while root.parent is not None:
                root = root.parent
            if root.name.startswith('FRONT_LED') and root.matrix_world.translation.z < 84.5:
                rgb0 = mat_info(m)[0]
                if rgb0[0] > 120 and rgb0[1] < 90:
                    tag = '_green'
        by.setdefault((m.name if m else '_none') + tag, (m, []))[1].append(o)
    i = 0
    for key, (m, lst) in by.items():
        i += 1
        name = '%s#%02d' % (group, i)
        bpy.ops.object.select_all(action='DESELECT')
        for o in lst:
            o.select_set(True)
        bpy.context.view_layer.objects.active = lst[0]
        f = os.path.join(OUT, 'stl', name.replace('#', '_m') + '.stl')
        bpy.ops.wm.stl_export(filepath=f, export_selected_objects=True, global_scale=1.0, apply_modifiers=True)
        rgb, met, rough, alpha = mat_info(m)
        if key.endswith('_green'):
            rgb, met, rough, alpha = (40, 205, 85), 0.0, 0.25, 1.0
        manifest.append(dict(group=group, name=name, file=os.path.basename(f), material=key, rgb=rgb, metallic=met, roughness=rough, alpha=alpha, objects=len(lst)))
    print('EXPG', group, len(objs), 'objects ->', i, 'materials')


manifest = []
# ---- RX (YD-ESP32-S3): shift, no headers, no 2nd USB-C
rx = O['RX_BOARD']
rx.location = rx.location + Vector((-2.0, -13.55, 0))
bpy.context.view_layer.update()
rxm = [k for k in kids(rx) if 'eader' not in k.name]
usbc = [k for k in rxm if k.name.startswith('USB Connector Type C female 6pin v3:2')][0]
rx_out = [k for k in rxm if not k.name.startswith('USB Connector Type C female 6pin v3:1')]
export_group('RX_BOARD', rx_out, manifest)
# ---- charger module: shifted, no micro-USB, USB-C copied from the YD connector (same x column, 7.7 mm behind)
md = O['MOD_BOARD']
dup = usbc.copy()
dup.data = usbc.data.copy()
bpy.context.scene.collection.objects.link(dup)
dup.parent = None
dup.matrix_world = Matrix.Translation(Vector((0.0, 7.7, 0.0))) @ usbc.matrix_world
md.location = md.location + Vector((-22.85, 9.5, 0.57))
bpy.context.view_layer.update()
export_group('MOD_BOARD', [k for k in kids(md) if 'USB_Micro' not in k.name] + [dup], manifest)
# ---- everything else is already in place
groups = {
    'LENS_red': ['LENS_red'], 'LENS_green': ['LENS_green'], 'REFLECTOR_red': ['REFLECTOR_red'], 'REFLECTOR_green': ['REFLECTOR_green'],
    'LEDBOARD_FULL': ['LEDBOARD_PCB', 'FRONT_LED', 'FRONT_LED.001', 'FRONT_RES', 'FRONT_RES.001'],
    'HOLDERS': ['HOLDER_-1', 'HOLDER_0', 'HOLDER_1'],
    'CELLS': ['CELL_-1', 'CELL_0', 'CELL_1', 'CELL_plus_-1', 'CELL_plus_0', 'CELL_plus_1', 'CELL_minus_-1', 'CELL_minus_0', 'CELL_minus_1'],
    'CTRL_PANEL': ['CTRLPCB', 'SLIDER_PCM12', 'SLIDER_stem', 'SLIDER_knob', 'CTRLPCB_LED_green', 'CTRLPCB_LED_amber', 'PIPE_green', 'PIPE_amber',
                   'PIPE_cap_green', 'PIPE_cap_amber', 'PIPE_bezel', 'LABELS'],
    'BUZZER': ['BUZZER'], 'ACCENT_INLAY': ['ACCENT_INLAY'], 'FOOT_F-1': ['FOOT_F-1'], 'FOOT_F1': ['FOOT_F1'],
}
for g, names in groups.items():
    ms = []
    for n in names:
        if n in O:
            ms += kids(O[n])
    export_group(g, list(dict.fromkeys(ms)), manifest)
json.dump(manifest, open(os.path.join(OUT, 'stl', 'mesh_manifest.json'), 'w'), indent=1)
print('MANIFEST', len(manifest), 'files')
for m in manifest:
    print('MAT %-18s %-34s rgb %s met %.2f rough %.2f alpha %.2f n=%d' % (m['name'], m['material'][:34], m['rgb'], m['metallic'], m['roughness'], m['alpha'], m['objects']))
