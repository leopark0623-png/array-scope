"""Compact two-lane replays derived from the compiled model."""
from itertools import groupby
import json


def pack(run):
    spans = []
    for (phase, tile), group in groupby(run['trace'], lambda f: (f['phase'], f['tile'])):
        frames = list(group)
        spans.append([frames[0]['cycle'], frames[-1]['cycle']+1, phase, tile])
    bus = []
    if 'transfers' in run:
        for event in run['transfers']:
            bus.append([event[key] for key in ('begin','end','panel','tile','bytes','early')])
    else:
        for begin, end, phase, tile in spans:
            t = run['tiles'][tile]
            demand = {'loadA': ('A', t['h']*run['k']), 'loadB': ('B', t['w']*run['k']),
                      'store': ('C', t['h']*t['w']*4)}
            if phase in demand:
                name, size = demand[phase]
                bus.append([begin,end,name,tile,size,False])
    return dict(lane=spans, bus=bus, cycles=run['stats']['cycles'], peak=run.get('peak_bytes',0))


def replay(simulate):
    rows = []
    for shape, order, width, stage, holds in [
        ((8,8,12),'snake',8,32,0), ((8,8,12),'snake',8,31,0),
        ((8,8,12),'snake',2,32,0), ((8,8,12),'snake',2,32,1),
        ((5,7,10),'row',8,35,0), ((3,7,4),'row',8,32,0)
    ]:
        pair = [simulate(shape, order, trace=1, bandwidth=width, stalls=holds, stage=s)
                for s in (0,stage)]
        plain, ahead = pair
        if plain['c'] != ahead['c'] or plain['stats']['cycles']-ahead['stats']['cycles'] != ahead['hidden']:
            raise ValueError('incorrect paired replay')
        for key in ['read_bytes','write_bytes','macs','misses','compute','stall','store']:
            if plain['stats'][key] != ahead['stats'][key]:
                raise ValueError('different workloads')
        rows.append(dict(shape=shape, order=order, width=width, stage=stage, holds=holds,
                         reads=plain['stats']['read_bytes'], pair=list(map(pack,pair))))
    return 'window.BUS_CASES = ' + json.dumps(rows,separators=(',',':')) + ';\n'
