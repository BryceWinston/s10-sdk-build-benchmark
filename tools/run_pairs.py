"""Offline clean/edited comparisons on the same host, one pair at a time."""
from pathlib import Path
import argparse,sys,os,json,hashlib
from bench import measure
from check_patch import verify
from pair_report import run
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference',type=Path);p.add_argument('candidate',type=Path);p.add_argument('report',type=Path)
    p.add_argument('--jobs',type=int,default=8);p.add_argument('--pairs',type=int,default=3)
    p.add_argument('--platform',choices=['x86','arm'],default='x86')
    a=p.parse_args()
    if os.environ.get('ROS_DISTRO')not in ('jazzy','humble'):raise RuntimeError('Source the base ROS environment first')
    if a.jobs<1 or a.pairs<1:raise ValueError('jobs and pairs must be positive')
    if a.report.exists():raise FileExistsError('choose a fresh output directory')
    verify(a.candidate.resolve())
    os.environ.update(PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0',OPENBLAS_NUM_THREADS='1')
    tag='B'
    for n in range(1,a.pairs+1):
        for mode in (['ref','opt'] if n%2 else ['opt','ref']):
            tree=a.reference if mode=='ref' else a.candidate
            measure(tree,a.report/(f'{tag}-{n}-{mode}'),a.jobs,a.platform)
    run(a.report,[(tag,a.pairs)],a.report/'stats')
if __name__=='__main__':main()
