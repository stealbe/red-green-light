"""RLGL: prepare a device model for the landing page (Blender 5.x, background).

  blender -b --factory-startup --python web_prepare.py -- <tx|rx> [report|build] [render]

Inputs (made by cascadio from the Fusion STEP export, plus the printed-part STLs):
  _work/<dev>_raw.glb       whole assembly with colours (z up, metres, NOT converted: glTF y-up is assumed by the file)
  ../../print/<device>/*.stl  printed parts (mm, CAD frame)
Outputs:
  rlgl_<dev>.blend          the shaded scene (parts grouped, named, materials, grain normal map)
  rlgl_<dev>.glb            for three.js (PBR, no external requests, no compression extension)
  previews/<dev>_*.png      Cycles previews
"""
import bpy, bmesh, sys, os, math, json, collections
import numpy as np
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index('--') + 1:]
DEV = ARGS[0]
MODE = ARGS[1] if len(ARGS) > 1 else 'build'
RENDER = 'render' in ARGS
HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, '_work')
PRINT = os.path.normpath(os.path.join(HERE, '..', '..', 'print', 'transmitter' if DEV == 'tx' else 'receiver'))
OUT_BLEND = os.path.join(HERE, 'rlgl_%s.blend' % DEV)
OUT_GLB = os.path.join(HERE, 'rlgl_%s.glb' % DEV)
PREV = os.path.join(HERE, 'previews')
os.makedirs(PREV, exist_ok=True)

