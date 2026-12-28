"""Report all trials in a fixed, predeclared run order; retain failures."""
import csv,json,sys,statistics,hashlib,re
from pathlib import Path
def compare(where,prefix,n):
    records=[]
    for trial in range(1,n+1):
        key=prefix+'-'+str(trial)
        def file(tag,item):
            folder=where/(key+'-'+tag)
            if (folder/'report').is_dir():folder=folder/'report'
            return json.loads((folder/(item+'.json')).read_text(encoding='utf8'))
        origin=file('ref','system');candidate=file('opt','system')
        if origin!=candidate:raise RuntimeError('different paired settings '+key)
        if not origin['cores']:raise RuntimeError('missing CPU affinity')
        a,b,c,d=[file(t,kind)for t in ('ref','opt')for kind in ('clean','incremental')]
        if any(v['exit']!=0 for v in (a,b,c,d)):raise ValueError('build failed '+key)
        if a['deployed_binary']==b['deployed_binary']or c['deployed_binary']==d['deployed_binary']:raise ValueError('installed executable unchanged')
        if len(d['new_or_updated_objects'])!=1 or 'policy_gains.cpp.o'not in d['new_or_updated_objects'][0]:raise ValueError(d['new_or_updated_objects'])
        x=c['wall_sec']/a['wall_sec'];y=d['wall_sec']/b['wall_sec']
        rec=dict(trial=key,system=origin['environment']['ROS_DISTRO'],
             order='reference then variant'if trial%2 else 'variant then reference',
             full_A_s=a['wall_sec'],full_variant_s=c['wall_sec'],full_ratio=x,
             gain_B_s=b['wall_sec'],gain_variant_s=d['wall_sec'],gain_ratio=y,
             meets_both=x<=.2 and y<=.1,original_objects=a['total_objects'],candidate_objects=c['total_objects'],
             incremental_original=b['new_or_updated_objects'][0],incremental_variant=d['new_or_updated_objects'][0])
        records.append(rec)
    return records
def stats(rows):
    m=lambda key:statistics.median(x[key]for x in rows)
    return {k:round(m(k),6)for k in ('full_A_s','full_variant_s','full_ratio','gain_B_s','gain_variant_s','gain_ratio')}|dict(
       full_range_pct=[round(f(x['full_ratio']for x in rows)*100,3)for f in [min,max]],
       gain_range_pct=[round(f(x['gain_ratio']for x in rows)*100,3)for f in [min,max]],
       pass_count=sum(x['meets_both'] for x in rows),pairs=len(rows))
def run(location,configs,dest):
    dest.mkdir(exist_ok=True,parents=True)
    tables=[];summaries={}
    for k,n in configs:
        samples=compare(location,k,n)
        tables.extend(samples)
        summaries[k]=stats(samples);print(k,summaries[k])
    with (dest/'pairs.csv').open('w',encoding='utf8',newline='')as f:
        tab=csv.DictWriter(f,fieldnames=tables[0].keys(),lineterminator='\n');tab.writeheader()
        for row in tables:tab.writerow(row)
    (dest/'summary.json').write_text(json.dumps(summaries,indent=2)+'\n',encoding='utf8',newline='\n')
if __name__=='__main__':
    if len(sys.argv)>1:
        counts=[(t.split(':')[0],int(t.split(':')[1]))for t in sys.argv[3:]]
        run(Path(sys.argv[1]),counts,Path(sys.argv[2]))
    else:run(Path('tests'),[('J',5),('H',3)],Path('reports'))
