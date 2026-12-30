"""Start the next flight job on the edge after commit. Audit the global clock."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from math import lcm
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.panel_restart import grant, rotate
from examples.phase_progress import NEW, READY, STABLE, d, events, operands, packets
from examples.phase_setup import scan_cost

SHAPE = NEW[1]
JOB = operands(*SHAPE)
MASK = READY[1]
PERIOD = lcm(64,len(MASK),3,2)
CENTER = 59
CASES = ((0,0),(0,'progress'),(8,0),(8,'progress'),(scan_cost(SHAPE),'progress'))
EXPECTED = [[sum(x*y for x,y in zip(row,col)) for col in zip(*JOB[1])] for row in JOB[0]]


def absolute(r,start,moving):
    """Check pins by absolute edge number without rotating the simulator masks."""
    rows = r['trace']
    d.require(r['c']==EXPECTED and len(rows)==r['transaction']['commit_cycle']+1,
              'wrong product or commit length')
    d.require(r['retirement']==dict(quiet_cycle=len(rows)-1,edges=[]) and
              (start+len(rows))%2==0,'next job cannot start here')
    d.require(r['avoid_phase']==(CENTER-start)%64 and len(rows)<STABLE[0],'hint or control')
    for i,e in enumerate(rows):
        t = start+i
        d.require(e['cycle']==i,'clock gap')
        if e['valid']:
            panel = e['panel']
            pin = t%2==0 if panel in ('A','B') else t%3==2 if panel=='C' else t%2==1
            d.require(panel in ('A','B','C','K') and e['ready']==pin,('port',t))
        if 'sample_read' in e:
            d.require(e['sample_read']==(t%2==0),('read sample',t))
        if 'sample_ready' in e:
            d.require(e['sample_ready']==(MASK[t%len(MASK)]=='1'),('response sample',t))
        for name in ('stale','response'):
            if name in e:
                d.require(e[name]['ready']==(MASK[t%len(MASK)]=='1'),('reply',t))
    live = events(r)
    d.require(len(live)==32 and r['return_path']['drops'][-1][1]<=live[0][1],'retry boundary')
    for _,issue,take in live:
        # The shift trigger restarts with each job. The bank period does not.
        g = start+issue
        slow = CENTER+int(moving and issue>=133)
        due = g+(59 if g%64==slow else 24)
        while MASK[due%len(MASK)]=='0':
            due += 1
        d.require(start+take==due,('absolute acceptance',g,due,start+take))


def flight(start,cost,probe,moving):
    if type(start) is not int or start<0 or type(moving) is not bool:
        raise ValueError('invalid start or motion')
    ports = tuple(rotate(m,start) for m in d.PORTS)
    mask = rotate(MASK,start)
    hint = (CENTER-start)%64
    latency = [24]*64
    latency[hint] = 59
    pins = ports[0],mask
    a = grant(4,pins,d.DEMO,JOB,0)+1
    b = grant(4,pins,d.DEMO,JOB,a)+1
    r = d.replay(mask,latency,a,b,'all',JOB,avoid=hint,sensor='accept',
                 motion=(133,1) if moving else STABLE,recovery='restart',
                 probe=probe,setup=cost,ports=ports)
    absolute(r,start,moving)
    return r


def measure(args):
    moving,start = args
    baseline = None
    costs = []
    for cost,probe in CASES:
        r = flight(start,cost,probe,moving)
        identity = r['aborted_issues'],r['return_path']['drops'],packets(r)
        if baseline is None:
            baseline = identity
        d.require(identity==baseline,'packet sequence or stale history changed')
        costs.append(len(r['trace']))
    return costs


def measure_all():
    with ProcessPoolExecutor(max_workers=5) as pool:
        rows = list(pool.map(measure,product((False,True),range(0,PERIOD,2)),chunksize=8))
    return dict(fixed=rows[:PERIOD//2],moving=rows[PERIOD//2:])


# Column used after the first job. The delay is paid once per sequence.
WARM = (0,1,0,1,1)


def validate(rows):
    if len(rows)!=PERIOD//2 or any(len(row)!=len(CASES) or
            any(type(n) is not int or n<=0 or n%2 for n in row) for row in rows):
        raise ValueError('incomplete or misaligned flight table')


def orbit(rows,start,case):
    """Elapsed clocks at job boundaries, then the index where repetition starts."""
    if type(start) is not int or not 0<=start<PERIOD or start%2:
        raise ValueError('an even phase in the period is required')
    if type(case) is not int or not 0<=case<len(CASES):
        raise ValueError('unknown policy')
    elapsed = [0]
    seen = {}
    while True:
        phase = (start+elapsed[-1])%PERIOD
        # Keep the first launch distinct even when its phase recurs.
        column = WARM[case] if len(elapsed)>1 else case
        key = phase,column
        if key in seen:
            return elapsed,seen[key]
        seen[key] = len(elapsed)-1
        elapsed.append(elapsed[-1]+rows[phase//2][column])


def duration(path,count):
    if type(count) is not int or count<0:
        raise ValueError('invalid job count')
    elapsed,entry = path
    if count<len(elapsed):
        return elapsed[count]
    loops,remaining = divmod(count-entry,len(elapsed)-1-entry)
    return loops*(elapsed[-1]-elapsed[entry])+elapsed[entry+remaining]


def doubling(rows,case,count):
    """Independent composition by powers of two from every start, cold edge first."""
    cost = [row[case] for row in rows]
    jump = [row[WARM[case]] for row in rows]
    n = count-1
    if n<0:
        raise ValueError('positive count required')
    def extend(prefix):
        return [t+jump[(i+t//2)%len(rows)] for i,t in enumerate(prefix)]
    while n:
        if n&1:
            cost = extend(cost)
        jump = extend(jump)
        n //= 2
    return cost


def report(rows):
    validate(rows)
    paths = [[orbit(rows,t,c) for t in range(0,PERIOD,2)] for c in range(len(CASES))]
    for c,seq in enumerate(paths):
        cycles = {}
        for elapsed,entry in seq:
            key = len(elapsed)-1-entry,elapsed[-1]-elapsed[entry]
            cycles[key] = cycles.get(key,0)+1
        print('column',c,'(jobs, clocks) and number of starts',cycles)
    for count in (1,2,4,8,16,64,256,1000000):
        times = []
        for c,seq in enumerate(paths):
            actual = [duration(path,count) for path in seq]
            d.require(actual==doubling(rows,c,count),'cycle and doubling disagree')
            times.append(actual)
        print('jobs',count,'start zero',[a[0] for a in times])
        for c,ref in ((3,1),(4,0),(1,0)):
            gains = [a-b for a,b in zip(times[ref],times[c])]
            independent = [r[ref]-r[c]+(count-1)*(r[WARM[ref]]-r[WARM[c]]) for r in rows]
            wins = sum(g>0 for g in gains)
            losses = sum(g<0 for g in gains)
            print(c,'vs',ref,'wins/ties/losses',wins,len(rows)-wins-losses,losses,
                  'strict reversals',sum(g*h<0 for g,h in zip(gains,independent)),
                  'range',min(gains),max(gains))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json',type=Path,help='write new flight tables')
    parser.add_argument('--audit-page',action='store_true')
    args = parser.parse_args()
    data = measure_all()
    for name,rows in data.items():
        print(name)
        report(rows)
    if args.json:
        with args.json.open('x',encoding='utf8') as f:
            json.dump(data,f,separators=(',',':'))
    if args.audit_page:
        page = (ROOT/'phase-chain.html').read_text(encoding='utf8')
        source = page.split('<script id="data" type="application/json">')[1].split('</script>')[0]
        d.require(source==json.dumps(data,separators=(',',':')),'stale flight table')
        print('Verified',len(CASES)*PERIOD,'C++ flights against the page')
