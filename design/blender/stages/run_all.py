"""Run the build stages in one Blender process and save the scene.
blender -b --factory-startup --python run_all.py -- s0_setup s1_boards s2_body s3_front ...
(Same code that ran through the Blender MCP socket: stages only need bpy.)"""
import sys, os, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
names = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
t0 = time.time()
for n in names:
    path = os.path.join(HERE, n + '.py')
    print('=== STAGE', n, flush=True)
    code = open(path, encoding='utf-8').read()
    try:
        exec(compile(code, path, 'exec'), {'__name__': '__stage__', 'bpy': __import__('bpy')})
    except Exception:
        traceback.print_exc()
        print('STAGE FAILED', n, flush=True)
        break
    print('--- %s done at %.0fs' % (n, time.time() - t0), flush=True)
import bpy
out = os.path.join(os.path.dirname(HERE), 'RLGL_Tower.blend')
bpy.ops.wm.save_as_mainfile(filepath=out)
print('SAVED', out, os.path.getsize(out))
