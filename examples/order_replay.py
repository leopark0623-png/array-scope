"""Replay the same grants in two runs with different slot feedback timing."""
import argparse
from collections import Counter
import json
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from latency_order import analyse
from examples import double_reset as d
from examples.panel_restart import grant

MATRIX = ([[12,-8,34],[-128,3,2],[127,0,1]], [[1,0,3],[4,1,2],[0,1,-8]])
JOBS = (d.SIGNED, ([[-128,127],[0,-7]], [[1,-30],[70,1]]), MATRIX)
PAGE = ROOT/'latency-order.html'


def events(run):
    # Retain identity, not just ordinal position. A grant can coincide
    # with acceptance of the previous reply in elastic mode.
    rows = run['trace']
    live = {e['cycle']: e for e in rows if e.get('grants') and e['generation'] == 3}
    out = []
    for e in rows:
        if e.get('response', {}).get('ready'):
            g = e['response']['issued']
            d.require(g in live, 'orphan or duplicate response')
            issue = live.pop(g)
            out.append(((issue['tile'], issue['step'], issue['grants']), g, e['cycle']))
    d.require(out and not live, 'missing live response')
    return out


def compare(mask, lat, rule='all', job=MATRIX, mode='elastic', exe=d.EXE):
    a = grant(4, ('10',mask), d.DEMO, job, 0)
    b = grant(4, ('10',mask), d.DEMO, job, a+1)
    ordered = not analyse(lat)['reversals']
    x,y = [d.replay(mask,lat,a+1,b+1,rule,job,4,exe,mode,flag) for flag in (False,True)]
    left,right = events(x),events(y)
    d.require(len(left) == len(right) and x['c'] == y['c'], 'different work')
    rows = []
    for (identity,g,t),(other,h,u) in zip(left,right):
        d.require(identity == other, 'grant identity changed')
        if ordered:
            d.require(h >= g and u >= t, ('order violation',lat,mask,rule,identity,g,t,h,u))
        rows.append([identity[0],g,t,h,u])
    commits = [run['transaction']['commit_cycle'] for run in (x,y)]
    if ordered:
        d.require(commits[1] >= commits[0], ('early commit',lat,mask,rule,commits))
    return dict(rows=rows, commit=commits)


def matrix_sweep(exe=d.EXE):
    rng = Random(243)
    counts = Counter()
    for job in JOBS:
        for rule in ('first','all'):
            for j in range(120):
                n = rng.randint(1,64)
                start = rng.randrange(n)
                mask = ''.join('1' if (k-start)%n < 1+j%3 else '0' for k in range(n))
                lag = rng.choice([1,17,28,32,61,64])
                mode = 'serial' if j%2 else 'elastic'
                # Match each fixed-delay case with a variable, ordered table.
                for name,lat in [('fixed',[lag]), ('padded',analyse([lag]+[1]*(n-1))['padded'])]:
                    pair = compare(mask,lat,rule,job,mode,exe)
                    counts[name+' pairs'] += 1
                    counts[name+' grants'] += len(pair['rows'])
                    counts[name+' later'] += int(pair['commit'][1] > pair['commit'][0])
    print(dict(counts))
    d.require(dict(counts) == {'fixed pairs':720, 'fixed grants':4560, 'fixed later':50,
                              'padded pairs':720, 'padded grants':4560, 'padded later':34},
              'matrix regression summary changed')
    return counts


def records(exe=d.EXE):
    data = dict(base=compare('1',[24],exe=exe), peak=compare('1',[60],exe=exe),
                raw=[], padded=[])
    for p in range(64):
        lat = [24]*64
        lat[p] = 60
        for name,table in [('raw',lat), ('padded',analyse(lat)['padded'])]:
            pair = compare('1',table,exe=exe)
            d.require(len(pair['rows']) == 15, 'unexpected grant count')
            data[name].append(pair)
    for name in ('raw','padded'):
        delta = [y-x for x,y in (pair['commit'] for pair in data[name])]
        summary = (sum(v<0 for v in delta), delta.count(0), sum(v>0 for v in delta),
                   min(delta), max(delta))
        print(name, 'earlier / equal / later / min / max', summary)
        d.require(summary == ((4,54,6,-36,72) if name == 'raw' else (0,64,0,0,0)),
                  'phase summary changed')
    return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe',type=Path,default=d.EXE)
    parser.add_argument('--sweep',action='store_true')
    parser.add_argument('--write',action='store_true',help='replace only the embedded trace data')
    args = parser.parse_args()
    if args.sweep:
        matrix_sweep(args.exe)
    data = json.dumps(records(args.exe),separators=(',',':'))
    html = PAGE.read_text(encoding='utf-8')
    start = html.index('id="records">') + len('id="records">')
    end = html.index('</script>',start)
    if args.write:
        PAGE.write_text(html[:start]+data+html[end:],encoding='utf-8')
    else:
        d.require(html[start:end] == data, 'stale demo records')
    print('130 pairs checked')
