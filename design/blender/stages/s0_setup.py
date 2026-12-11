import sys, importlib, os
sys.path.insert(0, r'E:\Kolledge\red-green-light\design\blender')
import bpy
import rlgl_lib as L
importlib.reload(L)

# 1. backup of the v1 scene (copy, the open file is untouched)
bak = os.path.join(L.ROOT, 'renders', 'RLGL_Tower_v1.blend')
if not os.path.exists(bak):
    bpy.ops.wm.save_as_mainfile(filepath=bak, copy=True)
print('BACKUP', os.path.exists(bak), os.path.getsize(bak) if os.path.exists(bak) else 0)

# 2. clean scene
L.clear_scene()
for me in list(bpy.data.meshes):
    bpy.data.meshes.remove(me)
sc = bpy.context.scene
sc.unit_settings.system = 'METRIC'
sc.unit_settings.scale_length = 0.001
sc.unit_settings.length_unit = 'MILLIMETERS'
print('OBJECTS after clear', len(sc.objects))

# 3. materials (BlenderKit metals are appended from the local cache)
M = L.materials()
print('MATERIALS', sorted(M.keys()))
print('KIT', M['steel'].name, M['steel2'].name)
