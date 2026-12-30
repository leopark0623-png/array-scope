"""Measure retry setup on a running external clock, including matched idle controls."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.phase_progress import NEW, READY, DELAYS, MOVES, STABLE, setup, d, events, packets


def scan_cost(shape):
    """Scenario: one nonempty diagonal per clock, then three register writes."""
    m,k,n = shape
    return 3 + sum(k+max(min(m-i,2),min(n-j,2))-1
                   for i in range(0,m,2) for j in range(0,n,2))


class Trial:
    def __init__(self,shape,mask,reg,lag,delay,move,phase=None):
        self.job,self.a,self.b,center = setup(shape,mask,reg)
        self.hint = center if phase is None else phase
        self.lat = [24]*64
        self.lat[self.hint] = delay
        self.mask,self.reg,self.lag,self.move = mask,reg,lag,move
        self.expected = [[sum(x*y for x,y in zip(row,col)) for col in zip(*self.job[1])]
                         for row in self.job[0]]
        self.invariants = None

    def run(self,cost,policy):
        r = d.replay(self.mask,self.lat,self.a,self.b,'all',self.job,registered=self.reg,
                     avoid=self.hint,sensor='accept',delayed=self.lag,motion=self.move,
                     recovery='restart',probe=policy,setup=cost)
        d.require(self.move!=STABLE or len(r['trace'])<=STABLE[0],'stationary group moved')
        d.require(r['c']==self.expected,'wrong signed result')
        # Both old replies must drain at the original absolute times.
        unchanged = (r['trace'][:self.b+1],r['return_path']['drops'],packets(r))
        if self.invariants is None:
            self.invariants = unchanged
        d.require(unchanged==self.invariants,'reset prefix, discards or packet order changed')
        return r

    def measure(self,cost,policy):
        r = self.run(cost,policy)
        return (r['transaction']['commit_cycle'],events(r)[0][1],
                r.get('probe_wait',{}).get('clock',-1))


def compare(shape,mask,reg,lag,delay,move,phase):
    trial = Trial(shape,mask,reg,lag,delay,move,phase)
    base,g,_ = trial.measure(0,0)
    guard = trial.measure(0,'guarded')[0]
    warm = trial.measure(0,'progress')[0]
    c = Counter(jobs=1,guarded=base-guard,warm=base-warm)
    for name,cost in [('load',3),('scan',scan_cost(shape))]:
        control,first,_ = trial.measure(cost,0)
        cold,actual,probe = trial.measure(cost,'progress')
        d.require(actual==first,'probe changed first grant')
        if probe<0:
            d.require(cold==control,'no-probe divergence')
        if g==first:
            d.require(cold==warm and control==base,'same first grant diverged')
        for key,value in dict(budget=cost,hidden=g==first,probes=probe>=0,
                              alignment=base-control,policy=control-cold,saved=base-cold,
                              faster=cold<warm,slower=cold>warm,penalty=max(0,cold-warm),
                              naive_error=abs(warm+cost-cold)).items():
            c[name+'_'+key] = int(value)
    return c


def batch(args):
    grid,index,reg,lag = args
    shape = NEW[index]
    cases = (product(READY,DELAYS,MOVES,[None]) if grid=='directed' else
             product([READY[index]],[59],MOVES[:3],range(64)))
    groups = defaultdict(Counter)
    for mask,delay,move,phase in cases:
        row = compare(shape,mask,reg,lag,delay,move,phase)
        key = grid+'-'+str(lag)+('-fixed' if move==STABLE else '-moving')
        merge(groups[key],row)
    return dict(groups)


def merge(total,row):
    # Counter addition would discard negative savings.
    for k,v in row.items():
        if k.endswith('_penalty'):
            total[k] = max(total[k],v)
        else:
            total[k] += v


def curve():
    rows = {}
    for state,move in [('fixed',STABLE),('moving',(133,1))]:
        trial = Trial(NEW[1],READY[1],False,0,59,move)
        rows[state] = []
        for cost in range(65):
            control = trial.measure(cost,0)[0]
            end,g,probe = trial.measure(cost,'progress')
            rows[state].append([g,control,end,probe])
    return rows


def study():
    summary = defaultdict(Counter)
    with ProcessPoolExecutor(max_workers=5) as pool:
        for part in pool.map(batch,product(('directed','phase'),range(4),(False,True),(0,1))):
            for k,row in part.items():
                merge(summary[k],row)
            print('checked',list(part),sum(r['jobs'] for r in part.values()),flush=True)
    for k,row in summary.items():
        print(k,dict(row))
    return dict(groups=summary,curve=curve())


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json',type=Path,help='write fresh results to a new file')
    parser.add_argument('--audit-page',action='store_true')
    args = parser.parse_args()
    data = study()
    if args.json:
        with args.json.open('x',encoding='utf8') as f:
            json.dump(data,f,sort_keys=True,separators=(',',':'))
    if args.audit_page:
        page = (ROOT/'phase-setup.html').read_text(encoding='utf8')
        source = page.split('<script id="data" type="application/json">')[1].split('</script>')[0]
        d.require(json.dumps(data,sort_keys=True)==json.dumps(json.loads(source),sort_keys=True),
                  'stale setup results')
        print('Matched 4,352 settings and 130 paired setup points.')
