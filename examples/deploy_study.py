"""Freeze a per-family enable table before running unseen traffic."""
import argparse
import csv
from collections import defaultdict
from fractions import Fraction
from dataclasses import dataclass,replace
import io
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from examples.preview_study import GRID,worlds
from examples.window_study import execute,fixture,predict,replay,shifted,train
from verify.edges import require

LIMIT = 2


def pack(words):
    require(1<=len(words)<=255,'bad table size')
    image = bytearray(b'IW\x01')
    image.append(len(words))
    for w in words:
        require(w is None or (type(w) is int and 0<=w<1<<30),'bad policy word')
        image.extend((0 if w is None else (1<<31)|w).to_bytes(4,'big'))
    return bytes(image)


def edit(job,delays,closures):
    flight = list(job.flight)
    ready = list(job.ready)
    for k,amount in delays:
        require(0<=k<64-job.begin and amount>0,'bad delay')
        flight[job.begin+k] += amount
    for k in closures:
        require(0<k<64-job.begin,'bad receiver offset')
        ready[job.begin+k] = '0'
    return replace(job,flight=tuple(flight),ready=''.join(ready))


def panels(i):
    """One change for development. Cross one of each kind for validation."""
    jobs = worlds(i)
    dev = set(shifted(i))
    valid = set()
    for j in jobs:
        for a in range(6):
            dev.add(edit(j,[(a,1)],[]))
            for b in range(1,7):
                if j.ready[j.begin+b]=='1':
                    dev.add(edit(j,[],[b]))
                    valid.add(edit(j,[(a,1)],[b]))
    dev.difference_update(jobs)
    valid.difference_update(jobs)
    valid.difference_update(dev)
    require(dev and valid,'empty panel')
    return dev,valid


@dataclass(frozen=True)
class Score:
    count: int
    delta: int
    worst: int


def score(jobs,word):
    if word is None:
        return Score(len(jobs),0,0)
    diffs = [predict(j,word)[2]-predict(j,None)[2] for j in jobs]
    return Score(len(jobs),sum(diffs),max(diffs))


def select(word,dev,valid):
    """Strict aggregate improvement and at most two lost clocks in each panel."""
    if word is None:
        return 'off'
    for label,s in [('development',dev),('validation',valid)]:
        require(s.count>0,'empty panel')
        if s.delta>=0 or s.worst>LIMIT:
            return label
    return 'enable'


@dataclass(frozen=True)
class Decision:
    word: int | None
    dev: Score
    valid: Score
    verdict: str

    @property
    def selected(self):
        return self.word if self.verdict=='enable' else None


def freeze():
    decisions = []
    for i in range(len(GRID)):
        word,_ = train(worlds(i))
        dev,valid = (score(panel,word) for panel in panels(i))
        decisions.append(Decision(word,dev,valid,select(word,dev,valid)))
    return tuple(decisions)


# The last two scenarios rotate the latency sequence before adding delays.
# Offsets below are relative to the first issue decision.
SCENARIOS = (
    ('early',0,((0,2),(2,1)),1,2),
    ('late',0,((1,1),(4,3)),4,3),
    ('rotate',1,((0,1),(3,2)),2,3),
    ('tail',1,((2,2),(5,3)),5,4),
)


