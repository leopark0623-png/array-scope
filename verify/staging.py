"""Reconstruct a shared bus by overlaying reads on a serial tile calendar."""
from __future__ import annotations
from collections import deque
from itertools import groupby
from typing import NamedTuple

from .cadence import ADVANCE, HOLD, tiled
from .edges import require
from .flight import unpack


class Slot(NamedTuple):
    panel: str
    offset: int
    data: str
    accepted: bool
    target: int
    early: bool
    sample: tuple | None


def staged(job, layout, policy, budget, skip=False):
    """Schedule from external inputs only. A reset rebuilds both queues cold."""
    width, read, write, reset, holds = policy
    require(type(budget) is int and 0 <= budget <= 4096, 'bad stage capacity')
    require(type(skip) is bool and (not skip or budget), 'invalid skip policy')
    require(type(reset) is int and reset >= -1 and
            all('1' in x and set(x) <= {'0','1'} for x in (read, write)), 'bad service')
    basic = tiled(*job, width, '1', '1', -1, holds, *layout)
    blocks = [list(group) for _, group in groupby(basic, key=lambda e:e[-1])]

    def attempt(t, generation):
        loads = [deque(e for e in block if e[2] in 'AB') for block in blocks] + [deque()]
        for i, block in enumerate(blocks):
            actions = deque(e[0] for e in block if e[0])
            stores = deque(e for e in block if e[2]=='C')
            fill = 0
            pending = False
            while loads[i] or actions or stores:
                action = 0
                early = False
                queue = None
                if loads[i]:
                    queue = loads[i]
                elif actions or pending:
                    if actions:
                        action = actions.popleft()
                    # Always finish a blocked offer, even outside the wave.
                    launch = bool(actions) or not skip
                    if pending or (launch and loads[i+1] and
                                   fill + len(loads[i+1][0][4])//2 <= budget):
                        early = True
                        queue = loads[i+1]
                else:
                    queue = stores
                panel, off, data, fire, target = '-', 0, '', False, -1
                if queue:
                    _, _, panel, off, data, _, target = queue[0]
                    mask = write if panel=='C' else read
                    fire = mask[t % len(mask)]=='1'
                    pending = early and not fire
                    if fire:
                        queue.popleft()
                        if early:
                            fill += len(data)//2
                sample = (generation,i,action) if action else None
                yield Slot(panel,off,data,fire,target,early,sample)
                t += 1

    for clock, row in enumerate(attempt(0,0)):
        if clock==reset:
            yield Slot('-',0,'',False,-1,False,None)
            yield from attempt(clock+1,1)
            return
        yield row


def audit(run, job, layout, policy, budget, skip=False):
    """Compare every clean transfer or independently locate the first fault."""
    require(run['skip_final_prefetch'] is skip, 'policy mismatch')
    trace = run['trace']
    samples = {}
    last = -1
    guard = run['flight'].get('guard')
    for row in run['flight']['samples']:
        require(type(row) is list and len(row)==5 and all(type(x) is int for x in row),
                'bad sample')
        t, g, tile, enable, word = row
        require(last < t < len(trace) and enable in (0,1) and g==int(0<=policy[3]<t)
                and tile>=0, 'bad sample order or tag')
        unpack(word,guard)
        samples[t] = (g,tile,ADVANCE if enable else HOLD)
        last = t

    plan = list(staged(job,layout,policy,budget,skip))
    first = None
    for t, e in enumerate(trace):
        require(type(e['cycle']) is int and e['cycle']==t, 'bad clock')
        require(e['panel'] in ('A','B','C','-') and e['valid'] is (e['panel']!='-')
                and type(e['ready']) is bool and type(e['early']) is bool
                and type(e['target']) is int and type(e['offset']) is int
                and type(e['data']) is str and len(e['data'])%2==0, 'bad bus record')
        if first is not None:
            continue
        require(t < len(plan), 'extra clock')
        s = plan[t]
        got = samples.get(t)
        expected = s.sample
        fields = [('action',expected[2] if expected else 0,got[2] if got else 0)]
        if expected and got:
            fields.append(('tile',expected[1],got[1]))
        fields.extend([('panel',ord(s.panel),ord(e['panel'])),('target',s.target,e['target']),
                       ('early',int(s.early),int(e['early'])),('offset',s.offset,e['offset']),
                       ('bytes',len(s.data)//2,len(e['data'])//2),
                       ('accepted',int(s.accepted),int(e['ready']))])
        for name, want, actual in fields:
            if want!=actual:
                first = dict(cycle=t,field=name,expected=want,actual=actual)
                break
        if first is None:
            require(e['data']==s.data, 'payload mismatch at '+str(t))
    require(first or len(plan)==len(trace), 'missing tail')
    require(run['advance_watch']==dict(matched=first['cycle'] if first else len(plan),
                                       first=first), 'inconsistent timing witness')
    return first
