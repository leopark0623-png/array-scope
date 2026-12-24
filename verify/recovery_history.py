"""Check posted spill ownership from a completed trace, without a timing model."""


def history(job):
    """Return (acceptance, completion, issue generation, return generation, tag).

    A response on a request edge still occupies its slot at the start of that
    edge. Check dependencies first, then retire. Do not infer ownership from
    the data, which can repeat across attempts.
    """
    if not job['events'] or len(job['events']) != job['cycles']:
        raise ValueError('full trace required')
    returns = {row[0]: row[1:] for row in job['returns']}
    if len(returns) != len(job['returns']):
        raise ValueError('multiple spill responses on one clock')
    pending, stores, memory = {}, {}, {}
    generation = serial = stale = 0
    result = []
    for t, event in enumerate(job['events']):
        op = event[0]
        if op == 'X':
            if t in returns:
                raise ValueError(f'clock {t} completion on reset')
            generation += 1
            continue
        if op in ('W', 'R', 'Y', 'K') and event[4]:
            pos = event[2]
            payload = event[5:7]
            if op in ('Y', 'K'):
                if op == 'Y':
                    entry = pending.get(stores.get(pos))
                    source = (entry[1], entry[4]) if entry else None
                else:
                    source = memory.get(pos)
                    if pos in stores:
                        raise ValueError(f'clock {t} superseded retained pair')
                if source != (generation, payload):
                    raise ValueError(f'clock {t} invalid local source')
            else:
                if pos in stores:
                    raise ValueError(f'clock {t} address {pos} still owned by store {stores[pos]}')
                if op == 'R':
                    if pos not in memory or memory[pos][0] != generation:
                        raise ValueError(f'clock {t} reload from another generation')
                    payload = memory[pos][1]
                else:
                    stores[pos] = serial
                pending[serial] = (t, generation, op, pos, payload)
                serial += 1
        if t in returns:
            tag, kind, address, old, x, y = returns.pop(t)
            if tag not in pending:
                raise ValueError(f'clock {t} unknown response')
            start, origin, command, pos, data = pending.pop(tag)
            if start >= t or (command, pos, data) != (kind, address, [x,y]):
                raise ValueError(f'clock {t} wrong response')
            if old != int(origin != generation):
                raise ValueError(f'clock {t} wrong cancellation flag')
            stale += old
            if kind == 'W':
                del stores[pos]
                memory[pos] = (origin, data)
            result.append((start,t,origin,generation,tag))
    if pending or returns or (serial,stale,generation) != (
            job['completed'],job['stale'],job['resets']):
        raise ValueError('incomplete retirement history')
    return result
