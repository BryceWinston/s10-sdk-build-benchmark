"""Check or apply the supplied source diff to a clean upstream checkout."""
from pathlib import Path
import sys,subprocess,hashlib,argparse
HERE=Path(__file__).resolve().parents[1]
BASE='603206852b92bdc9c7214ce55c9b5b28efe434b5'
def verify(tree):
    amount=0
    for line in (HERE/'sources.sha256').read_text(encoding='utf-8').splitlines():
        digest,name=line.split('  ',1)
        p=(tree/name).resolve()
        if not p.is_relative_to(tree)or not p.is_file():raise RuntimeError('Unexpected file '+name)
        if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:raise RuntimeError('Source mismatch '+name)
        amount+=1
    print('PASS',amount,'patched source files')
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('checkout',type=Path)
    mode=a.add_mutually_exclusive_group()
    mode.add_argument('--apply',action='store_true');mode.add_argument('--verify',action='store_true')
    args=a.parse_args()
    tree=args.checkout.resolve(strict=True)
    if args.verify:return verify(tree)
    def git(*argv):
        return subprocess.check_output(['git','-c','core.autocrlf=false','-C',str(tree),*map(str,argv)],text=True).strip()
    if Path(git('rev-parse','--show-toplevel')).resolve()!=tree:raise RuntimeError('Enter a repository root')
    if git('rev-parse','HEAD')!=BASE:raise RuntimeError('Use the documented upstream commit')
    if git('status','--porcelain=v1'):raise RuntimeError('Provide a clean disposable clone')
    diff=HERE/'s10.patch'
    git('apply','--check','--whitespace=error-all',diff)
    print('PASS source diff applies cleanly')
    if args.apply:
        git('apply','--whitespace=error-all',diff);verify(tree)
if __name__=='__main__':main()
