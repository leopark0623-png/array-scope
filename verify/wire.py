"""Project a validated full-identity trace onto a finite tag/slot interface."""
from functools import lru_cache
from itertools import zip_longest
from .edges import require


def safe_turn(mask, now, deadline, transfers, budget):
    """Worst-case continuation after granting an original on an awake edge.

    Explore interruptions and normal service independently of the C++ slot
    count. Once transfers finish, one non-reset edge must still be available.
    """
    if budget<0 or now>=deadline:
        return False

    @lru_cache(None)
    def visit(t, left, cuts):
        if t>deadline:
            return False
        if cuts and not visit(t+1,left,cuts-1):
            return False
        return left==0 or visit(t+1,left-int(mask[t%len(mask)]=='1'),cuts)

    return visit(now+1,transfers-int(mask[now%len(mask)]=='1'),budget)


def echo_edges(run):
    """Merge original deadlines and copies by whole handshakes, skipping resets."""
    if 'echo' not in run:
        return {}
    cfg = run['echo']
    guard = run.get('guard')
    basic = {'index','delay','saved','offered','discarded'}
    burst = basic | {'count','policy','windows','max_wait'}
    reserved = burst | {'reset_budget','resets_seen'}
    require(isinstance(guard,dict) and type(guard.get('lifetime')) is int and
            1<=guard['lifetime']<=64 and isinstance(cfg,dict) and
            set(cfg) in (basic,burst,reserved) and all(type(cfg[k]) is int for k in basic) and
            1<=cfg['delay']<=guard['lifetime'],'invalid echo parameters')
    count = cfg.get('count',1)
    if set(cfg)==reserved:
        require(cfg['policy'] in ('reserve','paced') and type(count) is int and 2<=count<=16 and
                type(cfg['reset_budget']) is int and 0<=cfg['reset_budget']<=32 and
                type(cfg['resets_seen']) is int,'invalid reset budget')
    elif set(cfg)==burst:
        require(type(count) is int and 2<=count<=16 and
                cfg['policy'] in ('batch','alternate','slack'),'invalid burst')
    link = run['return_path']
    latency = link['latency']
    mask = run['responses']['mask']
    cuts = set(link['resets'])
    queue = sorted(i+latency[i%len(latency)] for i,row in enumerate(run['trace'])
                   if row.get('grants'))
    require(1<=cfg['index']<=len(queue),'invalid echo index')

    def accepted(t):
        while t in cuts or mask[t%len(mask)]=='0':
            t += 1
        return t

    end = -1
    peak = 0
    i = 0

    def original():
        nonlocal end,peak,i
        end = accepted(max(end+1,queue[i]))
        peak = max(peak,end-queue[i])
        i += 1

    while i<cfg['index']:
        original()
    saved = end
    target = saved+cfg['delay']
    while i<len(queue) and queue[i]<target:
        original()

    ready = [j for j,bit in enumerate(mask) if bit=='1']
    gap = max(b-a for a,b in zip(ready,ready[1:]+[ready[0]+len(mask)]))
    occupied = {}
    windows = []
    for k in range(count):
        start = max(end+1,target)
        while start in cuts:
            start += 1
        deadline = saved+guard['lifetime']
        while k and i<len(queue) and queue[i]<=start:
            policy = cfg['policy']
            if policy in ('reserve','paced'):
                spent = sum(saved<t<start for t in cuts)
                # Ask the interruption tree whether two but not three
                # queued originals can safely precede the remaining copies.
                if (policy=='paced' and '0' not in mask and not spent and 2*k<count
                        and i+1<len(queue) and queue[i+1]<=start
                        and safe_turn(mask,start,deadline,count-k+1,cfg['reset_budget'])
                        and not safe_turn(mask,start,deadline,count-k+2,cfg['reset_budget'])):
                    break
                if not safe_turn(mask,start,deadline,count-k,cfg['reset_budget']-spent):
                    break
            elif policy=='batch' or (policy=='slack' and (deadline-start)//gap<count-k):
                break
            original()
            start = end+1
            while start in cuts:
                start += 1
            if policy not in ('reserve','paced'):
                break
        require(start-saved<=guard['lifetime'],'late copy')
        end = accepted(start)
        windows.append([start,end])
        for t in range(start,end+1):
            if t not in cuts:
                occupied[t] = 'discard' if t==end else 'hold-copy'
    require((saved,windows[0][0],end)==(cfg['saved'],cfg['offered'],cfg['discarded']),
            'incorrect echo schedule')
    if set(cfg)==reserved:
        require(cfg['resets_seen']==sum(saved<t<windows[-1][0] for t in cuts),
                'incorrect interrupt count')
    if count>1:
        while i<len(queue):
            original()
        require(identical(windows,cfg['windows']) and identical(peak,cfg['max_wait']),
                'incorrect burst schedule')
    return occupied


def events(run, unavailable=None):
    occupied = echo_edges(run)
    base = original_events(run,unavailable,occupied)
    if not occupied:
        yield from base
        return
    saved = None
    clocks = iter(occupied)
    t = next(clocks,None)
    for event in base:
        if event[0]==run['echo']['saved'] and event[1] in ('take','drop'):
            saved = event[2:]
        while t is not None and t<=event[0]:
            require(saved is not None,'missing original reply')
            yield [t,occupied[t],*saved]
            t = next(clocks,None)
        yield event
    while t is not None:
        require(saved is not None,'missing tail reply')
        yield [t,occupied[t],*saved]
        t = next(clocks,None)


def original_events(run, unavailable, occupied):
    link = run['return_path']
    tags = link['tags']
    latency = link['latency']
    ready = run['responses']['mask']
    config = run.get('guard')
    rotate = 'rotate_slots' in run
    if rotate:
        require(run['rotate_slots'] is True and config is not None,'bad slot rotation')
    previous = {}
    if 'guard' in run:
        require(isinstance(config,dict) and set(config)=={'bits','lifetime'} and
                type(config['bits']) is int and 0<=config['bits']<=3 and
                type(config['lifetime']) is int and 1<=config['lifetime']<=64,'bad guard')
    # Track accepted transfers by address. Count issues even across resets.
    last = {}
    issues = {}
    address = {}
    buffered = set()
    epoch = 0
    for t,row in enumerate(run['trace']):
        if row['phase']=='reset':
            epoch += 1
            for i in buffered:
                del address[i]
            buffered.clear()
            continue
        for field,accept,hold in [('response','take','hold'),('stale','drop','hold-old')]:
            if field not in row:
                continue
            r = row[field]
            i = r['issued']
            yield [t,accept if r['ready'] else hold,*address[i],r['lanes']]
            if r['ready']:
                last[address[i]] = t
                if field=='stale':
                    del address[i]
                else:
                    buffered.add(i)
        if 'collect' in row:
            i = row['collect']
            buffered.remove(i)
            yield [t,'collect',*address.pop(i),[]]
        if row.get('grants') or (config and unavailable is not None):
            tag = epoch % tags
            busy = {a[:2] for a in address.values()}
            # Prefer the tag's least recently issued slot, breaking ties by index.
            slots = sorted(range(2),key=lambda s: previous.get((tag,s),-1)) if rotate else range(2)
            for slot in slots:
                pair = tag,slot
                if pair in busy:
                    continue
                key = pair
                if config:
                    key += (issues.get(pair,0) % (2**config['bits']),)
                    if key in last and t-last[key]<config['lifetime']:
                        continue
                if row.get('grants'):
                    address[t] = key
                    previous[pair] = t
                    issues[pair] = issues.get(pair,0)+1
                break
            else:
                if unavailable is not None:
                    unavailable.add(t)
            if not row.get('grants'):
                continue
            require(t in address,f'no free slot at clock {t}')
            yield [t,'issue',*address[t],[]]

    # After publication the bus log is the only per-edge observation.
    # Rebuild blocked offers from original issue times and the ready mask.
    t = len(run['trace'])
    for due,i in sorted((i+latency[i%len(latency)],i) for i in address):
        t = max(t,due)
        lanes = [[x[0],x[3]] for x in run['trace'][i]['grants']]
        while t in occupied or ready[t%len(ready)]=='0':
            if t not in occupied:
                yield [t,'hold-old',*address[i],lanes]
            t += 1
        yield [t,'drop',*address[i],lanes]
        t += 1


def identical(want,got):
    # JSON booleans and floating-point indices compare equal to some integers.
    if type(want) is not type(got):
        return False
    if isinstance(want,list):
        return len(want)==len(got) and all(identical(a,b) for a,b in zip(want,got))
    return want==got


def check(run):
    require(isinstance(run.get('wire'),list),'missing wire trace')
    for want,got in zip_longest(events(run),run['wire']):
        if want is None:
            raise ValueError('extra wire event')
        require(identical(want,got),f'wire mismatch at clock {want[0]}: expected {want}, got {got}')


def blocked_edges(run):
    # Look only at earlier issues and the current service/collection phase.
    # The independent calendar decides whether the next grant must occur.
    blocked = set()
    if 'guard' in run:
        for _ in events(run,blocked):
            pass
    return blocked
