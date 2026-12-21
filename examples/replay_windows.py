"""Exhaustively compare every viewer setting with a closed-loop C++ execution."""
from itertools import product
from disturbance import ROOT, WAITS, capture, read
from replay_repairs import load


def replay(binary):
    count = clocks = 0
    for row in load('windows','windows'):
        for gap,cost in product(range(3,10),range(2)):
            waits = [w+cost for w in WAITS]
            run = capture(binary,row['key'],row['tick'],repeat=gap,waits=waits)
            trace = run['trace']
            s = row['samples']
            merged = int(s[:3],2) | int(s[gap:gap+3],2)
            decision = waits[2*merged+row['reset']%2]
            if (''.join(str(int(read(e))) for e in trace[:12])!=s or
                run['reset_at']!=row['reset'] or run.get('retry_wait',0)!=decision or
                len(trace)!=row['times'][decision]):
                raise ValueError((row,gap,cost))
            count += 1
            clocks += len(trace)
    return count,clocks


if __name__=='__main__':
    print('Viewer runs and checked clocks',replay(ROOT/'build/arrayscope'))