# ------------------------------------------------------------------ device configuration
CFG = {
    'tx': {
        'root': 'RLGL_NODE_TX',
        'groups': {'Antenna': 'rf', 'ESP32': 'board', 'Fasteners': 'fasteners', 'Lights': 'lights', 'Power': 'power', 'Printed': 'printed'},
        'stl': {'SLEEVE': ('sleeve', 'printed'), 'LID': ('lid', 'printed'), 'BASE': ('base', 'printed')},
        'names': {('lights', 'e7951d'): 'role_ring', ('lights', 'cd1e1e'): 'power_led', ('lights', 'b2b6be'): 'led_leads', ('lights', 'd6b88c'): 'led_resistor',
                  ('rf', 'c8a03c'): 'sma_connector', ('rf', '141416'): 'antenna', ('rf', 'e8e8e2'): 'pigtail',
                  ('fasteners', 'cdcfd4'): 'screws', ('fasteners', 'c8a03c'): 'inserts',
                  ('board', '447766'): 'board_pcb', ('board', '191919'): 'board_ic_black', ('board', 'f4e5a7'): 'board_gold', ('board', 'f6f6f3'): 'board_led_white',
                  ('board', 'f5f5f6'): 'board_usbc_shell', ('board', 'cad1ee'): 'board_wroom_shield', ('board', '393939'): 'board_wroom_body',
                  ('power', 'cdcfd4'): 'battery_steel', ('power', 'b2b6be'): 'battery_tabs', ('power', 'ebebe4'): 'battery_ring',
                  ('power', '1c1c1e'): 'wires_black', ('power', 'cd1e1e'): 'wires_red',
                  ('power', 'f5f5f6'): 'charger_usbc_shell', ('power', 'f4e5a7'): 'charger_usbc_contacts', ('power', '1a1a1a'): 'charger_usbc_plastic',
                  ('power', 'd2d1c7'): 'charger_smd_tin', ('power', '614537'): 'charger_smd_ceramic', ('power', '252424'): 'charger_ic'},
        'loose': {('power', '144696'): lambda o: 'battery_wrap' if o.dimensions.z > 0.04 else 'charger_pcb'},
        'dedupe': ['printed'],
        'cap': 2200,
        'caps': {'sleeve': 12000, 'lid': 5500, 'base': 5500, 'screws': 2000, 'inserts': 1500, 'sma_connector': 2500, 'antenna': 1700, 'board_pcb': 6500, 'board_gold': 2500, 'board_ic_black': 3000, 'board_wroom_shield': 3000},
    },
    'rx': {
        'root': 'RLGL_RX_TOWER',
        'groups': {'Batteries': 'batteries', 'Buzzer': 'buzzer', 'Charger': 'charger', 'Control': 'controls', 'Fasteners': 'fasteners', 'Feet': 'feet', 'LED board': 'ledboard',
                   'Light GREEN': 'light_green', 'Light RED': 'light_red', 'Printed': 'shell', 'RX board': 'board'},
        'stl': {'BODY': ('body', 'shell'), 'FRONT_PANEL': ('front_panel', 'shell'), 'REAR_COVER': ('rear_cover', 'shell'), 'PARTITION': ('partition', 'shell'),
                'HANDLE': ('handle', 'shell'), 'CELL_BAR': ('cell_bar', 'shell'), 'SLIDER_knob': ('slider_knob', 'controls'), 'PIPE_bezel': ('pipe_bezel', 'controls'),
                'ACCENT_INLAY': ('accent_inlay', 'shell'),
                'FOOT_FL': ('foot_fl', 'feet'), 'FOOT_FR': ('foot_fr', 'feet'), 'FOOT_RL': ('foot_rl', 'feet'), 'FOOT_RR': ('foot_rr', 'feet'),
                'LENS_red': ('lens_red', 'light_red'), 'REFLECTOR_red': ('reflector_red', 'light_red'), 'REFL_FLANGE_red': ('flange_red', 'light_red'), 'VISOR_red': ('visor_red', 'light_red'),
                'LENS_green': ('lens_green', 'light_green'), 'REFLECTOR_green': ('reflector_green', 'light_green'), 'REFL_FLANGE_green': ('flange_green', 'light_green'), 'VISOR_green': ('visor_green', 'light_green')},
        'names': {('fasteners', 'cbcbcb'): 'screws', ('wiring', '1c1c1e'): 'wire_black', ('wiring', 'cd1e1e'): 'wire_red', ('wiring', 'd4af37'): 'wire_gold',
                  ('wiring', '28b950'): 'wire_green', ('wiring', 'ebbe1e'): 'wire_yellow', ('wiring', '285ac8'): 'wire_blue', ('wiring', 'e8e8e2'): 'wire_white',
                  ('batteries', '262525'): 'battery_holders', ('batteries', 'dbbc7e'): 'battery_holder_contacts', ('board', '447766'): 'board_pcb', ('board', 'f4e5a7'): 'board_gold',
                  ('board', '191919'): 'board_ic_black', ('board', 'f6f6f3'): 'board_led_white', ('board', 'f5f5f6'): 'board_usbc_shell',
                  ('batteries', 'cdcfd4'): 'battery_steel', ('batteries', 'b2b6be'): 'battery_tabs', ('batteries', 'ebebe4'): 'battery_ring', ('batteries', '144696'): 'battery_wrap'},
        'loose': {},
        'dedupe': ['controls', 'feet', 'light_green', 'light_red', 'shell'],
        'cap': 2200,
        'caps': {'body': 18000, 'front_panel': 16000, 'rear_cover': 6000, 'handle': 4000, 'partition': 2500, 'cell_bar': 3000, 'lens_red': 3000, 'lens_green': 3000,
                 'reflector_red': 9000, 'reflector_green': 9000, 'flange_red': 3000, 'flange_green': 3000, 'visor_red': 3000, 'visor_green': 3000,
                 'screws': 6000, 'light_red_screws': 6000, 'light_green_screws': 6000, 'battery_steel': 4000, 'board_pcb': 6500, 'board_gold': 2500, 'board_ic_black': 3000},
    },
}
C = CFG[DEV]

# ------------------------------------------------------------------ helpers
def srgb_hex(c):
    f = lambda v: 12.92 * v if v <= 0.0031308 else 1.055 * (v ** (1 / 2.4)) - 0.055
    return '%02x%02x%02x' % tuple(int(round(f(v) * 255)) for v in c[:3])


