"""Check array sizing under every placement of up to two missing read slots."""
import argparse
import csv
import io
import itertools
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from phase import Calendar
from verify.edges import require

SOURCE = ROOT/'examples/scale-24x16x24.txt'


def calendar(holes):
    require(len(holes)<=2 and all(type(h) is int and 0<=h<64 for h in holes)
            and len(set(holes))==len(holes),'provide up to two distinct indices in 0..63')
    return Calendar(''.join('0' if i in holes else '1' for i in range(64)))


def predict(port,p,stage,rows=None,*,write=None):
    """Jump between tile events by counting grants on a periodic calendar."""
    require(type(p) is int and p in (6,8) and type(stage) is int
            and 0<=stage<=274-32*p,'invalid mesh or stage for this study')
    count = (24//p)**2
    beats = p*8
    window = 16+2*p-2
    t = blocked = drains = staged = stores = 0
    needed = 2*beats
    for tile in range(count):
        start = port.finish(t,needed)
        load_wait = start-t-needed
        stop = start+window
        # A last-edge issue can survive the window. Finish the pending
        # transfer before the first output write, then stop issuing.
        issued = 0 if tile==count-1 else min(stage//2,beats,
                   port.before(stop-1)-port.before(start)+1)
        done = port.finish(start,issued)
        drain = max(0,done-stop)
        early_wait = done-start-issued
        store_start = stop+drain
        end = store_start+2*p*p
        if write is not None:
            end = write.finish(store_start,2*p*p)
            stores += end-store_start-2*p*p
        if rows is not None:
            rows.append((p,tile,t,needed,load_wait,start,issued,early_wait,drain,end))
        t = end
        blocked += load_wait+early_wait
        drains += drain
        staged += 2*issued
        needed = beats-issued
    result = (t,blocked+stores,drains,staged)
    return result if write is None else (*result,stores)


def sweep(exe):
    data = subprocess.check_output([exe],input=SOURCE.read_bytes(),timeout=300)
    table = iter(data.decode('ascii').splitlines())
    summary = io.StringIO()
    writer = csv.writer(summary,lineterminator='\n')
    writer.writerow(['unavailable','side','stage','allocated','cases','best','worst',
                     'faster_than_six_at_52','equal','slower','clocks_checked'])
    for losses in range(3):
        groups = {}
        for holes in itertools.combinations(range(64),losses):
            port = calendar(holes)
            for p,limit in [(6,52),(8,18)]:
                for stage in range(0,limit+1,2):
                    result = predict(port,p,stage)
                    actual = tuple(map(int,next(table,'').split()))
                    require(actual==(-1,)*(2-losses)+holes+(p,stage)+result,
                            f'compiled mismatch {holes}, side {p}, stage {stage}, {result}, {actual}')
                    groups.setdefault((p,stage),[]).append(result[0])
        reference = groups[6,52]
        for (p,stage),times in groups.items():
            differences = [x-y for x,y in zip(times,reference)]
            writer.writerow([losses,p,stage,p*32+stage,len(times),min(times),max(times),
                             sum(x<0 for x in differences),differences.count(0),
                             sum(x>0 for x in differences),sum(times)])
    require(next(table,None) is None,'extra trials')
    return summary.getvalue()


def witness(binary,holes,budget):
    """Retain tile boundaries only after checking the original CLI trace."""
    require(type(budget) is int and 256<=budget<=274,'budget must be 256..274')
    port = calendar(holes)
    mask = ''.join('0' if i in holes else '1' for i in range(64))
    out = io.StringIO()
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(['side','tile','begin','demand_beats','demand_wait','mac_begin',
                     'early_beats','early_wait','drain','end_exclusive'])
    for p in (6,8):
        stage = 52 if p==6 else budget-256
        rows = []
        predict(port,p,stage,rows)
        cmd = [binary,'--resume','1','--trace','1','--cache','2','--size',str(p),
               '--order','snake','--stage',str(stage),'--bandwidth','2','--read-ready',mask]
        run = json.loads(subprocess.check_output(cmd,input=SOURCE.read_bytes(),timeout=20))
        offset = 0
        for tile,group in itertools.groupby(run['trace'],lambda e:e['tile']):
            log = list(group)
            load = [e for e in log if e['phase']=='load']
            early = [e for e in log if e['early']]
            record = (p,tile,offset,sum(e['ready'] for e in load),sum(not e['ready'] for e in load),
                      offset+len(load),sum(e['ready'] for e in early),sum(not e['ready'] for e in early),
                      sum(e['phase']=='drain' for e in log),offset+len(log))
            require(record==rows[tile],'tile discrepancy')
            writer.writerow(record)
            offset += len(log)
        require(rows[-1][-1]==offset==run['stats']['cycles'],'incomplete trace')
    return out.getvalue()


def outputs(binary):
    yield 'holes.csv',sweep(binary.parent/'holes')
    yield 'tie.csv',witness(binary,[2,42],273)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--holes',type=int,nargs='*',default=[2,42])
    parser.add_argument('--budget',type=int,default=273)
    parser.add_argument('--sweep',action='store_true')
    args = parser.parse_args()
    try:
        if args.sweep:
            print(sweep(ROOT/'build/holes'),end='')
        else:
            print(witness(ROOT/'build/arrayscope',args.holes,args.budget),end='')
    except ValueError as err:
        parser.error(str(err))
