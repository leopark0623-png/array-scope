"""A conservative clock budget independent of traces and operand values."""


from verify.posted import JobDelays, LogicalDelays, spill_delay


def gap(mask):
    """Maximum clocks up to and including a grant, starting at any phase."""
    if not mask or '1' not in mask or set(mask)-set('01'):
        raise ValueError('no periodic service guarantee')
    return 1+max(map(len,(mask+mask).split('1')))


def issue_slack(tags,read,forecast,feedback):
    """Extra clocks before a second offer, independent of actual service."""
    from verify.tagged import validate_policy
    validate_policy(tags,False,forecast,feedback)
    if feedback is not None:
        return feedback-1
    if forecast is not None:
        return gap(read)+2*gap(forecast)-2
    return 0


def restart_bound(shape, masks, posted, ready, queue=None, *, descriptor=False, fetch=None, tags=None, forecast=None, feedback=None, setup_port=None):
    """Clocks strictly after the last sampled X through V, both policies.

    Assume every partial sum spills, no forwarding and no concurrency credit.
    Also cover a full bank of outstanding requests of each kind on reset.
    """
    m,k,n,d = shape
    if min(shape)<1 or d>k:
        raise ValueError('invalid dimensions')
    read,write,step = map(gap,masks)
    passes = (k+d-1)//d
    pairs = (m*n+1)//2
    beats = sum((width*m+7)//8 + (width*n+7)//8
                for width in (min(d,k-i) for i in range(0,k,d)))
    spills = pairs*(passes-1)
    cost = dict(inputs=beats*read, mesh=(k+passes*(m+n-2))*step,
                merges=pairs*passes, writes=pairs*passes*write,
                reloads=spills*read, publish=gap(ready))
    _,slots,delays,ack = posted
    if isinstance(delays,JobDelays):
        delays = tuple(d for row in delays.rows for d in row)
    if isinstance(delays,LogicalDelays):
        delays = delays.values
    cost['spill_returns'] = (slots+2*spills)*(max(delays)+gap(ack))
    if queue:
        slots,delays,panel_ack = queue
        cost['panel_returns'] = (slots+beats)*(max(delays)+gap(panel_ack))
        cost['install'] = beats
    if descriptor:
        cost['descriptor'] = 2*read+1
    if fetch is not None:
        if not descriptor or type(fetch) is not int or not 1<=fetch<=64:
            raise ValueError('invalid descriptor delay')
        cost['fetch_returns'] = 3*(fetch+gap(ack)-1)
    if tags is not None:
        from verify.tagged import validate
        validate(tags,descriptor,fetch)
        count,first,second = tags
        cost['tag_returns'] = count*max(first,second)+first+second+(count+2)*(gap(ack)-1)
    if setup_port is not None:
        from verify.setup_port import service_cost
        service = service_cost(setup_port, tags, forecast)
        count, first, second = tags
        cost['descriptor'] = 2*service+1
        cost['tag_returns'] = count*max(first,second)+first+second+(count+2)*(service-1)
    slack = issue_slack(tags,masks[0],forecast,feedback)
    if slack:
        cost['issue_hold'] = slack
    return cost


def _grant(mask):
    """First clock *after* a handshake at or after t."""
    gap(mask)
    if len(mask) > 32:
        raise ValueError('mask too long')
    waits = [(mask+mask).index('1', i)-i+1 for i in range(len(mask))]
    return lambda t: t + waits[t % len(waits)]


def _bank(config):
    slots, delays, mask = config
    if (type(slots) is not int or not 1 <= slots <= 32 or not 1 <= len(delays) <= 32
            or any(type(x) is not int or not 1 <= x <= 64 for x in delays)):
        raise ValueError('invalid bank')
    return slots, delays, _grant(mask)


