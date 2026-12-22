"""Chronological lower bounds and an exact short-job search for two read credits."""
from dataclasses import dataclass
from .edges import require


@dataclass(frozen=True)
class Job:
    start: int
    count: int
    flight: tuple
    ready: str
    guard: int
    bits: int
    rotate: bool
    # Earlier issues in reservation order, with transfer edges including drops.
    history: tuple = ()

    def __post_init__(self):
        require(all(type(n) is int for n in (self.start,self.count,self.guard,self.bits))
                and self.start>=0 and 1<=self.count<=32 and 1<=self.guard<=64
                and 0<=self.bits<=3 and type(self.rotate) is bool,'invalid job')
        require(isinstance(self.flight,tuple) and 1<=len(self.flight)<=64
                and all(type(d) is int and 1<=d<=64 for d in self.flight),'bad flight')
        require(isinstance(self.ready,str) and len(self.ready)<=64 and
                '1' in self.ready and set(self.ready)<=set('01'),'bad mask')
        require(all(type(s) is int and s in (0,1) and type(t) is int and t>=0
                    for s,t in self.history) and
                len({t for _,t in self.history})==len(self.history),'bad history')

    @property
    def begin(self):
        return max([self.start]+[t for _,t in self.history])

    def due(self,t):
        return t+self.flight[t%len(self.flight)]


def bounds(job):
    """Return lower edges for issues, chronological transfers and ordered collects."""
    issued,transferred,collected = [],[],[]
    prior = sorted(t for _,t in job.history)
    keys = 2<<job.bits
    arrivals = []
    for j in range(job.count):
        first = issued[-1]+1 if issued else job.begin
        if j>=2:
            first = max(first,collected[j-2])
        if len(prior)+j>=keys:
            first = max(first,(prior+transferred)[-keys]+job.guard)
        issued.append(first)
        # Each suffix needs distinct launch edges. Later launches can be faster.
        # Beyond this window no additional edge can improve the first count dues.
        arrivals.append(sorted(job.due(s) for s in range(first,first+job.count-j+max(job.flight))))
        t = max(a[j-i] for i,a in enumerate(arrivals))
        if j:
            t = max(t,transferred[-1]+1)
        while job.ready[t%len(job.ready)]=='0':
            t += 1
        transferred.append(t)
        collected.append(max(t,collected[-1]+1 if j else 0))
    return issued,transferred,collected


def initial(job):
    # Each ring is ordered from the next sequence through the most recent one.
    rings = [(0,)*(1<<job.bits) for _ in range(2)]
    pref = 0
    for s,t in job.history:
        rings[s] = rings[s][1:]+(t+job.guard,)
        if job.rotate:
            pref = 1-s
    return 0,(),tuple(rings),pref


def choices(job,t,state):
    """Service, collect, then return grant and optional defer successors."""
    n,queue,rings,pref = state
    # A negative due time denotes a received but uncollected reply.
    if queue and job.ready[t%len(job.ready)]=='1':
        winner = min(((due,i) for i,(_,due) in enumerate(queue) if 0<=due<=t),default=None)
        if winner:
            i = winner[1]
            s = queue[i][0]
            queue = queue[:i]+((s,-1),)+queue[i+1:]
            rings = list(rings)
            rings[s] = rings[s][:-1]+(t+job.guard,)
    if queue and queue[0][1]<0:
        queue = queue[1:]
    # Absolute deadlines already reached cannot affect any future decision.
    rings = tuple(tuple(x if x>t else 0 for x in ring) for ring in rings)
    wait = (n,queue,rings,pref)
    if n<job.count and len(queue)<2:
        for s in (pref,1-pref):
            if rings[s][0] or (queue and queue[0][0]==s):
                continue
            updated = list(rings)
            updated[s] = rings[s][1:]+(0,)
            grant = (n+1,queue+((s,job.due(t)),),tuple(updated),1-s if job.rotate else 0)
            return (grant,wait)
    return (wait,)


def plan(job,greedy_end):
    """Breadth first by edge, with the shortest defer list per identical state."""
    require(type(greedy_end) is int and job.begin<greedy_end<=job.begin+4096,'bad horizon')
    frontier = {initial(job):()}
    visited = 0
    for t in range(job.begin,greedy_end+1):
        following = {}
        best = None
        for state,holds in frontier.items():
            visited += 1
            for skip,nxt in enumerate(choices(job,t,state)):
                path = holds+(t,) if skip else holds
                n,pending,_,_ = nxt
                remaining = job.count-n+len(pending)
                if not remaining:
                    if best is None or (len(path),path)<(len(best),best):
                        best = path
                elif remaining<=greedy_end-t:
                    prev = following.get(nxt)
                    if prev is None or (len(path),path)<(len(prev),prev):
                        following[nxt] = path
        if best is not None:
            return t,best,visited
        frontier = following
    raise ValueError('no completion by horizon')
