"""Budget three blocked transfers across up to two ordered responses."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.sink_stall import STARTS, baseline, direct, merged, policy, require, verify
from examples import output_buffer as single

DATA = ROOT/'examples/split_stall-data.js'
PREFIX = 'const splitStudy = '
MODES = ('--split','--split-buffer')


PHASE_DATA = ROOT / 'examples' / 'phase_bounds.js'
PHASE_PREFIX = 'const phaseBounds = '


def encode(grid):
    # Keep separate replayable witnesses for the two absolute finishes.
    def entry(row, offset):
        end, a, b, mask, code = row[offset:offset+5]
        return [end, mask, code, *[x for x in (a, b) if x >= 0]]

    return PHASE_PREFIX + '[\n' + ',\n'.join(
        json.dumps([s, *[[entry(r, 0), entry(r, 5)] for r in rows]])
        for s, rows in zip(STARTS, grid, strict=True)) + '\n];\n'


def holds(code):
    if type(code) is not int or code < -1:
        raise ValueError('invalid hold code')
    if code==-1:
        return -1,1,None
    high,low = divmod(code,24)
    first,length = low%8,1+low//8
    if high==0:
        return first,length,None
    second,repeat = (high-1)%8,1+(high-1)//8
    if first>=second or length+repeat>3:
        raise ValueError('invalid word order or pause budget')
    return first,length,(second,repeat)


def patterns():
    # Enumerate stimuli independently of the search witness packing.
    yield -1,1,None
    for i,d in product(range(8),range(1,4)):
        yield i,d,None
    for i,j in combinations(range(8),2):
        for a,b in [(1,1),(1,2),(2,1)]:
            yield i,a,(j,b)


def fixed(case):
    s,mask,output,(first,length,second) = case
    return direct((s,mask,first),length,output,second)


def audit(workers):
    total = 0
    with ProcessPoolExecutor(workers) as pool:
        for output in (False,True):
            for start,limit in [(24,0),(93,0)]:
                cases = product([start],[0],[output],patterns())
                group = list(pool.map(fixed,cases))
                require(len(group)==109,'missing stimuli')
                for phase,row in enumerate(merged((start,limit),MODES[output])):
                    j,p,c = zip(*(v[phase] for v in group))
                    require((row[0],row[5],row[10])==(max(j),max(p),sum(c)),'unmerged mismatch')
                    total += row[10]
                print(output,start,total,'cumulative unmerged runs',flush=True)


def witness(src,start,entry,output):
    end,phase,mask,code,*edges = entry
    first,length,second = holds(code)
    return verify(src,start,phase,tuple(edges),mask,first,length,output,second)


def query(case):
    s,output = case
    return merged((s,8),MODES[output])


def placement(src,one,two,output):
    """Zero-based reply IDs. Equal IDs mean one continuous pause."""
    if any(type(x) is not int or not 0<=x<8 for x in (one,two)):
        raise ValueError('expected reply indices 0 through 7')
    first = min(one,two)
    duration = 3 if one==two else (1 if one<two else 2)
    second = None if one==two else (max(one,two),3-duration)
    return verify(src,48,3,(29,84),40,first,duration,output,second)


def study(grids):
    src = baseline()
    tables = []
    cases = []
    for output,grid in zip((False,True),grids,strict=True):
        table = single.collect(src,grid,output,check=witness,modes=MODES)
        tables.append(table)
        old = single.load()['tables'][output]
        for a,b in zip(old,table,strict=True):
            require(a[0]==b[0] and a[3]<b[3] and all(a[i][0]<=b[i][0] for i in (1,2)),
                    'expanded schedule lost an extreme')
        print('larger joint and peer maxima by start',
              [sum(a[i][0]<b[i][0] for a,b in zip(old,table)) for i in (1,2)])
        print('peer bounds for joint limits 145 to 150',single.bounds(table))
        group = []
        for one,two in product(range(8),repeat=2):
            r = placement(src,one,two,output)
            group.append({k:r[k] for k in ('held','grants','accepted','deliveries','peer','joint')})
        cases.append(group)
    return dict(tables=tables,cases=cases)


def load():
    return json.loads(DATA.read_text().removeprefix(PREFIX).removesuffix(';\n'))


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--workers',type=int,choices=range(1,9),default=4)
    group = cli.add_mutually_exclusive_group()
    group.add_argument('--write',action='store_true')
    group.add_argument('--audit',action='store_true')
    group.add_argument('--replay',nargs=4,metavar=('MODE','LIMIT','ARRIVAL','METRIC'))
    group.add_argument('--place',nargs=3,metavar=('MODE','ONE_CLOCK_REPLY','TWO_CLOCK_REPLY'))
    args = cli.parse_args()
    if args.audit:
        audit(args.workers)
    elif args.replay or args.place:
        try:
            if args.replay:
                mode,limit,arrival,metric = args.replay
                run = single.replay_case(load(),mode,int(limit),int(arrival),metric,check=witness)
            else:
                mode,one,two = args.place
                if mode not in ('direct','buffer'):
                    raise ValueError('expected direct or buffer')
                run = placement(baseline(),int(one)-1,int(two)-1,mode=='buffer')
            print(json.dumps(run,indent=2))
        except ValueError as exc:
            cli.error(str(exc))
    else:
        with ProcessPoolExecutor(args.workers) as pool:
            grids = [list(pool.map(query,product(STARTS,[output]))) for output in (False,True)]
        data = PREFIX+json.dumps(study(grids),separators=(',',':'))+';\n'
        if args.write:
            PHASE_DATA.write_text(encode(grids[1]))
            DATA.write_text(data)
        else:
            require(PHASE_DATA.read_text()==encode(grids[1]),'stale phase bounds')
            require(DATA.read_text()==data,'stale split stall study')
