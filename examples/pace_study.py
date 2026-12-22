"""Compare two online policies with a full-rate two-credit queue model."""
import argparse
import csv
import io
import json
from itertools import combinations
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from examples.reserve_study import burst_input, checked_capture, schedules
from verify.edges import require


def replay(path, cuts):
    """Run a complete legal choice sequence through reload and drain.

    This oracle uses only the fixture and grant choices. Two slots each
    have eight identities. A handshake blocks reuse for 13 clocks.
    """
    due = []
    history = [[], []]
    issued = 0
    resume = 17
    reads = []
    for t in range(17, 128):
        if t in cuts:
            issued = 0
            resume = t + 17
            continue
        copy = 19 <= t < 19 + len(path) and path[t-19] in 'CF'
        if due and not copy:
            start, slot = due.pop(0)
            history[slot].append(t)
            reads.append((start+1, t, 'drop' if start < resume else 'take'))
        if t >= resume and issued < 32 and not any(start < resume for start, _ in due):
            for slot, times in enumerate(history):
                if any(s == slot for _, s in due):
                    continue
                if len(times) >= 8 and t < times[-8] + 13:
                    continue
                due.append((t, slot))
                issued += 1
                break
        if issued == 32 and not due:
            return reads
    raise ValueError('queue failed to drain')


def peak(reads):
    return max(reads, key=lambda r: r[1]-r[0])


def measure(path, cuts, run):
    reads = replay(path, cuts)
    due = [t+1 for t,a,*_ in run['wire'] if a == 'issue']
    completed = [(t,a) for t,a,*_ in run['wire'] if a in ('take','drop')]
    require(len(due) == len(completed) == len(reads), 'unmatched read')
    require(reads == [(d,t,a) for d,(t,a) in zip(due,completed)], 'queue mismatch')
    d,t,kind = peak(reads)
    require(run['echo']['max_wait'] == t-d, 'peak wait mismatch')
    require(run['stats']['cycles'] == reads[-1][1]+3, 'wrong commit timing')
    return [path, t-d, d, t, kind]


def capture(binary, count, cuts, policy):
    require(3 <= count <= 10 and policy in ('reserve2','paced'), 'choose 3..10 copies and reserve2 or paced')
    raw,case = burst_input(1,count,cuts,policy)
    path,run = checked_capture(binary,raw,case,cuts)
    require(run is not None, 'missed deadline')
    return measure(path,cuts,run),run


def compare(binary, count, cuts):
    base,old = capture(binary,count,cuts,'reserve2')
    paced,new = capture(binary,count,cuts,'paced')
    served = base[0].count('R')
    require(paced[0].count('R') == served, 'changed service count')
    require(old['stats']['cycles'] == new['stats']['cycles'], 'changed runtime')
    require(paced[1] <= base[1], 'peak regression')
    # Compare only schedules doing exactly the same amount of original
    # service before the last offer. They may know the future resets.
    choices = [s for s in schedules(1,count,cuts) if s.count('R') == served]
    require(base[0] in choices and paced[0] in choices, 'illegal path')
    def cost(s):
        d,t,_ = peak(replay(s,cuts))
        return t-d
    best = min(choices,key=cost)
    return [count, *cuts, *([0]*(2-len(cuts))), served, old['stats']['cycles'],
            *base, *paced, best, cost(best), len(choices)]


def outputs(binary):
    rows = [compare(binary,n,cuts) for n in range(3,11) for k in range(3)
            for cuts in combinations(range(19,32),k)]
    out = io.StringIO()
    writer = csv.writer(out,lineterminator='\n')
    writer.writerow(['copies','reset_a','reset_b','served','cycles'] +
                    [p+'_'+f for p in ('reserve','paced') for f in ('path','peak','due','end','kind')] +
                    ['best_path','best_peak','choices'])
    writer.writerows(rows)
    yield 'pace.csv',out.getvalue()
    yield '../pace.html',(HERE/'pace.template').read_text().replace(
        'PACE_DATA',json.dumps(rows,separators=(',',':')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--capture',nargs=3,metavar=('COPIES','RESETS','POLICY'))
    opts = parser.parse_args()
    exe = ROOT/'build/arrayscope'
    if opts.capture:
        n,reset,policy = opts.capture
        try:
            cuts = () if reset=='none' else tuple(map(int,reset.split(',')))
            print(json.dumps(capture(exe,int(n),cuts,policy)[1]))
        except ValueError as err:
            parser.error(str(err))
    else:
        for name,content in outputs(exe):
            path = HERE/name
            if opts.check:
                require(path.read_bytes()==content.encode(),f'{name} differs')
                print('Verified',name)
            else:
                path.write_bytes(content.encode())
