"""Forward simulations of two histories with the same two timing reports."""
from itertools import combinations
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.late_feedback import table, stationary
from examples.sample_time import calendar
from examples.calendar_switch import timeline

PAIR = [(1962,6,7),(146,37,39)]
PLANS = list(combinations(range(40,64),2))


def dataset(optimum):
    c = table(),stationary()
    result = []
    for p,a,b in PAIR:
        rows = calendar(c,0,a,b)
        trace = timeline(rows,p,True,(20,62,63))
        ideal = optimum(rows,p)
        spans = [t[2]+1-p for t in trace[:39]]
        loss = [timeline(rows,p,True,(20,y,z))[-1][2]+1-p-ideal for y,z in PLANS]
        result.append(dict(phase=p,cut=a,back=b,ideal=ideal,elapsed=spans,loss=loss))
    return result


if __name__=='__main__':
    sys.path.insert(0,str(ROOT/'tests'))
    from test_pause_frontier import optimum
    print(json.dumps(dataset(optimum),separators=(',',':')))
