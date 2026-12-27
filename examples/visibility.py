"""Measure fault visibility at finite horizons against independent byte predictions."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import combinations
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.reset_origin import BASE, instrument, measure, reference, require, run, workload
from verify.visibility import Watch, audit, HEADER

DATA = ROOT/'examples'/'visibility-data.js'


def scenario(period, resets=()):
    if period not in (5,8):
        raise ValueError('expected period 5 or 8')
    return replace(BASE, service=('1','1'+'0'*(period-1)), resets=resets)


def inspect(source, binary, cfg, *, check_clean=False, export=None):
    args, opts, baseline = source
    expected = list(reference(args, opts, cfg))
    faulty = run(*args, **opts, observe='data', binary=binary, capture=cfg.prefix(),
                 service=cfg.service, peer=cfg.peer, sink_bits=8)
    require(faulty['c'] == baseline['c'], 'matrix changed')
    if check_clean:
        job = measure(*source, cfg)
        require(job['beats'] == expected, 'reference failed on clean stream')
    origin = faulty['origin']
    actual = faulty['beats']
    first = next((t for t,(a,b) in enumerate(zip(expected, actual)) if a != b), None)
    healthy, watch = Watch(cfg), Watch(cfg)
    deadlines = []
    for t, beat in enumerate(expected):
        reset = t in cfg.resets
        state = healthy.step(t, reset, beat)
        require(state in ('clear','pending'), f'false positive at {t}')
        if state == 'pending' and reset and healthy.origin == origin and first is not None and t < first:
            deadlines.append([t,healthy.deadline])
    require(healthy.status == 'clear', 'unfinished reference capture')
    for t, beat in enumerate(actual):
        state = watch.step(t, t in cfg.resets, beat)
        if first is not None and origin <= t < first:
            require(state == 'pending', 'short capture incorrectly resolved')
    require(watch.alarm == first, f'first mismatch differs for {cfg.resets}')
    if first is None:
        require(origin < 0 and len(expected)==len(actual) and watch.status=='clear',
                'hidden activation or truncated run')
        return None
    require(watch.status=='protocol' and watch.origin == origin and first <= watch.deadline,
            'bad origin, timeout or missed protocol error')
    require(expected[first][0]==0 and actual[first][0]==faulty['skipped_bytes'],
            'unexpected byte offset')
    require(deadlines and deadlines[-1][1] == watch.deadline, 'deadline changed')
    if export is not None:
        export.append(HEADER)
        for t, beat in enumerate(actual):
            export.append(','.join(map(str,[t, int(t in cfg.resets), *beat])))
        require(audit(cfg, iter(export))['alarm'] == first, 'round trip failed')
    return dict(resets=cfg.resets, origin=origin, first=first, deadline=watch.deadline,
                revisions=deadlines, predicted=expected[first], observed=actual[first],
                publication_clocks=faulty['publication_clocks'], stream_clocks=len(actual))


def summarize(rows):
    histogram = Counter(r['first']-r['origin'] for r in rows)
    longest = max(rows, key=lambda r:r['first']-r['origin'])
    return dict(active=len(rows), delays=sorted(histogram.items()), longest=longest,
                held=sum(not r['observed'][3] for r in rows),
                after_publish=sum(r['first']>=r['publication_clocks'] for r in rows),
                max_budget=max(r['deadline']-r['origin'] for r in rows),
                min_slack=min(r['deadline']-r['first'] for r in rows))


def sweep(period, binary):
    source = workload()
    hits = []
    triples = []
    for edges in combinations(range(92),2):
        case = inspect(source, binary, scenario(period, edges), check_clean=True)
        if case is None:
            continue
        hits.append(case)
        # One consecutive-reset pair per interrupted prefix. Place the
        # third reset on the exact edge where the pair would first fail.
        a,b = edges
        if b == a+1 and case['origin'] == a:
            cfg = scenario(period, (a,b,case['first']))
            extra = inspect(source, binary, cfg, check_clean=True)
            require(extra and extra['origin']==a and extra['first'] > case['first'],
                    'third reset did not postpone the alarm')
            triples.append(extra)
    result = dict(pairs=summarize(hits), triples=summarize(triples))
    for group, data in result.items():
        print(period,group,data,flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--case', nargs='+', type=int, metavar='N',
                      help='response period (5 or 8) followed by two or three reset clocks')
    mode.add_argument('--audit', type=int, choices=(5,8), help='audit a CSV stream from stdin')
    parser.add_argument('--csv', action='store_true', help='export a failing --case to stdout')
    args = parser.parse_args()
    if args.csv and not args.case:
        parser.error('--csv requires --case')
    if args.audit:
        try:
            print(json.dumps(audit(scenario(args.audit), sys.stdin)))
        except ValueError as exc:
            parser.error(str(exc))
        return
    with TemporaryDirectory() as folder:
        if args.case:
            period,*edges = args.case
            if (period not in (5,8) or len(edges) not in (2,3) or
                    sorted(set(edges)) != edges or not 0 <= edges[0] < edges[-1] < 8192):
                parser.error('expected period and two or three increasing reset clocks')
            cfg = scenario(period, tuple(edges))
            lines = [] if args.csv else None
            result = inspect(workload(), instrument(folder), cfg, check_clean=True, export=lines)
            if args.csv and not lines:
                parser.error('no mismatch to export')
            print('\n'.join(lines) if args.csv else json.dumps(result, indent=2))
            return
        binary = instrument(folder)
        with ProcessPoolExecutor(max_workers=2) as pool:
            jobs = {p:pool.submit(sweep,p,binary) for p in (5,8)}
            result = {p:job.result() for p,job in jobs.items()}
        lines = []
        late = inspect(workload(), binary, scenario(8,(75,88)), check_clean=True, export=lines)
        require((late['publication_clocks'],late['first']) == (92,105), 'late example changed')
        capture = DATA.with_name('late_sink.csv')
        csv = '\n'.join(lines)+'\n'
        if args.write:
            capture.write_text(csv)
        require(capture.read_text() == csv, 'stale late alarm capture')
    js = 'const visibilityData = '+json.dumps(result,separators=(',',':'))+';\n'
    if args.write:
        DATA.write_text(js)
    require(DATA.read_text()==js, 'stale visibility results')


if __name__ == '__main__':
    main()
