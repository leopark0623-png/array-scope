"""Plan a one-row or one-column corner test without matrices or simulator traces."""
import argparse
from bisect import bisect_left
from dataclasses import dataclass, replace
from typing import NamedTuple


class Service:
    """Jump to the clock after the nth accepted beat of a periodic port."""

    def __init__(self, mask):
        if not isinstance(mask,str) or len(mask)>64 or '1' not in mask or set(mask)-set('01'):
            raise ValueError('expected 1 to 64 binary digits with at least one 1')
        self.period = len(mask)
        self.slots = [i for i,bit in enumerate(mask) if bit=='1']

    def finish(self, start, beats):
        if type(start) is not int or type(beats) is not int or min(start,beats)<0:
            raise ValueError('expected nonnegative clock and beat count')
        if beats==0:
            return start
        cycle,phase = divmod(start,self.period)
        skip,index = divmod(bisect_left(self.slots,phase)+beats-1,len(self.slots))
        return (cycle+skip)*self.period+self.slots[index]+1


@dataclass(frozen=True)
class Profile:
    response: str = '101'
    latency: tuple[int,...] = (1,1,5)
    mode: str = 'elastic'
    stalls: bool = False
    read: str = '1'
    write: str = '1'
    commit: str = '1'

    def __post_init__(self):
        for bits in (self.response,self.read,self.write,self.commit):
            Service(bits)
        if self.mode not in ('serial','elastic') or type(self.stalls) is not bool:
            raise ValueError('bad mode or stall setting')
        if (type(self.latency) is not tuple or not 1<=len(self.latency)<=64 or
                any(type(n) is not int or not 1<=n<=64 for n in self.latency)):
            raise ValueError('expected a tuple of 1 to 64 delays in [1,64]')


class Cost(NamedTuple):
    cycles: int
    packets: int
    # Exclusive ends of load, compute and store, in snake order.
    ends: tuple[tuple[int,int,int],...]


def occupancy(step, lanes, k, stride):
    """Maximum lane count in either bank of one panel on this diagonal."""
    active = max(0,min(lanes,step+1)-max(0,step-k+1))
    # A address = step + r*(k-1). B address = step*w + c*(1-w).
    # Consecutive positions alternate banks exactly when the stride is odd.
    return (active+1)//2 if stride%2 else active


