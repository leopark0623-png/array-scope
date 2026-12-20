"""Compare phase-aware schedules with compiled, clock-by-clock replays."""
import csv
import io
import json
import subprocess

from phase import Scheduler


def replay(binary, stimulus, shape, options, path, trace=False):
    text = stimulus(*shape)
    _, *rows = [list(map(int, row.split())) for row in text.splitlines()]
    a, b = rows[:shape[0]], rows[shape[0]:]
    expected = [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    args = [str(binary), '--resume','1','--trace',str(int(trace)),
            '--path',','.join(map(str,path))]
    for key,value in options.items():
        args.extend(['--'+key.replace('_','-'),str(value)])
    run = json.loads(subprocess.check_output(args, input=text, text=True))
    score = Scheduler(*shape, **options).score(path)
    if run['c'] != expected or (run['stats']['cycles'],run['stats']['read_bytes']) != score[:2]:
        raise ValueError((shape, path, run['stats'], score))
    return run


def inversion(binary, stimulus):
    shape = (3,2,5)
    options = dict(size=2, bandwidth=1, stage=4, read_ready='101')
    runs = []
    for prefix in [(3,5,4,0),(3,4,5,0)]:
        t, tags, traffic = Scheduler(*shape, **options).prefix(prefix)
        for suffix in [(1,2),(2,1)]:
            path = prefix+suffix
            run = replay(binary,stimulus,shape,options,path,True)
            frames = run['trace']
            start = next(i for i,f in enumerate(frames) if f['tile']==3 and f['phase']=='mac')
            prior = sum(f['ready'] and f['panel'] in ('A','B') for f in frames[:start])
            if ((start,(0,-1),prior) != (t,tags,traffic) or prior != 20 or
                    [f['cycle'] for f in frames] != list(range(run['stats']['cycles']))):
                raise ValueError('Unexpected state at tile zero')
            ticks = [[f['phase'],path[f['tile']],f['panel'],int(f['ready']),f['offset']]
                     for f in frames[start:]]
            runs.append(dict(path=path,start=start,ticks=ticks,cycles=len(frames),
                             reads=run['stats']['read_bytes']))
    return runs


def outputs(binary, stimulus):
    yield '3x2x5.txt', stimulus(3,2,5)
    data = inversion(binary,stimulus)
    yield 'phase.js', 'const traces = ' + json.dumps(data,separators=(',',':')) + ';\n'
    report = io.StringIO()
    writer = csv.writer(report,lineterminator='\n')
    writer.writerow('M K N tiles beam exact row col snake raw selected read_bytes transitions peak_layer pruned path'.split())
    options = dict(size=4, bandwidth=5, stage=24, cache=2, read_ready='10110',write_ready='101')
    for shape in [(5,7,10),(8,8,12),(7,3,13),(15,7,16),(24,8,24),(32,16,32),(32,7,64)]:
        model = Scheduler(*shape,**options)
        seen = set()
        for beam in ([0] if model.count<=8 else [])+[1,4,16]:
            result = model.solve(beam)
            costs = []
            for key in ['row','col','snake','search','selected']:
                entry = result[key]
                path = tuple(entry['path'])
                if path not in seen:
                    replay(binary,stimulus,shape,options,path)
                    seen.add(path)
                costs.append(entry['cycles'])
            writer.writerow([*shape,model.count,beam,int(result['exact']),*costs,
                             result['selected']['read_bytes'],result['transitions'],
                             result['peak_layer'],result['pruned'],
                             ' '.join(map(str,result['selected']['path']))])
    yield 'phase.csv', report.getvalue()
