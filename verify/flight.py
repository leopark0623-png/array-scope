"""Check controller-clock signatures and a first-divergence window against full inspection."""
from . import compact, pins
from .edges import require


def word(cells):
    fields = compact.signature([cell[4] for cell in cells])
    return sum(v << (9*i) for i,v in enumerate(fields))


def check(baseline, observed, jobs):
    """baseline uses the ordinary executable with inspection. Audit the bus before calling."""
    reference,_,_ = pins.replay(baseline,jobs)
    require(reference['first'] is None,'unclean reference')
    absolute = reference['stream']['absolute']
    frames = baseline['inspection']
    require([t for t in absolute if t is not None]==[f['cycle'] for f in frames],
            'synthetic clear in sample schedule')
    require(baseline['trace']==observed['trace'] and baseline['size']==observed['size'],
            'controller schedule changed')
    flight = observed.get('flight')
    require(type(flight) is dict and set(flight)=={'samples','window','trigger'},'bad flight')
    samples = flight['samples']
    require(type(samples) is list and len(samples)==len(frames),'missing or extra sample')
    full = observed.get('inspection')
    if full is not None:
        require(len(full)==len(frames),'bad inspection length')
    mismatches = []
    for i,(f,s) in enumerate(zip(frames,samples)):
        t = f['cycle']
        tag = [t,f['generation'],f['tile'],int(baseline['trace'][t]['phase']=='mac')]
        require(type(s) is list and len(s)==5 and all(type(x) is int for x in s)
                and s[:4]==tag,'bad sample tag')
        compact.unpack(s[4])
        if s[4]!=word(f['cells']):
            mismatches.append(i)
        if full is not None:
            require({**full[i],'cells':f['cells']}==f and s[4]==word(full[i]['cells']),
                    'compact and full inspection disagree')
    first = mismatches[0] if mismatches else None
    trigger = -1 if first is None else frames[first]['cycle']
    require(type(flight['trigger']) is int and trigger==flight['trigger'],'wrong first trigger')
    indices = [] if first is None else list(range(max(0,first-2),min(len(frames),first+3)))
    window = flight['window']
    require(type(window) is list and len(window)==len(indices),'wrong window length')
    for i,frame in zip(indices,window):
        require(type(frame) is dict and set(frame)=={'cycle','cells'} and
                type(frame['cycle']) is int and frame['cycle']==samples[i][0],'window shifted')
        cells = frame['cells']
        require(type(cells) is list and len(cells)==baseline['size']**2,'wrong cell count')
        for cell in cells:
            require(type(cell) is list and len(cell)==5 and all(type(x) is int for x in cell)
                    and cell[0] in (0,1) and cell[2] in (0,1)
                    and all(-128<=cell[j]<=127 for j in (1,3))
                    and -(1<<31)<=cell[4]<(1<<31),'invalid PE record')
        require(word(cells)==samples[i][4],'window signature mismatch')
        if full is not None:
            require(cells==full[i]['cells'],'window differs from full inspection')
    return [samples[i][0] for i in mismatches]
