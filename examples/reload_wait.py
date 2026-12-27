"""Separate read latency, mask alignment and competition for the return lane."""
import argparse
from itertools import combinations, product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.spare import inputs, execute, cut
from verify.diagnose import require
from verify.posted import LogicalDelays
from verify.reload_wait import explain

DATA = ROOT/'examples/reload_wait-data.js'
POLICIES = ('guarded','unused','spare','recent')
MASKS = tuple(''.join('1' if i in pair else '0' for i in range(6))
              for pair in combinations(range(6),2))
OLD = (4,6,9,13,23,41,64)
MAIN = (3,4,3,1)
EXTRA = ((2,6,4,1),(3,5,4,1))


def measure(mask,old,shape=MAIN,profile=None):
    """Only the victim changes between spare and recent. Admission stays fixed."""
    require(mask in MASKS and old in OLD,'outside the comparison grid')
    args,opts = inputs(old,4,'spare',mask,shape)
    _,slots,latencies,_ = opts['posted']
    if profile is not None:
        require(isinstance(profile,LogicalDelays),'expected logical delays')
        latencies = profile
    summaries,details = [],[]
    common = None
    for policy in POLICIES:
        opts['posted'] = policy,slots,latencies,mask
        job,path = execute(args,opts)
        t = cut(mask)
        require(job['events'][t-1][:5]==['W',0,2,4,1] and job['events'][t][0]=='X'
                and job['stale']==2 and job['peak_scratch']==args[3],'handoff changed')
        schedule = [(e[0] if e[0]=='W' else 'R',*e[1:4]) for e in job['events']
                    if e[0] in ('R','W','Y','K') and e[4]]
        signature = job['events'][:t+1],job['c'],schedule
        if common is None:
            common = signature
        require(common==signature,'different work or cancellation')
        rows = explain(job,latencies,mask)
        require(len(rows)==path.count('R'),'read count mismatch')
        costs = [sum(r[i+1]-r[i] for r in rows) for i in (1,2,3)]
        summaries.append([job['cycles'],*costs,path])
        details.append(rows)
    return summaries,details


def stress():
    """Periodic delays advance on logical reloads, including local hits."""
    for shape in EXTRA:
        timings = []
        for mask,seed in product(MASKS,range(8)):
            # The first two writes must still be pending at cancellation.
            profile = LogicalDelays((6,5)+tuple(1+(i*i+seed*i+3*seed)%13 for i in range(1,12)))
            runs,_ = measure(mask,6,shape,profile)
            timings.append([r[0] for r in runs])
        for a,b in ((2,0),(3,2)):
            delta = [t[a]-t[b] for t in timings]
            print(shape,POLICIES[a],'minus',POLICIES[b],sum(delta),min(delta),max(delta),
                  'faster/equal/slower',*(sum((x>0)-(x<0)==sign for x in delta) for sign in (-1,0,1)))


def reverse():
    """A directed counterexample found separately from the stress grid."""
    return measure('000101',6,EXTRA[0],LogicalDelays((6,5,5,18,18,7)))


def generate():
    cases = []
    for mask,old in product(MASKS,OLD):
        runs,rows = measure(mask,old)
        cases.append([mask,old,cut(mask),runs,rows if old==4 else None])
    runs,rows = reverse()
    cases.append(['000101',None,cut('000101'),runs,rows])
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--case',nargs=2,metavar=('MASK','OLD'))
    group.add_argument('--reverse',action='store_true')
    group.add_argument('--write',action='store_true')
    args = parser.parse_args()
    if args.case:
        mask,old = args.case
        if mask not in MASKS or old not in map(str,OLD):
            parser.error('choose two open bits in six and an old delay from '+str(OLD))
        runs,details = measure(mask,int(old))
    if args.reverse:
        runs,details = reverse()
    if args.case or args.reverse:
        for name,run,rows in zip(POLICIES,runs,details,strict=True):
            print(name,'clocks / base / alignment / contention / path',*run)
            print('tag issue due first-open reply')
            for row in rows:
                print(*row)
        return
    cases = generate()
    stress()
    js = 'const reloadWaitCases = '+json.dumps(cases,separators=(',',':'))+';\n'
    if args.write:
        DATA.write_text(js)
    require(DATA.read_text()==js,'stale read wait data')
    print(len(cases)-1,'paired cases and one directed reversal checked across four policies')


if __name__=='__main__':
    main()
