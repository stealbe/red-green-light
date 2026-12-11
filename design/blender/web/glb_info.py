"""Print what a .glb contains (no dependencies): python glb_info.py rlgl_tx.glb"""
import json, struct, sys, collections

for path in sys.argv[1:]:
    b = open(path, 'rb').read()
    magic, ver, length = struct.unpack('<4sII', b[:12])
    assert magic == b'glTF' and ver == 2 and length == len(b), (magic, ver, length, len(b))
    clen, ctype = struct.unpack('<II', b[12:20])
    j = json.loads(b[20:20 + clen])
    tris = 0
    for m in j.get('meshes', []):
        for p in m['primitives']:
            if 'indices' in p:
                tris += j['accessors'][p['indices']]['count'] // 3
    exts = j.get('extensionsUsed', [])
    print(path.split('\\')[-1], '%.1f MB' % (len(b) / 1048576.0), 'nodes', len(j['nodes']), 'meshes', len(j['meshes']), 'materials', len(j.get('materials', [])),
          'textures', len(j.get('textures', [])), 'images', len(j.get('images', [])), 'triangles', tris)
    print('  extensionsUsed:', exts, ' scenes:', len(j['scenes']), ' up-axis check: node count', len(j['nodes']))
    mats = j.get('materials', [])
    print('  materials:', ', '.join(m['name'] for m in mats if m['name'].startswith('M_') and not m['name'].startswith(('M_wire', 'M_metal_', 'M_0', 'M_1', 'M_2', 'M_3', 'M_4', 'M_5', 'M_6', 'M_7', 'M_8', 'M_9', 'M_a', 'M_b', 'M_c', 'M_d', 'M_e', 'M_f')))[:900])
    # hierarchy: group nodes
    roots = j['scenes'][0]['nodes']
    for r in roots:
        n = j['nodes'][r]
        print('  root', n['name'], 'children', len(n.get('children', [])))
        for c in n.get('children', []):
            cn = j['nodes'][c]
            print('    ', cn['name'], '->', [j['nodes'][k]['name'] for k in cn.get('children', [])][:14])
