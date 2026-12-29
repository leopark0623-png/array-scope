"""Compare recorder encodings on a live stream and a fully active 16 by 16 mesh."""
import argparse
from itertools import zip_longest
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from flight import injected, run, record, JOBS
from verify import flight, pins
from verify.edges import require

MODES = (None,13,263)
DELTAS = (-514,-257,257,514)


def trials():
    for delta in DELTAS:
        for i in range(256):
            yield i,-1,delta
            for j in range(i+1,256):
                yield i,j,delta


def sweep():
    # Independent prefix lengths at the 31st advance. Delta is always
    # divisible by 257 so all four original fields must remain unchanged.
    sums = [-128*127*(31-i//16-i%16) for i in range(256)]
    cells = [[0,0,0,0,x] for x in sums]
    base = [flight.word(cells,m) for m in MODES]
    clean = flight.unpack(base[0])
    hits = [[0,0] for _ in MODES]
    totals = [0,0]
    result = subprocess.check_output([ROOT/'build/guard-sweep'],text=True,timeout=120)
    for label,line in zip_longest(trials(),result.splitlines()):
        require(label is not None and line is not None,'wrong trial count')
        row = list(map(int,line.split()))
        require(len(row)==9 and tuple(row[:3])==label,'wrong trial order')
        i,j,delta = label
        kind = int(j>=0)
        totals[kind] += 1
        for z,m in enumerate(MODES):
            word,trigger = row[3+2*z:5+2*z]
            fields = flight.unpack(word,m)
            require(fields[:4]==clean,'original fields changed')
            # After exactly 12 positions the narrow weights repeat.
            expected = z==2 or (z==1 and (j<0 or (j-i)%12!=0))
            if m:
                weight = (1+i%(m-1))-(1+j%(m-1) if j>=0 else 0)
                require(fields[4]==(base[z]//257**4+weight*delta)%m,'wrong side field')
            require((word!=base[z])==expected and trigger==(30 if expected else -1),
                    'incorrect trigger')
            hits[z][kind] += int(expected)
    print('single and opposite trials',totals,'detections',hits)
    return dict(totals=totals,hits=hits)


def shifted_hold(exe):
    data = '1 3 1 1 2 3 4 5 6\n'
    args = '--resume 1 --trace 1 --stalls 1 --size 1 --inspect 1'.split()
    base = json.loads(subprocess.check_output([ROOT/'build/arrayscope',*args],input=data,text=True))
    env = dict(os.environ,TEST_SHIFT_HOLD='1',TEST_DELTA='0',TEST_EDGE='-1')
    for m in (13,263):
        bad = json.loads(subprocess.check_output([exe,*args,'--sum-guard',str(m)],
                                                  input=data,text=True,env=env))
        require(bad['c']==base['c']==[[32]] and bad['flight']['trigger']==-1,'bad control')
        def mask(run):
            return [e['cycle'] for e in run['trace'] if e['phase']=='stall']
        require(mask(base)==[4] and mask(bad)==[3],'hold failed to move')
        try:
            flight.check(base,bad,[([[1,2,3]],[[4],[5],[6]])],m)
        except ValueError as err:
            require(str(err)=='controller schedule changed','wrong failure')
        else:
            raise AssertionError('shared hold escaped schedule check')
    print('Shifted hold 4 to 3 escaped both triggers and failed the schedule check')


def stream():
    control = record(ROOT/'build/arrayscope')
    rows = []
    with injected() as exe:
        shifted_hold(exe)
        for delta in (0,1,257,514,3341,67591,878683):
            triggers = []
            for m in MODES:
                short = run(exe,delta,guard=m)
                full = run(exe,delta,full=True,guard=m)
                require(short['flight']==full['flight'] and 'inspection' not in short,
                        'capture depends on full inspection')
                require(control['c']==short['c']==full['c'],'changed output matrix')
                report,_,_ = pins.replay(full,JOBS)
                require(report['mismatches']==int(delta!=0),'injection count changed')
                if delta:
                    issue = report['stream']['issue']
                    require(issue['cycle']==368 and issue['observed'][4]==6059+delta,
                            'injection moved')
                detected = delta%257!=0 or (m is not None and delta%m!=0)
                for trace in (short,full):
                    require(flight.check(control,trace,JOBS,m)==([368] if detected else []),
                            'wrong mismatch list')
                triggers.append(short['flight']['trigger'])
            rows.append([delta,*triggers])
            print('stream',rows[-1])
    return rows


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--page',type=Path)
    args = parser.parse_args()
    data = dict(**sweep(),stream=stream())
    html = (ROOT/'sum-guard.html').read_text()
    fixture = 'const results='+json.dumps(data,separators=(',',':'))+';'
    require(html.count(fixture)==1,'stale guard data')
    if args.page:
        with args.page.open('x',encoding='utf8') as f:
            f.write(html)
