"""Audit the same seven time probes across eight READY patterns."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
import json
from operator import itemgetter
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.retry_capture_scan import ALPHABET, BINARY, FULL, SPARSE, compare, require
from examples.retry_swaps import minimum as marker_plan
from retry_capture import capture, diagnose, index, minimum, responses, selection, target

PAGE = ROOT/'retry-modes.html'
COMMON = (1,2,3,4,5,7,14)
LOCAL = {
    '1':SPARSE, '10':(1,2,4,10), '1110':(1,2,3,4,9), '011':(1,2,3,14),
    '11101':(1,2,3), '11110':(1,2), '01111':(1,4), '11111110':(1,2,5,7,11)
}
KEYS = [(d,p) for d in range(25,65) for p in range(64)]
WITNESSES = [
    ('1',26,11,26,51,[1]), ('011',27,12,27,36,[2]), ('011',27,36,27,60,[3]),
    ('1110',26,20,26,60,[4,6]), ('1',27,17,27,41,[7]),
    ('11111110',28,33,28,57,[5,10]), ('1',33,27,47,13,[14,15])
]


def run(mask,positions,width,keys=KEYS,audit=False):
    request = ''.join(f'{d} {p} {width} {selection(positions)}\n' for d,p in keys)
    cmd = [BINARY,'--audit' if audit else '--ready',mask]
    rows = subprocess.check_output(cmd,input=request,text=True,timeout=240).splitlines()
    require(len(rows)==len(keys),'missing run')
    return rows


def unpack(line):
    word,left,right = line.split()
    require(len(word)==300 and not set(word)-set('01'),'full capture')
    values = [int(word[i:i+10],2) for i in range(0,300,10)]
    return tuple(zip(values[:15],values[15:])),(int(left),int(right))


def reference(key):
    mask,d,p = key
    latency = [24]*64
    latency[p] = d
    result = compare(mask,latency)
    return responses(result),tuple(result['commit'])


def collect(mask):
    records = [unpack(line) for line in run(mask,FULL,10,audit=True)]
    for slots in (COMMON,LOCAL[mask]):
        for key,(times,_),word in zip(KEYS,records,run(mask,slots,6)):
            require(word==capture(times,slots,6),('online mismatch',mask,key,slots))
    return records


def bounds(catalog):
    # Compare absolute clocks, not just residues. Each witness forces
    # a different sample, even if clock counters were arbitrarily wide.
    seen = set()
    for m,d,p,e,q,positions in WITNESSES:
        a,b = catalog[m,d,p],catalog[m,e,q]
        changed = [i for i in FULL if a[i-1]!=b[i-1]]
        require(target(a)!=target(b) and positions==changed and seen.isdisjoint(changed),
                ('invalid lower bound',m,d,p,e,q))
        seen.update(changed)
    a,b = catalog['1',56,35],catalog['1',56,59]
    require(capture(a,FULL,5)==capture(b,FULL,5) and target(a)!=target(b),'width bound')
    require(len(WITNESSES)==len(COMMON),'slot bound')


def ambiguous(groups):
    ties = [g for g in groups.values() if len(g)>1]
    return len(ties),sum(len(keys) for g in ties for keys in g.values())


def swap_audit(catalog):
    # The host sees one common word and has no READY side information.
    pick = itemgetter(*(offset+i-1 for offset in (0,15) for i in COMMON))
    labels = {}
    rows = Counter()
    for times in catalog.values():
        values = tuple(x%64 for side in zip(*times) for x in side)
        label = target(times)
        require(labels.setdefault(pick(values),label)==label,'ambiguous common word')
        rows[values] += 1
    wrong,changed = Counter(),Counter()
    for values,n in rows.items():
        clean = pick(values)
        edits = list(values)
        for a,b in combinations(range(15),2):
            for offset in (0,15):
                i,j = a+offset,b+offset
                edits[i],edits[j] = values[j],values[i]
                word = pick(edits)
                edits[i],edits[j] = values[i],values[j]
                if word!=clean:
                    changed[a,b] += n
                if word in labels and labels[word]!=labels[clean]:
                    wrong[a,b] += n
    for counts in (wrong,changed):
        code = marker_plan(set(counts))
        require(all(code[i]!=code[j] for i,j in counts),'unprotected edge')
        print(len(counts),'edges,',sum(counts.values()),'events, schedule', ''.join(map(str,code)))
    require((len(wrong),sum(wrong.values()),len(changed),sum(changed.values()))==
            (20,12835,77,3066847),'swap coverage')
    previous = '012342523262372'
    require(sum(n for (a,b),n in wrong.items() if previous[a]==previous[b])==14,
            'stale five-sample guard control')


def encode(times,commits):
    # Delta code the two monotone timelines. Values 63 and up use
    # an escape followed by two base-64 digits.
    text = ''
    for side,end in zip(zip(*times),commits):
        last = 0
        for clock in (*side,end):
            gap = clock-last
            require(0<gap<4096,'nonmonotonic or oversized interval')
            text += ALPHABET[gap] if gap<63 else '_'+ALPHABET[gap//64]+ALPHABET[gap%64]
            last = clock
    return text


def verify(records):
    catalog = {k:v[0] for k,v in records.items()}
    bounds(catalog)
    groups = index(catalog,COMMON,6)
    require(len(groups)==2938 and ambiguous(groups)==(0,0),'common plan')
    require(ambiguous(index(catalog,SPARSE,6))==(35,2207),'legacy collisions')
    data = {}
    for m,slots in LOCAL.items():
        subset = {k:catalog[m,*k] for k in KEYS}
        require(minimum(subset,6)==slots,('local plan',m))
        table,ids = {},''
        deltas = []
        for d,p in KEYS:
            times,commits = records[m,d,p]
            label = target(times)
            require(diagnose(groups,capture(times,COMMON,6))['candidates']==[label],'bad label')
            row = encode(times,commits)
            i = table.setdefault(row,len(table))
            ids += ALPHABET[i//64]+ALPHABET[i%64]
            deltas.append((label,commits[1]-commits[0]))
        data[m] = dict(table=list(table),ids=ids,slots=slots)
        print(m,'bits',12*len(slots),'ties',ambiguous(index(subset,SPARSE,6)),
              'early',sum(y!=0 for y,_ in deltas),'wins',sum(t<0 for _,t in deltas),
              'early but later finish',sum(y!=0 and t>0 for y,t in deltas),
              'commit delta',min(t for _,t in deltas),max(t for _,t in deltas))
    swap_audit(catalog)
    return dict(modes=data,common=COMMON,old=SPARSE,witnesses=WITNESSES)


def sync(data,write=False):
    html = PAGE.read_text(encoding='utf-8')
    token = 'id="records">'
    i = html.index(token)+len(token)
    j = html.index('</script>',i)
    body = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(html[:i]+body+html[j:],encoding='utf-8')
    else:
        require(html[i:j]==body,'viewer data differs')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',action='store_true',help='check all clocks and commits')
    parser.add_argument('--write',action='store_true',help='rebuild viewer after reference checks')
    parser.add_argument('--jobs',type=int,choices=range(1,9),default=4)
    parser.add_argument('--decode',help='look up an 84-bit paired observation')
    args = parser.parse_args()
    if args.decode is not None and (args.write or args.reference):
        parser.error('choose decode or verification')
    if args.decode is not None and (len(args.decode)!=84 or set(args.decode)-set('01')):
        parser.error('expected exactly 84 binary digits')
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        records = {(m,d,p):row for m,batch in zip(LOCAL,pool.map(collect,LOCAL))
                   for (d,p),row in zip(KEYS,batch)}
        if args.decode is not None:
            groups = index({k:t for k,(t,_) in records.items()},COMMON,6)
            print(json.dumps(diagnose(groups,args.decode)))
            return
        if args.reference or args.write:
            for key,expected in zip(records,pool.map(reference,records,chunksize=32)):
                require(records[key]==expected,('clock or commit mismatch',key))
    sync(verify(records),args.write)
    print('Verified 20480 paired jobs, 2938 common words and 4300800 swaps')


if __name__=='__main__':
    main()
