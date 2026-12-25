"""Explain partial-sum sources from accepted requests and receipts alone."""
from typing import NamedTuple
from verify.recovery_history import history

POLICIES = ('retain', 'first', 'unused')


class Access(NamedTuple):
    clock: int
    address: int
    writer: int
    source: str
    reason: str
    since: int


class Change(NamedTuple):
    clock: int
    writer: int
    reason: str
    other: int


def explain(job, policy, slots):
    """Identify each writer by its transaction ID even when values repeat.

    Replay pre-edge uses, then completions, then new allocations. The model
    issues at most one request per clock. history checks payloads and epochs.
    """
    if policy not in POLICIES or type(slots) is not int or not 1 <= slots <= 32:
        raise ValueError('invalid retention configuration')
    spans = history(job)
    issues = {start: tag for start,_,_,_,tag in spans}
    ends = {tag: end for _,end,_,_,tag in spans}
    starts = {tag: start for start,_,_,_,tag in spans}
    receipts = {r[0]: r[1:5] for r in job['returns']}
    latest, lost = {}, {}
    uses, changes = [], []
    forwarded = set()
    resident = None
    busy = read_bytes = 0

    def record(tag, reason, other=-1):
        changes.append(Change(t,tag,reason,other))
        lost[tag] = (reason,t)

    for t,event in enumerate(job['events']):
        op = event[0]
        if op == 'X':
            if resident is not None:
                record(resident,'reset')
            resident = None
            latest.clear()
            continue
        if op in ('R','K','Y') and event[4]:
            pos = event[2]
            tag = latest.get(pos)
            if tag is None:
                raise ValueError(f'clock {t} missing writer')
            if ends[tag] >= t:
                want,reason,since = 'Y','pending',starts[tag]
                forwarded.add(tag)
            elif tag == resident:
                want,reason,since = 'K','saved',ends[tag]
                if policy != 'retain':
                    record(tag,'consumed')
                    resident = None
            else:
                want = 'R'
                reason,since = lost[tag]
                read_bytes += event[3]
            if op != want:
                raise ValueError(f'clock {t} expected {want} from write {tag}, got {op}')
            uses.append(Access(t,pos,tag,op,reason,since))

        if t in receipts:
            tag,kind,pos,old = receipts[t]
            busy -= 1
            if kind == 'W' and not old:
                if policy == 'unused' and tag in forwarded:
                    record(tag,'forwarded')
                elif policy != 'retain' and resident is not None:
                    record(tag,'bypassed',resident)
                else:
                    if resident is not None:
                        record(resident,'replaced',tag)
                    resident = tag
                    changes.append(Change(t,tag,'saved',-1))

        if t in issues:
            if busy + int(t in receipts) >= slots:
                raise ValueError(f'clock {t} issue into full queue')
            busy += 1
            tag = issues[t]
            if op == 'W':
                if resident is not None and latest.get(event[2]) == resident:
                    record(resident,'same-address',tag)
                    resident = None
                latest[event[2]] = tag
            if busy == slots and resident is not None:
                record(resident,'capacity',tag)
                resident = None
    if busy or read_bytes != job['bytes']['R']:
        raise ValueError('inconsistent traffic')
    return uses, changes
