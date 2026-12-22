"""Project a validated full-identity trace onto a finite tag/slot interface."""
from itertools import zip_longest
from .edges import require


def events(run):
    link = run['return_path']
    tags = link['tags']
    latency = link['latency']
    ready = run['responses']['mask']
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
                if field=='stale':
                    del address[i]
                else:
                    buffered.add(i)
        if 'collect' in row:
            i = row['collect']
            buffered.remove(i)
            yield [t,'collect',*address.pop(i),[]]
        if row.get('grants'):
            tag = epoch % tags
            free = {0,1} - {s for g,s in address.values() if g==tag}
            require(free,f'no free slot at clock {t}')
            address[t] = tag,min(free)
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
