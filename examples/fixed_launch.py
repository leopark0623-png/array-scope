"""Choose when to start the same signed matrix product under latency changes."""
import argparse
from collections import Counter
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from corner_plan import estimate
from examples.latency_pair import profile, search, observe, options, require
from examples.selector_jitter import SPANS


def sample(mask,p,gap,*,offset=0):
    """Return the observed bits and elapsed time, with bit zero at the root."""
    if type(mask) is not int or not 0<=mask<128 or gap not in SPANS:
        raise ValueError('invalid mask or waits')
    for n in range(1,7):
        if mask>>n&1 and not mask>>((n-1)//2)&1:
            raise ValueError('unreachable bit')
    bits = ''
    for t in SPANS[gap][1:]:
        node = int('1'+bits,2)-1
        if not mask>>node&1:
            break
        bits += p.response[(t+offset)%len(p.response)]
    return bits,offset+SPANS[gap][len(bits)]


@lru_cache(None)
def bounds(j,i,n):
    return search(profile(j,i),2,3,'column',start=2+n)


def optimize(budget):
    """Stop now or read and solve the two distinguishable subgroups."""
    if type(budget) is not int or not 0<=budget<=2:
        raise ValueError('expected budget 0..2')
    costs = {(i,n): max(bounds(j,i,n)[budget][0] for j in range(4))
             for i,n in product(range(5),range(8))}
    fixed = [max(costs[i,n] for i in range(5)) for n in range(8)]

    def choose(states,depth,node,delay):
        if not states:
            return 0,0
        stop = max(costs[i,SPANS[g][depth]+delay-1] for i,g in states),0
        if depth==3:
            return stop
        groups = [[],[]]
        for i,g in states:
            t = SPANS[g][depth+1]
            groups[int(profile(0,i).response[t%5])].append((i,g))
        (a,x),(b,y) = [choose(group,depth+1,2*node+1+bit,delay)
                       for bit,group in enumerate(groups)]
        return min(stop,(max(a,b),1<<node|x|y))

    paths = list(product(range(5),SPANS))
    best = min((*choose(paths,0,0,delay),delay) for delay in (1,2,3))
    return fixed,best


def plan(p,n,cuts):
    events = []
    cost = estimate(2,3,'column',p,decision_delay=n+1,events=events,**options(cuts))
    return cost.cycles,{e[1] for e in events if e[0]=='packet'}


def grid(p,starts):
    """Enumerate *shared* changes using the union of the current grant sets."""
    def walk(cuts):
        runs = [plan(p,n,cuts) for n in starts]
        yield tuple(t for t,_ in runs),cuts
        if len(cuts)==2:
            return
        last = cuts[-1][0] if cuts else -1
        for t in sorted(set.union(*(g for _,g in runs))):
            if t>last:
                for shift in range(1,len(p.latency)):
                    yield from walk(cuts+((t,shift),))
    yield from walk(())


def check_grid():
    count = 0
    for j,i,n in product(range(4),range(5),range(8)):
        worst = [0]*3
        for (end,),cuts in grid(profile(j,i),(n,)):
            worst[len(cuts)] = max(worst[len(cuts)],end)
            count += 1
        require([max(worst[:b+1]) for b in range(3)]==[t for t,_ in bounds(j,i,n)],
                f'bad bound {j} {i} {n}')
    return count


@lru_cache(None)
def extremes(j,i,n):
    low = high = None
    count = 0
    maxima = [0,0]
    for times,cuts in grid(profile(j,i),(0,n)):
        delta = times[1]-times[0]
        item = delta,times,cuts
        if low is None or delta<low[0]:
            low = item
        if high is None or delta>high[0]:
            high = item
        maxima = list(map(max,maxima,times))
        count += 1
    require(maxima==[bounds(j,i,x)[2][0] for x in (0,n)],'missed maximum')
    return low,high,count


def replay(j,i,g,mask,delay,cuts):
    p = profile(j,i)
    bits,elapsed = sample(mask,p,g)
    seen,log = [],[]
    cost = observe(2,3,p,'column',samples=len(bits),start_mask=mask,decision_delay=delay,
                   gap=tuple(map(int,g)),recorded=seen,packet_log=log,**options(cuts))
    predicted = estimate(2,3,'column',p,decision_delay=elapsed+delay,**options(cuts))
    require(''.join(seen)==bits and cost==predicted,'bad prefix or tile timing')
    return dict(bits=bits,start=1+elapsed+delay,end=cost[0],log=log)


def study():
    scores = [optimize(b) for b in range(3)]
    print(scores,flush=True)
    fixed,(end,mask,delay) = scores[2]
    require((min(fixed),end,mask,delay)==(292,290,5,2),'unexpected policy')
    cases = []
    counts = Counter()
    ranges = []
    partitions = {}
    for j,i,g in product(range(4),range(5),SPANS):
        _,elapsed = sample(mask,profile(j,i),g)
        n = elapsed+delay-1
        lo,hi,count = extremes(j,i,n)
        partitions[j,i,n] = count
        ranges.append((lo[0],hi[0]))
        a,b = bounds(j,i,0)[2],bounds(j,i,n)[2]
        counts['better' if b[0]<a[0] else 'worse' if b[0]>a[0] else 'tie'] += 1
        trials = []
        for cuts in (lo[2],hi[2],a[1],b[1]):
            left = replay(j,i,g,0,1,cuts)
            right = replay(j,i,g,mask,delay,cuts)
            trials.append(dict(cuts=cuts,left=left,right=right))
        for trial,expected in zip(trials,(lo,hi)):
            require((trial['left']['end'],trial['right']['end'])==expected[1],'wrong paired times')
        require(trials[2]['left']['end']==a[0] and trials[3]['right']['end']==b[0],'wrong peak')
        cases.append(dict(j=j,i=i,g=g,trials=trials))
    require(counts==dict(better=12,tie=48,worse=20),'per-scenario peak mismatch')
    require(min(ranges)[0]==-74 and max(x[1] for x in ranges)==74 and
            all(a<0<b for a,b in ranges),'paired range changed')
    print(dict(counts),len(partitions),'distinct timing cases',sum(partitions.values()),
          'joint representatives',len(cases)*8,'C++ runs',flush=True)
    return cases


def pack(cases):
    # Lookup gaps after the last read do not affect a trace. Share data
    # only after comparing the full replays, including the sampled bits.
    scenarios,logs = [],[]
    for c in cases:
        runs = c['trials']
        if runs not in logs:
            logs.append(runs)
        scenarios.append([c['j'],c['i'],c['g'],logs.index(runs)])
    return dict(scenarios=scenarios,logs=logs)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true',help='refresh offline witnesses')
    parser.add_argument('--grid',action='store_true',help='cross-check all eight launch times')
    parser.add_argument('--replay',nargs=4,metavar=('LATENCY','READY','GAPS','CASE'))
    args = parser.parse_args()
    if args.replay:
        j,i,g,key = args.replay
        keys = ('gain','loss','fixed','adaptive')
        if (args.write or args.grid or j not in list('0123') or i not in list('01234')
                or g not in SPANS or key not in keys):
            parser.error('use --replay 0..3 0..4 00|01|10|11 gain|loss|fixed|adaptive alone')
        j,i = int(j),int(i)
        n = 1+sample(5,profile(j,i),g)[1]
        lo,hi,_ = extremes(j,i,n)
        cuts = (lo[2],hi[2],bounds(j,i,0)[2][1],bounds(j,i,n)[2][1])[keys.index(key)]
        print(json.dumps(dict(cuts=cuts,left=replay(j,i,g,0,1,cuts),right=replay(j,i,g,5,2,cuts))))
    else:
        if args.grid:
            count = check_grid()
            require(count==283360,'unexpected grid size')
            print(count,'single-schedule representatives',flush=True)
        data = json.dumps(pack(study()),separators=(',',':'))
        page = ROOT/'fixed-launch.html'
        before,after = page.read_text().split('const data=')
        generated = before+'const data='+data+';'+after.split(';',1)[1]
        if args.write:
            page.write_text(generated)
        else:
            require(generated==page.read_text(),'stale fixed launch witnesses')
