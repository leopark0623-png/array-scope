"""Posted partial sums under a shared data budget, with a one-edge reversal."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verify.split_k import compare, expected, run

POLICIES = ('global', 'address', 'forward', 'retain')
SMALL = ([[2,3]], [[1,2,3,4,5],[6,7,8,9,10]], 1, 22)


def checked(args, **opts):
    job = run(*args, **opts)
    compare(job, expected(*args, **opts))
    return job


def small(policy, delay, reset=-1):
    return checked(SMALL, posted=(policy,2,(4,delay,1,1,12,12),'1'), reset=reset)


def profile(job):
    return [job['cycles'], job['bytes']['R'], job['bytes']['W'], job['peak'],
            sum(e[0]=='Y' for e in job['events']), sum(e[0]=='K' for e in job['events'])]


def study():
    clocks = count = 0
    sweep = []
    for delay in range(1,65):
        jobs = [small(policy,delay) for policy in POLICIES]
        if any(j['c'] != [20,25,30,35,40] for j in jobs):
            raise ValueError('wrong signed dot')
        clocks += sum(j['cycles'] for j in jobs)
        count += len(jobs)
        sweep.append([profile(j) for j in jobs])
    if [row[2][0] for row in sweep[13:15]] != [55,43]:
        raise ValueError('missing forwarding boundary')

    # One reset at every edge of each uninterrupted run. Include a stalled
    # operand queue, an odd final word and simultaneous response eligibility.
    a = [[1,-2,3,4,5,6,7],[2,3,5,6,1,9,-1],[-7,6,5,4,3,-2,1]]
    b = [[i,-i,10] for i in range(7)]
    args = (a,b,3,66,('101','10','001'))
    restarts = discarded = 0
    for policy in POLICIES:
        opts = dict(refill='shared',queue=(3,(4,1,2),'01'),
                    posted=(policy,3,(23,1,9,1),'101'))
        clean = checked(args, **opts)
        for t in range(clean['cycles']):
            job = checked(args, reset=t, **opts)
            if (job['events'][:t] != clean['events'][:t] or job['events'][t][0]!='X'
                    or job['c']!=clean['c'] or job['resets']!=1):
                raise ValueError((policy,t))
            clocks += job['cycles']
            restarts += 1
            discarded += job['stale']
    print(restarts,'reset experiments,',discarded,'pre-reset transactions retired')

    a = [[(r*37+k*17)%256-128 for k in range(24)] for r in range(8)]
    b = [[(k*5-c*13)%256-128 for c in range(8)] for k in range(24)]
    args = (a,b,8,256)
    grid = {}
    for delay in (8,32):
        blocking = checked(args, spill=('fence',(delay,),'1'))
        rows = []
        for slots in range(1,17):
            jobs = [checked(args, posted=(p,slots,(delay,),'1')) for p in POLICIES]
            if any(j['c']!=blocking['c'] or j['scratch']!=256 for j in jobs):
                raise ValueError((delay,slots))
            rows.append([profile(j) for j in jobs])
            count += len(jobs)
            clocks += sum(j['cycles'] for j in jobs)
        grid[delay] = dict(blocking=blocking['cycles'], rows=rows)
        print(delay, blocking['cycles'], [min((r[i][0],s) for s,r in enumerate(rows,1))
                                        for i in range(4)])
    print(count,'designs plus reset experiments,',clocks,'clocks excluding baselines')
    return dict(sweep=sweep, grid=grid)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    path = Path(__file__).with_suffix('.js')
    check = parser.parse_args().check
    result = 'const posted = '+json.dumps(study(),separators=(',',':'))+';\n'
    if check:
        if path.read_text()!=result:
            raise ValueError('posted study changed')
    else:
        with path.open('x') as output:
            output.write(result)