def hex_lin(h):
    f = lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return [f(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4)] + [1.0]


def select_only(objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def mat_hex(o):
    m = o.material_slots[0].material if o.material_slots else None
    if not m:
        return '888888'
    b = m.node_tree.nodes.get('Principled BSDF') if m.node_tree else None
    return srgb_hex(b.inputs['Base Color'].default_value if b else m.diffuse_color)


def faces(o):
    return len(o.data.polygons)


def smooth_by_angle(o, deg=32.0):
    select_only([o])
    try:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except Exception:
        pass
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(deg))


def decimate(o, cap):
    n = faces(o)
    if n <= cap:
        return
    select_only([o])
    try:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except Exception:
        pass
    md = o.modifiers.new('dec', 'DECIMATE')
    md.decimate_type = 'COLLAPSE'
    md.ratio = max(0.02, cap / float(n))
    md.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=md.name)


def dedupe(o, bvh, tol_m=0.00015, share=0.85):
    """delete the loose pieces of o that lie on the printed (STL) parts: the STEP still carries an older copy of some of them"""
    import bmesh as _bm
    from mathutils import Vector as _V
    bm = _bm.new()
    bm.from_mesh(o.data)
    _bm.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    seen = set()
    kill = []
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        stack, comp, vs = [f0], [], {}
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            comp.append(f)
            for v in f.verts:
                vs[v.index] = v.co.copy()
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        pts = list(vs.values())
        step = max(1, len(pts) // 24)
        pts = pts[::step]
        near = 0
        for v in pts:
            h = bvh.find_nearest(v)
            if h and h[3] is not None and h[3] < tol_m:
                near += 1
        if pts and near / float(len(pts)) >= share:
            kill.extend(comp)
    removed = len(kill)
    if kill:
        _bm.ops.delete(bm, geom=kill, context='FACES')
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()
    return removed


def box_uv(o, tile_m):
    """box projection by dominant normal axis, tile_m metres per uv unit (for the grain normal map)"""
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [(1, 2), (0, 2), (0, 1)][ax]
        for l in f.loops:
            co = l.vert.co
            l[uvl].uv = (co[a] / tile_m, co[b] / tile_m)
    bm.to_mesh(me)
    bm.free()


# ------------------------------------------------------------------ textures (generated, tileable, 512 px)
def _noise(n, seed, cutoff_u, cutoff_v=None):
    """tileable noise, low-pass filtered with a (possibly anisotropic) gaussian; unit std"""
    rng = np.random.default_rng(seed)
    F = np.fft.fft2(rng.standard_normal((n, n)))
    fu = np.fft.fftfreq(n)[None, :]
    fv = np.fft.fftfreq(n)[:, None]
    cv = cutoff_v if cutoff_v is not None else cutoff_u
    F *= np.exp(-((fu / cutoff_u) ** 2 + (fv / cv) ** 2))
    h = np.real(np.fft.ifft2(F))
    return (h - h.mean()) / (h.std() + 1e-9)


def _save_image(name, rgba, fmt):
    """rgba: float array (n, n, 4) in 0..1, row 0 = bottom. Written to _work/tex, loaded back (so the packed bytes are the file bytes), packed."""
    n = rgba.shape[0]
    d = os.path.join(WORK, 'tex')
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, name + ('.jpg' if fmt == 'JPEG' else '.png'))
    im = bpy.data.images.new(name + '_gen', n, n, alpha=False, float_buffer=False)
    im.pixels.foreach_set(rgba.astype(np.float32).ravel())
    im.filepath_raw = path
    im.file_format = fmt
    bpy.context.scene.render.image_settings.quality = 92
    im.save()
    bpy.data.images.remove(im)
    im = bpy.data.images.load(path)
    im.name = name
    im.colorspace_settings.name = 'Non-Color'
    im.pack()
    return im


IMAGES = {}


