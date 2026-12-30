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
