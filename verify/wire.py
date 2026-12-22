"""Project a validated full-identity trace onto a finite tag/slot interface."""
from itertools import zip_longest
from .edges import require


def events(run, unavailable=None):
    link = run['return_path']
    tags = link['tags']
    latency = link['latency']
    ready = run['responses']['mask']
    config = run.get('guard')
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
            for slot in range(2):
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
        while ready[t%len(ready)]=='0':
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
