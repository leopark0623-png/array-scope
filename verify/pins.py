"""Convert inspected stream tiles into isolated, software-checked mesh stimuli."""
from itertools import groupby
import re

from . import edges, tap
from .edges import require
from .lineage import locate


def pack(values):
    valid = sum(1 << i for i,x in enumerate(values) if x is not None)
    data = sum((x & 255) << (8*i) for i,x in enumerate(values) if x is not None)
    return valid,data


def vectors(case):
    out = [str(edges.validate(case))]
    for e in case['epochs']:
        a,b = e['a'],e['b']
        h,k,w = len(a),len(b),len(b[0])
        s = 0
        for bit in 'R'+e['enable']:
            go = bit=='1'
            wv,west = pack([row[s-i] if go and 0<=s-i<k else None for i,row in enumerate(a)])
            nv,north = pack([b[s-j][j] if go and 0<=s-j<k else None for j in range(w)])
            out.append(f"{int(bit=='R')} {int(go)} {h} {w} {wv:x} {nv:x} {west:x} {north:x}")
            s += go
    return '\n'.join(out)+'\n'


def verify_boundary(case, source):
    """Check unpacked lanes against geometric prefixes and a fresh C++ probe."""
    clocks = edges.validate(case)
    rows = source.split('\n')
    require(len(rows)==clocks+2 and rows[0]==str(clocks) and rows[-1]=='','bad pin count')
    p = case['size']
    cpp = edges.drive(case)
    report = edges.compare(case,cpp)
    require(report['first'] is None,'standalone C++ probe diverged')
    for t,(line,(epoch,control,_,grid,_)) in enumerate(zip(rows[1:-1],report['frames'])):
        error = f'bad pins at replay clock {t}'
        require(re.fullmatch(r'[01] [01] [1-9][0-9]? [1-9][0-9]?( (0|[1-9a-f][0-9a-f]{0,31})){4}',line),error)
        x = line.split()
        e = case['epochs'][epoch]
        go = control=='1'
        require(tuple(map(int,x[:4]))==(control=='R',go,len(e['a']),len(e['b'][0])),error)
        wv,nv,west,north = [int(v,16) for v in x[4:]]
        for mask,bus,indices,field in [(wv,west,range(0,p*p,p),0),(nv,north,range(p),2)]:
            require(mask < 1<<p and bus < 1<<(8*p),error)
            for i,idx in enumerate(indices):
                raw = (bus>>(8*i)) & 255
                actual = [mask>>i & 1,raw-256 if raw>=128 else raw]
                require(actual==(grid[idx][field:field+2] if go else [0,0]),error)
    return cpp


def replay(run, jobs, path=None):
    """Map mesh-only replay clocks to the original stream. Call the bus audit first."""
    panels = {}
    issue = locate(run,jobs,path,operands=panels)
    d = run['size']
    case = dict(size=d,epochs=[])
    absolute,tiles = [],[]
    rows = [edges.HEADER]

    def sample(clock,cells):
        t = len(absolute)
        absolute.append(clock)
        for pos,cell in enumerate(cells):
            rows.append(','.join(map(str,[t,*divmod(pos,d),*cell])))

    def key(f):
        return f['generation'],f['tile']

    for (g,tile),group in groupby(run['inspection'],key):
        frames = list(group)
        i,j = frames[0]['origin']
        a,b = jobs[min(g,len(jobs)-1)]
        mask = ''.join('1' if run['trace'][f['cycle']]['phase']=='mac' else '0' for f in frames)
        case['epochs'].append(dict(a=a[i:i+d],b=[row[j:j+d] for row in b],enable=mask))
        tiles.append(dict(generation=g,tile=tile,origin=[i,j],panels=panels[g,tile]))
        sample(None,[[0]*5]*(d*d))  # Local clear. No controller sample was taken here.
        for f in frames:
            sample(f['cycle'],f['cells'])

    pins = vectors(case)
    probe = verify_boundary(case,pins)
    observed = '\n'.join(rows)+'\n'
    result = edges.compare(case,observed)
    first = result['first']
    if issue is None:
        require(first is None and probe==observed,'clean replay disagrees')
    else:
        require(first and absolute[first['clock']]==issue['cycle'] and
                all(issue[k]==first[k] for k in ('row','col','fields','expected','observed')),
                'first divergence moved')
    result['stream'] = dict(absolute=absolute,tiles=tiles,issue=issue,cycles=len(run['trace']))
    if 'boundary' in run:
        summary,actual = tap.audit(run,result)
        if not summary['input_errors']:
            require(actual==pins,'packed capture disagrees with stimulus')
        result['tap'] = summary
    return result,pins,observed
