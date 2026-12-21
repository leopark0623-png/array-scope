"""Freeze the C++ prefix and sweep totals. The browser recomputes the suffix."""
from collections import Counter
import json
import sys

from arbitration import ROOT, MASKS, budgets, verify
from ports import policies, load, DEADLINE
from cap_search import TILES


def export():
    waits,caps,_ = policies()['pair']
    labels = load('pressure','pressure')['labels']
    old = load('ports','ports')['data']
    data = {}
    gaps = Counter()
    saved = lost = 0
    for mask in MASKS:
        rows = json.loads((ROOT/'build'/('arb-'+mask+'.json')).read_text())
        different = verify(mask,rows)
        starts = []
        for i,row in enumerate(rows):
            starts.append([row['reset'],row['addr']])
            if mask in old:
                reset,addr,events = old[mask]['rows'][i]
                if starts[-1]!=[reset,addr] or any(
                        [a[0],b[0],b[3]]!=[e[0],e[1],e[3]]
                        for (a,b,c),e in zip(row['events'],events)):
                    raise ValueError('different port baseline')
        trials = [event for row in rows for event in row['events'][1:]]
        clean = [row['events'][0] for row in rows]
        for a,b,c in trials+clean:
            gaps[c[0]-b[0]] += 1
        saved += sum(a[0]>DEADLINE>=c[0] for a,b,c in trials)
        lost += sum(a[0]<=DEADLINE<c[0] for a,b,c in trials)

        def late(items):
            return [sum(e[k][0]>DEADLINE for e in items) for k in range(3)]
        data[mask] = dict(starts=starts,slots=budgets(mask),late=late(trials),
                          clean=late(clean),different=different)
        print(mask,len(clean),late(clean),len(trials),late(trials),different)
    for group in ('clean','late'):
        print(group,'shared, split, priority',[sum(d[group][m] for d in data.values()) for m in range(3)])
    print('priority minus split',dict(gaps),'denials saved vs shared',saved,'newly late',lost)
    return dict(data=data,labels=labels,tiles=TILES,waits=waits,caps=caps)


if __name__=='__main__':
    payload = export()
    source = 'const study = '+json.dumps(payload,separators=(',',':'))+';\n'
    dest = ROOT/'examples/arb_data.js'
    if '--write' in sys.argv:
        dest.write_text(source)
    elif source!=dest.read_text():
        raise ValueError('stale arbitration fixture')
