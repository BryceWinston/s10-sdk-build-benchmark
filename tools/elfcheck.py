"""Inspect direct dependencies, resolved runtime closure and public C symbols.
Run only inside an isolated ROS image with trusted locally built SDK inputs.
"""
from pathlib import Path
import re,sys,subprocess,json
def read(p):
    binary=p/'install/s10_sdk_deploy/lib/s10_sdk_deploy/rl_deploy'
    dyn=subprocess.check_output(['readelf','-d',binary],text=True)
    needed=set(re.findall(r'Shared library: \[(.*?)\]',dyn))
    if not needed:raise RuntimeError('ELF dependency list missing')
    exports=set()
    for lib in (p/'install/drdds/lib').glob('libdrdds*.so'):
        raw=subprocess.check_output(['nm','-D','--defined-only',lib],text=True)
        for line in raw.splitlines():
            name=line.split()[-1]
            if name.startswith('drdds__') or name.startswith('rosidl_')and 'drdds' in name:
                exports.add((lib.name,name))
    if not exports:raise RuntimeError('no generated public C entrypoints')
    # Direct edges can move into a shared library when templates are consolidated.
    # Preserve both lists and compare the actually resolved dependency closure too.
    expanded=subprocess.check_output(['bash','-ec',
        'source "$1/install/setup.bash"; ldd "$1/install/s10_sdk_deploy/lib/s10_sdk_deploy/rl_deploy"',
        'inspect',str(p.resolve())],text=True)
    if 'not found' in expanded:raise RuntimeError('unresolved shared library')
    resolved={line.split()[0]for line in expanded.splitlines()if line.strip()}
    return needed,exports,resolved
a,b=(read(Path(p))for p in sys.argv[1:3])
print('Runtime libraries of stock executable',sorted(a[0]))
print('Runtime libraries of optimized executable',sorted(b[0]))
print('Generated C entrypoints',len(a[1]),len(b[1]))
print('Removed',len(a[1]-b[1]),'added',len(b[1]-a[1]))
print('Direct references only in stock',sorted(a[0]-b[0]))
print('Direct references only in candidate',sorted(b[0]-a[0]))
print('Resolved shared libraries',len(a[2]),len(b[2]))
print('Missing',sorted(a[2]-b[2]),'added',sorted(b[2]-a[2]))
if a[2]!=b[2] or a[1]!=b[1]:raise ValueError('different resolved library set or changed public C symbols')
print('PASS resolved dependency names and generated drdds C entrypoints')
