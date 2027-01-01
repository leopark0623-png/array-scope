"""Predict a held store's acceptance from mask phases and two past observations."""
from typing import NamedTuple
from store_bound import capture, deadline, witness


class Forecast(NamedTuple):
    clock: int
    protected: str
    blocked: tuple


def next_slot(mask, t):
    return next(k for k in range(t, t+len(mask)) if mask[k % len(mask)] == '1')


class Calendar:
    """Both ports fair, initially empty at clock zero, no reset or withdrawal."""

    def __init__(self, read, reader, write):
        masks = (read, reader, write)
        if any(not isinstance(m, str) or len(m) > 64 for m in masks):
            raise ValueError('expected binary masks of length 1 to 64')
        self.limit = deadline(*masks)
        self.clients = (('I', read), ('R', reader))
        self.write = write

    def forecast(self, t, lost_at=None):
        """Return the latest feasible grant, or the exact grant with loss history.

        lost_at(client, clock) must say if an eligible client lost to a store.
        A missing callback models arbitrary legal traffic before the offer.
        """
        if type(t) is not int or t < 0:
            raise ValueError('expected nonnegative integer offer clock')
        blocked = set()
        owners = ''
        for client, mask in self.clients:
            last = next((k for k in range(t-1, max(-1, t-1-len(mask)), -1)
                         if mask[k % len(mask)] == '1'), None)
            if last is None or self.write[last % len(self.write)] == '0':
                continue
            if lost_at is not None:
                lost = lost_at(client, last)
                if type(lost) is not bool:
                    raise ValueError('missing loss observation')
                if not lost:
                    continue
            owners += client
            blocked.add(next_slot(mask, t))
        slot = next_slot(self.write, t)
        denied = []
        while slot in blocked:
            denied.append(slot)
            slot = next_slot(self.write, slot+1)
        return Forecast(slot, owners, tuple(denied))


def replay(cfg, run):
    """Check each C edge. Compute forecasts before inspecting current READY."""
    if cfg.get('bus') != 'fair' or cfg.get('output_port') != 'fair' or cfg['reset'] >= 0:
        raise ValueError('requires two fair arbiters and no reset')
    cal = Calendar(cfg['read'], cfg['reader_ready'], cfg['write'])
    history = {}
    pending = None
    beats = iter(run['reader']['beats'])
    reader = next(beats, None)
    rows = []

    def lost_at(client, clock):
        last, lost = history[client]
        if last != clock:
            raise AssertionError('history out of phase')
        return lost

    for t, e in enumerate(run['trace']):
        if e['cycle'] != t:
            raise AssertionError('missing clock')
        store = e['panel'] == 'C' and e['valid']
        if pending is not None and not store:
            raise AssertionError(f'clock {t} store withdrawn')
        if store:
            if pending is None:
                pending = cal.forecast(t, lost_at)
                rows.append((t, cal.forecast(t), pending))
            if bool(e['ready']) != (t == pending.clock):
                raise AssertionError(f'clock {t} expected grant at {pending.clock}')
            if e['ready']:
                pending = None
        # Record only the most recent open slot per client, including idle slots.
        inp = e.get('input', e)
        active = reader is not None and reader[0] == t
        for client, mask in cal.clients:
            if mask[t % len(mask)] == '1':
                lost = (inp['panel'] in ('A', 'B') and not inp['ready']
                        if client == 'I' else active and not reader[4])
                history[client] = t, lost
        if active:
            reader = next(beats, None)
    if pending is not None or not rows:
        raise AssertionError('incomplete store trace')
    return rows


if __name__ == '__main__':
    print('gap  reader request  store offer  latest  predicted  protected')
    for g in (1, 4, 32, 64):
        cfg = witness(g)
        t = cfg['reader_start']+1
        for start in (t-1, t):
            case = dict(cfg, reader_start=start)
            rows = replay(case, capture(**case))
            _, cap, exact = next(row for row in rows if row[0] == t)
            print(f'{g:3} {start:15} {t:12} {cap.clock:7} {exact.clock:10}  {exact.protected}')