def estimate(d, k, extension, p=Profile(), *, events=None, samples=0, decision_delay=0,
             latency_step=None, latency_step2=None):
    """Predict one replacement job. Optionally log packet and advance clocks."""
    if type(d) is not int or not 2<=d<=16 or type(k) is not int or not 1<=k<=64:
        raise ValueError('expected side 2..16 and reduction length 1..64')
    if extension not in ('row','column') or not isinstance(p,Profile):
        raise ValueError('expected row or column and a timing profile')
    read,write,reply,commit = map(Service,(p.read,p.write,p.response,p.commit))
    if type(samples) is not int or not 0<=samples<=64:
        raise ValueError('expected 0..64 post-reset samples')
    if type(decision_delay) is not int or not 0<=decision_delay<=64:
        raise ValueError('expected a decision delay in 0..64')
    start = p.latency
    changes = []
    after = start
    for index,pair in enumerate((latency_step,latency_step2)):
        if pair is None:
            continue
        if not isinstance(pair,tuple) or len(pair)!=2:
            raise ValueError('expected (clock,shift)')
        cut,shift = pair
        if (type(cut) is not int or not 0<=cut<=10**9 or
                type(shift) is not int or not 0<=shift<len(start)):
            raise ValueError('invalid latency step')
        if index and (not changes or cut<=changes[-1][0]):
            raise ValueError('latency steps must be in increasing clock order')
        after = after[shift:]+after[:shift]
        changes.append((cut,after))
    t = 1 + samples + decision_delay  # The selector cannot observe new bits.
    packets = 0
    ends = []
    h2,w2 = (2,1) if extension=='row' else (1,2)
    # Two cached panels. Reuse A across each tile row and B at the turn.
    for h,w in ((d,d),(d,w2),(h2,w2),(h2,d)):
        if len(ends) in (0,2):
            t = read.finish(t,(h*k+1)//2)
        if len(ends)!=2:
            t = read.finish(t,(w*k+1)//2)
        loaded = t
        refill = False
        for step in range(k+h+w-2):
            if p.stalls and step%5==2:
                t += 1
                refill = False
            count = max(occupancy(step,h,k,k-1),occupancy(step,w,k,1-w))
            if not count:  # A drain diagonal still advances the mesh.
                t += 1
                refill = False
            for _ in range(count):
                issue = t-int(refill)
                pattern = start
                for cut,after in changes:
                    if issue<cut:
                        break
                    pattern = after
                due = issue+pattern[issue%len(pattern)]
                t = reply.finish(due,1)
                if events is not None:
                    events.append(('packet',issue,t-1))
                refill = p.mode=='elastic'
            if events is not None:
                events.append(('advance',len(ends),step,t-1))
            packets += count
        computed = t
        t = write.finish(t,2*h*w)
        ends.append((loaded,computed,t))
    return Cost(commit.finish(t,1),packets,tuple(ends))


def rotations(d,k,p):
    """Only response-ready alignment varies. Keep the other clocks fixed."""
    for i in range(len(p.response)):
        q = replace(p,response=p.response[i:]+p.response[:i])
        yield q,estimate(d,k,'row',q),estimate(d,k,'column',q)


def _costs(pairs):
    costs = list(pairs)
    if not costs:
        raise ValueError('at least one phase required')
    for row,column in costs:
        if type(row) is not int or type(column) is not int or min(row,column)<0:
            raise ValueError('expected nonnegative cycle counts')
    return costs


def _choice(row,column):
    return 'row' if row<column else 'column' if column<row else 'tie'


def minimax(pairs):
    """Smallest worst excess over choosing with exact response phase."""
    gaps = [row-column for row,column in _costs(pairs)]
    row = max(0,max(gaps))
    column = max(0,-min(gaps))
    return _choice(row,column),row,column


def worst_time(pairs):
    """Deadline objective. Compare maximum absolute times over the same phases."""
    row,column = map(max,zip(*_costs(pairs)))
    return _choice(row,column),row,column


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('side',type=int,help='array side, 2 to 16')
    parser.add_argument('k',type=int,help='reduction length, 1 to 64')
    parser.add_argument('--mode',choices=('serial','elastic'),default='elastic')
    parser.add_argument('--latency',default='1,1,5',help='comma-separated issue delays')
    parser.add_argument('--stalls',action='store_true')
    for key in ('response','read','write','commit'):
        parser.add_argument('--'+key,default=getattr(Profile,key),help='periodic ready bits')
    a = parser.parse_args()
    try:
        p = Profile(a.response,tuple(map(int,a.latency.split(','))),a.mode,a.stalls,
                    a.read,a.write,a.commit)
        rows = list(rotations(a.side,a.k,p))
    except ValueError as error:
        parser.error(str(error))
    print('phase mask row_clocks column_clocks row_packets column_packets fastest')
    costs = []
    for i,(q,r,c) in enumerate(rows):
        choice = _choice(r.cycles,c.cycles)
        print(i,q.response,r.cycles,c.cycles,r.packets,c.packets,choice)
        costs.append((r.cycles,c.cycles))
    if any(max(pair)>100000 for pair in costs):
        print('Projection exceeds the C++ stream trace limit for at least one case.')
    choice,r,c = minimax(costs)
    print(f'Minimize worst extra clocks: {choice} (row {r}, column {c})')
    choice,r,c = worst_time(costs)
    print(f'Minimize worst total clocks: {choice} (row {r}, column {c})')


if __name__=='__main__':
    main()
