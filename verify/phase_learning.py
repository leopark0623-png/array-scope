"""Project candidate service windows onto observable transfer times."""


class Hypotheses:
    def __init__(self, hint, sensor, delayed, mask, recovery=None, probe=0):
        if (sensor not in ('valid','accept','naive') or type(hint) is not int
                or not 0<=hint<64 or delayed not in (0,1) or '1' not in mask):
            raise ValueError('invalid learner')
        self.phases = [(hint+i)%64 for i in (-1,0,1)]
        self.remaining = set(self.phases)
        self.previous = self.remaining
        self.sensor = sensor
        self.delayed = delayed
        self.mask = mask
        if recovery not in (None,'disable','restart'):
            raise ValueError('invalid recovery')
        if type(probe) is not int or probe not in (0,1,2) or (probe and recovery!='restart'):
            raise ValueError('invalid probe ordinal')
        self.probe = probe
        self.chances = []
        self.first = []
        self.recovery = recovery
        self.conflicts = []
        self.history = []
        self.edge = None

    def block(self,t):
        visible = self.previous if self.delayed and self.edge==t else self.remaining
        if visible!={t%64}:
            return False
        self.chances.append(t)
        return len(self.chances)!=self.probe

    def probe_clock(self):
        return self.chances[self.probe-1] if 0<self.probe<=len(self.chances) else -1

    def observe(self,issue,first,take):
        def project(age):
            if self.sensor!='accept':
                return issue+age
            start = (issue+age)%len(self.mask)
            return issue+age+(self.mask*2).index('1',start)-start

        # Any accepted edge between the projections of 25 and 64
        # can be produced by at least one slow latency in that interval.
        seen = first if self.sensor=='valid' else take
        fast = seen==project(24)
        slow = seen>issue+24 if self.sensor=='naive' else project(25)<=seen<=project(64)
        self.first.append(first)
        self.edge = take
        self.previous = self.remaining
        consistent = {p for p in self.phases if (slow if p==issue%64 else fast)}
        self.remaining = self.previous & consistent
        if self.previous and not self.remaining:
            self.conflicts.append(take)
            if self.recovery=='restart':
                self.remaining = consistent
        self.history.append(sum(1<<i for i,p in enumerate(self.phases) if p in self.remaining))


# Positive aggregate savings on the calibration grid. Key = evidence lag,
# prior issues // 4, registered slot, hint offset, age > 25, fresh transfer.
PROBE_KEYS = frozenset({
    (0,3,0,0,False,True), (0,3,1,0,False,True), (0,3,1,0,True,True),
    (0,2,0,0,False,True), (0,1,0,0,False,False),
    (1,3,0,0,False,False), (1,3,1,0,False,False),
})


def probe_key(t,hint,registered,lag,pairs):
    horizon = t-lag
    visible = [(g,u) for g,u in pairs if u<=horizon]
    if not visible:
        return None
    g,u = visible[-1]
    return lag,len(pairs)//4,int(registered),(hint-t)%64,u-g>25,u==horizon


def planned_grants(job, size=2, banks=4, skew_a=0, skew_b=0):
    """Count nonempty transposed bank queues without a response calendar."""
    from .banking import rounds
    left,right = job
    total = 0
    for i in range(0,len(left),size):
        for j in range(0,len(right[0]),size):
            top = [row[j:j+size] for row in right]
            for groups in rounds(left[i:i+size],top,size,banks,skew_a,skew_b):
                total += sum(bool(g) for g in groups)
    return total


class Adaptive(Hypotheses):
    """Clock-level reference using a full list of completed transfers."""
    def __init__(self,hint,sensor,lag,mask,recovery,registered,guarded=False,planned=None):
        if sensor!='accept' or recovery!='restart':
            raise ValueError('adaptive probe requires accept and restart')
        super().__init__(hint,sensor,lag,mask,recovery)
        self.hint = hint
        self.registered = registered
        self.pairs = []
        self.guarded = guarded
        if planned is not None and (not guarded or type(planned) is not int or planned<=0):
            raise ValueError('invalid progress configuration')
        self.planned = planned
        self.prior = self.bucket = -1

    def observe(self,issue,first,take):
        super().observe(issue,first,take)
        self.pairs.append((issue,take))

    def block(self,t):
        if not super().block(t):
            return False
        if len(self.chances)!=1:
            return True
        key = probe_key(t,self.hint,self.registered,self.delayed,self.pairs)
        if self.planned is not None:
            self.prior = len(self.pairs)
            self.bucket = 4*self.prior//self.planned
            if key is not None:
                key = (key[0],self.bucket,*key[2:])
        if self.guarded:
            if not self.pairs:
                return True
            g,u = self.pairs[0]
            # Earliest transfer under normal service, using only the
            # prefix up to this completed response.
            if u>t-self.delayed or g%64!=self.hint:
                return True
            normal = next((x for x in range(g+24,u+1) if self.mask[x%len(self.mask)]=='1'),u)
            if normal==u:
                return True
        if key in PROBE_KEYS:
            self.probe = 1
            return False
        return True
