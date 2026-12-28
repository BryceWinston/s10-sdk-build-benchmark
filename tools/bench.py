"""Measure the same full and gain-only rebuilds for self-contained SDK source trees.
Runs in a throwaway build directory. Refuses to edit a source checkout directly.
"""
from __future__ import annotations
import os,sys,time,json,hashlib,shutil,difflib,resource,subprocess,argparse,platform,datetime,shlex
from pathlib import Path
def report_objects(root):
    return {p.relative_to(root).as_posix():(p.stat().st_mtime_ns,p.stat().st_size)
            for p in root.glob('build/**/*.o') if p.is_file()}
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def build(where,cmd,mode,report,env):
    before=report_objects(where)
    filename=report/(mode+'.log')
    with filename.open('wb')as out:
        r0=resource.getrusage(resource.RUSAGE_CHILDREN)
        start=time.monotonic_ns()
        proc=subprocess.run(cmd,cwd=where,stdout=out,stderr=subprocess.STDOUT,env=env)
        elapsed=(time.monotonic_ns()-start)/1.e9
        r1=resource.getrusage(resource.RUSAGE_CHILDREN)
    info=dict(exit=proc.returncode,wall_sec=elapsed,user_sec=r1.ru_utime-r0.ru_utime,sys_sec=r1.ru_stime-r0.ru_stime,
              process_rss_highwater_kib=r1.ru_maxrss)
    if proc.returncode:
        print(filename.read_text(errors='replace')[-1600:])
        raise RuntimeError('build failed '+mode)
    after=report_objects(where)
    changed=sorted(z for z,v in after.items() if before.get(z)!=v)
    info.update(new_or_updated_objects=changed,total_objects=len(after))
    binary=where/'install/s10_sdk_deploy/lib/s10_sdk_deploy/rl_deploy'
    if not binary.is_file() or not os.access(binary,os.X_OK):raise RuntimeError("No installed program")
    info['deployed_binary']=sha(binary)
    info['deployed_libraries']={p.relative_to(where).as_posix():sha(p)for p in (where/'install/s10_sdk_deploy').glob('**/*.so')if p.is_file()}
    print(mode,'wall',round(elapsed,3),'user',round(info['user_sec'],2),'updated',len(changed),'peak',r1.ru_maxrss,flush=True)
    (report/(mode+'.json')).write_text(json.dumps(info,indent=2))
    return info
def measure(template,root,jobs,arch,change='gains'):
    template,root=Path(template).resolve(),Path(root).resolve()
    if root.exists():raise FileExistsError('Use a new benchmark directory')
    if not (template/'src/drdds/CMakeLists.txt').is_file() or not (template/'src/S10_sdk_deploy/CMakeLists.txt').is_file():
        raise ValueError('Missing source files')
    if root.is_relative_to(template):raise ValueError('Create a sibling directory, outside the input')
    root.mkdir(parents=True)
    where=root/'case';report=root/'report';report.mkdir()
    def stage_file(a,b):
        if 'third_party' in Path(a).parts or Path(a).suffix=='.onnx':
            try:
                os.link(a,b)
                return b
            except OSError:pass
        return shutil.copy2(a,b)
    for child in sorted((template/'src').iterdir()):
        if child.is_dir() and (child/'package.xml').is_file():
            shutil.copytree(child,where/'src'/child.name,symlinks=True,copy_function=stage_file)
    command=['colcon','build','--packages-up-to','s10_sdk_deploy','--parallel-workers',str(jobs),
         '--event-handlers','console_direct+','--cmake-args','-DBUILD_PLATFORM='+arch,'-DCMAKE_EXPORT_COMPILE_COMMANDS=ON']
    env=dict(os.environ,CCACHE_DISABLE='1',CMAKE_BUILD_PARALLEL_LEVEL=str(jobs),MAKEFLAGS='-j'+str(jobs),
             OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
    meta=dict(project='DeepRoboticsLab/sdk_deploy',command=shlex.join(command),
        environment={k:env.get(k)for k in ['ROS_DISTRO','CMAKE_BUILD_PARALLEL_LEVEL','MAKEFLAGS','CCACHE_DISABLE','LANG']},
        os=platform.platform(),machine=platform.machine(),cores=sorted(os.sched_getaffinity(0)),
        cxx=subprocess.check_output(['g++','--version'],text=True).splitlines()[0],
        cmake=subprocess.check_output(['cmake','--version'],text=True).splitlines()[0],
        labels='untouched clean workspace, then one equivalent source change; external dependencies provided by the same ROS installation')
    def clean(s):
        if s.is_symlink():raise RuntimeError('only edit normal files in the disposable copy')
        return s.read_text(encoding='utf8')
    sd=where/'src/S10_sdk_deploy'
    source=sd/'run_policy/s10_policy_runner.hpp'
    alt=sd/'run_policy/policy_gains.cpp'
    if change=='gains' and alt.is_file():source=alt
    original=clean(source)
    # Two small, exactly representable changes for an isolated offline fixture.
    # These are test markers only. Never use the benchmark binary on hardware.
    if source==alt:
        repl=[('80.0f, 80.0f, 80.0f, 0.0f','80.125f, 80.0f, 80.0f, 0.0f'),
              ('2.0f, 2.0f, 2.0f, 0.8f','2.0625f, 2.0f, 2.0f, 0.8f')]
    else:repl=[('Vec4f(80, 80, 80, 0.)','Vec4f(80.125f, 80, 80, 0.)'),
               ('Vec4f(2, 2, 2, 0.8)','Vec4f(2.0625f, 2, 2, 0.8)')]
    edited=original
    for before,after in repl:
        if edited.count(before)!=1:raise RuntimeError('unrecognized gain layout')
        edited=edited.replace(before,after)
    print('Experiment',str(root),meta['cxx'],flush=True)
    (report/'system.json').write_text(json.dumps(meta,indent=2))
    a=build(where,command,'clean',report,env)
    # Mark two physical files only if the SDK implementation truly needs two.
    # Here the original and the new SDK each modify exactly one file.
    relative=source.relative_to(where).as_posix()
    (report/'gains.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True),edited.splitlines(True),fromfile=relative,tofile=relative)))
    source.write_text(edited,encoding='utf8')
    b=build(where,command,'incremental',report,env)
    if a['deployed_binary']==b['deployed_binary'] and a['deployed_libraries']==b['deployed_libraries']:
        raise RuntimeError('gain edit did not change the distributed build')
    print('incremental objects',b['new_or_updated_objects'],flush=True)
    for pr in ['drdds','s10_compile_core','s10_sdk_deploy']:
        cc=where/'build'/pr/'compile_commands.json'
        if cc.is_file():shutil.copyfile(cc,report/(pr+'-commands.json'))
    for i,q in enumerate(sorted((where/'log').glob('build_*/events.log'))):
        shutil.copyfile(q,report/('events-'+str(i)+'.log'))
    return a,b
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('template');p.add_argument('output');p.add_argument('-j',type=int,default=2);p.add_argument('--platform',choices=['x86','arm'],default='x86')
    args=p.parse_args();measure(args.template,args.output,args.j,args.platform)
