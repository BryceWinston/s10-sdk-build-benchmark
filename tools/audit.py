"""Independently recompute all included measurements. No imports from the SDK."""
import csv,hashlib,json,re,tempfile
from pathlib import Path
from pair_report import run
ROOT=Path(__file__).resolve().parents[1]
def require(condition,msg):
    if not condition:raise ValueError(msg)
def check_sums(folder,manifest):
    seen=set()
    for line in manifest.read_text(encoding='utf-8').splitlines():
        sha,p=line.split('  ',1)
        x=(folder/p).resolve()
        require(x.is_relative_to(folder) and x.is_file() and x not in seen,'invalid entry '+p)
        require(hashlib.sha256(x.read_bytes()).hexdigest()==sha,'digest mismatch '+p)
        seen.add(x)
    return len(seen)
def audit():
    n=check_sums(ROOT,ROOT/'SHA256SUMS')
    results=ROOT/'results'
    trials=results/'builds'
    print('PASS',n,'evidence files and sources')
    with tempfile.TemporaryDirectory() as d:
        stage=Path(d)
        run(trials,[('J13',5),('H13',3)],stage)
        for name in ['summary.json','pairs.csv']:
            require((stage/name).read_bytes()==(results/name).read_bytes(),'inconsistent derived file '+name)
    with (results/'pairs.csv').open(encoding='utf-8')as f:
        rows=list(csv.DictReader(f))
    for row in rows:
        for which in ('ref','opt'):
            data=trials/(row['trial']+'-'+which)
            diff=(data/'gains.diff').read_text(encoding='utf-8')
            require('80.125f' in diff and '2.0625f' in diff,'wrong test marker')
            for m in ('clean','incremental'):
                j=json.loads((data/(m+'.json')).read_text(encoding='utf-8'))
                require(len(j['deployed_binary'])==64 and j['wall_sec']>0,'incomplete record')
                require((data/(m+'.log')).stat().st_size>500,'build log missing')
                obj=j['new_or_updated_objects']
                if m=='clean':require(len(obj)==j['total_objects']>0,'not clean')
                else:
                    target='main.cpp.o' if which=='ref' else 'policy_gains.cpp.o'
                    require(len(obj)==1 and obj[0].endswith('/'+target),'incorrect incremental object')
    print('PASS',len(rows),'pairs, commands, ratios, parameter edits and rebuilt objects')
    for dist in ('J13','H13','aarch64'):
        pp=(results/'smoke'/(dist+'-policy.log')).read_text(encoding='utf-8')
        h=re.findall(r'^([0-9a-f]{64})\s+[^\n]*\.bin$',pp,re.M)
        require(len(h)==4 and h[:2]==h[2:] and h[0]!=h[1],'policy checks '+dist)
        require(pp.count('PASS 165 inference steps')==4,'missing run '+dist)
        if dist!='aarch64':
            x=(results/'smoke'/(dist+'-generated.log')).read_text(encoding='utf-8')
            require('PASS identical generator outputs' in x and 'SDK headers 66 different 0' in x,'headers '+dist)
            x=(results/'smoke'/(dist+'-transport.log')).read_text(encoding='utf-8')
            require(x.count('PASS typed input')==5 and 'PASS typed output' in x,'transport '+dist)
            for which in ('opt','ref'):
                x=(results/'smoke'/(dist+'-1-'+which+'.log')).read_text(encoding='utf-8')
                require('process exit 0 forced False smoke completed True' in x,'smoke '+dist)
            dep=(results/'smoke'/(dist+'-elf.log')).read_text(encoding='utf-8')
            require('Removed 0 added 0' in dep and 'PASS resolved dependency names' in dep,'runtime linkage '+dist)
            require((results/'smoke'/(dist+'-ldd-ref.txt')).read_bytes()==(results/'smoke'/(dist+'-ldd-opt.txt')).read_bytes(),'ldd differences '+dist)
        print('PASS',dist,'policy traces and associated checks')
    check=(results/'smoke/interface-change.log').read_text(encoding='utf8')
    require('PASS stock and candidate regenerated' in check and check.count('PASS changed Steer.msg')==2,'IDL regression')
    require('PASS AArch64 ELF' in (results/'smoke/aarch64-link.log').read_text(encoding='utf8'),'ELF')
    print('PASS incremental interface change and supplemental ARM64 link')
if __name__=='__main__':audit()
