"""Check the return link using unbounded job identities and matrix prefix sums."""
from pathlib import Path
import json
import subprocess

from .edges import expected, require

EXE = Path(__file__).resolve().parents[1]/'build/late'


def encode(d,bits,ready,jobs):
    a,b = jobs[0][2:]
    lines = [f'{d} {len(a)} {len(b)} {len(b[0])} {bits} {len(jobs)} {ready}']
    for start,delay,a,b in jobs:
        lines.append(f'{start} {delay}')
        lines.extend(' '.join(map(str,row)) for row in a+b)
    return '\n'.join(lines)+'\n'


def reference(d,bits,ready,jobs):
    # One credit per tag. A reservation survives reset until serviced.
    # Keep full owner identities for correctness even when tags wrap.
    credits = {}
    log = []
    epochs = []
    finish = None
    for owner,(reset,latency,a,b) in enumerate(jobs):
        h,k,w = len(a),len(b),len(b[0])
        steps = h+k+w-2
        requests = k+max(h,w)-1
        next_reset = jobs[owner+1][0] if owner+1<len(jobs) else None
        tag = owner % (1<<bits)
        enabled = []
        step = 0
        while len(log)!=next_reset and (step<steps or credits):
            t = len(log)
            require((t+1)*d*d<=200000,'too long')
            is_reset = t==reset
            issue = offer = selected = -1
            action = 'reset' if is_reset else 'idle'
            advance = guard = 0
            if credits:
                earliest = min(credits.values())
                due,sent,source = earliest
                if due<=t:
                    offer = sent
                    selected = source % (1<<bits)
                    if not is_reset:
                        if ready[t%len(ready)]=='0':
                            action = 'hold'
                        else:
                            del credits[selected]
                            action = 'take' if source==owner else 'drop'
            if not is_reset:
                advance = int(action=='take' or requests<=step<steps)
                enabled.append(str(advance))
                step += advance
                if step<requests:
                    if tag not in credits:
                        issue = step
                        credits[tag] = (t+latency,t,owner)
                    elif credits[tag][2]!=owner:
                        guard = 1
                if step==steps and finish is None:
                    require(next_reset is None,'reset after completion')
                    finish = t
            log.append(dict(epoch=owner,issue=issue,offer=offer,tag=selected,action=action,
                            advance=advance,guard=guard,live=len(credits)))
        epochs.append(dict(a=a,b=b,enable=''.join(enabled)))
    # The mesh reference adds an implicit clear before the first issue.
    frames = expected(dict(size=d,epochs=epochs))
    next(frames)
    for row in log:
        epoch,_,_,cells = next(frames)
        require(row['epoch']==epoch,'reset alignment')
        row['cells'] = cells
    require(next(frames,None) is None,'extra reference edge')
    c = [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    return dict(trace=log,finish=finish,quiet=len(log)-1,c=c,
                peak=max(e['live'] for e in log),waits=sum(e['guard'] for e in log),
                dropped=sum(e['action']=='drop' for e in log))


def check(run,case):
    ref = reference(*case)
    for t,(seen,want) in enumerate(zip(run['trace'],ref['trace'])):
        require(seen==want,f'wrong return or mesh state at clock {t}')
    require(len(run['trace'])==len(ref['trace']),'wrong capture length')
    require(run==ref,'wrong result or accounting')


def simulate(case,binary=None):
    raw = subprocess.check_output([binary or EXE],input=encode(*case),text=True,timeout=10)
    run = json.loads(raw)
    check(run,case)
    return run
