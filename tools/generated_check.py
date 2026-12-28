"""Compare the generated interface set and content between two clean workspaces.
Generated interface files are compared before considering any install artifacts.
This script does not access a network, ROS master, robot or device.
"""
from pathlib import Path
import json,sys,hashlib,os
src,alt=[Path(p).resolve() for p in sys.argv[1:3]]
exts={'.py','.c','.cpp','.h','.hpp','.idl','.rs','.msg','.srv'}
def files(p):
    d=p/'build'/'drdds'
    return {x.relative_to(d).as_posix():x for x in d.rglob('*') if x.is_file() and x.suffix in exts and x.relative_to(d).parts[0].startswith('rosidl_')}
def src_key(path):return hashlib.sha256(path.read_bytes()).hexdigest()
a,b=files(src),files(alt)
if not a or not b:raise RuntimeError('missing rosidl outputs')
print('Reference files',len(a),'variant',len(b))
missing=sorted(a.keys()-b.keys());extra=sorted(b.keys()-a.keys())
changed=[x for x in sorted(a.keys()&b.keys()) if src_key(a[x])!=src_key(b[x])]
print('Absent',len(missing),'added',len(extra),'changed',len(changed))
for key in missing[:3]+extra[:3]+changed[:9]:print('difference',key)
def packages(p):
    d=p/'install'/'drdds'
    return {x.relative_to(d).as_posix()for x in d.rglob('*')if x.is_file()and not (x.name.endswith('.pyc')or x.name=='local_setup.sh')}
m=packages(src);n=packages(alt)
if not m or not n:raise RuntimeError('missing drdds install')
print('Installed file list',len(m),len(n),'missing',len(m-n),'extra',len(n-m))
print('Shared libraries',sum('.so'in f for f in m),sum('.so'in f for f in n))
shadow=alt/'build/s10_compile_core/private_cpp/'
changed_headers=[]
if not shadow.is_dir() or not list(shadow.rglob('*.hpp')):raise RuntimeError('missing private headers')
if shadow.is_dir():
 for f in shadow.rglob('*.hpp'):
    name='rosidl_generator_cpp/'+f.relative_to(shadow).as_posix()
    if name not in b or f.read_bytes()!=b[name].read_bytes():changed_headers.append(name)
 print('SDK headers',len(list(shadow.rglob('*.hpp'))),'different',len(changed_headers))
 for f in changed_headers[:3]:print('Header difference',f)
if missing or extra or m!=n or changed_headers:sys.exit(3)
if changed:sys.exit(4)
print('PASS identical generator outputs and installed paths')
