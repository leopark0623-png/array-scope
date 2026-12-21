"""Hold both offers but allow at most one grant. Replay each matched denial."""
from itertools import product
import json
import sys

from ports import ROOT, balanced, report, run_study

MASKS = tuple(balanced())


def budgets(pattern):
    """Worst-case input slots between the first MAC and final write inclusive."""
    result = []
    for span,outputs,cap in ((4,16,3),(2,8,2)):
        slots = []
        for r,w in product(range(len(pattern)),range(2)):
            first = span+int((w+span)%2==0)
            writes = set(range(first,first+2*outputs,2))
            slots.append(sum(t not in writes and pattern[(t+r)%len(pattern)]=='1'
                             for t in range(max(writes)+1)))
        result.append([min(slots),cap+1])
    return result


def verify(pattern,rows):
    if pattern not in MASKS or len(rows)!=10*len(pattern):
        raise ValueError('invalid sweep')
    sufficient = all(have>=need for have,need in budgets(pattern))
    mismatches = 0
    for i,row in enumerate(rows):
        if tuple(row['key'])!=(i//10,i//5%2,i%5) or len(row['events'])!=18:
            raise ValueError('incomplete phase sweep')
        for shared,split,priority in row['events']:
            if priority[3] or shared[3]:
                raise ValueError('double grant')
            if split[0]!=priority[0]:
                mismatches += 1
    if sufficient and mismatches:
        raise ValueError('violated slot guarantee')
    return mismatches


if __name__=='__main__':
    for mask in sys.argv[1:] or MASKS:
        rows = run_study(ROOT/'build/arrayscope',mask,arbitration=True)
        print(mask,budgets(mask),'different from split',verify(mask,rows))
        report(rows)
        (ROOT/'build'/('arb-'+mask+'.json')).write_text(json.dumps(rows)+'\n')
