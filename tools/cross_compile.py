"""Supplemental AArch64 build validation from an existing clean Jazzy build.

Reuse the exact CMake-generated, architecture-independent source files. Compile
every translation unit with the ARM64 cross toolchain, target ROS headers and
the vendor's ARM ONNX Runtime. This verifies cross ABI compilation and linking
only. No CPU time here is a native device benchmark.
"""
from pathlib import Path
from subprocess import run
import os,sys,shlex,json,re,hashlib,concurrent.futures
src=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
out.mkdir(parents=True,exist_ok=False)
arm='/work/arm-linux'
ros=arm+'/opt/ros/jazzy';sysroot='/work/cross'
names={'/usr/bin/c++':'g++-13','/usr/bin/cc':'gcc-13','/usr/bin/ar':'ar','/usr/bin/ranlib':'ranlib'}
packages=['drdds','s10_compile_core','s10_sdk_deploy']
def convert(s):
    if s.startswith('-llttng-'):return arm+'/usr/lib/aarch64-linux-gnu/lib'+s[2:]+'.so'
    if s.endswith('/libs10_gamepad_io.a'):return str(out/'s10_compile_core/input/libs10_gamepad_io.a')
    if s.startswith('-Wl,-rpath,'):
        return '-Wl,-rpath,$ORIGIN/../lib:/opt/ros/jazzy/lib'
    for a,b in [
       ('/usr/lib/x86_64-linux-gnu',arm+'/usr/lib/aarch64-linux-gnu'),
       ('/usr/include/x86_64-linux-gnu',arm+'/usr/include/aarch64-linux-gnu'),
       ('/usr/include/python3.12',arm+'/usr/include/python3.12'),
       ('/usr/lib/python3/dist-packages/numpy',arm+'/usr/lib/python3/dist-packages/numpy'),
       ('/opt/ros/jazzy',ros),('onnxruntime//x86/','onnxruntime/arm/'),('onnxruntime/x86/','onnxruntime/arm/'),
       ('cpython-312-x86_64-linux-gnu','cpython-312-aarch64-linux-gnu')]:
        s=s.replace(a,b)
    for pkg in packages:
        s=s.replace(str(src/'install'/pkg/'lib')+'/',str(out/pkg)+'/')
    if s.endswith('/run_policy/policy_gains.cpp') and src.name=='case':
        s=str(src.parents[1]/('input-'+src.parent.name)/'src/S10_sdk_deploy/run_policy/policy_gains.cpp')
    return s
def invoke(args,wd,link=False):
    command=['aarch64-linux-gnu-'+names[args[0]]]
    if args[0] in ('/usr/bin/c++','/usr/bin/cc'):
        command+=['--sysroot='+sysroot,'-idirafter',arm+'/usr/include','-idirafter',arm+'/usr/include/aarch64-linux-gnu']
        if link:command+=['-Wl,-rpath-link,'+':'.join((ros+'/lib',arm+'/usr/lib/aarch64-linux-gnu',str(out/'drdds')))]
    command+=[convert(a) for a in args[1:]]
    if '-o' in command:
        target=(wd/command[command.index('-o')+1]).resolve()
        if not target.is_relative_to(out):raise ValueError('unexpected link destination')
        target.parent.mkdir(parents=True,exist_ok=True)
    p=run(command,cwd=wd,capture_output=True,text=True)
    if p.returncode:
        print('Failure',args[0],args[-1],p.returncode,flush=True)
        print('\n'.join([l for l in p.stderr.splitlines() if 'error:' in l or 'cannot' in l or 'undefined' in l][:6]),p.stderr[-450:],flush=True)
        raise RuntimeError('ARM compilation or link failed')
    return command
def compile_one(rec):
    pkg,t=rec
    wd=out/pkg/Path(t['directory']).relative_to(src/'build'/pkg)
    args=shlex.split(t['command'])
    obj=Path(convert(args[args.index('-o')+1]))
    if obj.is_absolute()or '..' in obj.parts:raise ValueError(obj)
    (wd/obj).parent.mkdir(exist_ok=True,parents=True)
    return invoke(args,wd)
commands=[]
all_compile=[]
for pkg in packages:
    (out/pkg).mkdir()
    root=src/'build'/pkg
    entries=json.loads((root/'compile_commands.json').read_text())
    all_compile.extend((pkg,m)for m in entries)
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    for cmd in pool.map(compile_one,all_compile):commands.append(cmd)
print('Compiled AArch64 translation units',len(commands),flush=True)
for pkg in packages:
    root=src/'build'/pkg
    pending=sorted(root.rglob('link.txt'))
    while pending:
        success=False
        for f in list(pending):
            rel=f.parent.parent.parent.relative_to(root)
            wd=out/pkg/rel
            lines=[shlex.split(line)for line in f.read_text().splitlines() if line.strip()]
            if any(not (wd/convert(x)).exists() for cmd in lines for x in cmd if not x.startswith('-')and x.endswith('.so')and '-o' in cmd and x!=cmd[cmd.index('-o')+1]):
                continue
            for cmd in lines:commands.append(invoke(cmd,wd,True))
            print('Linked',pkg,f.parent.name,flush=True)
            pending.remove(f);success=True
        if not success:
            for f in pending[:3]:
                for line in f.read_text().splitlines()[:1]:
                    args=shlex.split(line)
                    print('unresolved',f.parent.name,[convert(a)for a in args if a.endswith('.so') and not a.startswith('-')and not (out/pkg/convert(a)).exists()][:7])
            raise RuntimeError('incomplete link inputs')
(out/'compile-log.json').write_text(json.dumps(commands,indent=1))
for binary in [*sorted((out/'drdds').rglob('*.so')),out/'s10_sdk_deploy/rl_deploy']:
    h=run(['aarch64-linux-gnu-readelf','-h',binary],capture_output=True,text=True,check=True).stdout
    if 'AArch64'not in h:raise ValueError(binary)
print('PASS AArch64 ELF for rl_deploy and',len(list((out/'drdds').rglob('*.so'))),'shared objects')
