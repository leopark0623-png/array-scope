"""Generate a policy sweep and paired, clock-indexed port recordings."""
import csv
from io import StringIO
import json
from subprocess import run


def capture(binary, stimulus, *, size=4, order='snake', width=2, stage=0,
            read='1', write='1', reset=-1, holds=0, trace=1):
    args = [binary, '--size', size, '--order', order, '--bandwidth', width,
            '--stage', stage, '--read-ready', read, '--write-ready', write,
            '--stalls', holds, '--resume', 1, '--trace', trace]
    if reset >= 0:
        args.extend(['--reset-at', reset])
    result = run(list(map(str, args)), input=stimulus, text=True, capture_output=True,
                 check=True, timeout=10)
    return json.loads(result.stdout)


def compact(obj):
    return json.dumps(obj, separators=(',', ':'))


def outputs(binary, simulate, stimulus):
    data = StringIO()
    out = csv.writer(data, lineterminator='\n')
    out.writerow(['m','k','n','order','width','stage','holds_enabled','serial_clocks',
                  'whole_clocks','resume_clocks','read_bytes','write_bytes',
                  'early_bytes','peak_bytes','partial_panels'])
    for shape in [(8, 8, 12), (5, 7, 10)]:
        for order in ['row', 'col', 'snake']:
            for width in [1, 2, 8]:
                for holds in [0, 1]:
                    serial = simulate(shape, order, bandwidth=width, stalls=holds)
                    for stage in [14, 28, 31, 32, 64]:
                        whole = simulate(shape, order, bandwidth=width, stalls=holds, stage=stage)
                        resumed = capture(binary, stimulus(*shape), order=order, width=width,
                                          stage=stage, holds=holds, trace=0)
                        for other in [whole, resumed]:
                            if other['c'] != serial['c'] or any(
                                    other['stats'][k] != serial['stats'][k]
                                    for k in ('read_bytes', 'write_bytes')):
                                raise ValueError('policy comparison changed output or traffic')
                        s = resumed['stats']
                        out.writerow([*shape, order, width, stage, holds, serial['stats']['cycles'],
                                      whole['stats']['cycles'], s['cycles'], s['read_bytes'],
                                      s['write_bytes'], s['prefetched'], s['peak_bytes'], s['resumed']])
    yield 'resume.csv', data.getvalue()

    tiny = '1 1 2\n-128\n127 -128\n'
    yield 'blocked.txt', tiny
    cases = []
    fields = 'phase tile step panel target offset data ready early fill'.split()
    for source, budget, flags in [
        (tiny, 1, dict(size=1, width=1, read='110000')),
        (stimulus(8, 8, 12), 32, {}),
        (tiny, 1, dict(size=1, width=3, read='110000', write='001', reset=10)),
        (tiny, 1, dict(size=1, width=1, read='110000', reset=4))]:
        pair = [capture(binary, source, stage=s, **flags) for s in [0, budget]]
        if pair[0]['c'] != pair[1]['c']:
            raise ValueError('trace output changed')
        cases.append([[{k: obj[k] for k in ('stage','bandwidth','read_ready','write_ready','stats')},
                       [[frame[k] for k in fields] for frame in obj['trace']]] for obj in pair])
    yield 'service.js', ('window.service = [\n' + ',\n'.join(map(compact, cases)) + '\n];\n')
