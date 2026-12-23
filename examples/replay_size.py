"""Find a common replay lifetime for each excluded matched read pair."""
import argparse
from collections import Counter
from dataclasses import replace
from itertools import islice, product
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.parity_panel import batch_run, cases, inspect
from verify.edges import require
from verify.replay_size import size
from verify.watch import predict

WATCH = ROOT/'build/watch'
SIZE = ROOT/'build/replay-size'
FLAGS = ('--sideband','--packed')


def prefix(lines):
    t = 0
    takes = []
    events = []
    for line in lines:
        events.append(line)
        if line.startswith(('tick ','reset ')):
            t += 1
        if line.startswith('take '):
            takes.append(t)
            if len(takes)==2:
                return takes, events
    raise ValueError('missing original transfers')


def contract(c, stamps):
    a,b = stamps
    return b-a,c.echo_delay,c.second_delay,c.stalls,c.resets


def baseline(batch, n, packed):
    # A refusal ends immediately after the second transfer, before its tick.
    data = ''.join(c.line() for c in batch)
    out = subprocess.check_output([WATCH,FLAGS[packed],'--slow-read',str(n)],
                                  input=data,text=True,timeout=60)
    stream = iter(out.splitlines())
    rows = []
    for c in batch:
        ref = predict(c,packed=packed,slow_read=n)
        times, expected = prefix(ref)
        require(prefix(stream)==(times,expected), 'different admission prefix')
        verdict = next(ref)=='unproven'
        if verdict:
            require(next(stream,None)=='unproven', 'expected immediate refusal')
        else:
            for line in stream:
                require(line!='unproven', 'unexpected refusal')
                if line.startswith('end '):
                    break
            else:
                raise ValueError('missing verdict')
        rows.append((times,verdict))
    require(next(stream,None) is None,'trailing capture')
    return rows


def replay(batch, n, counts):
    if not batch:
        return
    jobs = [c for c,_ in batch]
    clocks = []
    for p, flag in enumerate(FLAGS):
        result = batch_run(WATCH,jobs,flag,'--slow-read',str(n))
        times = inspect(jobs,result,p,counts,slow_read=n)
        stream = iter(result[0].splitlines())
        for (_,before), clock in zip(batch,times,strict=True):
            require(clock is not None,'sized replay refused')
            require(prefix(stream)[0]==before[p], 'sizing changed observed gap')
            for line in stream:
                if line=='wait reuse':
                    counts['reuse_waits'] += 1
                if line.startswith('end '):
                    break
        clocks.append(times)
    for x,y in zip(*clocks,strict=True):
        counts['replayed'] += 1
        counts['slower' if y>x else 'equal' if x==y else 'faster'] += 1


def panel(n, mask):
    counts = Counter()
    quiet = Counter()
    it = (replace(c,first=0,second=1,mask=mask) for c in cases())
    while batch := list(islice(it,32)):
        sides = [baseline(batch,n,p) for p in (False,True)]
        contracts = [contract(c,times) for side in sides
                     for c,(times,_) in zip(batch,side,strict=True)]
        sizes = size(SIZE,contracts)
        rerun = []
        known_quiet = []
        boundary = [[],[]]
        for i,(c,side,packed) in enumerate(zip(batch,*sides,strict=True)):
            h = sizes[i],sizes[i+len(batch)]
            require(tuple(x>c.lifetime for x in h)==(side[1],packed[1]),'bad inverse')
            if max(h)<=c.lifetime:
                counts['original'] += 1
                continue
            times = side[0],packed[0]
            gap = max(b-a for a,b in times)
            # With these fixed lags, the oldest deadline alone is tight.
            require(max(h)==gap+1+c.resets,'unexpected active constraint')
            counts['reset_margin' if gap<c.lifetime else 'late_arm'] += 1
            # Separate control. Both actual resets already precede the
            # first read. Only relax the future-reset promise in this run.
            if gap<c.lifetime:
                known_quiet.append((replace(c,resets=0),times))
            counts['one_sided'] += int(side[1]!=packed[1])
            # Replay the limiting side just below the common minimum.
            # When the computed value exceeds the model, test the cap.
            p = int(h[1]>h[0])
            boundary[p].append((replace(c,lifetime=min(64,max(h)-1)), times[p]))
            if max(h)>64:
                counts['over_cap'] += 1
                continue
            rerun.append((replace(c,lifetime=max(h)),times))
        for p, rows in enumerate(boundary):
            if rows:
                observed = baseline([c for c,_ in rows],n,bool(p))
                require(observed==[(stamps,True) for _,stamps in rows], 'boundary admitted')
        replay(rerun,n,counts)
        replay(known_quiet,n,quiet)
    require(counts['original']+counts['replayed']+counts['over_cap']==5580,'lost pairs')
    require(quiet['replayed']==counts['reset_margin'],'incomplete quiet control')
    return dict(counts, quiet_verified=quiet['replayed'])


