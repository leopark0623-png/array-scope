"""Reconstruct live and cancelled read ownership on the physical time axis."""
from bisect import bisect_right

from verify.diagnose import require


def audit(job):
    """Use after spill_arrivals.check validates the schedule and returned data.

    A read occupies the ingress buffer on [arrival, retirement). Its reset
    status changes on the first producer reset following its issue. A trace
    reader reset alone cannot cancel a producer transaction.
    """
    end = job['publication_clocks']
    samples = job.get('buffered_reads')
    require(isinstance(samples, list) and len(samples) == end, 'missing wall samples')
    enabled = [t for t, row in enumerate(job['coupled']) if row[19]]
    require(enabled and len(enabled) == len(job['events']) and enabled[-1] == end-1, 'clock mapping')
    resets = []
    requests = []
    for wall, event in zip(enabled, job['events'], strict=True):
        if event[0] == 'X':
            resets.append(wall)
        if event[0] in ('R', 'W') and event[4]:
            requests.append((wall, event[0]))
    due = {tag: wall for wall, tag in job['arrivals']}
    tags = set(range(len(requests)))
    require(len(job['arrivals']) == len(tags) and set(due) == tags, 'arrival tags')
    live = [0]*(end+1)
    killed = [0]*(end+1)
    writes = {}
    reads = {}
    for local, tag, op, _, stale, lo, hi in job['returns']:
        require(tag in tags and 0 <= local < len(enabled), 'bad retirement')
        tags.remove(tag)
        issue, kind = requests[tag]
        arrival, retire = due[tag], enabled[local]
        require(kind == op and issue < arrival <= retire and retire not in resets,
                'bad lifetime')
        if op != 'R':
            continue
        index = bisect_right(resets, issue)
        cancel = resets[index] if index < len(resets) and resets[index] < retire else None
        require(stale == int(cancel is not None), 'wrong read owner')
        split = retire if cancel is None else max(arrival, cancel)
        live[arrival] += 1
        live[split] -= 1
        killed[split] += 1
        killed[retire] -= 1
        if cancel is None:
            writes[retire] = (tag, lo, hi)
        reads[tag] = (issue, arrival, cancel, retire)
    require(not tags, 'missing retirement')
    nlive = ndead = 0
    register = (-1, 0, 0)
    for wall, row in enumerate(samples):
        nlive += live[wall]
        ndead += killed[wall]
        register = writes.get(wall, register)
        expected = [nlive, ndead, register[0] if wall in writes else -1, *register]
        require(isinstance(row, list) and all(type(x) is int for x in row)
                and row == expected, f'wall {wall} got {row}, expected {expected}')
    require(nlive == ndead == 0, 'undrained reads')
    return reads
