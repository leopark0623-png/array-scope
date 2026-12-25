"""Compare reset acceptance, scalar staging and publication on a shared port."""
from argparse import ArgumentParser
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.setup_port import checked_bounds, fixture, monitor
from verify.reset_graph import Port, explore

DATA = ROOT / 'examples/commit-data.js'
READY = ('1', '00001')
DEMO = ((2,2), '01011', 2)
TARGETS = (-16256, 16129)


def acceptance(spans, gap):
    """A reset exactly on the scheduled V edge wins."""
    if type(gap) is not int or gap < 1:
        raise ValueError('positive reset gap required')
    return tuple(gap <= span for span in spans)


def replay(config, ready, resets, side):
    delays, mask, timeout = config
    args, opts = fixture(delays, resets, mask, 'rr', timeout if side else None)
    jobs = [([[-128 if i%2 == 0 else 127]], [[127]]) for i in range(len(resets))]
    opts['replace'] = ('drain', ready, jobs, [1]*len(jobs))
    job, _ = checked_bounds(args, opts)
    monitor(job, mask, 'rr')
    generation, clock = job['commit']
    if (not generation or job['returns'] or job['bytes']['R'] or job['bytes']['W']
            or generation != sum(t <= clock for t in resets)
            or job['c'] != [TARGETS[(generation-1)%2]]):
        raise ValueError('unexpected spill, generation or product')
    return job


def audit_trace(events, delays, ready, incoming=None):
    """Recover the post-X port for every possible cut in one C++ trace.

    Retain old reply order and advance the due count through the reset.
    Only the final uninterrupted suffix is returned.
    """
    pending = {}
    prefer = False
    cuts = []
    stage = 0
    last = None
    for t, e in enumerate(events):
        op = e[0]
        tags = sorted(pending, key=pending.get)
        cut = Port(prefer, tuple((max(0, pending[tag][0]-t-1), tag) for tag in tags))
        if op == 'X':
            last = ((t+1) % 5, cut)
            stage = 0
            cuts.clear()
            continue
        cuts.append(cut)
        if op == 'G' and stage == 0:
            if e[4]:
                pending[e[3]] = (t+delays[e[2]//8],t)
                prefer = True
            if e[6]:
                del pending[e[5]]
                prefer = False
        elif pending or op != 'IABTMCV'[stage]:
            raise ValueError(f'clock {t} invalid scalar stage')
        elif stage < 6:
            stage += 1
        else:
            fire = int(ready[t%len(ready)])
            if e[4] != fire or bool(fire) != (t == len(events)-1):
                raise ValueError(f'clock {t} publication handshake')
    if incoming is not None and incoming != last:
        raise ValueError('wrong phase or pending replies after reset')
    if not events or events[-1][0] != 'V':
        raise ValueError('missing publication')
    return cuts


def check_side(config, ready, state, visit, side):
    job = replay(config, ready, visit.resets, side)
    cuts = audit_trace(job['events'], config[0], ready, (state.phase, state[1+side]))
    if (job['commit'][0] != len(visit.resets) or len(cuts) != visit.spans[side]
            or len(visit.children) != min(visit.spans)):
        raise ValueError('wrong common reset horizon')
    for gap, child in enumerate(visit.children,1):
        if child[1+side] != cuts[gap-1] or child.phase != (state.phase+gap)%5:
            raise ValueError(('bad successor',visit.resets,gap,side))
    return job


def check_boundary(config, ready, state, visit):
    """Check the final common X, both ends of the split window and one late X."""
    for i in (0,1):
        check_side(config, ready, state, visit, i)
    a,b = sorted(visit.spans)
    for gap in sorted({a,a+1,b,b+1}):
        path = visit.resets + (visit.resets[-1]+gap,)
        for side, taken in enumerate(acceptance(visit.spans,gap)):
            job = replay(config, ready, path, side)
            generation, clock = job['commit']
            if generation != len(visit.resets)+int(taken):
                raise ValueError(('wrong reset acceptance',path,side))
            if not taken and clock != path[-2]+visit.spans[side]:
                raise ValueError('later reset changed completed output')


def configs():
    path = ROOT / 'examples/reset-graph.js'
    data = json.loads(path.read_text(encoding='utf-8').split(' = ',1)[1].strip().rstrip(';'))
    return [(tuple(r['delays']),r['mask'],r['h']) for r in data if r['worst'] <= 3]


def study(ready, full):
    cache = {}
    total = edges = over = splits = peak = 0
    for config in configs():
        delays, mask, h = config
        graph = explore(*config, ready=ready)
        total += len(graph)
        edges += sum(len(v.children) for v in graph.values())
        fast = min(graph, key=lambda s: graph[s].penalty)
        slow = max(graph, key=lambda s: graph[s].penalty)
        most = graph[slow].penalty
        peak = max(peak,most)
        over += most > 3
        splits += most != 0 or graph[fast].penalty != 0
        for state in dict.fromkeys((slow,fast)):
            check_boundary(config,ready,state,graph[state])
        if full:
            for state,v in graph.items():
                p = state.phase
                for side,k in enumerate((1,h)):
                    key = (delays,mask,k,p,state[1+side])
                    # Another peer can require a longer common prefix.
                    if key not in cache or len(v.resets) == 1:
                        job = check_side(config,ready,state,v,side)
                        # Store all local successors even beyond this peer's V.
                        cache[key] = audit_trace(job['events'],delays,ready)
                    cuts = cache[key]
                    if len(cuts) != v.spans[side] or any(
                            c[1+side]!=cuts[i] or c.phase!=(p+i+1)%5
                            for i,c in enumerate(v.children)):
                        raise ValueError('inconsistent projected edge')
    if full:
        print('C++ local suffixes',len(cache))
    return dict(ready=ready,states=total,edges=edges,over=over,splits=splits,peak=peak)


def example(ready, second):
    if ready not in READY or type(second) is not int or not 2 <= second <= 21:
        raise ValueError('use a known sink and a second reset at 2..21')
    traces = []
    for side in (0,1):
        j = replay(DEMO, ready, (1,second), side)
        line = ''.join('w' if e[0]=='V' and not e[4] else e[0] for e in j['events'])
        traces.append(dict(line=line,commit=j['commit'],value=j['c'][0],
                           discarded=j['discarded_bytes']))
    return traces


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--reset',type=int)
    p.add_argument('--full',action='store_true')
    args = p.parse_args()
    if args.reset is not None:
        if args.full or not 2 <= args.reset <= 21:
            p.error('use --reset 2..21 without --full')
        for ready in READY:
            print(ready,example(ready,args.reset))
    else:
        summaries = [study(r,args.full) for r in READY]
        for row in summaries:
            print(row)
        data = dict(summary=summaries, traces={r:[example(r,x) for x in range(2,22)] for r in READY})
        content = 'const commitWindow = ' + json.dumps(data,separators=(',',':')) + ';\n'
        if args.write:
            DATA.write_text(content,encoding='utf-8')
        if args.check and DATA.read_text(encoding='utf-8') != content:
            raise SystemExit('stale commit window data')
