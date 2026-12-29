"""Remove one read slot per run and replay the clean decision as a control."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from alignment import shift
from feedback_study import JOBS, OPTS, CAPACITY, CUT, COST, command
from retain_study import inputs
from verify.retention import check, calendar

MASKS = OPTS[:8]+('00001',)
WAITS = tuple(map(int,'0010100101011000'))
LAYOUTS = ((2,3),)*3
DEADLINE = 479


def read(e):
    return e['panel'] in ('A','B') and e['ready']


def capture(binary,key,tick=None,fixed=None,bits=3,waits=WAITS,*,repeat=0,masks=MASKS,caps=None,prepare=False,dual=False,priority=False,inspect=False,tap=False,guard=None):
    actions = [(2,3,w if fixed is None else fixed) for w in waits]
    local,args = command(shift(masks,key),LAYOUTS[:2],CAPACITY,CUT,COST,bits,actions)
    if guard is not None:
        args.extend(['--sum-guard',str(guard)])
    if tap:
        args.extend(['--tap','1'])
    if inspect or tap:
        args.extend(['--inspect','1'])
    if dual:
        args.extend(['--retry-ports','2'])
    if priority:
        args.extend(['--write-priority','1'])
    if prepare:
        args.extend(['--prepare-pair','1'])
    if caps is not None:
        args.extend(['--retry-caps','/'.join(','.join(map(str,v)) for v in caps)])
    if repeat:
        args.extend(['--repeat-after',str(repeat)])
    if tick is not None:
        args.extend(['--deny-read-at',str(tick)])
    run = json.loads(subprocess.check_output([binary,*args],input=inputs(JOBS),text=True,timeout=15))
    # Determine the reset and decision without using the C++ response.
    first = calendar(JOBS[0],0,0,*local,deny=tick)[2]
    update = calendar(JOBS[1],len(first),1,*local,deny=tick)[2]
    reset = next(e['cycle']+1 for e in update if e['panel']=='C' and e['ready'] and e['pending']==CUT)
    prefix = first+update
    index = 2*sum(int(read(prefix[i]) or read(prefix[i+repeat]))<<(bits-1-i)
                  for i in range(bits))+reset%2
    check(run,JOBS,local,reset,LAYOUTS,COST,actions[index][2],(bits,2,actions,CUT),tick,repeat,caps,prepare,dual,priority)
    return run


def compare(binary,key,clean,tick):
    original = clean['trace']
    if tick<0 or tick>=len(original) or not read(original[tick]):
        raise ValueError('expected an accepted input transfer')
    run = capture(binary,key,tick)
    trace = run['trace']
    if trace[:tick]!=original[:tick]:
        raise ValueError('injection changed the past')
    offered = ('panel','target','offset','early','data','generation')
    release = next(e for e in trace[tick:] if read(e))
    for e in trace[tick:release['cycle']+1]:
        if any(e[k]!=original[tick][k] for k in offered) or not e['valid']:
            raise ValueError('offer changed while blocked')
    before = clean.get('retry_wait',0)
    after = run.get('retry_wait',0)
    # Identical actions share the same execution. Only changed actions
    # require an additional simulation with all entries pinned.
    control = run if after==before else capture(binary,key,tick,before)
    reset = run['reset_at']
    if control['trace'][:reset+1]!=trace[:reset+1]:
        raise ValueError('control changed the prefix')
    return [tick,release['cycle'],reset,run['observation']['index'],
            len(trace),len(control['trace']),original[tick]['generation'],int(original[tick]['early'])]


def sweep(binary):
    cases = []
    for key in product(range(6),range(2),range(5)):
        clean = capture(binary,key)
        events = [compare(binary,key,clean,e['cycle']) for e in clean['trace'] if read(e)]
        cases.append(dict(key=key,reset=clean['reset_at'],index=clean['observation']['index'],
                          clocks=len(clean['trace']),events=events))
    return dict(waits=WAITS,deadline=DEADLINE,cases=cases)


def address(history,reset,n):
    return 2*int(history[:n],2)+reset%2


def fit(rows,n,protect):
    """Keep every clean decision. Change a cell only for a strict net gain."""
    table = [WAITS[2*((i//2)>>(n-3))+i%2] for i in range(2<<n)]
    groups = {}
    for history,reset,times,key,tick in rows:
        groups.setdefault(address(history,reset,n),[]).append((times,tick))
    for i,group in groups.items():
        if any(tick is None for times,tick in group):
            continue
        current = table[i]
        saved = sum(t[current]>DEADLINE>=t[1-current] for t,_ in group)
        lost = sum(t[current]<=DEADLINE<t[1-current] for t,_ in group)
        if saved>lost and (not protect or lost==0):
            table[i] = 1-current
    return table


def repair(binary,cases):
    rows = []
    for case in cases:
        key = case['key']
        early = [(e[0],e[4]) for e in case['events'] if e[0]<6]
        for tick,total in [(None,case['clocks']),*early]:
            runs = [capture(binary,key,tick,w) for w in (0,1)]
            reset = runs[0]['reset_at']
            if runs[0]['trace'][:reset+1]!=runs[1]['trace'][:reset+1]:
                raise ValueError('different fixed-action prefixes')
            history = ''.join(str(int(read(e))) for e in runs[0]['trace'][:6])
            times = [len(run['trace']) for run in runs]
            if times[WAITS[address(history,reset,3)]]!=total:
                raise ValueError('baseline replay mismatch')
            rows.append([history,reset,times,key,tick])
    policies = []
    for n in range(3,7):
        # No later disturbance can reach a new address if both parities
        # of every undisturbed read prefix have their original decision.
        clean = {h[:n] for h,_,_,_,t in rows if t is None}
        for protect in (True,False):
            table = fit(rows,n,protect)
            for h in clean:
                for parity in (0,1):
                    if table[address(h,parity,n)]!=WAITS[address(h,parity,3)]:
                        raise ValueError('later decision may change')
            if n==5:
                for h,r,times,key,tick in rows:
                    run = capture(binary,key,tick,bits=n,waits=table)
                    i = address(h,r,n)
                    if run['observation']['index']!=i or len(run['trace'])!=times[table[i]]:
                        raise ValueError('policy replay mismatch')
            policies.append(dict(bits=n,protect=protect,table=table))
    return dict(rows=rows,policies=policies)


def outputs(binary):
    data = sweep(binary)
    yield 'disturbance.js','const study = '+json.dumps(data,separators=(',',':'))+';\n'
    fitted = repair(binary,data['cases'])
    yield 'repair.js','const repair = '+json.dumps(fitted,separators=(',',':'))+';\n'


if __name__=='__main__':
    data = sweep(ROOT/'build/arrayscope')
    for label,select in [('observation',lambda e:e[0]<3),('later',lambda e:e[0]>=3)]:
        rows = [e for case in data['cases'] for e in case['events'] if select(e)]
        print(label,len(rows),'worst',max(e[4] for e in rows),'late (table, pinned)',
              Counter((e[4]>DEADLINE,e[5]>DEADLINE) for e in rows))
