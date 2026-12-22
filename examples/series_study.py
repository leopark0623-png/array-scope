"""Replay three signed jobs on a two-tile array with bounded packet tags."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from verify import recycle, residency, stores
from verify.edges import require

INPUT = """1 2 2
2 3
4 1
5 -2
1 2 2
6 -7
8 -3
9 4
1 2 2
-128 127
127 2
-128 -2
"""
MASK = '1111111111100011'


def flags(tags,delay):
    times = [1]*64
    times[2:4] = [delay,delay-1]
    times[7:9] = [64,63]
    args = ('--resume 1 --replace 1 --order snake --size 1 --banks 4 --bandwidth 4 '
            '--copy-width 1 --stage 0 --recycle 1 --split-words 1 --response elastic '
            '--return-path tagged --credits 2 --trace 1 --inspect 1 --tap 1 --audit-output 1 '
            f'--reset-list 4,9 --tags {tags} --response-ready {MASK} --latency ')
    return args.split()+[','.join(map(str,times))]


def capture(run):
    # Only occupied port edges need a record. Keep post-commit discards
    # separate because the accelerator trace ends when the result is visible.
    events = {}
    for t,e in enumerate(run['trace']):
        r = e.get('response') or e.get('stale')
        if r or 'grants' in e or 'collect' in e:
            events[t] = [e['generation'] if 'grants' in e else None,
                         r and r['issued'],int(bool(r and r['ready'])),
                         int('stale' in e),e.get('collect')]
    codes = dict(load='L',stall='S',reset='R',mac='M',commit='K',store='W')
    return dict(phases=''.join(codes[e['phase']] for e in run['trace']),
                events=events,tail=run['return_path']['tail_drops'])


def outputs(binary):
    jobs = stores.jobs_from(INPUT,3)
    out = io.StringIO()
    table = csv.writer(out,lineterminator='\n')
    table.writerow('delay tags payload_bytes peak_packets tag_wait commit_cycle quiet_cycle tail_clocks'.split())
    cases = {}
    sweep = []
    for delay in range(2,65):
        group = []
        for tags in range(1,5):
            run = json.loads(subprocess.check_output([binary,*flags(tags,delay)],
                                                     input=INPUT,text=True,timeout=10))
            require(not residency.check(run,jobs)['mismatches'],'PE mismatch')
            recycle.check(run)
            check = stores.audit(run,jobs)
            require(not any(check[k] for k in ('first_store','visible_errors','snapshot_drift')),
                    'output mismatch')
            require(run['c']==[[-32512,-510]],'wrong final generation')
            link = run['return_path']
            end = run['transaction']['commit_cycle']
            quiet = link['quiet_cycle']
            table.writerow([delay,tags,link['payload_bytes'],link['peak'],link['tag_wait'],
                            end,quiet,quiet-end])
            group.append([end,quiet,link['tag_wait'],link['peak']])
            if delay in (9,32,64):
                cases.setdefault(delay,[]).append(capture(run))
        sweep.append(group)
    yield 'series.txt',INPUT
    yield 'series.csv',out.getvalue()
    data = json.dumps(dict(sweep=sweep,cases=cases),separators=(',',':'))
    yield '../series.html',(HERE/'series.template').read_text().replace('SERIES_DATA',data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--capture',nargs=2,type=int,metavar=('TAGS','DELAY'))
    args = parser.parse_args()
    binary = ROOT/'build/arrayscope'
    if args.capture:
        tags,delay = args.capture
        if not (1<=tags<=4 and 2<=delay<=64):
            parser.error('use 1 to 4 tags and 2 to 64 clocks')
        subprocess.run([binary,*flags(tags,delay)],input=INPUT,text=True,check=True)
    else:
        for name,text in outputs(binary):
            path = HERE/name
            if args.check:
                require(path.read_bytes()==text.encode(),f'{name} differs')
                print('Verified',name)
            else:
                path.write_bytes(text.encode())
