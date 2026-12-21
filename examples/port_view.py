"""Build the offline comparison from checked port replays and shared-port minima."""
from itertools import product
import json
import sys

from burst_bound import study
from disturbance import ROOT, DEADLINE, MASKS, capture
from ports import PATTERNS, load, policies


def witness(pattern,rows,labels):
    masks = MASKS[:6]+(pattern,)+MASKS[7:]
    for i,row in enumerate(rows):
        for j,(a,b,_) in enumerate(row['events'][1:]):
            if not a[0]>DEADLINE>=b[0]:
                continue
            strips = []
            for dual,(end,tick,release,both) in enumerate((a,b)):
                v = capture(ROOT/'build/arrayscope',row['key'],tick,repeat=6,prepare=True,
                            masks=masks,caps=policies()['pair'][1],dual=bool(dual))
                trace = v['trace']
                if len(trace)!=end or row['reset']!=v['reset_at']:
                    raise ValueError('stale replay')
                strip = []
                for e in trace[tick-3:tick+6]:
                    r = e.get('input',e)
                    def byte(f,panels):
                        if f['panel'] in panels:
                            return [f['target'],f['panel'],f['offset'],f['data'],int(f['ready'])]
                        return None
                    strip.append([byte(r,('A','B')),byte(e,('C',))])
                if strip[3][0][:3]!=labels[j] or strip[3][0][-1]:
                    raise ValueError('wrong byte')
                strips.append(strip)
            if strips[1][3][1] and strips[1][3][1][-1] and max(a[2]-a[1],b[2]-b[1])<=5:
                return [i,j+1,[a[1],b[1]],strips]
    raise ValueError('missing independent hold')


def export():
    labels = load('pressure','pressure')['labels']
    best = study()
    data = {}
    for p,pattern in enumerate(PATTERNS):
        rows = json.loads((ROOT/'build'/('ports-'+pattern+'.json')).read_text())
        keys = list(product(range(len(pattern)),range(2),range(5)))
        if [tuple(r['key']) for r in rows]!=keys:
            raise ValueError('incomplete phase sweep')
        table = []
        for i,row in enumerate(rows):
            if len(row['events'])!=18:
                raise ValueError('missing target')
            events = []
            for j,trial in enumerate(row['events']):
                vals = [e[0] for e in trial]+[trial[1][3]]
                if p==0:
                    key,loss,pair,end = best[18*i+j][:4]
                    if (keys[i],j-1,vals[0])!=(key,loss,pair):
                        raise ValueError('different shared reference')
                    vals.append(end)
                events.append(vals)
            table.append([row['reset'],row['addr'],events])
        data[pattern] = dict(rows=table,example=witness(pattern,rows,labels))
    return dict(labels=labels,data=data)


if __name__=='__main__':
    payload = export()
    source = 'const ports = '+json.dumps(payload,separators=(',',':'))+';\n'
    dest = ROOT/'examples/ports.js'
    if '--write' in sys.argv:
        dest.write_text(source)
    elif source!=dest.read_text():
        raise ValueError('stale port comparison')
    for pattern,item in payload['data'].items():
        print(pattern,len(item['rows']),'starts, example',item['example'][:3])
