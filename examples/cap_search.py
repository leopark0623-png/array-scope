"""Exact finite search for the seed-235 one-byte retry. No general mesh claims."""
from collections import defaultdict
from itertools import product
from disturbance import WAITS, DEADLINE
from replay_repairs import load

# With two cache lines, these are the input bytes missing on entry, mesh
# spans including holds, and serialized output bytes for the six retry tiles.
TILES = ((4,4,16),(2,4,16),(4,4,16),(2,4,16),(3,2,8),(2,2,8))
FULL = (2,3,2,3,2)
NEXT = (2,1,0,0,1,0)  # distance to next service in 001101


def finish(caps,start,r,w,k,deny):
    """Advance to each reservation boundary. Deny is a logical read ordinal."""
    t = start
    staged = ordinal = 0
    for (need,span,size),cap in zip(TILES,(*caps,0)):
        for _ in range(need-staged):
            t += NEXT[(t+r)%6]
            if ordinal==deny:
                t += 1+NEXT[(t+1+r)%6]
            t += 1
            ordinal += 1
        end = t+span
        staged = 0
        while t<end and staged<cap:
            t += NEXT[(t+r)%6]
            if ordinal==deny:
                t += 1+NEXT[(t+1+r)%6]
            t += 1
            staged += 1
            ordinal += 1
        t = max(end,t)
        # Odd write slots, then next edge after the last accepted byte.
        t += 1-(t+w)%2 + 2*size-1
    return t+(4-t-k)%5+1


def targets(cases):
    for c in cases:
        addr = c['index']
        first = c['reset']+1+WAITS[addr]
        yield addr,(first,*c['key'],-1),c['clocks'],True
        ordinal = 0
        for tick,_,reset,_,_,pinned,gen,_ in c['events']:
            # Prior denials have already happened. Use the changed reset
            # and the proven repeated-window action, with no further loss.
            if gen==2:
                yield addr,(first,*c['key'],ordinal),pinned,False
                ordinal += 1
            else:
                if reset%2!=addr%2:
                    raise ValueError('reset parity changed')
                yield addr,(reset+1+WAITS[addr],*c['key'],-1),pinned,False
        if ordinal!=17:
            raise ValueError('unexpected retry traffic')


def search(cases):
    groups = defaultdict(list)
    for addr,args,base,clean in targets(cases):
        if finish(FULL,*args)!=base:
            raise ValueError('baseline mismatch')
        groups[addr].append((args,base,clean))
    options = defaultdict(list)
    for caps in product(*(range(n+1) for n in FULL)):
        memo = {}
        for addr,rows in groups.items():
            lost = misses = cycles = 0
            for args,base,clean in rows:
                if args not in memo:
                    memo[args] = finish(caps,*args)
                time = memo[args]
                if clean and time>DEADLINE:
                    break
                lost += base<=DEADLINE<time
                misses += time>DEADLINE
                cycles += time
            else:
                options[addr].append((lost,misses,cycles,caps))
    safe = [FULL]*16
    fewest = [FULL]*16
    for addr,rows in options.items():
        safe[addr] = min(rows)[3]
        fewest[addr] = min(rows,key=lambda x:(x[1],x[0],x[2],x[3]))[3]
    return [safe,fewest]


if __name__=='__main__':
    cases = load('disturbance','study')['cases']
    for plan in search(cases):
        print('/'.join(','.join(map(str,row)) for row in plan))
        for scope in (True,False):
            pairs = [(base,finish(plan[a],*args)) for a,args,base,clean in targets(cases)
                     if not clean and (args[-1]>=0)==scope]
            print('retry' if scope else 'prior',len(pairs),sum(y>479 for x,y in pairs),
                  sum(x<=479<y for x,y in pairs),sum(x>479>=y for x,y in pairs),max(y for x,y in pairs))
