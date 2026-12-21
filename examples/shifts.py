"""Compare shaped read/write outages against a periodic service calendar."""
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
from examples.holes import SOURCE, calendar, predict
from verify.edges import require

PAIRS = tuple(itertools.combinations(range(64),2))
DESIGNS = ((6,52),(8,14),(8,16),(8,18))


def rotate(pair,shift):
    require(type(shift) is int and 0<=shift<64,'shift must be in 0..63')
    return tuple(sorted((x+shift)%64 for x in pair))


def check(log,shift,ports):
    """Consume exactly four records per pair, in canonical order."""
    lines = iter(log.splitlines())
    by_design = {design:[] for design in DESIGNS}
    for pair in PAIRS:
        out = ports[rotate(pair,shift)]
        for p,s in DESIGNS:
            expected = predict(ports[pair],p,s,write=out)
            record = tuple(map(int,next(lines,'').split()))
            require(record==(*pair,p,s,*expected),
                    f'shift {shift}, pair {pair}, side {p}, stage {s}, expected {expected}, got {record}')
            by_design[p,s].append(record[4])
    require(next(lines,None) is None,'extra records')
    small = by_design[6,52]
    for design in DESIGNS[1:]:
        large = by_design[design]
        lead = [x-y for x,y in zip(small,large)]
        a,b = PAIRS[lead.index(min(lead))]
        yield (shift,design[1],len(lead),sum(x>0 for x in lead),lead.count(0),
               sum(x<0 for x in lead),min(lead),max(lead),a,b,max(small),max(large),
               sum(small),sum(large))


def sweep(folder=None):
    ports = {h:calendar(h) for h in PAIRS}
    buf = io.StringIO()
    writer = csv.writer(buf,lineterminator='\n')
    writer.writerow(('shift','stage8','pairs','wins8','ties','wins6','min_lead8','max_lead8',
                     'min_a','min_b','max_time6','max_time8','sum_time6','sum_time8'))
    for d in range(64):
        if folder is None:
            log = subprocess.check_output([ROOT/'build/holes','--shift',str(d)],
                                          input=SOURCE.read_bytes(),timeout=120).decode('ascii')
        else:
            log = (folder/f'{d}.txt').read_text(encoding='ascii')
        writer.writerows(check(log,d,ports))
    return buf.getvalue()


def replay():
    """Reconstruct both sides of the one-clock reversal from four CLI traces."""
    writer_buf = io.StringIO()
    writer = csv.writer(writer_buf,lineterminator='\n')
    writer.writerow(('shift','side','tile','begin','load_waits','mac_begin','early_beats',
                     'early_waits','drain','store_begin','store_waits','end_exclusive',
                     'first_blocked_clock','offset','bytes','accepted_clock'))
    pair = (23,44)
    for d in (2,3):
        shifted = rotate(pair,d)
        for p,s in ((6,52),(8,16)):
            args = [ROOT/'build/arrayscope','--resume','1','--trace','1','--cache','2',
                    '--size',str(p),'--stage',str(s),'--bandwidth','2','--order','snake']
            for key,h in [('--read-ready',pair),('--write-ready',shifted)]:
                args.extend([key,''.join('0' if i in h else '1' for i in range(64))])
            run = json.loads(subprocess.check_output(args,input=SOURCE.read_bytes(),timeout=20))
            rows = []
            expected = predict(calendar(pair),p,s,rows,write=calendar(shifted))
            stats = run['stats']
            require(tuple(stats[k] for k in ('cycles','blocked','drain','prefetched'))==expected[:4],
                    'summary mismatch')
            trace = run['trace']
            require(len(trace)==expected[0],'wrong trace length')
            for _,tile,t,needed,wait,start,issued,early,drain,end in rows:
                log = trace[t:end]
                require(all(e['tile']==tile and e['cycle']==t+i for i,e in enumerate(log)),
                        'tile boundary mismatch')
                load = [e for e in log if e['phase']=='load']
                ahead = [e for e in log if e['early']]
                stores = [e for e in log if e['phase']=='store']
                blocked = [e for e in stores if not e['ready']]
                store_start = start+14+2*p+drain
                require((len(load),sum(e['ready'] for e in load),len(ahead),
                         sum(e['ready'] for e in ahead),sum(e['phase']=='drain' for e in log),
                         stores[0]['cycle'],len(stores)-len(blocked))==
                        (needed+wait,needed,issued+early,issued,drain,store_start,2*p*p),
                        'transfer mismatch')
                for e in blocked:
                    require(e['cycle']+1<end and all(trace[e['cycle']+1][k]==e[k]
                            for k in ('valid','panel','target','offset','data')),'unstable store')
                first = blocked[0]
                accepted = next(e['cycle'] for e in stores if e['ready'] and e['cycle']>first['cycle'])
                writer.writerow((d,p,tile,t,wait,start,issued,early,drain,store_start,len(blocked),
                                 end,first['cycle'],first['offset'],first['data'],accepted))
    return writer_buf.getvalue()


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--replay',action='store_true',help='compare shifts +2 and +3')
    group.add_argument('--logs',type=Path,help='reuse batch logs 0.txt through 63.txt')
    parser.add_argument('--check',action='store_true',help='verify the committed CSV')
    args = parser.parse_args()
    result = replay() if args.replay else sweep(args.logs)
    if args.check:
        name = 'reversal.csv' if args.replay else 'shifts.csv'
        require(result.encode()==SOURCE.with_name(name).read_bytes(),name+' differs')
        print('Verified four CLI traces' if args.replay else
              'Verified 516,096 stream records against the event model')
    else:
        sys.stdout.write(result)
