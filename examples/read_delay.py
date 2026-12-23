"""Rebuild the offline READY explorer from checked C++ response captures."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.parity_panel import batch_run
from verify.edges import require
from verify.source_bytes import audit
from verify.watch import check
from verify.witness import origins, parse, route

WATCH = ROOT/'build/watch'
WINDOW = parse('2 59 1011 0 1 pool double 20 1 11 1 greedy 1 2 extra 9 mesh shift 0 fifo 1 3 shape 1 2 6 3')
PHASE = parse('2 50 1011 0 1 pool double 20 1 11 1 greedy 1 2 extra 9 mesh shift 0 fifo 1 2 shape 2 8 1 auto')
SPILL = parse('2 8 1011 9 19 pool double 20 1 11 1 greedy 1 2 extra 9 mesh shift 0 oldest 3 2 shape 3 5 3 0')
MODES = ('sideband', 'packed')


def capture(c, packed, ordinal, binary=WATCH):
    flags = [] if ordinal is None else ['--slow-read', str(ordinal)]
    out, raw = batch_run(binary, [c], '--'+MODES[packed], *flags)
    events, raw = out.splitlines(), raw.splitlines()
    edges = check(c, events, packed=packed, slow_read=ordinal)
    report = audit(c, raw, events, packed=packed, slow_read=ordinal)
    require(not report['first'] and not report['changes'] and edges==report['edges'],
            'capture failed source check')
    return events, raw


def summarize(c, packed, ordinal, binary=WATCH):
    events, _ = capture(c, packed, ordinal, binary)
    work = list(route(c))
    reads, by_issue, beats, responses = [], {}, [], []
    index = 0
    for i, (line, (t, job, owner)) in enumerate(zip(events, origins(c, events, packed=packed),
                                                   strict=True)):
        op, *fields = line.split()
        if op=='reset':
            index = 0
        elif op=='issue':
            step = work[index]
            require(all(owner[k]==v for k,v in step.items()), 'route drift')
            delay = c.delay if index==ordinal else 1
            require(events[i-1]==f'latency {index} {delay}', 'misplaced delay')
            by_issue[t] = len(reads)
            reads.append(dict(job=job, index=index, delay=delay, issued=t, **step))
            index += 1
        elif op=='beat':
            beats.append([t, by_issue[owner['issued']], int(fields[0])])
        elif op in ('hold','take','hold-copy','discard','old','drop'):
            responses.append([t, by_issue[owner['issued']], op])
    require(index==len(work), 'missing final reads')
    _, clocks, *product = events[-1].split()
    return dict(clocks=int(clocks), product=list(map(int, product)), reads=reads,
                beats=beats, responses=responses)


def pair(c, ordinal, binary=WATCH):
    a, b = [summarize(c, p, ordinal, binary) for p in (False, True)]
    require(a['product']==b['product'], 'different products')
    for x, y in zip(a['reads'], b['reads'], strict=True):
        require({**x, 'issued':0}=={**y, 'issued':0}, 'different work or latency')
    return dict(stimulus=c.line().strip(), slow_read=ordinal, sideband=a, packed=b)


def study(binary=WATCH):
    # With the calendar enabled, only one side hits the long window.
    # Demand an exact trace match on that side when fixing its delay by read.
    for shift, packed, index in [(0,False,6), (-2,True,5)]:
        c = replace(WINDOW, shift=shift)
        old, raw = capture(c, packed, None, binary)
        new, control = capture(c, packed, index, binary)
        require(old==[s for s in new if not s.startswith('latency ')] and raw==control,
                'control did not reproduce window')
        result = pair(c, index, binary)
        print('read', index, *(result[k]['clocks'] for k in MODES))
    reset = pair(SPILL, 2, binary)
    for key in MODES:
        slow = [r for r in reset[key]['reads'] if r['delay']>1]
        require([(r['job'],r['issued'],r['round']) for r in slow]==[(0,8,1),(1,18,1),(2,28,1)],
                'spill across reset')
    data = {}
    for mask in ('1011','1','0111','1101','1110'):
        result = pair(replace(PHASE, mask=mask), 0, binary)
        print('READY', mask, *(result[k]['clocks'] for k in MODES))
        # The UI shares the input route across runs. Only issue times vary.
        data[mask] = {}
        for key in MODES:
            row = result[key]
            row['issues'] = [r['issued'] for r in row.pop('reads')]
            data[mask][key] = row
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--sweep', action='store_true')
    args = parser.parse_args()
    page = ROOT/'read.html'
    text = page.read_text()
    start = '<script id="samples" type="application/json">'
    before, body = text.split(start)
    _, after = body.split('</script>', 1)
    payload = json.dumps(study(), separators=(',',':'))
    updated = before + start + payload + '</script>' + after
    if args.check:
        require(text==updated, 'stale read explorer')
    else:
        page.write_text(updated)
    if args.sweep:
        from examples.read_panel import panel
        for n in (0, 1):
            for mask in ('1','1011'):
                print(n, mask, panel(WATCH, mask, n), flush=True)


if __name__=='__main__':
    main()
