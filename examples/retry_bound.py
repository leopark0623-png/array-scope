"""An informed wait-only bound for losses after sampling and before reset."""
from collections import Counter
from disturbance import (CAPACITY, COST, CUT, DEADLINE, JOBS, LAYOUTS, MASKS, ROOT,
                         WAITS, calendar, capture, command, shift)
from replay_repairs import load


def suffix(key,reset):
    """Retry begins cold. The only timing inputs are the masks and start clock."""
    opts = shift(MASKS,key)
    local,_ = command(opts,LAYOUTS[:2],CAPACITY,CUT,COST,3,[(2,3,w) for w in WAITS])
    finishes = []
    for delay in range(30):
        start = reset+1+delay
        finishes.append(start+len(calendar(JOBS[2],start,2,*local)[2]))
    return finishes


def replay(binary):
    checked = {}
    stats = Counter()
    witness = None
    for c in load('disturbance','study')['cases']:
        key = tuple(c['key'])
        for tick,_,reset,_,_,pinned,gen,_ in c['events']:
            if tick<9 or gen==2 or pinned<=DEADLINE:
                continue
            if (key,reset) not in checked:
                finishes = suffix(key,reset)
                for delay,expected in enumerate(finishes):
                    run = capture(binary,key,tick,delay,repeat=6)
                    if run['reset_at']!=reset or len(run['trace'])!=expected:
                        raise ValueError((key,reset,delay,'suffix mismatch'))
                checked[key,reset] = finishes
            finishes = checked[key,reset]
            if finishes[WAITS[c['index']]]!=pinned:
                raise ValueError('baseline mismatch')
            best = finishes.index(min(finishes))
            run = capture(binary,key,tick,best,repeat=6)
            if run['reset_at']!=reset or len(run['trace'])!=finishes[best]:
                raise ValueError('best wait replay failed')
            stats['late'] += 1
            if finishes[best]<=DEADLINE:
                stats['recovered'] += 1
                if witness is None:
                    witness = (key,tick,reset,pinned,best,finishes[best])
    if (len(checked),stats['late'],stats['recovered'])!=(24,155,6):
        raise ValueError(stats)
    return dict(stats),len(checked),witness


if __name__=='__main__':
    print('Counts, unique suffixes and first recovery',replay(ROOT/'build/arrayscope'))
