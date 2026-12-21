"""Match retry bytes across a shared port and independent read/write channels."""
from itertools import product
import json
import sys

from disturbance import ROOT, MASKS, DEADLINE, capture
from pressure import transfers, match, load
from lookup import policies

PATTERNS = ('000111','00001111','001101')


def balanced():
    """One representative per primitive balanced rotation through period eight."""
    for n in range(2,9,2):
        for pattern in map(''.join,product('01',repeat=n)):
            if pattern.count('1')*2==n and all(pattern<pattern[i:]+pattern[:i] for i in range(1,n)):
                yield pattern


def run_study(binary,pattern,*,arbitration=False):
    if pattern not in (tuple(balanced()) if arbitration else PATTERNS):
        raise ValueError('unknown mask')
    caps = policies()['pair'][1]
    labels = load('pressure','pressure')['labels']
    masks = MASKS[:6]+(pattern,)+MASKS[7:]
    rows = []
    for key in product(range(len(pattern)),range(2),range(5)):
        # Keep the original sampling window even on the eight-clock mask.
        def run(mode,tick=None):
            return capture(binary,key,tick,repeat=6,prepare=True,dual=mode>0,
                           caps=caps if arbitration or mode<2 else None,masks=masks,
                           priority=arbitration and mode==2)
        clean = [run(i) for i in range(3)]
        reset = clean[0]['reset_at']
        ref = transfers(clean[0])
        reads = [match(ref,c) for c in clean]
        targets = [k for k in ref if k[0]==2]
        if [list(k[1:4]) for k in targets]!=labels:
            raise ValueError('target identities changed')
        addr = clean[0]['observation']['index']
        events = []
        for ident in [None,*targets]:
            results = []
            for i,c in enumerate(clean):
                tick = reads[i][ident]['cycle'] if ident else -1
                v = run(i,tick) if ident else c
                trace = v['trace']
                if (v['reset_at']!=reset or v['observation']['index']!=addr or
                    trace[:reset+1]!=clean[0]['trace'][:reset+1] or
                    v['footprint']['capacity']!=187):
                    raise ValueError('different prefix, action or reservation')
                release = -1
                if ident:
                    release = match(ref,v)[ident]['cycle']
                    if release<=tick or trace[:tick]!=c['trace'][:tick]:
                        raise ValueError('denial mismatch')
                both = sum(e['ready'] and e['input']['ready'] for e in trace if 'input' in e)
                record = [len(trace),tick,release,both]
                if arbitration and i==2:
                    if both:
                        raise ValueError('two transfers on a single path')
                    contested = sum(e['input']['contended'] for e in trace if 'input' in e)
                    grants = sum(e['input']['ready'] for e in trace if 'input' in e)
                    record.extend([contested,grants])
                results.append(record)
            events.append(results)
        rows.append(dict(key=key,addr=addr,reset=reset,events=events))
    return rows


def report(rows):
    for i in range(3):
        pairs = [(e[0][0],e[i][0]) for r in rows for e in r['events'][1:]]
        print(i,'clean late',sum(r['events'][0][i][0]>DEADLINE for r in rows),
              'denials',len(pairs),'late',sum(y>DEADLINE for x,y in pairs),
              'saved',sum(x>DEADLINE>=y for x,y in pairs),'new',sum(x<=DEADLINE<y for x,y in pairs),
              'worst',max(y for x,y in pairs),flush=True)


if __name__=='__main__':
    for pattern in sys.argv[1:] or PATTERNS:
        rows = run_study(ROOT/'build/arrayscope',pattern)
        (ROOT/'build'/('ports-'+pattern+'.json')).write_text(json.dumps(rows)+'\n')
        print(pattern)
        report(rows)