def image(kind):
    if kind in IMAGES:
        return IMAGES[kind]
    n = 512
    one = np.ones((n, n))
    if kind == 'n_peel':                                  # fine "orange peel" of printed / moulded plastic
        h = 0.9 * _noise(n, 7, 0.07) + 0.1 * _noise(n, 8, 0.22)
        gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
        gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
        nx, ny, nz = -gx * 0.9, -gy * 0.9, one
        l = np.sqrt(nx * nx + ny * ny + nz * nz)
        rgba = np.stack([nx / l * 0.5 + 0.5, ny / l * 0.5 + 0.5, nz / l * 0.5 + 0.5, one], -1)
        fmt = 'PNG'
    else:
        # packed glTF metallic-roughness: R unused, G roughness, B metallic
        if kind == 'orm_plastic':
            g = 0.50 + 0.035 * _noise(n, 11, 0.04) + 0.008 * _noise(n, 12, 0.20)
            b = 0.0 * one
        elif kind == 'orm_rubber':
            g = 0.86 + 0.030 * _noise(n, 13, 0.05) + 0.010 * _noise(n, 14, 0.2)
            b = 0.0 * one
        elif kind == 'orm_anodized':                      # brushed along u: long in u, short in v
            g = 0.36 + 0.07 * _noise(n, 15, 0.012, 0.35) + 0.025 * _noise(n, 16, 0.05, 0.4)
            b = 1.0 * one
        else:
            raise KeyError(kind)
        g = np.clip(g, 0.02, 1.0)
        rgba = np.stack([one, g, b, one], -1)
        fmt = 'JPEG'
    IMAGES[kind] = _save_image(kind, rgba, fmt)
    return IMAGES[kind]


# ------------------------------------------------------------------ materials
MATS = {}


def _tex(nt, kind, noncolor=True):
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = image(kind)
    t.interpolation = 'Linear'
    t.extension = 'REPEAT'
    return t


