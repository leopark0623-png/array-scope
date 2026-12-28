"""Oracle and time-preserving recorder for the fixed 12-tile stream experiment."""
from collections import Counter, deque
from dataclasses import dataclass
from functools import lru_cache
from itertools import islice
from struct import pack

from .edges import expected, require
from .write_capture import WIRING

A = [[2*(4*i+k)-55 for k in range(4)] for i in range(14)]
B = [[43-2*(11*k+j) for j in range(11)] for k in range(4)]
C = [[sum(x*y for x, y in zip(row, col)) for col in zip(*B)] for row in A]
ORIGINS = [[i, j] for i in range(0, 14, 4) for j in range(0, 11, 4)]
CODES = (0, 7, 25, 30, 42, 45, 51, 52)
RESET, END = 254, 255


@dataclass(frozen=True)
class Job:
    width: int = 8
    stage: int = 8
    read: str = '101'
    write: str = '001'
    reset: int = -1

    def __post_init__(self):
        require(1 <= self.width <= 32 and 0 <= self.stage <= 32, 'invalid capacity')
        for mask in self.read, self.write:
            require(1 <= len(mask) <= 32 and '1' in mask and set(mask) <= set('01'),
                    'invalid readiness')
        require(self.reset >= -1, 'invalid reset')

    def config(self):
        return dict(policy='resume', stage=self.stage, bandwidth=self.width, read_ready=self.read,
                    write_ready=self.write, reset_at=self.reset, size=4, cache=2, stalls=True,
                    order='row', m=14, k=4, n=11)


@lru_cache(None)
def geometry(tile):
    i, j = ORIGINS[tile]
    a, b = A[i:i+4], [row[j:j+4] for row in B]
    h, w = len(a), len(b[0])
    enables = ''.join('01' if q in (2, 7) else '1' for q in range(h+w+2))
    states = expected(dict(size=4, epochs=[dict(a=a, b=b, enable=enables)]))
    return (h, w), [(go == '1', n-int(go), cells) for _, go, n, cells in states if go != 'R']


def transfers(tile, width):
    """Two slots keep A across a tile row. Each B is new, even at the row wrap."""
    i, j = ORIGINS[tile]
    def chunks(panel, data):
        return [(panel, tile, off, data[off:off+width]) for off in range(0, len(data), width)]
    a = bytes(x & 255 for row in A[i:i+4] for x in row)
    b = bytes(x & 255 for row in B for x in row[j:j+4])
    c = b''.join(pack('<i', x) for row in C[i:i+4] for x in row[j:j+4])
    return deque(([] if j else chunks('A', a)) + chunks('B', b)), deque(chunks('C', c))


def epoch(job, start, generation):
    queues = [transfers(tile, job.width) for tile in range(12)]
    now, fill = start, 0

    def clock(phase, queue=None, step=-1, cells=None):
        nonlocal now, fill
        panel, target, offset, data = queue[0] if queue else ('-', -1, 0, b'')
        pattern = job.write if panel == 'C' else job.read
        take = bool(data) and pattern[now % len(pattern)] == '1'
        early = target > tile
        if take:
            queue.popleft()
            if early:
                fill += len(data)
        port = dict(cycle=now, phase=phase, tile=tile, step=step, fill=fill, valid=bool(data),
                    ready=take, panel=panel, target=target, offset=offset, early=early, data=data.hex())
        sample = None
        if cells is not None:
            sample = dict(cycle=now, generation=generation, tile=tile, origin=ORIGINS[tile],
                          hits=[tile % 3 != 0, False], resident=4*sum(shape), cells=cells)
        now += 1
        return port, sample

    for tile, (loads, stores) in enumerate(queues):
        fill = 0
        while loads:
            yield clock('load', loads)
        ahead = queues[tile+1][0] if tile < 11 else None
        shape, ticks = geometry(tile)
        for go, step, grid in ticks:
            offer = ahead if ahead and fill+len(ahead[0][3]) <= job.stage else None
            edge = clock('mac' if go else 'stall', offer, step, grid)
            yield edge
        # An outstanding offer survives the last advance. Never issue a new one here.
        while edge[0]['valid'] and not edge[0]['ready']:
            edge = clock('drain', ahead)
            yield edge
        while stores:
            yield clock('store', stores)


def schedule(job):
    if job.reset < 0:
        yield from epoch(job, 0, 0)
        return
    first = epoch(job, 0, 0)
    yield from islice(first, job.reset)
    require(next(first, None) is not None, 'reset outside job')
    yield dict(cycle=job.reset, phase='reset', tile=-1, step=-1, fill=0, valid=False,
               ready=False, panel='-', target=-1, offset=0, early=False, data=''), None
    yield from epoch(job, job.reset+1, 1)


def signature(cells):
    # Bit masks from the row-major register wiring in tests/byte_signature.hpp.
    taps = (0x2521, 0x08aa, 0x4190, 0x2281, 0x0c42, 0x840c, 0x5050, 0x9204)
    low = sum((pe[4] & 1) << z for z, pe in enumerate(cells))
    return sum(((low & mask).bit_count() & 1) << bit for bit, mask in enumerate(taps))


