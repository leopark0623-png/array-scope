"""Replay accepted reads into a fixed byte pool. Check either renaming or explicit moves."""
from itertools import groupby
from .edges import require


def check(run):
    """Independently reconstruct every lane from the bus and last observed uses."""
    d, depth, space = run['size'], run['k'], run['stage']
    require(run['cache'] == 2 and run['order'] == 'snake', 'unsupported layout')
    size = d * depth
    pool = [None] * (2*size + space)
    banks = {'A': list(range(size)), 'B': list(range(size, 2*size))}
    stage = list(range(2*size, len(pool)))
    taps = {f['cycle']: f['lanes'] for f in run['boundary']}
    origins = run['origins']
    engine = run.get('copy')
    moved = direct = active = exposed = 0
    releases = borrowed = peak = transfers = 0
    for tile, group in groupby(run['trace'], key=lambda x: x['tile']):
        events = list(group)
        i, j = origins[tile]
        h, w = min(d, run['m']-i), min(d, run['n']-j)
        current = depth*(h+w)
        victim = None
        if tile+1 < len(origins):
            ni, nj = origins[tile+1]
            require((ni == i) != (nj == j), 'not one retained panel')
            victim = 'B' if ni == i else 'A'
            lanes = slice(d, 2*d) if victim == 'B' else slice(0, d)
            last = max(e['cycle'] for e in events if e['phase'] == 'mac'
                       and any(q >= 0 for q, _ in taps[e['cycle']][lanes]))
        fill = copied = staged = 0
        released = False
        for e in events:
            t = e['cycle']
            # With no MAC window left, a pending read still belongs
            # to the old stage through drain. Remap it at store entry.
            can_release = e['phase']=='store' or ('recycle' in run and e['phase'] in ('mac','stall'))
            if victim and not released and t > last and can_release:
                bank = banks[victim]
                if engine:
                    # Fixed addresses. Invalidate all previous contents.
                    for addr in bank:
                        pool[addr] = None
                else:
                    bank[:fill], stage[:fill] = stage[:fill], bank[:fill]
                    require(sorted(banks['A'] + banks['B'] + stage) == list(range(len(pool))),
                            'aliased byte allocation')
                released = True
                current -= (w if victim == 'B' else h)*depth
                releases += int(e['phase'] in ('stall', 'mac'))
            if e['panel'] in banks:
                kind, off, data = e['panel'], e['offset'], bytes.fromhex(e['data'])
                dest = banks[kind]
                if e['early']:
                    require(kind == victim and off == fill, 'wrong early read')
                    if not released:
                        dest = stage
                require(off+len(data) <= len(dest), 'offer exceeds storage')
                if e['ready']:
                    origin = origins[e['target']][0 if kind == 'A' else 1]
                    for pos, val in enumerate(data, off):
                        pool[dest[pos]] = (kind, origin, pos, val)
                    transfers += len(data)
                    if e['early']:
                        fill += len(data)
                        if released:
                            direct += len(data)
                        else:
                            staged += len(data)
            if 'copy' in e:
                require(engine and released and e['panel'] in ('C','-'), 'slot conflict')
                chunk = e['copy']
                raw = bytes.fromhex(chunk['data'])
                require(chunk['offset']==copied and len(raw)==min(engine['width'],staged-copied)
                        and raw, 'wrong copy interval')
                for pos, val in enumerate(raw, copied):
                    item = pool[stage[pos]]
                    require(item and item[-1] == val, 'wrong copy data')
                    pool[bank[pos]], pool[stage[pos]] = item, None
                copied += len(raw)
                moved += len(raw)
                active += 1
                exposed += int(e['phase']=='copy')
            require(fill == e['fill'], 'wrong prefetched length')
            if e['phase'] in ('mac','stall'):
                for lane, (q, val) in enumerate(taps[t]):
                    if q < 0:
                        continue
                    kind, org, pos = ('A', i, lane*depth+q) if lane < d else ('B', j, q*w+lane-d)
                    require(pool[banks[kind][pos]] == (kind, org, pos, val % 256),
                            f'wrong input at cycle {t}, lane {lane}')
            peak = max(peak, current+fill)
            borrowed = max(borrowed, fill-space)
        if engine:
            require(copied == staged, 'incomplete prefix')
    if engine:
        require((moved,direct,active,exposed) == tuple(engine[k] for k in ('bytes','direct','clocks','exposed')),
                'copy totals disagree')
    if 'recycle' in run:
        require(run['recycle'] == dict(input_budget=len(pool), releases=releases,
                                   live_peak=peak, borrowed_peak=borrowed), 'wrong allocation summary')
    require(transfers == run['stats']['read_bytes'], 'read total mismatch')
