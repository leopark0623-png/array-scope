"""Check repeated resets and replay graph witnesses in the C++ accelerator."""
from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.issue_guard import CAP, DELAYS, TEST, guard, tune
from examples.setup_port import checked_bounds, fixture, monitor
from verify.reset_graph import Port, explore

DATA = ROOT / 'examples/reset-graph.js'


def observe(events, delays, end):
    """Reconstruct surviving tags at clock end from accepted trace events."""
    outstanding = {}
    reply_first = False
    for clock, event in enumerate(events[:end]):
        if event[0] == 'X':
            continue
        if event[0] != 'G':
            raise ValueError('early activation')
        if event[4]:
            outstanding[event[3]] = (clock+delays[event[2]//8], clock)
            reply_first = True
        if event[6]:
            del outstanding[event[5]]
            reply_first = False
    order = sorted(outstanding, key=outstanding.get)
    return Port(reply_first, tuple((max(0,outstanding[tag][0]-end), tag)
                                   for tag in order))


def check_local(delays, mask, state, visit, side, h):
    """One complete suffix also contains every prefix up to the next reset."""
    resets = visit.resets
    args, opts = fixture(delays, resets, mask, 'rr', None if h == 1 else h)
    job, bound = checked_bounds(args, opts)
    monitor(job, mask, 'rr')
    events = job['events']
    start = resets[-1]+1
    if job['c'] != [-16256] or job['commit'][0] != len(resets):
        raise ValueError('wrong generation or product')
    if bound.observed != visit.spans[side] or start % 5 != state.phase:
        raise ValueError(('recovery mismatch', delays, mask, h, resets))
    if observe(events, delays, start) != state[1+side]:
        raise ValueError(('wrong incoming port state', resets, side))
    if ''.join(e[0] for e in events[-7:]) != 'IABTMCV':
        raise ValueError('unexpected publication tail')
    for offset, child in enumerate(visit.children):
        # Replace the edge at start+offset with X. No grants on X.
        cut = start+offset
        after = observe(events[:cut]+[['X']], delays, cut+1)
        if after != child[1+side] or child.phase != (cut+1)%5:
            raise ValueError(('transition mismatch', resets, side, offset))
    return events


def replay(delays, mask, h, state, visit):
    return [check_local(delays,mask,state,visit,i,k) for i,k in enumerate((1,h))]


def audit_all(graph, delays, mask, h, seen):
    """Share identical local suffix checks across peers and mask rotations."""
    for state, visit in graph.items():
        phase = state.phase
        calendar = mask[phase:]+mask[:phase]
        for i, k in enumerate((1,h)):
            key = (delays, calendar, state[1+i], k)
            if key not in seen or len(visit.resets) == 1:
                check_local(delays, mask, state, visit, i, k)
                seen.add(key)


def survey(full=False):
    records = []
    seen = set()
    for delays in product(DELAYS, repeat=2):
        h = tune(delays)
        if h == 1:
            continue
        for mask in TEST:
            if guard(delays,mask,h) == 1:
                continue
            graph = explore(delays,mask,h)
            if full:
                audit_all(graph,delays,mask,h,seen)
            peak = max(graph, key=lambda s:graph[s].penalty)
            first = next((s for s,v in graph.items() if v.penalty > CAP), None)
            witness = first or peak
            traces = replay(delays, mask, h, witness, graph[witness])
            if peak != witness:
                replay(delays, mask, h, peak, graph[peak])
            record = dict(delays=delays, mask=mask, h=h, states=len(graph),
                          depth=max(len(v.resets) for v in graph.values()),
                          worst=graph[peak].penalty, resets=graph[witness].resets,
                          spans=graph[witness].spans)
            # Only accepted transfers and reset edges for the compact viewer.
            record['paths'] = [transfers(events) for events in traces]
            records.append(record)
    if full:
        print('distinct local suffixes checked',len(seen))
    return records


def transfers(events):
    result = []
    for t, e in enumerate(events):
        if e[0] == 'G' and e[4]:
            result.append([t,'AB'[e[2]//8],e[3]])
        elif e[0] == 'G' and e[6]:
            result.append([t,'s' if e[1]!=e[7] else 'ab'[e[8]//8],e[5]])
    return result


def compare_previous(records):
    """Apply the stronger fallback to the frozen two-reset comparison."""
    data = (ROOT / 'examples/guard-data.js').read_text(encoding='utf-8')
    rows = json.loads(data.split(' = ',1)[1].strip().rstrip(';'))
    settings = {(*r['delays'],r['mask']):r for r in records}
    eligible = {(a,b,m) for a,b,m,_,h,*_ in rows if h > 1}
    if settings.keys() != eligible or len(rows) != 480:
        raise ValueError('inconsistent two-reset table')
    totals = []
    for a,b,m,_,h,_,_,eager,trial,_ in rows:
        if h > 1:
            record = settings[a,b,m]
            if h != record['h'] or trial[6] > record['worst']:
                raise ValueError('two-reset penalty missing from graph')
            if record['worst'] > CAP:
                h = 1
        totals.append(eager if h == 1 else trial)
    return tuple(map(sum,zip(*totals)))[:4]


def main():
    parser = ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--check',action='store_true')
    action.add_argument('--write',action='store_true')
    action.add_argument('--case',nargs=3,metavar=('A','B','MASK'))
    parser.add_argument('--peak',action='store_true',help='replay maximum penalty with --case')
    parser.add_argument('--full',action='store_true')
    opts = parser.parse_args()
    if opts.case:
        if opts.full:
            parser.error('use --full with the survey')
        try:
            a,b,mask = opts.case
            delays = (int(a),int(b))
            h = guard(delays,mask,tune(delays))
            if h == 1:
                parser.error('already eager under the two-reset policy')
        except ValueError as exc:
            parser.error(str(exc))
        graph = explore(delays,mask,h)
        peak = max(graph, key=lambda s:graph[s].penalty)
        state = peak if opts.peak else next((s for s,v in graph.items() if v.penalty > CAP), peak)
        visit = graph[state]
        print('states',len(graph),'peak penalty',graph[peak].penalty,
              'selected H',1 if graph[peak].penalty > CAP else h)
        print('shortest failure' if not opts.peak and visit.penalty > CAP else 'peak example',
              visit.resets, 'spans',visit.spans)
        for name, events in zip(('eager','candidate'), replay(delays,mask,h,state,visit)):
            print(name,transfers(events),'publish',len(events)-1)
        return
    if opts.peak:
        parser.error('--peak requires --case')
    rows = survey(opts.full)
    print('two-reset totals (clocks, stale, cancelled, idle)', compare_previous(rows))
    print('settings', len(rows), 'states',sum(r['states'] for r in rows),
          'rejected',sum(r['worst']>CAP for r in rows),
          'peak penalty',max(r['worst'] for r in rows))
    data = 'const resetGraph = ' + json.dumps(rows,separators=(',',':')) + ';\n'
    if opts.write:
        DATA.write_text(data, encoding='utf-8')
    if opts.check and DATA.read_text(encoding='utf-8') != data:
        raise SystemExit('stale reset graph replay')


if __name__ == '__main__':
    main()
