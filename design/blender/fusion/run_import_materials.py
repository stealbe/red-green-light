import adsk.core
def run(_context: str):
    for f in ('build_fusion7.py', 'materials.py'):
        ns = {}
        exec(open(r'E:\Kolledge\red-green-light\design\blender\fusion' + '\\' + f, encoding='utf-8').read(), ns)
        ns['run']('')
