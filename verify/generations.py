"""Check serial, resident split-K work across cancellations, including discarded lanes."""
from verify.diagnose import integers, require
from verify.split_k import expected


def audit(job, args, opts):
    """Return publication mismatches. Inconsistent or incomplete traces raise ValueError."""
    gold = expected(*args, **opts)
    events = gold['events']
    require(all(isinstance(e,list) and integers(e[1:]) for e in job['events']) and
            integers(job['commit']), 'invalid event')
    require(all(integers(r) and len(r)==22 and r[19] in (0,1) for r in job['coupled']),
            'bad clock sample')
    require(job['events'] == events and job['commit'] == gold['commit'], 'schedule or payload')
    wall = [t for t, r in enumerate(job['coupled']) if r[19]]
    require([job['coupled'][t][18] for t in wall] == list(range(len(events))) and
            wall[-1]+1 == job['publication_clocks'], 'clock alignment')
    _, _, pairs, depths = opts['replace']
    work = [(args[0], args[1], args[2]), *[(a,b,d) for (a,b),d in zip(pairs,depths,strict=True)]]
    samples = {}
    for row in job['updates']:
        require(integers(row) and len(row)==6, 'invalid PE sample')
        edge, cell, q, x, y, total = row
        key = edge, cell, q
        require(key not in samples, 'duplicate PE sample')
        samples[key] = x, y, total

    active = None
    jobs, staged, target = [], {}, {}
    for edge, event in enumerate(events):
        op, base, pos, size, fire = event[:5]
        if op == 'I':
            require(active is None and base == len(jobs), 'expected sequential installs')
            active = base
            a, b, depth = work[active]
            m, k, n = len(a), len(b), len(b[0])
            require(depth==k or event[5]==m*n, 'resident outputs required')
            info = dict(install=wall[edge], products=0, merges=0, staged=0, first=None)
            jobs.append(info)
            target = {}
            prefixes = {}
        elif op == 'X':
            require(active is not None, 'reset before install')
            info['cancel'] = wall[edge]
            active = None
        elif op in ('T','M','C','V'):
            require(active is not None, 'no owner')
            if op == 'V':
                if fire:
                    require(edge == len(events)-1 and base == active, 'early publication')
                    info['publish'] = wall[edge]
                continue
            end = min(k, base+depth)
            if op == 'T' and fire:
                # Diagonal delay is row + column. A reset can cut any diagonal short.
                for cell in range(m*n):
                    i, j = divmod(cell,n)
                    q = base + pos - i - j
                    if base <= q < end:
                        # Extend the independent dot product only as work reaches this cell.
                        prefix = prefixes.setdefault(cell,[0])
                        require(len(prefix)==q+1, 'nonconsecutive product')
                        prefix.append(prefix[-1]+a[i][q]*b[q][j])
                        total = prefix[-1]-prefix[base]
                        require(samples.pop((edge,cell,q),None)==(a[i][q],b[q][j],total),
                                f'job {active} edge {edge} cell {cell} K {q}')
                        info['products'] += 1
            if op in ('M','C'):
                for lane in range(size if op=='M' else size//4):
                    cell = pos+lane
                    require(cell in prefixes and len(prefixes[cell])==end+1, 'early merge')
                    dot = prefixes[cell][-1]
                    require(event[5+lane]==dot, 'prefix dot mismatch')
                    if not fire:
                        continue
                    if op == 'M':
                        info['merges'] += 1
                    else:
                        require(end==k and cell not in target, 'bad stage')
                        key = active, edge, cell
                        staged[key] = dot
                        target[cell] = key
                        info['staged'] += 1
                        if cell == 0:
                            info['first'] = [wall[edge],dot]
    require(not samples, 'unconsumed PE sample')
    require(len(jobs)==len(work) and 'publish' in jobs[-1] and len(target)==m*n and
            integers(job['c']) and len(job['c'])==len(job['origins'])==m*n, 'incomplete publication')
    require(4*sum(r['staged'] for r in jobs[:-1])==job['discarded_bytes'], 'discard accounting')
    wrong, misrouted = [], []
    for cell, source in enumerate(job['origins']):
        require(integers(source) and len(source)==3 and tuple(source) in staged,
                'origin never staged')
        require(staged[tuple(source)]==job['c'][cell], 'value and origin disagree')
        if tuple(source)!=target[cell]:
            misrouted.append(cell)
        if job['c'][cell]!=gold['c'][cell]:
            wrong.append(cell)
    return dict(jobs=jobs, wrong=wrong, misrouted=misrouted)
