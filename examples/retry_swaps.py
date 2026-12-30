"""Synthesize marker schedules, verify the C++ receiver and replay one swap."""
import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.retry_capture_scan import ALPHABET, SPARSE, compare, require, responses, target
from examples.retry_integrity_scan import MASK, pack, square_free

EXE = ROOT/'build/retry-swaps'
PAGE = ROOT/'retry-swaps.html'
PAIRS = list(combinations(range(15),2))
SLOTS = tuple(i-1 for i in SPARSE)
NAMES = ('original','always','joint','samples','identity')
MODES = ('1','10')


def reference(mask,d,p):
    latency = [24]*64
    latency[p] = d
    return responses(compare(mask,latency))


def solve(edges,size):
    """Canonical coloring with an extra no-adjacent-repeat constraint."""
    def extend(prefix):
        i = len(prefix)
        if i == 15:
            return prefix
        # Symbol names are arbitrary. Introduce unused names in order.
        for symbol in range(min(size,len(set(prefix))+1)):
            if any(prefix[j]==symbol and (j,i) in edges for j in range(i)):
                continue
            trial = prefix+(symbol,)
            if any(trial[-n:]==trial[-2*n:-n] for n in range(1,len(trial)//2+1)):
                continue
            result = extend(trial)
            if result is not None:
                return result
        return None
    return extend(())


def minimum(edges):
    for size in range(1,16):
        result = solve(edges,size)
        if result is not None:
            return result
    raise AssertionError('unique slot tags must work')


def read_runs(mask,keys,check):
    payload = ''.join(f'{mask} {d} {p}\n' for d,p in keys)
    lines = subprocess.check_output([EXE],input=payload,text=True,timeout=180).splitlines()
    require(len(lines)==len(keys),'missing frames')
    for key,line in zip(keys,lines):
        fields = list(map(int,line.split()))
        require(len(fields)==242,('report length',key))
        times = tuple(zip(fields[:15],fields[121:136]))
        if check:
            require(times==reference(mask,*key),('full trace mismatch',mask,key))
        yield key,times,(fields[15:121],fields[136:])


def catalog(mask,check):
    keys = [(d,p) for d in range(25,65) for p in range(64)]
    rows,labels,records = [],{},[]
    for key,times,reports in read_runs(mask,keys,check):
        sides = tuple(tuple(x%64 for x in t) for t in zip(*times))
        label = target(times)
        clean = tuple(pack([t[i] for i in SLOTS]) for t in sides)
        require(labels.setdefault(clean,label)==label,('ambiguous clean word',mask,key))
        require(clean==(reports[0][0],reports[1][0]),('clean report',mask,key))
        rows.append(''.join(ALPHABET[x] for t in sides for x in t)+ALPHABET[label])
        records.append((key,sides,label,clean,reports))

    wrong,changed = Counter(),Counter()
    for key,sides,label,clean,reports in records:
        for side,t in enumerate(sides):
            for j,(a,b) in enumerate(PAIRS,1):
                edited = list(t)
                edited[a],edited[b] = t[b],t[a]
                sample = pack([edited[i] for i in SLOTS])
                if sample != reports[side][j]&MASK:
                    raise AssertionError(('payload',mask,key,side,a,b))
                if sample!=clean[side]:
                    changed[a,b] += 1
                word = (clean[0],sample) if side else (sample,clean[1])
                guessed = labels.get(word)
                if guessed is not None and guessed!=label:
                    wrong[a,b] += 1
    return rows,records,wrong,changed


def verify(check=False):
    data = {mask:catalog(mask,check) for mask in MODES}
    first = set(data['1'][2])
    joint = first | set(data['10'][2])
    touch = {(a,b) for a,b in PAIRS if a in SLOTS or b in SLOTS}
    require((len(first),len(joint),len(touch))==(13,24,60),'edge counts')
    codes = [tuple(map(int,square_free())),minimum(first),minimum(joint),
             minimum(touch),tuple(range(15))]
    require([len(set(code)) for code in codes]==[3,4,4,8,15],'minimum alphabets')
    expected = [sum((code[a]!=code[b])<<k for k,code in enumerate(codes))
                for a,b in PAIRS]
    print('Symbols by policy',dict(zip(NAMES,codes)),flush=True)
    for mask,(_,records,wrong,changed) in data.items():
        require(set(changed)==touch,'sample edges')
        for key,_,_,_,reports in records:
            for report in reports:
                if [x>>30 for x in report[1:]]!=expected:
                    raise AssertionError(('tag mismatch',mask,key))
        def misses(counts):
            return [sum(n for (a,b),n in counts.items() if code[a]==code[b]) for code in codes]
        escaped = misses(wrong)
        missed_changes = misses(changed)
        require(sum(wrong.values())=={'1':5379,'10':138}[mask],'wrong lookup total')
        require(escaped=={'1':[1794,0,0,0,0],'10':[24,22,0,0,0]}[mask],'wrong label escapes')
        require(missed_changes[-2:]==[0,0],'missed sample change')
        print('READY',mask,'faults',len(records)*2*len(PAIRS),'wrong',sum(wrong.values()),
              'escaped',escaped,'changed',sum(changed.values()),'escaped',missed_changes)
    print('Undetected swaps per pair of runs',
          [2*sum(code[a]==code[b] for a,b in PAIRS) for code in codes])
    return dict(rows={m:data[m][0] for m in MODES},codes=codes)


def sync(data,write):
    html = PAGE.read_text(encoding='utf-8')
    token = 'id="catalog">'
    i = html.index(token)+len(token)
    j = html.index('</script>',i)
    body = json.dumps(data,separators=(',',':'))
    if write:
        PAGE.write_text(html[:i]+body+html[j:],encoding='utf-8')
    else:
        require(html[i:j]==body,'stale viewer data')


def replay(mask,d,p,side,a,b):
    if (mask not in MODES or not 25<=d<=64 or not 0<=p<64 or side not in ('D','R')
            or not 1<=a<b<=15):
        raise ValueError('expected READY 1 or 10, delay 25..64, phase 0..63, D or R, 1 <= a < b <= 15')
    _,times,reports = next(read_runs(mask,[(d,p)],True))
    rows = json.loads(PAGE.read_text(encoding='utf-8').split('id="catalog">')[1]
                      .split('</script>')[0])['rows'][mask]
    labels = {}
    for row in rows:
        key = tuple(pack([ALPHABET.index(row[o+i]) for i in SLOTS]) for o in (0,15))
        label = ALPHABET.index(row[-1])
        require(labels.setdefault(key,label)==label,'ambiguous dictionary')
    word = [r[0] for r in reports]
    require(labels[tuple(word)]==target(times),'wrong baseline')
    index = int(side=='R')
    report = reports[index][1+PAIRS.index((a-1,b-1))]
    word[index] = report&MASK
    raw = labels.get(tuple(word),'unknown')
    return dict(truth=target(times),unguarded=raw,
                decisions={name:'reject' if report>>(30+k)&1 else raw
                           for k,name in enumerate(NAMES)})


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',action='store_true',help='audit all clocks against the Python calendar')
    parser.add_argument('--write',action='store_true',help='refresh demo after a full audit')
    parser.add_argument('--case',nargs=6,metavar=('READY','DELAY','PHASE','SIDE','A','B'))
    args = parser.parse_args()
    if args.case:
        if args.write or args.reference:
            parser.error('choose replay or sweep')
        mask,d,p,side,a,b = args.case
        try:
            print(json.dumps(replay(mask,int(d),int(p),side,int(a),int(b))))
        except ValueError as exc:
            parser.error(str(exc))
    else:
        sync(verify(args.reference or args.write),args.write)
