"""Test frozen first-wait decisions across job lengths. All clocks are simulated."""
import argparse
from collections import Counter, defaultdict
import json
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from types import SimpleNamespace
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.phase_shapes import SHAPES, MASKS, SLOW, STABLE, d, events, grant, operands, packets
from examples.phase_hint import confirmed, evidence, PROBE_KEYS
from verify.phase_learning import planned_grants

NEW = ((2,5,3),(3,5,4),(4,4,5),(5,6,4))
READY = ('110110111011111011101','1011101111010111110111',
         '01110110111101111011011','1110011110111011110110111')
DELAYS = (31,42,50,59)
MOVES = (STABLE,(133,-1),(133,1),(317,-1),(317,1))
RULES = ('guarded','progress')


def setup(shape,mask,reg):
    job = operands(*shape)
    a = grant(4,('10',mask),d.DEMO,job,0)+1
    b = grant(4,('10',mask),d.DEMO,job,a)+1
    rows = d.predict(job,4,mask,[24]*64,a,b,'all','elastic',reg)[0]
    first = next(e['cycle'] for e in rows if e.get('grants') and e['generation']==3)
    return job,a,b,first%64


def replay(shape,mask,reg,lag,delay,move,phase=None):
    job,a,b,center = setup(shape,mask,reg)
    total = planned_grants(job)
    hint = center if phase is None else phase
    lat = [24]*64
    lat[hint] = delay

    def run(mode):
        r = d.replay(mask,lat,a,b,'all',job,registered=reg,avoid=hint,sensor='accept',
                     delayed=lag,motion=move,recovery='restart',probe=mode)
        d.require(move!=STABLE or len(r['trace'])<=STABLE[0],'control moved')
        return r

    base = run(0)
    log = events(base)
    expected = [[sum(x*y for x,y in zip(row,col)) for col in zip(*job[1])] for row in job[0]]
    d.require(base['c']==expected and len(log)==total,'product or grant count')
    # Independent second check. Freeze the wait-only prefix and select
    # between complete no-probe and forced-first traces, including stalls.
    row = SimpleNamespace(issues=[g for _,g,_ in log],takes=[u for _,_,u in log],
                          waits=base['deferred_issues'])
    choices = [False,False]
    if row.waits:
        prefix,key = evidence(row,hint,reg,mask,lag)
        if key and confirmed(prefix):
            relative = (lag,4*len(prefix[3])//total,*key[2:])
            choices = [k in PROBE_KEYS for k in (key,relative)]
    force = run(1) if any(choices) else None
    if force:
        d.require(force['c']==expected and packets(force)==packets(base),'packet identity')
        force.pop('probe_wait')
    out = [base]
    for rule,use in zip(RULES,choices):
        actual = run(rule)
        meta = actual.pop('probe_wait')
        d.require((meta['clock']>=0)==use and actual==(force if use else base),'branch mismatch')
        actual['probe_wait'] = meta
        out.append(actual)
    return out


def sweep(args):
    panel,shape,lag = args
    groups = {'fixed':Counter(),'moving':Counter()}
    if panel=='pilot':
        cases = product(MASKS,(False,True),SLOW,MOVES[:1]+((97,-1),(97,1)),[None])
    elif panel=='directed':
        cases = product(READY,(False,True),DELAYS,MOVES,[None])
    else:
        cases = product([READY[NEW.index(shape)]],(False,True),[59],MOVES[:3],range(64))
    extremes = {}
    for case in cases:
        mask,reg,delay,move,phase = case
        runs = replay(shape,mask,reg,lag,delay,move,phase)
        t,old,new = [r['transaction']['commit_cycle'] for r in runs]
        meta = runs[2]['probe_wait']
        group = 'fixed' if move==STABLE else 'moving'
        row = groups[group]
        row['jobs'] += 1
        for label,r,c in zip(RULES,runs[1:],(old,new)):
            row[label] += t-c
            row[label+'_uses'] += r['probe_wait']['clock']>=0
            row[label+'_worst'] = max(row[label+'_worst'],c-t)
        row['wins'] += new<old
        row['losses'] += new>old
        for sign in (1,-1):
            gain = sign*(old-new)
            if gain>extremes.get(sign,(0,))[0]:
                extremes[sign] = gain,case,(t,old,new),meta
    return panel,shape,lag,planned_grants(operands(*shape)),groups,extremes


def witness():
    out = {}
    for name,move in [('fixed',STABLE),('moving',(133,1))]:
        _,old,new = replay(NEW[1],READY[1],False,0,59,move)
        out[name] = [dict(commit=r['transaction']['commit_cycle'],
                          pairs=[[g,u] for _,g,u in events(r)]) for r in (old,new)]
    return out


def study():
    jobs = [(name,shape,lag) for name in ('pilot','directed','phase')
            for shape in (SHAPES if name=='pilot' else NEW) for lag in (0,1)]
    summary = defaultdict(Counter)
    with ProcessPoolExecutor(max_workers=4) as pool:
        for panel,shape,lag,n,groups,extremes in pool.map(sweep,jobs):
            print(panel,shape,lag,n,groups,extremes,flush=True)
            for state,row in groups.items():
                counts = summary[f'{panel}-{lag}-{state}']
                for key,value in row.items():
                    if key.endswith('_worst'):
                        counts[key] = max(counts[key],value)
                    else:
                        counts[key] += value
    for key,row in summary.items():
        print(key,dict(row))
    return dict(witness=witness(),summary=summary)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--audit-page',action='store_true')
    mode.add_argument('--json',type=Path,help='write the complete page data to a new file')
    args = parser.parse_args()
    data = study()
    if args.audit_page:
        page = (ROOT/'phase-progress.html').read_text(encoding='utf8')
        source = page.split('<script id="data" type="application/json">')[1].split('</script>')[0]
        d.require(json.dumps(data,sort_keys=True)==json.dumps(json.loads(source),sort_keys=True),
                  'stale timeline or aggregate')
        print('All 5,888 comparisons and both timeline pairs match the page.')
    if args.json:
        with args.json.open('x',encoding='utf8') as f:
            json.dump(data,f,sort_keys=True,separators=(',',':'))