def capture(run):
    """Pack observed samples only. The schedule oracle never feeds this encoder."""
    ranks = Counter()
    samples = iter(run['inspection'])
    out = bytearray()
    gap, previous, header = 0, None, None
    for t, edge in enumerate(run['trace']):
        require(edge['cycle'] == t, f'clock {t}: missing port edge')
        if edge['phase'] == 'reset':
            out.extend(pack('<HB', gap, RESET))
            ranks.clear()
            gap, previous = 0, None
        elif edge['phase'] in ('mac', 'stall'):
            sample = next(samples, None)
            require(sample and sample['cycle'] == t, f'clock {t}: missing mesh sample')
            if sample['tile'] != previous:
                i, j = sample['origin']
                shape = min(4, 14-i), min(4, 11-j)
                out.extend(pack('<HBB', gap, CODES[ranks[shape]], 0))
                header = len(out)-1
                ranks[shape] += 1
                previous = sample['tile']
                gap = 0
            require(gap == 0, f'clock {t}: non-contiguous mesh')
            out[header] += 1
            out.append(signature(sample['cells']))
        else:
            gap += 1
    require(next(samples, None) is None, 'surplus mesh sample')
    out.extend(pack('<HB', gap, END))
    return bytes(out)


def replay(job, data):
    """Return the timed mesh bytes after checking framing and the fixed job."""
    pos, gap, remaining, seen = 0, 0, 0, Counter()
    result = []
    def read(n):
        nonlocal pos
        require(pos+n <= len(data), f'clock {t}: clipped at byte {pos}')
        pos += n
        return int.from_bytes(data[pos-n:pos], 'little')

    def check_header(tag):
        require(read(2) == gap, f'clock {t}: wrong gap')
        require(read(1) == tag, f'clock {t}: wrong tag')

    for port, sample in schedule(job):
        t = port['cycle']
        if sample:
            tile = sample['tile']
            if port['step'] == 0:
                shape, ticks = geometry(tile)
                rank = seen[shape]
                check_header((7 if rank & 1 else 0) ^ (25 if rank & 2 else 0) ^
                             (42 if rank & 4 else 0))
                seen[shape] += 1
                remaining = read(1)
                wanted = min(len(ticks), job.reset-t) if t < job.reset else len(ticks)
                require(remaining == wanted, f'clock {t}: wrong length')
                gap = 0
            value = read(1)
            reference = 0
            for mask, pe in zip(WIRING[8], sample['cells']):
                if pe[4] & 1:
                    reference ^= mask
            require(value == reference, f'clock {t}: mesh byte {value:02x} expected {reference:02x}')
            result.append((t, tile, value))
            remaining -= 1
        elif port['phase'] == 'reset':
            check_header(RESET)
            gap = 0
            seen.clear()
        else:
            gap += 1
    t += 1
    check_header(END)
    require(pos == len(data) and remaining == 0, 'bad end of record')
    return result


def watch_summary(trace, mode):
    """Count obligations on a clean trace by looking ahead from each refusal."""
    waits = [p for p in trace if p['panel'] == 'C' and not p['ready']]
    cancelled = sum(trace[p['cycle']+1]['phase'] == 'reset' for p in waits)
    require(mode in (1, 2), 'invalid watch mode')
    peak = max((len(p['data'])//2 for p in waits), default=0)
    bits = 8*peak if mode == 1 or not peak else 1+(8*peak-1).bit_length()
    return dict(comparisons=len(waits)-cancelled, cancelled=cancelled, pending=False,
                mode=mode, peak_beat_bytes=peak, payload_bits=bits, first=None)


def audit(job, run):
    """Compare the full trace separately. Parity cannot certify arithmetic."""
    require(all(run[k] == v for k, v in job.config().items()), 'unexpected configuration')
    trace, mesh = iter(run['trace']), iter(run['inspection'])
    stats = Counter(resumed=0)
    partial = set()
    for port, sample in schedule(job):
        t = port['cycle']
        got = next(trace, None)
        require(got == port, f'clock {t}: port {got} expected {port}')
        if sample:
            actual = next(mesh, None)
            require(actual == sample, f'clock {t}: mesh state')
        stats['cycles'] += 1
        stats['drain'] += port['phase'] == 'drain'
        stats['resets'] += port['phase'] == 'reset'
        stats['peak_bytes'] = max(stats['peak_bytes'], port['fill'])
        stats['blocked'] += port['valid'] and not port['ready']
        if port['phase'] == 'reset':
            partial.clear()
        if port['phase'] == 'load' and port['panel'] in partial:
            stats['resumed'] += 1
            partial.remove(port['panel'])
        if port['ready']:
            n = len(port['data'])//2
            stats['write_bytes' if port['panel'] == 'C' else 'read_bytes'] += n
            stats['prefetched'] += n*port['early']
            if port['early']:
                panel = port['panel']
                shape, _ = geometry(port['target'])
                if port['offset']+n < 4*shape[int(panel == 'B')]:
                    partial.add(panel)
                else:
                    partial.discard(panel)
    require(next(trace, None) is None and next(mesh, None) is None, 'extra clocks')
    require(all(run['stats'][k] == v for k, v in stats.items()), 'port counters')
    require(run['c'] == C and run['origins'] == ORIGINS, 'wrong result or order')
    if 'store_watch' in run:
        require(run['store_watch'] == watch_summary(run['trace'], run['store_watch']['mode']), 'store monitor disagrees')
    data = capture(run)
    replay(job, data)
    return data
