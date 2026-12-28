"""Incremental interface regeneration test, separate disposable workspaces only."""
from pathlib import Path
from subprocess import run
import os,sys,hashlib,shutil
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    base,variant,out=[Path(v).resolve() for v in sys.argv[1:4]]
    if out.exists() or out.is_relative_to(base) or out.is_relative_to(variant):raise ValueError('use a separate new test folder')
    out.mkdir(parents=True)
    cmd=['colcon','build','--packages-up-to','s10_sdk_deploy','--parallel-workers','8','--event-handlers','console_direct+','--cmake-args','-DBUILD_PLATFORM=x86','-DCMAKE_EXPORT_COMPILE_COMMANDS=ON']
    env=dict(os.environ,CMAKE_BUILD_PARALLEL_LEVEL='8',MAKEFLAGS='-j8',CCACHE_DISABLE='1',PYTHONDONTWRITEBYTECODE='1')
    for label,tree in [('ref',base),('opt',variant)]:
        where=out/label
        for d in ('drdds','S10_sdk_deploy','s10_compile_core'):
            if (tree/'src'/d).exists():shutil.copytree(tree/'src'/d,where/'src'/d,symlinks=True)
        def build(suffix):
            f=where/(suffix+'.log')
            with f.open('wb')as stream:
                r=run(cmd,cwd=where,env=env,stdout=stream,stderr=-2)
            if r.returncode!=0:raise RuntimeError(f.read_text(errors='replace')[-1000:])
        build('before')
        msg=where/'src/drdds/msg/Steer.msg'
        if msg.is_symlink() or not msg.resolve().is_relative_to(where):raise ValueError('not a fixture')
        header=where/'build/drdds/rosidl_generator_cpp/drdds/msg/detail/steer__struct.hpp'
        private=where/'build/s10_compile_core/private_cpp/drdds/msg/detail/steer__struct.hpp'
        before=sha(header)
        if label=='opt' and before!=sha(private):raise ValueError('initial private header mismatch')
        # A harmless compile-only constant in a private copy. No controller is started.
        with msg.open('a',encoding='utf8')as h:h.write('\nuint8 SDK_BUILD_SANITY=73\n')
        build('after')
        if sha(header)==before or b'SDK_BUILD_SANITY' not in header.read_bytes():raise RuntimeError('stale public interface')
        if label=='opt' and sha(private)!=sha(header):raise RuntimeError('stale internal header')
        print('PASS changed Steer.msg',label,before,sha(header),flush=True)
    run([sys.executable,'-B',str(Path(__file__).with_name('generated_check.py')),str(out/'ref'),str(out/'opt')],check=True)
    print('PASS stock and candidate regenerated the complete matching interface set')
if __name__=='__main__':main()
