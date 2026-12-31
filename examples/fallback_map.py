"""Regenerate the offline seven-future data from elapsed-time state sets."""
from itertools import combinations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.late_feedback import table, stationary
from examples.sample_time import calendar
from examples.calendar_switch import timeline

CASES = [(38,41),(42,48),(43,47),(43,51),(43,54),(45,50),(57,63)]
PLANS = list(combinations(range(40,64),2))


def data(optimum):
    c = table(),stationary()
    result = []
    for a,b in CASES:
        rows = calendar(c,0,a,b)
        trace = timeline(rows,74,True,(20,62,63))
        if (trace[32][1],trace[38][2]+1-74)!=(924,36078):
            raise ValueError('example no longer has identical reports')
        ideal = optimum(rows,74)
        losses = [timeline(rows,74,True,(20,y,z))[-1][2]+1-74-ideal for y,z in PLANS]
        result.append([a,b,ideal,losses])
    return result


if __name__=='__main__':
    sys.path.insert(0,str(ROOT/'tests'))
    from test_pause_frontier import optimum
    print(json.dumps(data(optimum),separators=(',',':')))
