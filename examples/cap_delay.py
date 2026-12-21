"""Charge one extra retry clock to both frozen cap policies, without refitting."""
from cap_search import finish
from disturbance import ROOT, WAITS, DEADLINE, capture
from pressure import match, transfers, load


def evaluate(binary,plan,cases):
    waits = [w+1 for w in WAITS]
    clean_misses = late = new = count = worst = 0
    for c in cases:
        key = c['key']
        addr = c['index']
        start = c['reset']+1+waits[addr]
        clean = capture(binary,key,repeat=6,waits=waits,caps=plan)
        original = transfers(capture(binary,key,repeat=6))
        beats = match(original,clean)
        if len(clean['trace'])!=finish(plan[addr],start,*key,-1):
            raise ValueError('clean schedule')
        clean_misses += len(clean['trace'])>DEADLINE
        ordinal = 0
        for clock,_,reset,_,_,base,gen,_ in c['events']:
            ident = next(k for k,v in original.items() if v['cycle']==clock)
            tick = beats[ident]['cycle']
            run = capture(binary,key,tick,repeat=6,waits=waits,caps=plan)
            time = len(run['trace'])
            if (run['reset_at']!=reset or run['observation']['index']!=addr or
                time!=finish(plan[addr],reset+1+waits[addr],*key,ordinal if gen==2 else -1)):
                raise ValueError((key,clock,'schedule mismatch'))
            if gen==2:
                match(original,run)
                ordinal += 1
            elif tick!=clock:
                raise ValueError('changed pre-reset transfer')
            count += 1
            late += time>DEADLINE
            new += base<=DEADLINE<time
            worst = max(worst,time)
    return count,clean_misses,late,new,worst


if __name__=='__main__':
    cases = load('disturbance','study')['cases']
    plans = load('pressure','pressure')['plans']
    for plan,expected in zip(plans,[(3190,4,656,377,486),(3190,0,449,210,484)]):
        result = evaluate(ROOT/'build/arrayscope',plan,cases)
        if result!=expected:
            raise ValueError(result)
        print('denials, clean misses, late, newly late vs original, worst',result,flush=True)
