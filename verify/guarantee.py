"""Independent finite game. Reset precedes selection, READY follows it."""
from functools import lru_cache
from .edges import require


@lru_cache(maxsize=8192)
def game(gap, lifetime, lag_a, lag_b, stalls, resets):
    """Return A-first, B-first and adaptive wins, allowing intentional idles."""
    require(all(type(x) is int for x in (gap,lifetime,lag_a,lag_b,stalls,resets))
            and gap>0 and 1<=lag_a<=lifetime<=64 and 1<=lag_b<=lifetime
            and 0<=stalls<=64 and 0<=resets<=64, 'invalid service contract')
    release = lag_a-gap,lag_b
    end = lifetime-gap,lifetime

    @lru_cache(None)
    def win(t, left, held, low, budget, allowed):
        # left contains unoffered copies. A held packet is already on time.
        if any(t>end[i] for i in left):
            return False
        if budget and not win(t+1,left,held,low,budget-1,allowed):
            return False
        if held is not None:
            return handshake(t,left,held,low,budget)
        for i in left:
            if i not in allowed or release[i]>t:
                continue
            rest = tuple(j for j in left if j!=i)
            if not rest or handshake(t,rest,i,0,budget):
                return True
        return win(t+1,left,None,0,budget,allowed)

    def handshake(t,left,i,low,budget):
        # The same offer must work for both replies from the environment.
        if not win(t+1,left,None,0,budget,left):
            return False
        return low==stalls or win(t+1,left,i,low+1,budget,left)

    result = tuple(win(1,(0,1),None,0,resets,choices) for choices in ((0,),(1,),(0,1)))
    win.cache_clear()
    return result


def bounded_turns(case,a,b):
    a_first,b_first,adapt = game(b-a,case.lifetime,case.echo_delay,case.second_delay,
                                case.stalls,case.resets)
    require(adapt==(a_first or b_first),'adaptive gap')
    if not adapt:
        return None
    if case.earliest and b_first and b+case.second_delay<a+case.echo_delay:
        a_first = False
    clock = b
    cuts = 0
    starts = [None,None]
    for i in ((0,1) if a_first else (1,0)):
        low = 0
        while True:
            clock += 1
            if clock in (case.first,case.second):
                cuts += 1
                require(cuts<=case.resets,'copy reset limit exceeded')
                continue
            if clock<(a,b)[i]+(case.echo_delay,case.second_delay)[i]:
                continue
            if starts[i] is None:
                starts[i] = clock
                require(clock<=(a,b)[i]+case.lifetime,'missed first offer')
            if case.mask[clock%len(case.mask)]=='1':
                break
            low += 1
            require(low<=case.stalls,'copy stall limit exceeded')
    return starts
