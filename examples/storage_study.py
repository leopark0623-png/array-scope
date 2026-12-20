"""Exhaust both seven-byte allocations with the compiled stream."""
import csv
import io
from itertools import permutations
import json
import subprocess

from bounds import Scheduler, bound, suffix
from storage import frontier


def outputs(binary,stimulus):
    job = stimulus(3,1,3)
    table = io.StringIO()
    out = csv.writer(table,lineterminator='\n')
    out.writerow(['budget','allocated','slots','stage','peak_cache','read_bytes',
                  'baseline','maximum','path','waits'])
    data = dict(runs=0,splits=[],points=[])
    for slots,stage in [(2,3),(3,1)]:
        model = Scheduler(3,1,3,size=2,cache=slots,stage=stage,bandwidth=1)
        routes = []
        for p in permutations(range(4)):
            arg = f'3 1 3 2 {slots} 1 {stage} 0 2 0 '+' '.join(map(str,p))+'\n'
            lines = subprocess.check_output([binary.parent/'waits','--envelope'],
                                            input=arg,text=True).splitlines()
            traffic,total = map(int,lines[0].split())
            bins = [tuple(map(int,line.split())) for line in lines[1:]]
            if total != 3**traffic or sum(c for _,_,c in bins)!=total:
                raise ValueError('missing delay scripts')
            data['runs'] += total
            curve = []
            for budget in range(2*traffic+1):
                worst = max(t for b,t,c in bins if b<=budget)
                if worst!=bound(model,p,2,0,budget)['maximum']:
                    raise ValueError('bound differs from stream')
                curve.append(worst)
            routes.append((traffic,curve,p,bins))
        split = []
        for budget in range(15):
            def score(entry):
                traffic,curve,path,_ = entry
                return curve[min(budget,len(curve)-1)],traffic,curve[0],path
            traffic,curve,path,bins = min(routes,key=score)
            winner = bound(model,path,2,0,budget)
            hist = {}
            for b,t,count in bins:
                if b<=budget:
                    hist[t] = hist.get(t,0)+count
            replay = job+suffix(winner)
            args = [binary,'--size','2','--cache',str(slots),'--stage',str(stage),
                    '--bandwidth','1','--resume','1','--delays','1','--path',','.join(map(str,path))]
            stats = json.loads(subprocess.check_output(args,input=replay,text=True))['stats']
            if (stats['cycles'],stats['read_bytes'],stats['blocked'])!=(
                    max(hist),traffic,winner['blocked']):
                raise ValueError('compiled replay mismatch')
            if budget==12:
                yield f'split-{slots}.txt',replay
            split.append(dict(order=path,traffic=traffic,counts=hist,peak=stats['peak_bytes'],
                              waits=winner['read_waits'],hidden=winner['hidden']))
        data['splits'].append(split)
    full = Scheduler(3,1,3,size=2,cache=4,stage=4,bandwidth=1)
    for b in range(15):
        points = frontier(full,12,2,0,b)['frontier']
        best = min(v['maximum'] for v in points if v['allocated']<=7)
        if best!=min(max(split[b]['counts']) for split in data['splits']):
            raise ValueError('equal-budget comparison disagrees with frontier')
        data['points'].append([])
        for v in points:
            row = [v[k] for k in ('allocated','slots','stage','peak_cache','read_bytes',
                                  'baseline','maximum')]
            data['points'][-1].append(row)
            out.writerow([b,*row,' '.join(map(str,v['path'])),' '.join(map(str,v['read_waits']))])
    yield 'storage.csv',table.getvalue()
    yield 'storage.js','const study = '+json.dumps(data,separators=(',',':'))+';\n'
