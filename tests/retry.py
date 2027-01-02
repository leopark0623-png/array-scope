"""Screen prospective plans, replay successful retries, and vary descriptor arrival."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import json
import subprocess
import sys

from arm_history import CAP, SETUP, capture, finish
from batch_pair import cases
from shape_sweep import matrix

ROOT = Path(__file__).resolve().parents[1]
# Each eligibility time is verified against the actual warm-up run.
CONTEXT = {390:(4,3),430:(4,0),487:(5,3),492:(5,8),532:(5,5),
           566:(6,1),620:(6,0),660:(7,1),723:(7,0),299:(3,1)}
MODES = ((1,False),(5,False),(5,True))


@lru_cache(None)
def sources():
    return {k[:2]:a for k,(a,_) in cases() if k[2:]==(1,0)}


def fixture(line):
    i,arm,pause,m,k,n,r,w,u,h,j,l,x,y,z,release,target,ready,pruned = line.split()
    dims = tuple(map(int,(m,k,n)))
    suffix = tuple(map(int,(h,j,l))),tuple(map(int,(x,y,z)))
    context = CONTEXT[int(arm)]
    a,b = matrix(*dims)
    job = dict(sources()[1,0],a=a,b=b,read=r,write=w,reader_ready=u,
               update=matrix(*suffix[0]),replacement=matrix(*suffix[1]))
    key = (*context,dims,r,w,u,suffix,int(i))
    return key,(sources()[context],job),int(pause),int(release),tuple(map(int,(arm,target,ready,pruned)))


def drive(pairs,pause,releases,count,prune,traces=None,handoff=False):
    windows = {key:(0,releases[key]) for key in pairs}
    logs,info = {},{}
    rows = capture(pairs,pause,0,7,matrix=True,drain=True,
                   work=(dict.fromkeys(pairs,CAP),2,logs),setup=info,advance=SETUP,
                   pool=57,late=True,phase=(8,1),response='1000',windows=windows,
                   history=(1,1),search=(count,0,2),prune=prune,traces=traces,handoff=handoff)
    return rows,logs,info


def sweep(record,validate=None):
    key,pair,pause,release,(arm,*_) = record
    # One training pair followed by an identical context at each release.
    pairs = {(*key,t):pair for t in range(-1,arm+1)}
    releases = {k:max(0,k[-1]) for k in pairs}
    runs = [drive(pairs,pause,releases,*mode) for mode in MODES]
    if validate:
        validate(pairs,pause,releases,runs)
    plans = []
    for rows,logs,info in runs:
        sample = (*key,release)
        plans.append(dict(trials=logs[sample],first=rows[sample][0][2],
                          ready=info[sample][15],end=finish(rows[sample])))
    # Encode only transitions in the measured finish. Repeated intervals
    # are not extrapolated to later releases.
    changes = []
    for t in range(arm+1):
        end = [finish(rows[(*key,t)]) for rows,_,_ in runs]
        if not changes or changes[-1][1:]!=end:
            changes.append([t,*end])
    return dict(id=key[-1],key=key[:-1],arm=arm,pause=pause,release=release,
                plans=plans,changes=changes)


def experiment(validate=None,screen=None):
    if screen is None:
        screen = subprocess.check_output([ROOT/'build/retry-probe'],text=True)
    *lines,summary = screen.splitlines()
    fields = ('plans','changed','slower','retries','kept','shortened','fullWork','prunedWork')
    stats = dict(zip(fields,map(int,summary.split()[1:])))
    if len(lines)!=stats['retries'] or len(stats)!=len(fields):
        raise AssertionError('incomplete screen')
    groups = defaultdict(list)
    records = [fixture(line) for line in lines]
    for entry in records:
        groups[entry[2]].append(entry)
    wins,skipped = [],[]
    for pause,entries in groups.items():
        # The same tag is deliberately overwritten by a training pair
        # before each scored pair. None of the training finishes count.
        pairs,releases = {},{}
        for k,pair,_,release,_ in entries:
            for j in (0,1):
                pairs[(*k,j)] = pair
                releases[(*k,j)] = release
        runs = [drive(pairs,pause,releases,*mode) for mode in MODES]
        if validate:
            validate(pairs,pause,releases,runs)
        for k,pair,_,release,expected in entries:
            key = (*k,1)
            one,full,pruned = runs
            meta = full[2][key]
            if (meta[12],meta[16],meta[15],pruned[2][key][16])!=expected:
                raise AssertionError(('screen mismatch',key))
            if meta[12]!=meta[17] or len(full[1][key])<2 or not meta[18]:
                raise AssertionError(('history mismatch',key))
            end = finish(full[0][key])
            if finish(pruned[0][key])!=end or finish(one[0][key])<end:
                raise AssertionError(('finish regression',key))
            if finish(one[0][key])>end:
                wins.append((k[-1],finish(one[0][key])-end))
            if not pruned[2][key][18]:
                skipped.append(k[-1])
    stats['wins'] = sorted(wins)
    stats['skipped'] = len(skipped)
    examples = {i for i,_ in wins} | {min(skipped)}
    return dict(stats=stats,examples=[sweep(e,validate) for e in records if e[0][-1] in examples])


def encode(report):
    return json.dumps(report,separators=(',',':'))


if __name__=='__main__':
    result = experiment()
    if sys.argv[1:]==['--json']:
        print(encode(result))
    else:
        print(result['stats'])
        for case in result['examples']:
            print(case['id'],case['plans'],case['changes'])
