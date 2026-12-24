"""Independent scheduler for a port with interleaved original replies."""
from functools import lru_cache
from .edges import require
from .guarantee import game


@lru_cache(maxsize=16384)
def safe(windows, stalls, resets):
    """Force an original now. Explore every legal continuation of service.

    Windows are inclusive, relative to this awake edge. A transfer whose
    first offer met its deadline may remain locked past that deadline.
    """
    @lru_cache(None)
    def play(t, index, low, cuts):
        if index == len(windows):
            return True
        if low is None and t > windows[index][1]:
            return False
        if t and cuts and not play(t+1,index,low,cuts-1):
            return False
        if low is None:
            if t < windows[index][0]:
                return play(t+1,index,None,cuts)
            if index == len(windows)-1:
                return True
            low = 0
        # Either transfer on this edge or spend one low sample.
        return (play(t+1,index+1,None,cuts) and
                (low==stalls or play(t+1,index,low+1,cuts)))

    answer = play(0,-1,0,resets)
    play.cache_clear()
    return answer


class Shared:
    def __init__(self,c,a=None,b=None):
        self.case = c
        self.cuts = c.resets
        self.lock = None
        self.low = 0
        if c.sharing in ('rolling','lend','rolling_buf','lend_buf'):
            self.windows = []
            self.order = []
            return
        self.windows = [(a+c.echo_delay,a+c.lifetime),(b+c.second_delay,b+c.lifetime)]
        x,y,win = game(b-a,c.lifetime,c.echo_delay,c.second_delay,c.stalls,c.resets)
        self.order = []
        if win:
            self.order = sorted((0,1),key=lambda i: (not (x,y)[i],self.windows[i][0],i))

    def arm(self,t):
        i = len(self.windows)
        require(self.case.sharing in ('rolling','lend','rolling_buf','lend_buf') and i<2,'bad replay slot')
        lag = (self.case.echo_delay,self.case.second_delay)[i]
        self.windows.append((t+lag,t+self.case.lifetime))
        self.order.append(i)

    def reset(self):
        self.cuts -= 1
        require(self.cuts>=0,'copy reset limit exceeded')

    def choose(self,t,due):
        if self.lock is not None:
            return self.lock
        i = self.order[0]
        released = t>=self.windows[i][0]
        if due and (not released or self.case.sharing in ('greedy','credit','lend','lend_buf')):
            windows = tuple((self.windows[j][0]-t,self.windows[j][1]-t) for j in self.order)
            if safe(windows,self.case.stalls,self.cuts):
                return 'original'
        require(t<=self.windows[i][1],'late copy')
        return i if released else None

    def observe(self,choice,ready):
        if choice is None:
            return
        if ready:
            if choice!='original':
                self.order.pop(0)
            self.lock,self.low = None,0
        else:
            self.lock = choice
            self.low += 1
            name = 'original' if choice=='original' else 'copy'
            require(self.low<=self.case.stalls,name+' stall limit exceeded')