def example(k=2):
    from verify.witness import parse
    return parse(f'2 17 1 0 1 pool double 20 1 11 1 greedy 1 2 extra 9 mesh shift 0 fifo 1 2 shape 1 {k} 1 0')


def witness():
    from examples.read_delay import capture
    from verify.watch import check
    tests = {}
    for name, c, p in [
        ('side',example(),False),
        ('declined',example(),True),
        ('no_future_reset',replace(example(),resets=0),True),
        ('sized',replace(example(),lifetime=21),True),
        ('interrupt',replace(example(),first=23,second=24,lifetime=21),True),
        ('too_late',replace(example(),delay=19,resets=0),True),
        ('limit',replace(example(),delay=60,lifetime=64),True),
        ('over_limit',replace(example(),delay=61,lifetime=64),True)
    ]:
        events = subprocess.check_output([WATCH,FLAGS[p],'--slow-read','1'],
                                         input=c.line(),text=True,timeout=10).splitlines()
        check(c,events,packed=p,slow_read=1)
        stamps,_ = prefix(events)
        h, = size(SIZE,[contract(c,stamps)])
        require((events[-1]=='unproven')==(h>c.lifetime),'incorrect witness verdict')
        if h<=c.lifetime:
            require(capture(c,p,1)[0]==events,'observer altered replay')
        tests[name] = dict(stimulus=c.line().strip(),args=[FLAGS[p],'--slow-read','1'],
                           transfers=stamps,minimum=h,events=events)
    return tests


def costs():
    from examples.read_delay import capture
    rows = []
    for k in (10,32):
        for h in range(21,65):
            row = [k,h]
            for p in (False,True):
                events,_ = capture(replace(example(k),lifetime=h),p,1)
                a,b = prefix(events)[0]
                require(b-a==17+int(p),'unexpected gap')
                row.extend([int(events[-1].split()[1]),events.count('wait reuse')])
            rows.append(row)
    return rows


def plot(rows):
    series = [r for r in rows if r[0]==32]
    def x(r):
        return 82+(r[1]-21)*16
    def y(v):
        return 359-(v-100)*1.65
    parts = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 476" width="940" height="476" role="img" aria-labelledby="title desc">
<title id="title">Cost of extending the duplicate lifetime</title>
<desc id="desc">For 32 reads the two publication times increase from 105 and 110 clocks at lifetime 21 to 234 and 239 at lifetime 64.</desc>
<rect width="940" height="476" fill="#f5f6f1"/>
<g font-family="DejaVu Sans,sans-serif" fill="#182e38">
<text x="34" y="39" font-size="24" font-weight="bold">How long should a reply ID stay reserved?</text>
<text x="35" y="68" font-size="15">32 reads · FIFO depth 1 · 2 bytes per beat · READY always high · synthetic INT8 model</text>
<text x="35" y="102" font-size="14" font-weight="bold">Clocks to publication</text>''']
    for v in (100,125,150,175,200,225,250):
        parts.append(f'<path d="M82 {y(v)}H770" stroke="#c9d4d5"/><text x="69" y="{y(v)+5}" text-anchor="end" font-size="14">{v}</text>')
    for r in series:
        if r[1] in (21,28,36,44,52,60,64):
            parts.append(f'<text x="{x(r)}" y="388" font-size="14" text-anchor="middle">{r[1]}</text>')
    for idx, label, color, offset in [(2,'Sideband','#05665c',18),(4,'Packed','#994110',-7)]:
        points = ' '.join(f'{x(r)},{y(r[idx]):.2f}' for r in series)
        parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3"/>')
        for r in (series[0],series[-1]):
            parts.append(f'<circle cx="{x(r)}" cy="{y(r[idx])}" r="4" fill="{color}"/>')
        last = series[-1][idx]
        parts.append(f'<text x="782" y="{y(last)+offset}" font-size="15" font-weight="bold" fill="{color}">{label} {last}</text>')
    parts.append('''<text x="426" y="419" font-size="15" text-anchor="middle">First-offer lifetime H (clocks)</text>
<text x="35" y="456" font-size="14">At H = 21 both parity modes are admitted. Longer reuse timers can stall later reads.</text>
</g></svg>''')
    return '\n'.join(parts)+'\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--sweep', action='store_true')
    args = parser.parse_args()
    rows = costs()
    files = {
        'replay_boundary.json': json.dumps(witness(),indent=2)+'\n',
        'replay_cost.csv': 'k,lifetime,side_clocks,side_reuse_waits,packed_clocks,packed_reuse_waits\n'
                           + ''.join(','.join(map(str,r))+'\n' for r in rows),
        'replay_cost.svg': plot(rows)
    }
    if args.sweep:
        results = {f'{n}/{m}':panel(n,m) for n,m in product((0,1),('1','1011'))}
        files['replay_panel.json'] = json.dumps(results,indent=2,sort_keys=True)+'\n'
    for name, content in files.items():
        path = ROOT/'examples'/name
        if args.check:
            require(path.read_text()==content, 'stale '+name)
        else:
            path.write_text(content)
        print(name)


if __name__=='__main__':
    main()