def pbr(name, color, rough=0.5, metal=0.0, coat=0.0, coat_rough=0.12, emis=None, emis_k=0.0, sheen=0.0, ior=1.46, spec=0.5,
        trans=0.0, aniso=0.0, orm=None, peel=0.0):
    """glTF-exportable Principled material. orm: 'orm_plastic' | 'orm_rubber' | 'orm_anodized' (roughness/metal from a map, scalars ignored); peel: normal-map strength"""
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    rgb = hex_lin(color) if isinstance(color, str) else list(color) + [1.0]
    b.inputs['Base Color'].default_value = rgb
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['IOR'].default_value = ior
    for k, v in (('Coat Weight', coat), ('Coat Roughness', coat_rough), ('Sheen Weight', sheen), ('Specular IOR Level', spec),
                 ('Transmission Weight', trans), ('Anisotropic', aniso)):
        if k in b.inputs:
            b.inputs[k].default_value = v
    if emis is not None:
        b.inputs['Emission Color'].default_value = hex_lin(emis) if isinstance(emis, str) else list(emis) + [1.0]
        b.inputs['Emission Strength'].default_value = emis_k
    uv = False
    if orm:
        t = _tex(nt, orm)
        s = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(t.outputs['Color'], s.inputs['Color'])
        nt.links.new(s.outputs['Green'], b.inputs['Roughness'])
        nt.links.new(s.outputs['Blue'], b.inputs['Metallic'])
        uv = True
    if peel > 0:
        t = _tex(nt, 'n_peel')
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = peel
        nt.links.new(t.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
        uv = True
    m['uv'] = uv
    m.diffuse_color = rgb
    MATS[name] = m
    return m


GOLD = {'f4e5a7', 'd3af38', 'a58400', 'd4af37', 'c8a03c'}
STEELISH = {'cbcbcb', 'cdcfd4', 'b2b6be', 'c0c0c0', 'cccccc', 'a0a0a0', 'b2b2b2', 'c8cbd2', 'd3d6d3', '707070', '81888c', 'b0a998', 'aaaaaa', 'cdcfd4', 'd2d1c7'}


def material_for(part, group, hx):
    """PBR recipe by part / group / the colour the STEP carries (tuned for three.js with a room environment, see README)"""
    # ---- printed shell: satin graphite PETG, orange-peel grain, micro roughness variation, a thin clear coat for the broad highlight
    if part in ('sleeve', 'body', 'cell_bar', 'partition'):
        return pbr('M_graphite', '2a2b2f', orm='orm_plastic', peel=0.07, coat=0.12, coat_rough=0.28)
    if part in ('lid', 'base', 'front_panel', 'rear_cover'):
        return pbr('M_graphite_light', '38393d', orm='orm_plastic', peel=0.07, coat=0.12, coat_rough=0.28)
    # ---- lights
    if part == 'role_ring':                              # translucent amber diffuser over the WS2812: the page drives the emissive part
        return pbr('M_role_ring', 'e0861a', rough=0.22, coat=0.8, coat_rough=0.06, trans=0.35, ior=1.5, emis='ff8a10', emis_k=0.18)
    if part == 'power_led':
        return pbr('M_led_power', 'c81414', rough=0.10, coat=0.8, coat_rough=0.04, trans=0.5, ior=1.55, emis='ff1408', emis_k=1.3)
    if part == 'lens_red':
        return pbr('M_lens_red', 'd01c1c', rough=0.06, coat=0.5, coat_rough=0.03, trans=0.85, ior=1.5, emis='ff2010', emis_k=0.55)
    if part == 'lens_green':
        return pbr('M_lens_green', '1fb54a', rough=0.06, coat=0.5, coat_rough=0.03, trans=0.85, ior=1.5, emis='20ff60', emis_k=0.55)
    if part.startswith('reflector_'):                    # polished mirror cup
        return pbr('M_reflector', 'd8d8dc', rough=0.07, metal=1.0)
    if part.startswith('flange_'):
        return pbr('M_flange_white', 'f0f0f2', rough=0.45, coat=0.2, coat_rough=0.2, orm=None, peel=0.0)
    if part.startswith('visor_') or part == 'pipe_bezel':
        return pbr('M_black_plastic', '141416', orm='orm_plastic', peel=0.16, coat=0.18, coat_rough=0.2)
    # ---- metals and rubber
    if part == 'handle':                                 # black anodised aluminium, brushed along the rod
        return pbr('M_black_anodized', '26262a', orm='orm_anodized', aniso=0.65, spec=0.6)
    if part in ('led_leads', 'screws', 'inserts', 'sma_connector') or part.endswith('_screws'):
        return pbr('M_metal_' + (part if not part.endswith('_screws') else 'screws'), hx, rough=0.28, metal=1.0)
    if part == 'accent_inlay':
        return pbr('M_accent_amber', 'e7951d', rough=0.22, metal=1.0, coat=0.3, coat_rough=0.1)
    if part == 'slider_knob':
        return pbr('M_knob_orange', 'ff6a00', rough=0.30, coat=0.5, coat_rough=0.1)
    if part == 'antenna':                                # silicone antenna sleeve, satin black
        return pbr('M_rubber_antenna', '0e0e10', rough=0.45, coat=0.15, coat_rough=0.35, orm=None, peel=0.0)
    if part == 'pigtail':
        return pbr('M_cable_white', 'e8e8e2', rough=0.45, coat=0.15, coat_rough=0.3)
    if part.startswith('foot_'):
        return pbr('M_rubber_foot', '0f0f11', orm='orm_rubber', peel=0.30, sheen=0.5, ior=1.4, spec=0.3)
    # ---- generic by colour (board, modules, wiring)
    key = 'M_%s' % hx
    if hx in GOLD:                                       # ENIG pads, brass
        return pbr(key, hx, rough=0.26, metal=1.0)
    if group == 'wiring':                                # wire insulation: slightly glossy
        return pbr('M_wire_' + hx, hx, rough=0.38, coat=0.25, coat_rough=0.15)
    if hx in STEELISH:                                   # tinned / nickel / steel
        return pbr(key, hx, rough=0.34, metal=1.0)
    if hx in ('447766', '144696'):                       # solder mask / cell wrap: lacquered
        return pbr(key, hx, rough=0.38, coat=0.6, coat_rough=0.08)
    if hx in ('191919', '1a1a1a', '1c1c1e', '232326', '262525', '252424', '141416', '3d3a3a', '282626', '121213', '19191c'):   # epoxy mould / black plastic
        return pbr(key, hx, rough=0.42, coat=0.2, coat_rough=0.2)
    if hx in ('f6f6f3', 'ffffff', 'f5f5f6', 'e8e8e2', 'fbfaf5', 'fdfcf3'):                                                        # silkscreen / white plastic
        return pbr(key, hx, rough=0.5)
    return pbr(key, hx, rough=0.48, coat=0.1, coat_rough=0.3)


# ------------------------------------------------------------------ build
def clean_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0


def import_glb():
    bpy.ops.import_scene.gltf(filepath=os.path.join(WORK, '%s_raw.glb' % DEV))
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    root_names = {o.name for o in bpy.data.objects if o.parent is None}
    R = Matrix.Rotation(math.radians(-90.0), 4, 'X')          # undo the y-up assumption of the raw file: CAD z up again
    out = []
    for o in meshes:
        p = o
        top = o.name
        while p.parent is not None and p.parent.name not in root_names:
            p = p.parent
        grp_name = p.name
        M = R @ o.matrix_world
        o.data = o.data.copy()
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
        o.data.transform(M)
        o['grp'] = grp_name
        out.append(o)
    for o in list(bpy.data.objects):
        if o.type != 'MESH':
            bpy.data.objects.remove(o)
    return out


def group_key(grp_name):
    for k, v in C['groups'].items():
        if grp_name.startswith('G ' + k):
            return v
    return 'wiring'


def split_materials(objs):
    res = []
    for o in objs:
        if len(o.material_slots) > 1:
            select_only([o])
            before = set(bpy.data.objects)
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.mesh.separate(type='MATERIAL')
            bpy.ops.object.mode_set(mode='OBJECT')
            new = [x for x in bpy.data.objects if x not in before]
            for x in new:
                x['grp'] = o['grp']
            res.extend([o] + new)
        else:
            res.append(o)
    return res


def run_build():
    clean_scene()
    raw = import_glb()
    print('B raw meshes', len(raw), 'faces', sum(faces(o) for o in raw))
    parts = split_materials(raw)
    print('B after material split', len(parts))
    buckets = collections.defaultdict(list)
    dropped = collections.Counter()
    for o in parts:
        if not o.data.polygons:
            bpy.data.objects.remove(o)
            continue
        g = group_key(o['grp'])
        if g is None:
            dropped[o['grp'][:30]] += faces(o)
            bpy.data.objects.remove(o)
            continue
        hx = mat_hex(o)
        name = C['names'].get((g, hx)) or ('%s_%s' % (g, hx))
        buckets[(g, name, hx)].append(o)
    print('B dropped (printed duplicates)', dict(dropped))
    final = []
    for (g, name, hx), lst in buckets.items():
        select_only(lst)
        if len(lst) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        o.name = name
        o.data.name = name
        o['grp2'] = g
        o['hex'] = hx
        sp = C.get('loose', {}).get((g, hx))
        if sp:
            select_only([o])
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.mesh.separate(type='LOOSE')
            bpy.ops.object.mode_set(mode='OBJECT')
            pieces = [x for x in bpy.data.objects if x.type == 'MESH' and x.get('grp2') == g and x.get('hex') == hx or x is o]
            pieces = [x for x in bpy.data.objects if x.type == 'MESH' and x.name.startswith(o.name.split('.')[0]) and x not in final]
            groups = collections.defaultdict(list)
            for x in pieces:
                groups[sp(x)].append(x)
            for nm, lst in groups.items():
                select_only(lst)
                if len(lst) > 1:
                    bpy.ops.object.join()
                z = bpy.context.view_layer.objects.active
                z.name = nm
                z.data.name = nm
                z['grp2'] = g
                z['hex'] = hx
                final.append(z)
            continue
        final.append(o)
    # printed parts from the STL set
    for fn, (part, pgroup) in C['stl'].items():
        before = set(bpy.data.objects)
        bpy.ops.wm.stl_import(filepath=os.path.join(PRINT, fn + '.stl'))
        o = [x for x in bpy.data.objects if x not in before][0]
        o.data.transform(Matrix.Scale(0.001, 4))
        o.name = part
        o.data.name = part
        o['grp2'] = pgroup
        o['hex'] = ''
        final.append(o)
    bpy.context.view_layer.update()
    if C.get('dedupe'):
        from mathutils.bvhtree import BVHTree
        stl_objs = [x for x in final if x['hex'] == '' and x['grp2'] not in ('wiring',)]
        bmx = bmesh.new()
        for x in stl_objs:
            bmx.from_mesh(x.data)
        bmesh.ops.triangulate(bmx, faces=bmx.faces[:])
        bvh = BVHTree.FromBMesh(bmx)
        bmx.free()
        for x in list(final):
            if x['hex'] != '' and x['grp2'] in C['dedupe']:
                n = dedupe(x, bvh)
                if n:
                    print('B dedupe %s: removed %d faces that duplicate a printed part' % (x.name, n))
                if not x.data.polygons:
                    final.remove(x)
                    bpy.data.objects.remove(x)
                elif x['grp2'] != 'controls':
                    x.name = x.data.name = ('%s_screws' % x['grp2']) if x['hex'] in STEELISH else ('%s_hardware_%s' % (x['grp2'], x['hex']))
                    print('B kept from a printed-part group: %s faces %d dims(mm) %.1f %.1f %.1f' % (x.name, faces(x), x.dimensions.x * 1000, x.dimensions.y * 1000, x.dimensions.z * 1000))
    # report
    for o in sorted(final, key=lambda x: -faces(x)):
        d = o.dimensions
        print('B part %-26s grp %-9s hex %s faces %6d  dims(mm) %.1f %.1f %.1f' % (o.name, o['grp2'], o['hex'], faces(o), d.x * 1000, d.y * 1000, d.z * 1000))
    if MODE == 'report':
        return
    # decimate + shade + material
    for o in final:
        decimate(o, C.get('caps', {}).get(o.name, C['cap']))
        smooth_by_angle(o)
        mat = material_for(o.name, o['grp2'], o['hex'])
        o.data.materials.clear()
        o.data.materials.append(mat)
        if mat.get('uv'):
            box_uv(o, 0.014)
    # hierarchy
    root = bpy.data.objects.new(C['root'], None)
    bpy.context.scene.collection.objects.link(root)
    emp = {}
    for o in final:
        g = o['grp2']
        if g not in emp:
            e = bpy.data.objects.new(g, None)
            bpy.context.scene.collection.objects.link(e)
            e.parent = root
            emp[g] = e
        o.parent = emp[g]
    zmin = min((Vector(o.matrix_world @ Vector(c)).z for o in final for c in o.bound_box))
    root.location.z = -zmin
    print('B total faces', sum(faces(o) for o in final), 'zmin(mm)', round(zmin * 1000, 2))
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    export_glb()


def export_glb():
    bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_format='GLB', export_apply=True, export_yup=True, export_image_format='AUTO',
                              export_texcoords=True, export_normals=True, export_materials='EXPORT', export_cameras=False, export_lights=False)
    print('B glb', OUT_GLB, os.path.getsize(OUT_GLB) // 1024, 'KB')


run_build()
