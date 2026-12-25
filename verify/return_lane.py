"""Audit a shared response trace using only accepted commands and bus signals."""
from verify.posted import spill_delay


def audit(job, queue, posted, policy):
    """Check slot ownership, stable valid, capacity and two-way fairness."""
    def require(ok, reason):
        if not ok:
            raise ValueError(f'clock {t} {reason}')

    def first(bank):
        return min(((due, tag) for tag, due in bank.items() if due <= t),
                   default=(0, -1))[1]

    rotating = policy in ('rr', 'rr-all')
    if not rotating and policy not in ('panel', 'spill'):
        raise ValueError('unknown shared-lane policy')
    capacity, panel_latency, mask = queue
    _, _, spill_latency, ack = posted
    events = job['events']
    if not events or mask != ack or len(events) != job['cycles']:
        raise ValueError('expected a complete shared-lane trace')
    responses = {r[0]: r[1] for r in job['returns']}
    decisions = {r[0]: r[1:] for r in job['lane']}
    if len(responses) != len(job['returns']) or len(decisions) != len(job['lane']):
        raise ValueError('duplicate clock')
    panel, spill = {}, {}
    buffered = set()
    draining = False
    serial = contests = generation = rank = 0
    held = owed = pending_panel = None
    # Panel starts with tie priority after every reset.
    preference = 1
    for t, event in enumerate(events):
        kind = event[0]
        receipt = responses.pop(t, -1)
        record = decisions.pop(t, None)
        if kind == 'X':
            generation += 1
            rank = 0
            buffered.clear()
            draining = bool(panel)
            require(receipt == -1 and record is None, 'transfer on reset')
            held = owed = pending_panel = None
            preference = 1
            continue
        window = kind in ('Q', 'D')
        p, s = first(panel), first(spill)
        ready = mask[t % len(mask)] == '1'
        require((kind == 'D') == draining, 'wrong drain phase')
        if window:
            used = len(panel) + len(buffered)
            require(event[9] == used and used <= capacity, 'panel occupancy')
            require(event[6] == p, 'wrong panel candidate')
            if kind == 'D':
                require(not event[3] and event[4] == -1 and not event[5] and event[8] == -1,
                        'issue, advance or installation during drain')
            if event[8] != -1:
                require(event[8] in buffered, 'installation without buffered reply')
                buffered.remove(event[8])
            payload = tuple(event[10])
            require((1 <= len(payload) <= 8) if p >= 0 else not payload,
                    'invalid panel payload width')
            if pending_panel is not None:
                require((p, payload) == pending_panel, 'panel changed before acceptance')
            pending_panel = (p, payload) if p >= 0 and not event[7] else None
        else:
            require(not panel and not buffered, 'panel left outstanding')
        if window and max(p, s) >= 0:
            require(record is not None and record[:2] == [p, s], 'missing or wrong candidates')
            source, fire = record[2:]
            require(source in (0, 1) and (s, p)[source] >= 0, 'empty source')
            require(fire == ready, 'lost service opportunity')
        else:
            require(record is None, 'unexpected decision')
            source = 0 if s >= 0 else None

        if held is not None:
            require(source == held, 'source changed under backpressure')
        elif min(p, s) >= 0:
            if rotating:
                require(source == preference, 'wrong round-robin selection')
            else:
                require(source == int(policy == 'panel'), 'fixed priority')
        held = None if ready else source
        take = ready and source is not None
        require((event[7] if window else 0) == (take and source == 1), 'panel handshake')
        require(receipt == (s if take and source == 0 else -1), 'spill handshake')
        if take:
            if rotating and owed is not None:
                require(source == owed, 'second denial of a waiting source')
            owed = None
            if min(p, s) >= 0:
                contests += 1
                owed = 1-source
            if min(p, s) >= 0 or policy == 'rr-all':
                preference = 1-source
            if source:
                del panel[p]
                if draining:
                    draining = bool(panel)
                else:
                    buffered.add(p)
            else:
                del spill[s]
        if window and event[5]:
            tag = event[4]
            require(used < capacity, 'no free panel slot at issue')
            require(tag >= 0 and tag not in panel and tag not in buffered, 'panel tag still live')
            panel[tag] = t + panel_latency[tag % len(panel_latency)]
        if kind in ('R', 'W') and event[4]:
            spill[serial] = t + spill_delay(spill_latency,serial,generation,kind,rank)
            serial += 1
        if kind in ('R','W','K','Y') and event[4]:
            rank += 1
    require(not (panel or buffered or spill or responses or decisions), 'unmatched responses')
    require(contests == job['contests'], 'contest count')
