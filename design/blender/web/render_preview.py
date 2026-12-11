"""Cycles previews of a shaded device scene.
  blender -b rlgl_tx.blend --python render_preview.py -- <tx|rx> [samples]
"""
import bpy, sys, os, math
from mathutils import Vector

DEV = sys.argv[sys.argv.index('--') + 1]
SAMPLES = int(sys.argv[sys.argv.index('--') + 2]) if len(sys.argv) > sys.argv.index('--') + 2 else 64
HERE = os.path.dirname(bpy.data.filepath)
PREV = os.path.join(HERE, 'previews')
os.makedirs(PREV, exist_ok=True)
sc = bpy.context.scene

# ---- world: soft studio gradient
w = bpy.data.worlds.new('studio')
sc.world = w
w.use_nodes = True
nt = w.node_tree
nt.nodes.clear()
tc = nt.nodes.new('ShaderNodeTexCoord')
sep = nt.nodes.new('ShaderNodeSeparateXYZ')
ramp = nt.nodes.new('ShaderNodeValToRGB')
bg = nt.nodes.new('ShaderNodeBackground')
out = nt.nodes.new('ShaderNodeOutputWorld')
nt.links.new(tc.outputs['Generated'], sep.inputs[0])
nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
ramp.color_ramp.elements[0].color = (0.020, 0.022, 0.028, 1)
ramp.color_ramp.elements[1].color = (0.20, 0.22, 0.26, 1)
nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
bg.inputs['Strength'].default_value = 1.0
nt.links.new(bg.outputs['Background'], out.inputs['Surface'])

# ---- floor (shadow catcher look: dark glossy plane)
bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0, 0, 0))
fl = bpy.context.active_object
fl.name = 'PREVIEW_FLOOR'
fm = bpy.data.materials.new('floor')
fm.use_nodes = True
b = fm.node_tree.nodes['Principled BSDF']
b.inputs['Base Color'].default_value = (0.015, 0.016, 0.02, 1)
b.inputs['Roughness'].default_value = 0.75
fl.data.materials.append(fm)


def area(name, loc, target, size, energy, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, 'AREA')
    d.energy = energy
    d.size = size
    d.color = color
    o = bpy.data.objects.new(name, d)
    sc.collection.objects.link(o)
    o.location = loc
    v = Vector(target) - Vector(loc)
    o.rotation_euler = v.to_track_quat('-Z', 'Y').to_euler()
    return o


# bounding box
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.name != 'PREVIEW_FLOOR']
zs = [(o.matrix_world @ Vector(c)) for o in meshes for c in o.bound_box]
mn = Vector((min(v.x for v in zs), min(v.y for v in zs), min(v.z for v in zs)))
mx = Vector((max(v.x for v in zs), max(v.y for v in zs), max(v.z for v in zs)))
cen = (mn + mx) / 2
H = mx.z - mn.z
print('P bbox mm', [round(v * 1000) for v in mn], [round(v * 1000) for v in mx])
fl.scale = (3.0, 3.0, 1)

KD = {'tx': 0.45, 'rx': 0.42}[DEV]
FOC = Vector((cen.x, cen.y, {'tx': 0.07, 'rx': cen.z}[DEV]))       # what the lights and the cameras look at
kp = (FOC.x + KD, FOC.y - KD, FOC.z + KD * 0.8)
area('key', kp, FOC, KD, 60 * (Vector(kp) - FOC).length ** 2)
rp = (FOC.x - KD * 0.9, FOC.y + KD * 0.8, FOC.z + KD * 0.9)
area('rim', rp, FOC, KD * 0.8, 45 * (Vector(rp) - FOC).length ** 2, (0.8, 0.9, 1.0))
fp = (FOC.x - KD, FOC.y - KD * 0.9, FOC.z)
area('fill', fp, FOC, KD, 10 * (Vector(fp) - FOC).length ** 2, (1.0, 0.95, 0.9))

cam_d = bpy.data.cameras.new('cam')
cam = bpy.data.objects.new('cam', cam_d)
sc.collection.objects.link(cam)
sc.camera = cam
cam_d.lens = 70
sc.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    sc.cycles.device = 'GPU'
except Exception as e:
    print('P gpu fail', e)
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.render.resolution_x = 1100
sc.render.resolution_y = 1500
sc.view_settings.view_transform = 'Khronos PBR Neutral'
sc.view_settings.exposure = -1.0


def shot(name, eye, target, lens=70):
    cam_d.lens = lens
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(PREV, '%s_%s.png' % (DEV, name))
    bpy.ops.render.render(write_still=True)
    print('P rendered', sc.render.filepath)


def vis(names, on):
    for o in bpy.data.objects:
        if o.name in names:
            o.hide_render = not on
            o.hide_viewport = not on


SHELL = {'tx': ['sleeve', 'lid', 'base'], 'rx': ['body', 'front_panel', 'rear_cover']}[DEV]
D = {'tx': 0.62, 'rx': 0.46}[DEV]
Fz = FOC.z
shot('hero', (FOC.x + D * 0.55, FOC.y - D * 0.8, Fz + D * 0.16), FOC, 60)
shot('back', (FOC.x - D * 0.55, FOC.y + D * 0.8, Fz + D * 0.16), FOC, 60)
if DEV == 'tx':
    shot('detail_front', (0.075, -0.20, 0.060), (0.0, -0.016, 0.040), 85)
vis(SHELL, False)
shot('inside', (FOC.x + D * 0.45, FOC.y - D * 0.85, Fz + D * 0.1), (FOC.x, FOC.y, Fz - 0.02 if DEV == 'tx' else Fz), 60)
vis(SHELL, True)
