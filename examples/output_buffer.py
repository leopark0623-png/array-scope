"""Compare read slot retention and a one-word fall-through buffer."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.sink_stall import STARTS, baseline, direct, merged, policy, require, verify

DATA = ROOT/'examples/output_buffer-data.js'
PREFIX = 'const outputStudy = '
MODES = ('--burst','--buffer')


def fixed(case):
    start,mask,code,output = case
    return direct((start,mask,code%8 if code>=0 else -1),max(1,1+code//8),output)


def audit(workers):
    total = 0
    with ProcessPoolExecutor(workers) as pool:
        for output in (False,True):
            for start,limit in [(0,0),(21,1),(48,1),(93,0)]:
                masks = [m for m in range(256) if m.bit_count()<=limit]
                group = list(pool.map(fixed,product([start],masks,range(-1,24),[output])))
                for phase,r in enumerate(merged((start,limit),MODES[output])):
                    j,p,c = zip(*(v[phase] for v in group))
                    require((r[0],r[5],r[10])==(max(j),max(p),sum(c)),'unmerged mismatch')
                    total += r[10]
                print(output,start,total,'cumulative unmerged runs',flush=True)


def witness(src,start,entry,output):
    end,phase,mask,code,*edges = entry
    require(-1<=code<24,'invalid hold code')
    index = -1 if code<0 else code%8
    duration = 1 if code<0 else code//8+1
    return verify(src,start,phase,tuple(edges),mask,index,duration,output)


def collect(src,grid,output,*,check=witness,modes=MODES):
    table = []
    visits = 0
    for s,rows in zip(STARTS,grid,strict=True):
        peaks = [[],[]]
        for phase,row in enumerate(rows):
            visits += row[11]
            for k,metric in enumerate(('joint','peer')):
                end,a,b,mask,code = row[k*5:k*5+5]
                require(a==b==-1 or (0<=a<row[0] and (b==-1 or a<b<row[0])),'reset')
                entry = [end,phase,mask,code,*[x for x in (a,b) if x>=0]]
                run = check(src,s,entry,output)
                require(run[metric]==end,'incorrect extreme')
                peaks[k].append(entry)
        table.append([s,*(max(items,key=lambda v:v[0]) for items in peaks),
                      sum(row[10] for row in rows)])
    print(modes[output],sum(r[3] for r in table),'histories',visits,'state visits')
    return table


def query(case):
    s,output = case
    return merged((s,8),MODES[output])


def bounds(table):
    # Search horizon ends at 94 for a peer limit of 65.
    result = []
    for limit in range(145,151):
        choices = policy(table,limit)
        peak = max((r[2][0]-t if r else 999) for t,r in enumerate(choices))
        result.append(peak if peak<=65 else None)
    return result


def study(grids):
    src = baseline()
    tables = [collect(src,grid,bool(output)) for output,grid in enumerate(grids)]
    cases = [[verify(src,24,3,(29,84),4,0 if d else -1,d or 1,output)
              for d in range(4)] for output in (False,True)]
    for table in tables:
        print('peer bound for joint limits 145 to 150',bounds(table))
    return dict(tables=tables,cases=cases)


def replay_case(data,mode,limit,arrival,metric,*,check=witness):
    if (mode not in ('direct','buffer') or type(limit) is not int or not 145<=limit<=150
            or type(arrival) is not int or not 0<=arrival<=54 or metric not in ('joint','peer')):
        raise ValueError('expected direct or buffer, limit 145-150, arrival 0-54 and joint or peer')
    output = mode=='buffer'
    table = data['tables'][output]
    row = policy(table,limit)[arrival]
    if row is None or row[2][0]-arrival>65:
        raise ValueError('no start meets both limits at this arrival')
    w = row[1 if metric=='joint' else 2]
    run = check(baseline(),row[0],w,output)
    require(run[metric]==w[0],'incorrect replay')
    return dict(mode=mode,arrival=arrival,turnaround=run['peer']-arrival,**run)


def load():
    return json.loads(DATA.read_text().removeprefix(PREFIX).removesuffix(';\n'))


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--workers',type=int,choices=range(1,9),default=4)
    group = cli.add_mutually_exclusive_group()
    group.add_argument('--write',action='store_true')
    group.add_argument('--audit',action='store_true')
    group.add_argument('--replay',nargs=4,metavar=('MODE','LIMIT','ARRIVAL','METRIC'))
    args = cli.parse_args()
    if args.audit:
        audit(args.workers)
    elif args.replay:
        mode,limit,arrival,metric = args.replay
        try:
            print(json.dumps(replay_case(load(),mode,int(limit),int(arrival),metric),indent=2))
        except ValueError as exc:
            cli.error(str(exc))
    else:
        with ProcessPoolExecutor(args.workers) as pool:
            grids = [list(pool.map(query,product(STARTS,[output]))) for output in (False,True)]
        data = PREFIX+json.dumps(study(grids),separators=(',',':'))+';\n'
        if args.write:
            DATA.write_text(data)
        else:
            require(DATA.read_text()==data,'stale output study')