def _carry(events, returns, spill, panel):
    """Reconstruct outstanding due clocks from a validated prefix through X."""
    if events and events[-1][0] != 'X':
        raise ValueError('prefix must end at reset')
    responses = {r[0]: r[1] for r in returns}
    if len(responses) != len(returns):
        raise ValueError('duplicate response clock')
    stores, inputs = {}, {}
    serial = generation = rank = 0
    for t, e in enumerate(events):
        if e[0]=='X':
            generation += 1
            rank = 0
        if t in responses:
            tag = responses.pop(t)
            if e[0] == 'X' or tag not in stores or stores.pop(tag) > t:
                raise ValueError('invalid spill response')
        if e[0] in ('R','W') and e[4]:
            delays = spill[1]
            stores[serial] = t + spill_delay(delays,serial,generation,e[0],rank)
            serial += 1
        if e[0] in ('R','W','Y','K') and e[4]:
            rank += 1
        if e[0] in ('Q','D'):
            if not panel:
                raise ValueError('unexpected panel traffic')
            if e[7] and (e[6] not in inputs or inputs.pop(e[6]) > t):
                raise ValueError('invalid panel response')
            if e[5]:
                if e[4] in inputs:
                    raise ValueError('duplicate panel request')
                delays = panel[1]
                inputs[e[4]] = t + delays[e[4] % len(delays)]
    if responses or len(stores) > spill[0] or len(inputs) > (panel[0] if panel else 0):
        raise ValueError('inconsistent prefix')
    return serial, list(stores.values()), list(inputs.values())


