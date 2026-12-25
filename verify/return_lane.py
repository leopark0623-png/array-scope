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

    _, panel_latency, mask = queue
    _, _, spill_latency, ack = posted
    events = job['events']
    if not events or mask != ack or len(events) != job['cycles']:
        raise ValueError('expected a complete shared-lane trace')
    responses = {r[0]: r[1] for r in job['returns']}
    decisions = {r[0]: r[1:] for r in job['lane']}
    if len(responses) != len(job['returns']) or len(decisions) != len(job['lane']):
        raise ValueError('duplicate clock')
    panel, spill = {}, {}
    serial = contests = generation = 0
    held = owed = None
    for t, event in enumerate(events):
        kind = event[0]
        receipt = responses.pop(t, -1)
        record = decisions.pop(t, None)
        if kind == 'X':
            generation += 1
            require(receipt == -1 and record is None, 'transfer on reset')
            held = owed = None
            continue
        window = kind in ('Q', 'D')
        p, s = first(panel), first(spill)
        ready = mask[t % len(mask)] == '1'
        if window:
            require(event[6] == p, 'wrong panel candidate')
        else:
            require(not panel, 'panel left outstanding')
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
        elif min(p, s) >= 0 and policy != 'rr':
            require(source == int(policy == 'panel'), 'fixed priority')
        held = None if ready else source
        take = ready and source is not None
        require((event[7] if window else 0) == (take and source == 1), 'panel handshake')
        require(receipt == (s if take and source == 0 else -1), 'spill handshake')
        if take:
            if policy == 'rr' and owed is not None:
                require(source == owed, 'second denial of a waiting source')
            owed = None
            if min(p, s) >= 0:
                contests += 1
                owed = 1-source
            if source:
                del panel[p]
            else:
                del spill[s]
        if window and event[5]:
            tag = event[4]
            require(tag not in panel, 'panel tag still live')
            panel[tag] = t + panel_latency[tag % len(panel_latency)]
        if kind in ('R', 'W') and event[4]:
            spill[serial] = t + spill_delay(spill_latency,serial,generation,kind)
            serial += 1
    require(not (panel or spill or responses or decisions), 'unmatched responses')
    require(contests == job['contests'], 'contest count')
