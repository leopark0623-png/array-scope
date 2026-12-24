"""Audit a one-entry fall-through stage from an event log, without a scheduler."""
from collections import Counter

from .hold import audit as stability, need, packet


def ledger(c, lines):
    """Track physical ownership through resets, queue release and collection."""
    buffered = c.sharing.endswith('_buf')
    lines = list(lines)
    need(stability(lines)['first'] is None, 'unstable receiver')
    waiting, filled, released = {}, {}, {}
    uses = Counter()
    priority = [0,1]
    sources, arrivals, deliveries = [], [], []
    data = Counter()
    parked = incoming = original = issue = collect = None
    held_copy = False
    t = generation = copies = 0
    for line in lines:
        op, *args = line.split()
        if op == 'admit':
            need(buffered and incoming is None, 'unexpected admission')
            incoming = packet(args)
        elif op in ('hold', 'old', 'take', 'drop'):
            original = op, packet(args)
        elif op in ('hold-copy', 'discard'):
            need(copies < len(sources), 'copy without source')
            stamp, payload = sources[copies]
            need(payload == packet(args), 'wrong replay')
            if not held_copy:
                lower = c.second_delay if copies else c.echo_delay
                need(lower <= t-stamp <= c.lifetime, 'copy outside receiver window')
            held_copy = op == 'hold-copy'
            copies += int(not held_copy)
        elif op == 'issue':
            need(issue is None and len(args)==3, 'bad issue')
            issue = tuple(map(int,args))
        elif op == 'collect':
            need(collect is None and len(args)==3, 'bad collection')
            collect = tuple(map(int,args))
        elif op == 'end':
            need(not waiting and not filled and parked is None and copies==2, 'incomplete drain')
            need(len(arrivals)==len(deliveries)==sum(uses.values()), 'lost packet')
            need(sum(b-a for a,b in zip(arrivals,deliveries))==data['occupied'],
                 'inconsistent residence time')
            return data, arrivals, deliveries
        if op not in ('tick', 'reset', 'tail'):
            continue
        need((op=='reset') == (t in (c.first,c.second)), 'wrong reset clock')
        data['tail'] += int(op=='tail')
        data['occupied'] += int(parked is not None)
        if op == 'reset':
            need(incoming is issue is collect is None, 'reset handshake')
            generation += 1
            filled.clear()
            data['retained'] += int(parked is not None)
        if incoming:
            need(waiting.get(incoming[:2], (None,))[0]==incoming[2], 'admission without owner')
            arrivals.append(t)
        drain = False
        if original:
            kind, payload = original
            slot = payload[:2]
            need(slot in waiting and waiting[slot][0]==payload[2], 'stale original ID')
            cancelled = waiting[slot][1] != generation
            need(cancelled == (kind in ('old','drop')), 'wrong generation')
            if buffered:
                need(payload == (parked or incoming), 'stage payload or order')
            drain = kind in ('take','drop')
            if drain:
                del waiting[slot]
                if not cancelled:
                    filled[slot] = payload[2]
                released[payload[:3]] = t
                if len(sources)<2:
                    sources.append((t,payload))
                deliveries.append(t)
                if not buffered:
                    arrivals.append(t)
                data['dropped'] += int(cancelled)
        if parked is not None:
            need(drain or incoming is None, 'overwrite while full')
            if drain:
                data['replace' if incoming else 'drain'] += 1
                parked = incoming
        elif incoming:
            data['bypass' if drain else 'store'] += 1
            parked = None if drain else incoming
        if collect:
            need(filled.pop(collect[:2],None)==collect[2], 'collection without data')
        if issue:
            slot = issue[:2]
            need(slot not in waiting and slot not in filled, 'slot still owned')
            age = t-released.get(issue,-c.lifetime-1)
            need(age>=c.lifetime, 'early ID reuse')
            data['boundary'] += int(age==c.lifetime)
            tag, index = slot
            need(0<=tag<c.tags and index in (0,1), 'invalid physical slot')
            codes = (1<<c.bits) + ((c.extra>>(2*tag+index))&1)
            need(issue[2]==uses[slot]%codes, 'wrong sequence')
            # Reconstruct eligibility from logged ownership and retirements.
            # Check the priority order even when a lower-ranked ID is legal.
            if c.alternate_tags:
                def eligible(pair):
                    if pair in waiting or pair in filled:
                        return False
                    pos = 2*pair[0]+pair[1]
                    size = (1<<c.bits)+bool(c.extra & (1<<pos))
                    key = (*pair,uses[pair]%size)
                    return key not in released or released[key]+c.lifetime<=t
                winner = next(pair for tag_id in priority for pair in
                              ((tag_id,0),(tag_id,1)) if eligible(pair))
                need(slot==winner, 'wrong rotating grant')
                priority.remove(tag)
                priority.append(tag)
            uses[slot] += 1
            waiting[slot] = issue[2],generation
        need(len(waiting)-int(parked is not None)<=c.depth, 'queue overflow')
        if c.combined:
            need(len(waiting)<=c.depth, 'combined capacity exceeded')
        incoming = original = issue = collect = None
        t += 1
    raise ValueError('missing end')