def phase_bound(shape, masks, posted, ready, *, scratch, refill=None, queue=None,
                lane=None, events=(), returns=(), descriptor=False, fetch=None, overlap=False, tags=None, forecast=None, feedback=None, setup_port=None):
    """Bound clocks from immediately after X through V, or from power-on.

    Provide only the audited prefix (including X), its spill receipts, the
    incoming shape and the fixed service configuration. No later reset.
    See docs/DEADLINE.md for the serialization argument and assumptions.
    """
    m, k, n, d = shape
    if (any(type(x) is not int for x in shape) or min(shape) < 1 or max(m,n) > 16
            or k > 4096 or d > min(k,128) or type(scratch) is not int or scratch > 65536):
        raise ValueError('invalid layout')
    if (posted[0] not in ('global','address','forward','retain','first','unused','wide','guarded','alternate')
            or refill not in (None,'ping','a-first','shared','dual')
            or (queue is not None and refill not in ('shared','dual'))
            or lane not in (None,'rr','rr-all','panel','spill')
            or (lane and (not queue or queue[-1] != posted[-1]))):
        raise ValueError('incompatible service configuration')
    read, write, step = map(_grant, masks)
    publish = _grant(ready)
    table = posted[2] if isinstance(posted[2],JobDelays) else None
    logical = isinstance(posted[2],LogicalDelays)
    if logical:
        slots,_,grant = _bank((posted[1],posted[2].values,posted[3]))
        spill = (slots,posted[2],grant)
    elif table:
        # A prefix can end before any future scheduled reset. Use the
        # current generation for the uninterrupted suffix, even in that case.
        generation = sum(e[0]=='X' for e in events)
        store_delay = spill_delay(table,0,generation,'W')
        read_delay = spill_delay(table,0,generation,'R')
        slots,_,grant = _bank((posted[1],(store_delay,),posted[3]))
        spill = (slots,table,grant)
    else:
        spill = _bank(posted[1:])
    panel = _bank(queue) if queue is not None else None
    serial, old_s, old_p = _carry(events, returns, spill, panel)
    start = len(events)

    def drain(due, ack):
        t = start
        for release in sorted(due):
            t = ack(max(t, release))
        return t

    slack = issue_slack(tags,masks[0],forecast,feedback)
    outstanding = {}
    if tags is not None:
        from verify.tagged import validate
        validate(tags,descriptor,fetch)
        for t,e in enumerate(events):
            if e[0]!='G':
                continue
            if e[4]:
                if e[3] in outstanding or not 0<=e[3]<tags[0] or e[2] not in (0,8):
                    raise ValueError('invalid live tag')
                outstanding[e[3]] = t+tags[1+e[2]//8]
            if e[6] and (e[5] not in outstanding or outstanding.pop(e[5])>t):
                raise ValueError('invalid tag return')
        if outstanding and (old_p or (old_s and not overlap)):
            raise ValueError('incompatible residuals')

    reserved = set()
    fence = start
    if fetch is not None:
        if not descriptor or type(fetch) is not int or not 1<=fetch<=64:
            raise ValueError('invalid descriptor delay')
        # A reset cannot erase the physical request. A discarded return
        # consumes the same service slot as a live one.
        due = None
        for t,e in enumerate(events):
            if e[0]=='L' and e[4]:
                if due is not None:
                    raise ValueError('descriptor slot reused')
                due = t+fetch
            if e[0] in ('U','O') and e[4]:
                if due is None or t<due:
                    raise ValueError('unexpected descriptor return')
                due = None
    def reply(release):
        t = spill[2](release)
        while t-1 in reserved:
            t = spill[2](t)
        return t

    if (fetch is not None or tags is not None) and overlap and not old_p:
        # With no residual panel, only old spills can take a slot away
        # from a descriptor. Reserve them at their absolute grant dates.
        cursor = start
        for release in sorted(old_s):
            cursor = spill[2](max(cursor, release))
            reserved.add(cursor-1)
        end = start if tags is not None or due is None else reply(max(start,due))
    else:
        if fetch is not None and due is not None:
            old_s.append(due)
        end = drain(old_s + old_p if lane else old_s, spill[2])
        if panel and not lane:
            end = max(end, drain(old_p, panel[2]))

    if setup_port is not None and (overlap or not descriptor):
        raise ValueError('shared setup requires drained descriptor mode')
    if descriptor:
        if setup_port is not None:
            from verify.setup_port import service_cost
            # Charge every transfer separately. A pending contender either
            # moves or another transfer does, so RR needs only one gap.
            service = service_cost(setup_port, tags, forecast)
            delay = sum(max(0, release-end) for release in outstanding.values())
            end += (4+len(outstanding))*service + delay + sum(tags[1:])-2 + slack
        elif tags is not None:
            # Only the count and release dates affect capacity. A response
            # on the issue edge can release credit for the following edge.
            pending = sorted(outstanding.values())
            cursor = end
            for index,latency in enumerate(tags[1:]):
                if index:
                    # Closing the issue gate cannot prevent earlier responses.
                    end += slack
                if len(pending)==tags[0]:
                    cursor = reply(max(cursor,pending.pop(0)))
                    end = max(end,cursor)
                end = read(end)
                while pending and reply(max(cursor,pending[0]))<=end:
                    cursor = reply(max(cursor,pending.pop(0)))
                pending.append(end-1+latency)
                pending.sort()
            for release in pending:
                cursor = reply(max(cursor,release))
            end = max(end,cursor)
        else:
            for _ in range(2):
                end = read(end)
                if fetch is not None:
                    end = reply(end-1+fetch)
        end += 1
        if reserved:
            fence = max(reserved)+1
            # A single pass with direct reads cannot use the response
            # lane again before publication. Only that fence needs to wait.
            if panel or d<k:
                end = max(end,fence)

    slots = spill[0] + (panel[0] if panel else 0)
    room = scratch - 8*slots - d*(m+n)*(2 if refill == 'ping' and d < k else 1)
    if room < 0:
        raise ValueError('insufficient scratch')
    pairs = (m*n+1)//2
    local = pairs if room >= 4*m*n else room//8

    def load(t, width):
        beats = (width*m+7)//8 + (width*n+7)//8
        for j in range(beats):
            if panel and j >= panel[0]:
                t += 1  # make room for one issue even if every slot is buffered
            t = read(t)
            if panel:
                delays = panel[1]
                t = panel[2](t - 1 + delays[j % len(delays)])
        return t + (min(beats, panel[0]) if panel else 0)

    # Optional forwarding changes the latency of *later* requests. Preserve
    # the latest cursor for each reachable next spill ordinal modulo period.
    # Job-specific service has a single state regardless of bypasses.
    writes = (store_delay,) if table else spill[1]
    reloads = (read_delay,) if table else spill[1]
    if logical:
        # Start a fresh attempt. A local hit takes one clock and advances
        # the same phase as a reload, so the serialized reload dominates.
        writes = reloads = posted[2].values
        serial = 0
    period = len(writes)
    states = {serial % period: load(end, d)}
    for base in range(0, k, d):
        width = min(d, k-base)
        more = base+width < k

        def compute(t):
            if base and not refill:
                t = load(t, width)
            for _ in range(width+m+n-2):
                t = step(t)
            if more and refill:
                t = load(t, min(d,k-base-width))
            return t

        states = {i: compute(t) for i,t in states.items()}
        for pair in range(pairs):
            external = pair >= local
            if base and external:
                reads = {(i+1)%period: spill[2](read(t)-1+reloads[i])
                         for i,t in states.items()}
                if not logical and posted[0] in ('forward','retain','first','unused','wide','guarded'):
                    for i,t in states.items():
                        reads[i] = max(reads.get(i,0), t+1)
                states = reads
            if not more:
                states = {i: write(t+1) for i,t in states.items()}
            elif external:
                states = {(i+1)%period: spill[2](write(t+1)-1+writes[i])
                          for i,t in states.items()}
            else:
                states = {i: t+1 for i,t in states.items()}
    return publish(max(fence,max(states.values()))) - start