def trials(i):
    jobs = worlds(i)
    dev,valid = panels(i)
    seen = set(jobs)|dev|valid
    for name,phase,delays,start,length in SCENARIOS:
        for w,job in enumerate(jobs):
            pattern = GRID[i][1][w//2]
            t = job.begin
            rotated = tuple(pattern[(u-t+phase)%len(pattern)] for u in range(t,64))
            j = replace(job,flight=job.flight[:t]+rotated)
            # Start the burst on a cycle capable of taking a response.
            first = j.ready.index('1',t+start)-t
            sample = edit(j,delays,range(first,first+length))
            require(sample not in seen and sample.ready!=job.ready,'overlapping input')
            seen.add(sample)
            yield name,w,first,sample


def stimulus(j,cut,image,i):
    lines = fixture(j,cut,0,image).splitlines()
    lines.insert(2,str(i))
    return '\n'.join(lines)+'\n'


def deployed(binary,j,cut,image,i,word,cache):
    log,holds,cycles = predict(j,word)
    run = json.loads(subprocess.check_output([binary.with_name('preview'),'--deploy'],
                                             input=stimulus(j,cut,image,i),text=True,timeout=15))
    require(run.pop('window')==log and run['stats']['cycles']==cycles,'bad deployed timeline')
    require(run==replay(binary,j,cut,holds,cache),'deployed replay mismatch')
    return cycles


def measure(binary,decisions,image,i):
    d = decisions[i]
    cut = GRID[i][0][1]
    for name,w,first,j in trials(i):
        cache = {}
        base = replay(binary,j,cut,(),cache)['stats']['cycles']
        raw = base if d.word is None else execute(binary,j,cut,d.word,cache)['cycles']
        chosen = deployed(binary,j,cut,image,i,d.selected,cache)
        require(chosen==(raw if d.selected is not None else base),'wrong selection')
        delay = base
        if d.selected is not None:
            delay = raw if d.selected==0 else execute(binary,j,cut,0,cache)['cycles']
        yield [i,name,w,first,base,raw,chosen,delay]


def calibration(binary,decisions):
    """Audit both panels for each active candidate against C++ and manual replay."""
    count = 0
    for i,d in enumerate(decisions):
        if d.word is None:
            continue
        cut = GRID[i][0][1]
        for panel,expected in zip(panels(i),(d.dev,d.valid),strict=True):
            deltas = []
            for j in sorted(panel,key=lambda j:(j.ready,j.flight)):
                cache = {}
                base = replay(binary,j,cut,(),cache)['stats']['cycles']
                raw = execute(binary,j,cut,d.word,cache)['cycles']
                deltas.append(raw-base)
            require(Score(len(panel),sum(deltas),max(deltas))==expected,'panel drift')
            count += len(deltas)
    return count


def diagnose(binary,image,decisions):
    """Post-test attribution. Toggle four factors of the frozen worst case."""
    from examples.window_study import transfers
    i,w = 44,3
    original = worlds(i)[w]
    name,_,first,target = list(trials(i))[-1]
    require(name=='tail','scenario order')
    outcomes = []
    for mask in range(16):
        j = shifted(i)[w] if mask&1 else original
        delays = [x for n,x in enumerate(SCENARIOS[-1][2]) if mask & (2<<n)]
        j = edit(j,delays,range(first,first+4) if mask&8 else [])
        require(mask!=15 or j==target,'witness drift')
        cache = {}
        word = decisions[i].selected
        cycles = deployed(binary,j,4,image,i,word,cache)
        base = replay(binary,j,4,(),cache)['stats']['cycles']
        events = [transfers(binary,j,4,predict(j,v)[1]) for v in (None,word)]
        require([a[-1][3]+3 for a in events]==[base,cycles],'collection drift')
        outcomes.append(dict(mask=mask,cycles=[base,cycles],events=events,ready=j.ready))
    return outcomes


COLUMNS = 'family scenario world burst_start immediate raw gated delay'.split()
FIELDS = ('family candidate dev_n dev_delta dev_worst valid_n valid_delta '
          'valid_worst decision').split()


def table(header,rows):
    buf = io.StringIO()
    writer = csv.writer(buf,lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    return buf.getvalue()


def balanced(rows):
    """Give each distinct stimulus equal weight, retaining family-specific outcomes."""
    groups = defaultdict(list)
    earlier = set()
    ordered = iter(rows)
    for i in range(len(GRID)):
        earlier.update(worlds(i))
        for panel in panels(i):
            earlier.update(panel)
        for name,w,start,j in trials(i):
            row = next(ordered,None)
            require(row and row[:4]==[i,name,w,start],'missing or misordered trial')
            groups[j].append(row[4:])
    require(next(ordered,None) is None and earlier.isdisjoint(groups),'extra or reused trial')
    require(all(len({r[0] for r in group})==1 for group in groups.values()),'baseline drift')
    for k,label in enumerate(COLUMNS[4:]):
        cost = sum(Fraction(sum(r[k] for r in group),len(group)) for group in groups.values())
        varies = sum(len({r[k] for r in group})>1 for group in groups.values())
        losses = sum(any(r[k]>r[0] for r in group) for group in groups.values())
        yield [label,len(groups),cost.numerator,cost.denominator,varies,losses]


def outputs(binary):
    decisions = freeze()
    image = pack([d.selected for d in decisions])
    yield 'deployment.hex',image.hex()+'\n'
    panels_csv = []
    for i,d in enumerate(decisions):
        panels_csv.append([i,'off' if d.word is None else f'{d.word:08x}',
                           d.dev.count,d.dev.delta,d.dev.worst,
                           d.valid.count,d.valid.delta,d.valid.worst,d.verdict])
    yield 'deployment.csv',table(FIELDS,panels_csv)
    rows = [row for i in range(len(decisions)) for row in measure(binary,decisions,image,i)]
    yield 'deployment_test.csv',table(COLUMNS,rows)
    yield 'deployment_balanced.csv',table(
        'policy distinct_inputs numerator denominator varying_cost any_loss'.split(),balanced(rows))
    cases = diagnose(binary,image,decisions)
    require(max(r[6]-r[4] for r in rows)==cases[-1]['cycles'][1]-cases[-1]['cycles'][0],
            'worst case changed')
    data = dict(cases=cases,panels=panels_csv,rows=[row[4:] for row in rows])
    page = (HERE/'deployment.template').read_text()
    yield '../deployment.html',page.replace('@DATA@',json.dumps(data,separators=(',',':')))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--check',action='store_true')
    group.add_argument('--audit',action='store_true')
    group.add_argument('--fixture',nargs=3,metavar=('FAMILY','SCENARIO','WORLD'))
    args = parser.parse_args()
    binary = ROOT/'build/arrayscope'
    if args.audit:
        print('Audited',calibration(binary,freeze()),'active development and validation cases')
    elif args.fixture:
        f,name,w = args.fixture
        i = int(f)
        samples = {(k,v):j for k,v,_,j in trials(i)}
        if (name,int(w)) not in samples:
            parser.error('unknown scenario or world')
        image = bytes.fromhex((HERE/'deployment.hex').read_text())
        require(image==pack([d.selected for d in freeze()]),'deployment table changed')
        print(stimulus(samples[name,int(w)],GRID[i][0][1],image,i),end='')
    else:
        for name,text in outputs(binary):
            if args.check:
                require((HERE/name).read_bytes()==text.encode(),name+' differs')
                print('Verified',name)
            else:
                (HERE/name).write_bytes(text.encode())
