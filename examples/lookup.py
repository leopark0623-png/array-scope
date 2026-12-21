"""Replay matched losses with different times for reading a retry table."""
from itertools import product
import json
import sys

from cap_search import finish
from disturbance import ROOT, MASKS, WAITS, DEADLINE, capture
from pressure import transfers, match, load

PATTERNS = ('001101','000111','001011')


def policies():
    safe,fast = load('pressure','pressure')['plans']
    return {
        'original': (WAITS,None,False),
        'serial': ([w+1 for w in WAITS],fast,False),
        'shared': ([1]*16,fast,False),
        'pair': (WAITS,fast,True),
        'protected': (WAITS,safe,True),
    }


def replay(binary,pattern):
    trained = pattern==PATTERNS[0]
    prior = {tuple(c['key']):c for c in load('disturbance','study')['cases']}
    masks = MASKS[:6]+(pattern,)+MASKS[7:]
    configs = policies()
    results = []
    for key in product(range(6),range(2),range(5)):
        def run(name,tick=None):
            waits,plan,prepare = configs[name]
            return capture(binary,key,tick,repeat=6,waits=waits,caps=plan,
                           prepare=prepare,masks=masks)
        clean = {name:run(name) for name in configs}
        ref = transfers(clean['original'])
        offered = {name:match(ref,c) for name,c in clean.items()}
        c = prior[key]
        events = {e[0]:e for e in c['events']}
        if trained and (set(events)!={beat['cycle'] for beat in ref.values()} or
                        c['clocks']!=len(clean['original']['trace'])):
            raise ValueError('different baseline')
        addr = clean['original']['observation']['index']
        reset = clean['original']['reset_at']
        if any(v['reset_at']!=reset or v['observation']['index']!=addr for v in clean.values()):
            raise ValueError('changed observation')
        ordinal = 0
        losses = []
        for ident,beat in ref.items():
            gen,tile,panel,offset,width = ident
            if not trained and gen!=2:
                continue
            times = []
            ticks = []
            for name,(waits,plan,prepare) in configs.items():
                tick = offered[name][ident]['cycle']
                ticks.append(tick)
                if trained and name=='original':
                    times.append(events[tick][5])
                    continue
                v = run(name,tick)
                trace = v['trace']
                if trace[:tick]!=clean[name]['trace'][:tick] or v['observation']['index']!=addr:
                    raise ValueError('changed prefix or address')
                if gen==2:
                    if match(ref,v)[ident]['cycle']<=tick:
                        raise ValueError('target did not stall')
                elif tick!=beat['cycle'] or transfers(v)[ident]['cycle']<=tick:
                    raise ValueError('wrong earlier loss')
                if trained:
                    event = events[beat['cycle']]
                    start = event[2]+1+waits[addr]
                    if v['reset_at']!=event[2] or len(trace)!=finish(plan[addr],start,*key,
                                                                  ordinal if gen==2 else -1):
                        raise ValueError('completion mismatch')
                times.append(len(trace))
            losses.append([[gen,tile,panel,offset],ticks,times])
            ordinal += gen==2
        if ordinal!=17:
            raise ValueError('missing retry targets')
        results.append(dict(key=key,reset=reset,addr=addr,
                            clean=[len(v['trace']) for v in clean.values()],losses=losses))
    return results


def summary(rows):
    for i,name in enumerate(policies()):
        pairs = [(times[0],times[i]) for r in rows for _,_,times in r['losses']]
        print(name,len(pairs),sum(r['clean'][i]>DEADLINE for r in rows),
              sum(y>DEADLINE for x,y in pairs),sum(x<=DEADLINE<y for x,y in pairs),
              sum(x>DEADLINE>=y for x,y in pairs),max(y for x,y in pairs),flush=True)


if __name__=='__main__':
    for pattern in sys.argv[1:] or PATTERNS:
        if pattern not in PATTERNS:
            raise ValueError('unknown pattern')
        rows = replay(ROOT/'build/arrayscope',pattern)
        path = ROOT/'build'/('lookup-'+pattern+'.json')
        path.write_text(json.dumps(rows,separators=(',',':'))+'\n')
        print(pattern,'trials, clean misses, late, new, saved, worst')
        summary(rows)
