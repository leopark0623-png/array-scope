"""Two-credit service calendar and a separate trace-based ownership check."""
from collections import deque
from heapq import heappop, heappush

from .edges import require


def calendar(plan, begin, holds, mask, link):
    # Flatten the precomputed bank queues, keeping the diagonal boundaries.
    todo = deque((s, group, j+1 == len(groups))
                 for s, groups in enumerate(plan)
                 for j, group in enumerate(groups) if group)
    times = link['times']
    port = link['old']
    live = {}
    order = deque()
    buffered = set()
    rows = []

    def service(t):
        if not port or port[0][0] > t:
            return None
        sent = port[0][1]
        ready = mask[t % len(mask)] == '1'
        if ready:
            heappop(port)
        if sent in live:
            if ready:
                buffered.add(sent)
            return dict(issued=sent, ready=ready, lanes=live[sent])
        return None

    # Old replies also consume service during loads and between tiles.
    for t in range(link['cursor'], begin):
        if not port:
            break
        service(t)
    for step, groups in enumerate(plan):
        if holds and step % 5 == 2:
            require(not order, 'issue crossed hold')
            rows.append(['stall', step, [], service(begin+len(rows))])
        while True:
            t = begin+len(rows)
            returned = service(t)
            advance = not groups[0]
            if order and order[0][0] in buffered:
                sent, advance = order.popleft()
                buffered.remove(sent)
                del live[sent]
            issue = []
            if todo and len(order) < 2:
                future, group, last = todo[0]
                barrier = holds and future > step and future % 5 == 2
                drain = link['policy'] == 'drain' and port and not order
                if not barrier and not drain:
                    todo.popleft()
                    issue = group
                    live[t] = [[g[0], g[3]] for g in group]
                    order.append((t, last))
                    heappush(port, (t+times[t % len(times)], t))
            rows.append(['mac' if advance else 'stall', step, issue, returned])
            if advance:
                break
    require(not order and not todo, 'unfinished tile')
    link['cursor'] = begin+len(rows)
    return rows


def audit(run, link, mask):
    latency = link['latency']
    memory = {}
    pending = deque()
    filled = set()
    aborted, flushed, drops = [], [], []
    peak = overtakes = 0
    for t, row in enumerate(run['trace']):
        expected = {}
        if row['phase'] == 'reset':
            require(t == run['reset_at'] and not row.get('grants'), 'invalid reset')
            require(run['cancelled']['issued'] == next(iter(pending), -1), 'wrong cancellation')
            aborted = list(memory)
            flushed = [i for i in pending if i in filled]
            pending.clear()
            filled.clear()
        elif memory:
            due, sent = min((i+latency[i % len(latency)], i) for i in memory)
            if due <= t:
                ready = mask[t % len(mask)] == '1'
                stale = sent not in pending
                expected['stale' if stale else 'response'] = dict(
                    issued=sent, ready=ready, lanes=memory[sent])
                if ready:
                    del memory[sent]
                    if stale:
                        drops.append([sent, t])
                    else:
                        overtakes += sent != pending[0] and pending[0] not in filled
                        filled.add(sent)
        if pending and pending[0] in filled:
            expected['collect'] = pending.popleft()
            filled.remove(expected['collect'])
        require({k:row[k] for k in ('response','stale','collect') if k in row} == expected,
                f'wrong return or collection at clock {t}')
        if row.get('grants'):
            require(len(pending) < 2 and (link['policy'] == 'tagged' or
                    all(i in pending for i in memory)), 'unavailable read credit')
            pending.append(t)
            memory[t] = [[g[0], g[3]] for g in row['grants']]
            peak = max(peak, len(memory)+len(filled))
    require(not pending, 'uncollected reads')
    slots = 2 if link['policy'] == 'drain' else 4
    require(link == dict(credits=2, policy=link['policy'], latency=latency, aborted=aborted,
                         flushed=flushed, drops=drops, outstanding=list(memory), peak=peak,
                         overtakes=overtakes, payload_bytes=slots*2*min(run['size'],run['banking']['count'])),
            'incorrect dual-credit totals')
