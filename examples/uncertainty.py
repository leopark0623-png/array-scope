"""Generate a compact replay table and a printable policy comparison."""
import csv
import io
import json

from robust import Scheduler, analyze, routes


def rotate(mask, i):
    j = i % len(mask)
    return mask[j:]+mask[:j]


def outputs(stimulus):
    shape = (6,3,12)
    yield '6x3x12.txt', stimulus(*shape)
    data = io.StringIO()
    out = csv.writer(data,lineterminator='\n')
    out.writerow(['stage_bytes','offset','read_ready','write_ready','best_cycles',
                  'best_path','nominal','deadline','robust','feasible_at_300'])
    payload = dict(paths=[], cases={})
    for stage in (0,6,12,18):
        model = Scheduler(*shape, size=4, cache=4, bandwidth=6, stage=stage,
                          read_ready='1001',write_ready='10000')
        result = analyze(model,300)
        opt = result['oracle']['cycles']
        # Several routes have identical traffic and latency vectors.
        # Keep every route selectable via a lossless dictionary index.
        vectors, ids = {}, []
        for path,traffic,times in routes(model):
            if stage == 0:
                payload['paths'].append(''.join(map(str,path)))
            key = (traffic,*times)
            ids.append(vectors.setdefault(key,len(vectors)))
        payload['cases'][stage] = dict(opt=opt,vectors=list(vectors),ids=ids)
        for i,cost in enumerate(opt):
            out.writerow([stage,i,rotate('1001',i),rotate('10000',i),cost,
                          ' '.join(map(str,result['oracle']['paths'][i])),
                          *[result[k]['cycles'][i] for k in ('nominal','deadline','robust')],
                          result['feasible']])
    yield 'uncertainty.js', 'const lab = '+json.dumps(payload,separators=(',',':'))+';\n'
    yield 'uncertainty.csv', data.getvalue()
