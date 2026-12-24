"""Explore recovery deadlines with real split-k executions and synthetic inputs."""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from examples.reshape import BINARY, checked_bounds, expected, witness
from verify.restart_bound import phase_bound


def empty_queue(binary=BINARY):
    """The same incoming descriptor can see different latency ordinals."""
    args, opts = witness(2)
    opts['posted'] = ('address', 2, (1, 1, 64), '1')
    for edge in range(14):
        opts['reset'] = (edge,)
        j, result = checked_bounds(args, opts, binary)
        if j['commit'][0] != 1 or j['c'] != [10]:
            raise ValueError('missing replacement')
        # Deliberately wrong assumption: treat every X like power-on.
        naive = phase_bound((1,2,1,1), args[4], opts['posted'], '1', scratch=args[3])
        yield edge, j['stale'], naive, result


def chart(rows):
    """Render the short sweep without a plotting dependency."""
    parts = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 470" width="960" height="470" role="img" aria-labelledby="title detail">
<title id="title">Recovery time for fourteen reset clocks</title>
<desc id="detail">Reset at clock 5 takes 13 clocks to recover. At clock 7 the queue is also empty but recovery takes 76 clocks. Both produce 10.</desc>
<rect width="960" height="470" rx="14" fill="#102036"/>
<g font-family="DejaVu Sans, sans-serif" fill="#f3f7ff">
<text x="38" y="44" font-size="25" font-weight="bold">An empty queue can still remember a request</text>
<text x="39" y="75" font-size="16" fill="#bdcbdf">Same INT8 job  /  spill delays repeat 1, 1, 64  /  clocks after reset through publication</text>
<g font-size="15">
<rect x="40" y="98" width="20" height="13" fill="#56d6c4"/>
<text x="69" y="110">C++ recovery</text>
<path d="M224 104h27" stroke="#ffcc61" stroke-width="4"/>
<text x="261" y="110">Phase bound</text>
<path d="M415 104h35" stroke="#ff968b" stroke-width="3" stroke-dasharray="6 4"/>
<text x="459" y="110">Assume a fresh start</text>
<text x="913" y="110" text-anchor="end" fill="#bdcbdf">Coarse bound 272 (off scale)</text>''']
    for y in (0,20,40,60,80):
        top = 375-3*y
        parts.append(f'<path d="M72 {top}h852" stroke="#435770"/>')
        parts.append(f'<text x="59" y="{top+5}" text-anchor="end" fill="#bdcbdf">{y}</text>')
    for edge, carried, naive, row in rows:
        x = 108+60*edge
        h = 3*row.observed
        parts.append(f'<rect x="{x-17}" y="{375-h}" width="34" height="{h}" fill="#56d6c4"/>')
        parts.append(f'<path d="M{x-22} {375-3*row.phase}h44" stroke="#ffcc61" stroke-width="4"/>')
        parts.append(f'<text x="{x}" y="{375-h+20}" fill="#102036" text-anchor="middle">{row.observed}</text>')
        parts.append(f'<text x="{x}" y="399" text-anchor="middle">{edge}{"*" if carried else ""}</text>')
        parts.append(f'<path d="M{x-30} {375-3*naive}h60" stroke="#ff968b" stroke-dasharray="6 4" stroke-width="2"/>')
    parts.append('<text x="79" y="440">Reset clock</text><text x="920" y="440" text-anchor="end" fill="#bdcbdf">* One request outstanding at reset</text></g></g></svg>')
    return '\n'.join(parts)+'\n'


def sweep(binary=BINARY, descriptor=False, fetch=None, tags=None, defer=False, forecast=None, feedback=None):
    """Exhaust all serving 2-bit masks on five ports within a small domain."""
    total = exact = stale = mixed = hits = 0
    for read, write, step, ack, ready in product(('01','10','11'), repeat=5):
        for queued in (False, True):
            args = ([[2,3,1]], [[5,6],[7,8],[1,1]], 1,
                    35 if queued else 19, (read,write,step))
            opts = dict(descriptor=descriptor,fetch=fetch,tags=tags,defer=defer,forecast=forecast,feedback=feedback,
                            reset=(999,), posted=('address',2,(9,1,4),ack),
                        replace=('overlap',ready,[([[4,-1,2]], [[3],[2],[5]])],[1]))
            if queued:
                opts.update(queue=(2,(4,2),ack), refill='shared', lane='rr')
            # Pick the cut from the reference's old job, before any policy
            # can change execution. The second cut samples a live panel too.
            events = expected(*args, **opts)['events']
            w = next(t for t,e in enumerate(events) if e[0]=='W' and e[4])
            q = next(t for t,e in enumerate(events) if t>w and e[0]=='Q' and e[5]) if queued else w+1
            for edge, policy, mode in product((w+1,q+1), ('address','global','forward','retain'),
                                              ('drain','overlap')):
                opts.update(reset=(edge,), posted=(policy,*opts['posted'][1:]),
                            replace=(mode,*opts['replace'][1:]))
                j, result = checked_bounds(args, opts, binary)
                if j['commit'][0] != 1 or j['c'] != [20] or j['stale'] != 1:
                    raise ValueError((args,opts,result))
                total += 1
                exact += result.phase == result.observed
                stale += j['stale']
                mixed += j['events'][edge+1][0] == 'D'
                hits += any(e[0] in ('Y','K') for e in j['events'])
    print(total, 'runs,', exact, 'exact,', stale, 'stale spill returns,',
          mixed, 'mixed drains,', hits, 'runs with bypass')
    if (total, mixed) != (7776,1944) or not hits:
        raise ValueError('lost reset or bypass coverage')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, default=BINARY)
    parser.add_argument('--sweep', action='store_true')
    parser.add_argument('--descriptor', action='store_true', help='charge setup in the sweep only')
    parser.add_argument('--forecast')
    parser.add_argument('--feedback',type=int)
    parser.add_argument('--defer',action='store_true')
    parser.add_argument('--tags',type=int,nargs=3,metavar=('COUNT','FIRST','SECOND'))
    parser.add_argument('--fetch', type=int, help='descriptor response delay in the sweep')
    parser.add_argument('--refresh', action='store_true', help='rewrite the tracked figure')
    args = parser.parse_args()
    rows = list(empty_queue(args.binary))
    svg = Path(__file__).with_suffix('.svg')
    if args.refresh:
        svg.write_text(chart(rows), encoding='utf-8')
    elif svg.read_text(encoding='utf-8') != chart(rows):
        raise ValueError('review deadline.svg against the new traces')
    print('reset  carried  naive  observed  phase  coarse')
    for edge, carried, naive, row in rows:
        print(f'{edge:5} {carried:8} {naive:6} {row.observed:9} {row.phase:6} {row.coarse:7}')
    if args.sweep:
        sweep(args.binary,args.descriptor,args.fetch,args.tags,args.defer,args.forecast,args.feedback)
