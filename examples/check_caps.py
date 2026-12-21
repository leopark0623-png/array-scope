"""Check every candidate against an independent retry service calendar."""
from collections import defaultdict
from itertools import product
from cap_search import FULL, targets, finish
from disturbance import JOBS, MASKS, LAYOUTS, CAPACITY, CUT, COST, WAITS, command, shift, read
from replay_repairs import load
from verify.retention import calendar


def check_space():
    # Cache only equivalent rotations. Absolute time has no other effect
    # after the reset and wait. Keep all publication phases distinct.
    cases = load('disturbance','study')['cases']
    labels = load('pressure','pressure')['labels']
    phases = defaultdict(set)
    total = 0
    for _,(start,r,w,k,loss),_,_ in targets(cases):
        for cost in (0,1):
            t = start+cost
            phases[((r+t)%6,(w+t)%2)].add(((k+t)%5,loss))
        total += 1
    actions = [(2,3,w) for w in WAITS]
    tested = clocks = vectors = 0
    for caps in product(*(range(n+1) for n in FULL)):
        vectors += 1
        for (r,w),requests in phases.items():
            local,_ = command(shift(MASKS,(r,w,0)),LAYOUTS[:2],CAPACITY,CUT,COST,3,actions)
            def trace(tick):
                return calendar(JOBS[2],0,2,*local,deny=tick,caps=caps)[2]
            clean = trace(None)
            beats = [e for e in clean if read(e)]
            if [[e['target'],e['panel'],e['offset']] for e in beats]!=labels:
                raise ValueError('candidate reordered input')
            for loss in sorted({j for _,j in requests}):
                frames = clean if loss<0 else trace(beats[loss]['cycle'])
                clocks += len(frames)
                # The commit mask cannot affect the independent load or store ports.
                first = next(e['cycle'] for e in frames if e['phase']=='commit')
                for k,j in requests:
                    if j!=loss:
                        continue
                    end = first
                    while MASKS[-1][(end+k)%5]=='0':
                        end += 1
                    if finish(caps,0,r,w,k,j)!=end+1:
                        raise ValueError((caps,r,w,k,j,end))
                    tested += 1
    if vectors!=432 or total!=3250 or tested!=vectors*sum(map(len,phases.values())):
        raise ValueError('incomplete coverage')
    print(vectors,'vectors,',tested,'distinct phase/loss comparisons,',clocks,'calendar clocks')
    print(vectors*total*2,'candidate outcomes covered including equivalent rotations')


if __name__=='__main__':
    check_space()
