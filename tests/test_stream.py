"""Independent packed-byte and absolute-time reference for shared and independent channels."""
import json
import random
from struct import pack
import unittest

from test_model import encode, invoke, layout, matmul, operands, resident


def sample(clock, phase, tile=-1, step=-1, fill=0):
    return dict(cycle=clock, phase=phase, tile=tile, step=step, fill=fill,
                valid=False, ready=False, panel="-", target=-1, offset=0,
                early=False, data="")


def oracle(a, b, size, order, cache, width, space, holds, read, write, reset, deny=None, caps=None, dual=False, priority=False, recycle=False,
           copy_width=0, copy_order="defer", banks=0, skew_a=0, skew_b=0, split_words=False, align_reads=False,
           response=None, response_ready="1", link=None, ports=None, pack_banks=None, bank_timing=None, pack_ahead=False, fair=False,
           veto_store=None):
    """Schedule service intervals first, then overlay them on a mesh calendar."""
    c = matmul(a, b)
    tiles = list(layout(len(a), len(c[0]), size, order))
    if isinstance(order, list):
        tiles = [tiles[i] for i in order]
    history, requests, results, windows = [], [], [], []

    plans = []

    def split(kind, raw):
        if align_reads and kind!='C':
            words = [raw[x:x+banks] for x in range(0,len(raw),banks)]
            return [(kind,i*banks+j,block[j:j+width]) for i,block in enumerate(words)
                    for j in range(0,len(block),width)]
        return [(kind, o, raw[o:o+width]) for o in range(0, len(raw), width)]

    for i, j, h, w in tiles:
        tags = [('A', i), ('B', j)]
        hit = resident(history, cache)
        history.extend(tags)
        rows = bytes(x % 256 for row in a[i:i+h] for x in row)
        cols = bytes(x % 256 for row in b for x in row[j:j+w])
        requests.append([beat for tag, raw in zip(tags, (rows, cols))
                         if tag not in hit for beat in split(tag[0], raw)])
        results.append(split('C', b''.join(pack('<i', x) for row in c[i:i+h]
                                           for x in row[j:j+w])))
        length = len(b) + h + w - 2
        if banks:
            from verify.banking import rounds
            plans.append(list(rounds(a[i:i+h],[row[j:j+w] for row in b],size,banks,skew_a,skew_b)))
        else:
            plans.append(None)
        windows.append([('stall' if tick else 'mac',k) for k in range(length)
                        for tick in range(int(holds and k%5==2),-1,-1)])

    def schedule(start):
        trace = []
        queues = [r.copy() for r in requests] + [[]]
        for tile, window in enumerate(windows):
            fill = 0

            occupied = set()
            protected = set()
            if fair:
                # Rank available read slots by absolute time. Subtract prior
                # stores that took a slot before the stage was full.
                prefix = [0]
                for bit in read:
                    prefix.append(prefix[-1]+int(bit))
                def rank(t):
                    periods, tail = divmod(t, len(read))
                    return periods*prefix[-1]+prefix[tail]
                collisions = 0

            def reserve(beat, phase, early=False):
                nonlocal fill, collisions
                panel, off, data = beat
                mask = write if panel == 'C' else read
                pos = (start + len(trace)) % len(mask)
                # Removing the first available slot leaves the mask running.
                slots = mask[pos:] + mask[:pos]
                wait = slots.index('1')
                if panel == 'C' and (fair or veto_store):
                    while True:
                        candidate = start+len(trace)+wait
                        # First remove slots already promised to input.
                        busy = candidate in protected and read[candidate%len(read)]=='1'
                        if not busy and not (veto_store and veto_store(candidate)):
                            break
                        wait += 1
                        while slots[wait%len(slots)]!='1':
                            wait += 1
                if fair and panel == 'C':
                    served = rank(candidate)-rank(start+begin)-collisions
                    if served < eligible and read[candidate%len(read)]=='1':
                        collisions += 1
                        end = (read+read).index('1',candidate%len(read)+1)
                        gap = end-candidate%len(read)
                        protected.update(range(candidate+1,candidate+gap+1))
                if early and priority:
                    # Remove all pre-booked output slots before choosing
                    # a read grant. A store can span many mask periods.
                    origin = start+len(trace)
                    while origin+wait in occupied or origin+wait==deny:
                        wait += 1
                        while slots[wait%len(slots)]!='1':
                            wait += 1
                elif panel!='C' and start+len(trace)+wait==deny:
                    wait = (slots+slots).index('1',wait+1)
                for tick in range(wait+1):
                    accepted = tick == wait
                    if accepted and early:
                        fill += len(data)
                    row = sample(start+len(trace), phase, tile, fill=fill)
                    row.update(panel=panel, target=tile+int(early), offset=off,
                               valid=True, early=early, ready=accepted, data=data.hex())
                    trace.append(row)

                # Group one accepted bus beat by destination word. Reserve
                # a second clock for the suffix, never a second handshake.
                if (split_words and panel!='C' and
                        (not early or (release<stop and len(trace)-1>=release))):
                    word = off//banks
                    suffix = bytes(v for i,v in enumerate(data,off) if i//banks != word)
                    if suffix:
                        extra = sample(start+len(trace),'fragment',tile,fill=fill)
                        extra['fragment'] = dict(panel=panel,target=tile+int(early),
                                                 offset=(word+1)*banks,data=suffix.hex())
                        trace.append(extra)

            for beat in queues[tile]:
                reserve(beat, 'load')
            begin = len(trace)
            if banks:
                from verify.banking import calendar
                events = calendar(plans[tile],start+begin,holds,response,response_ready,link)
                window = [(phase,step) for phase,step,_,_ in events]
            ahead = queues[tile+1]
            limit = caps[tile] if caps is not None and ahead else space
            # Schedule C independently, starting right after compute.
            # Overlay A/B reservations on the resulting clock intervals.
            stores = []
            stop = begin+len(window)
            if dual:
                trace.extend([None]*len(window))
                next_start = stop
                guarded = priority and pack_ahead == 'guarded'
                if guarded or fair:
                    # Count whole beats that fit. While C holds the bus,
                    # the next batch can start one edge after a successful
                    # input, after the final eligible beat, or after C fires.
                    eligible = total = 0
                    for _,_,payload in ahead:
                        total += len(payload)
                        if total > limit:
                            break
                        eligible += 1
                    probe = begin
                    grants = 0
                for beat in results[tile]:
                    if ports:
                        # Count distinct source words by interval, deduct a
                        # forwarded prefix and reserve every non-final pair.
                        _,off,data = beat
                        reads = (off+len(data)-1)//4 - off//4 + 1
                        reads -= int(ports=='reuse' and off%4!=0)
                        rounds = (reads+1)//2
                        if pack_banks:
                            # Minimum contiguous partition into single reads
                            # or unlike-bank pairs. No simulated port state.
                            pitch = tiles[tile][3]
                            end = (off+len(data)+3)//4
                            cost = [0]
                            last = None
                            for word in range(end-reads,end):
                                rr,cc = divmod(word,pitch)
                                color = (rr*(1 if pack_banks=='xor' else size)+cc)%2
                                if pack_banks=='stripe':
                                    color = word%2
                                best = cost[-1]
                                if last is not None and last!=color:
                                    best = min(best,cost[-2])
                                cost.append(1+best)
                                last = color
                            rounds = cost[-1]
                        # A registered pair costs two edges in isolation.
                        # Overlap saves all but the final return edge.
                        if bank_timing and reads:
                            rounds = 2*rounds if bank_timing=='serial' else rounds+1
                        # With one transfer of lookahead the first offer
                        # releases the collector. The bus itself remains
                        # occupied through acceptance of the older bytes.
                        earliest = next_start if pack_ahead else len(trace)
                        if guarded and off:
                            # Scan only slots up to the last C acceptance.
                            # No later output can affect these grants.
                            while probe < len(trace) and grants < eligible:
                                clock = start+probe
                                probe += 1
                                free = clock not in occupied and read[clock%len(read)]=='1'
                                grants += int(free)
                                if probe >= next_start and free:
                                    break
                            earliest = max(earliest,probe)
                        for _ in range(earliest+max(0,rounds-1)-len(trace)):
                            trace.append(sample(start+len(trace),'gather',tile))
                    next_start = len(trace)+1
                    reserve(beat, 'store')
                    if guarded:
                        occupied.add(start+len(trace)-1)
                stores = trace[stop:]
                if priority:
                    occupied = {s['cycle'] for s in stores if s['ready']}
                del trace[begin:]
                stop += len(stores)
            # The last lane use defines the first possible slot write.
            release = stop
            if recycle and ahead:
                lanes = tiles[tile][2 if ahead[0][0] == 'A' else 3]
                release = 1 + max(pos for pos, (phase, step) in enumerate(window, begin)
                                  if phase == 'mac' and any(0 <= step-i < len(b) for i in range(lanes)))
            while (ahead and len(trace) < release
                   and fill + len(ahead[0][2]) <= limit):
                reserve(ahead.pop(0), 'drain', True)

            def pad(bound):
                while len(trace) < bound:
                    trace.append(sample(start+len(trace), 'idle', tile, fill=fill))

            # A read held across release writes directly on acceptance.
            # Without a release, even a drained beat goes through the stage.
            if copy_width:
                cutoff = release if release < stop else len(trace)
                raw = b''.join(bytes.fromhex(e['data']) for e in trace[begin:cutoff] if e['ready'])
                chunks = []
                stride = banks if split_words else max(1,len(raw))
                for word in range(0,len(raw),stride):
                    line = raw[word:word+stride]
                    for x in range(0,len(line),copy_width):
                        chunks.append(dict(offset=word+x,data=line[x:x+copy_width].hex()))
                early = []
            if release < stop:
                pad(release)
                if copy_width and copy_order == 'first':
                    early = list(range(len(trace), min(stop, len(trace)+len(chunks))))
                    pad(len(trace)+len(early))
                while ahead and len(trace) < stop:
                    reserve(ahead.pop(0), 'drain', True)
                if copy_width and copy_order == 'idle':
                    early = list(range(len(trace), min(stop, len(trace)+len(chunks))))
            for pos, (phase, step) in enumerate(window, begin):
                if pos == len(trace):
                    trace.append(sample(start+pos, phase, tile, step, fill))
                else:
                    trace[pos].update(phase=phase, step=step)
                if banks:
                    _,_,issued,returned = events[pos-begin]
                    if issued:
                        trace[pos]['grants'] = issued
                    if returned:
                        trace[pos]['response'] = returned
            if dual:
                for pos,store in enumerate(stores,begin+len(window)):
                    if pos<len(trace):
                        e = trace[pos]
                        store['input'] = {key:e[key] for key in ('panel','target','offset','ready','data')}
                        if priority:
                            t = e['cycle']
                            store['input']['contended'] = t in occupied and read[t%len(read)]=='1'
                            if fair:
                                store['input']['owed'] = t in protected
                        store['fill'] = e['fill']
                        trace[pos] = store
                    else:
                        store['fill'] = fill
                        trace.append(store)
            else:
                # The first C beat can overlap a pending direct write.
                spill = trace.pop()['fragment'] if split_words and trace[-1]['phase']=='fragment' else None
                store_start = len(trace)
                for beat in results[tile]:
                    reserve(beat, 'store')
                if spill:
                    trace[store_start]['fragment'] = spill
                    store_start += 1
                if copy_width:
                    positions = early + list(range(store_start,store_start+len(chunks)-len(early)))
                    for pos, chunk in zip(positions,chunks):
                        if pos == len(trace):
                            trace.append(sample(start+pos,'copy',tile,fill=fill))
                        trace[pos]['copy'] = chunk
        return trace

    log = schedule(0)
    if 0 <= reset < len(log):
        log = log[:reset] + [sample(reset, 'reset')] + schedule(reset+1)
    channels = log+[dict(f['input'],early=True,valid=True,phase='store')
                    for f in log if 'input' in f]
    fired = [f for f in channels if f['ready']]
    stats = dict(cycles=len(log), blocked=sum(f['valid'] for f in channels)-len(fired),
                 drain=sum(f['phase'] == 'drain' for f in log),
                 prefetched=sum(len(f['data'])//2 for f in fired if f['early']),
                 peak_bytes=max(f['fill'] for f in log),
                 resumed=sum(f['phase'] == 'load' and f['offset'] > 0 and
                             (prev['phase'] not in ('load','fragment') or
                              prev.get('fragment',prev)['panel'] != f['panel'])
                             for prev, f in zip(log, log[1:])),
                 read_bytes=sum(len(f['data'])//2 for f in fired if f['panel'] != 'C'),
                 write_bytes=sum(len(f['data'])//2 for f in fired if f['panel'] == 'C'),
                 resets=sum(f['phase'] == 'reset' for f in log))
    return c, [list(t[:2]) for t in tiles], log, stats


class StreamTests(unittest.TestCase):
    def compare(self, a, b, size=4, order='snake', cache=2, width=2, space=32,
                holds=0, read='1', write='1', reset=-1):
        c, origins, log, stats = oracle(a, b, size, order, cache, width, space,
                                        holds, read, write, reset)
        args = ['--size', str(size), '--cache', str(cache), '--bandwidth', str(width),
                '--stage', str(space), '--stalls', str(holds), '--trace', '1',
                '--resume', '1', '--read-ready', read, '--write-ready', write]
        args.extend(['--path', ','.join(map(str, order))] if isinstance(order, list)
                    else ['--order', order])
        if reset >= 0:
            args.extend(['--reset-at', str(reset)])
        proc = invoke(encode(a, b), *args)
        self.assertEqual(proc.returncode, 0, proc.stderr[:200])
        got = json.loads(proc.stdout)
        self.assertEqual(got['origins'], origins)
        self.assertEqual(len(got['trace']), len(log))
        for x, y in zip(got['trace'], log):
            self.assertEqual(x, y, f"first differing clock {y['cycle']}")
        self.assertEqual(got['stats'], stats)
        self.assertEqual(got['c'], c)
        return got

    def test_seeded_service_calendars(self):
        for seed in range(96):
            with self.subTest(seed=seed):
                rng = random.Random(seed)
                def mask():
                    return ''.join(rng.choices('10', k=rng.randrange(10))) + '1'
                a, b = operands(*(rng.randint(1, 9) for _ in range(3)), rng)
                self.compare(a, b, rng.randint(1, 6), rng.choice(['row', 'col', 'snake']),
                             rng.randint(2, 6), rng.choice([1, 2, 3, 5, 8, 65536]),
                             rng.choice([0, 1, 5, 14, 31, 4096]), seed % 2,
                             mask(), mask(), rng.choice([-1, rng.randrange(250)]))

    def test_held_offer_crosses_store_boundary(self):
        got = self.compare([[-128]], [[127, -128]], size=1, width=1, read='1100')
        rows = got['trace'][2:6]
        self.assertEqual([f['phase'] for f in rows], ['mac', 'drain', 'drain', 'store'])
        self.assertEqual([f['data'] for f in rows[:3]], ['80']*3)
        self.assertEqual([f['ready'] for f in rows[:3]], [False, False, True])

    def test_abort_every_edge_including_last_and_after_completion(self):
        a, b = operands(2, 5, 4, random.Random(608))
        opts = dict(size=2, width=3, read='10000', write='001', holds=1, space=10)
        first = self.compare(a, b, **opts)
        self.assertEqual({x['phase'] for x in first['trace']},
                         {'mac', 'load', 'store', 'stall', 'drain'})
        self.assertGreater(first['stats']['resumed'], 0)
        for clock in range(len(first['trace'])+1):
            with self.subTest(clock=clock):
                self.compare(a, b, reset=clock, **opts)

    def test_short_words_and_custom_path(self):
        a, b = operands(3, 5, 3, random.Random(1))
        self.compare(a, b, 2, [2, 1, 3, 0], width=3, read='0'*63+'1', write='110')
        self.compare(a, b, 2, [0, 3, 2, 1], width=2, space=12, reset=18)

    def test_admission_cliffs(self):
        a, b = operands(8, 8, 12, random.Random(42))
        for bw, space, holds, expected in [(2, 32, 0, 318), (2, 32, 1, 326),
                                           (8, 31, 0, 145), (8, 32, 0, 140),
                                           (2, 1, 0, 388)]:
            got = self.compare(a, b, width=bw, space=space, holds=holds)
            self.assertEqual(got['stats']['cycles'], expected)

    def test_reject_invalid_controls_and_bound_trace(self):
        for args in ['--resume 2', '--read-ready 1', '--reset-at 0', '--write-ready 1',
                     '--resume 1 --read-ready 10x', '--resume 1 --write-ready 00',
                     '--resume 1 --read-ready ' + '1'*65, '--resume 1 --reset-at -2']:
            proc = invoke('1 1 1 2 3', *args.split())
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, '')
        proc = invoke(encode(*operands(32, 32, 32, random.Random(42))), '--size', '1',
                      '--resume', '1', '--read-ready', '0001', '--trace', '1',
                      '--bandwidth', '1')
        self.assertIn('trace limit', proc.stderr)
        self.assertEqual(proc.stdout, '')


class RecordingTests(unittest.TestCase):
    """The distributed charts must agree with independent expectations."""

    @staticmethod
    def matrices(name):
        from pathlib import Path
        path = Path(__file__).resolve().parents[1] / 'examples' / name
        rows = [list(map(int, line.split())) for line in path.read_text().splitlines()]
        m = rows[0][0]
        return rows[1:1+m], rows[1+m:]

    def test_policy_sweep(self):
        import csv
        from pathlib import Path
        from test_overlap import oracle as baseline
        path = Path(__file__).resolve().parents[1] / 'examples' / 'resume.csv'
        with path.open() as fp:
            rows = list(csv.DictReader(fp))
        self.assertEqual(len(rows), 180)
        seen = set()
        for row in rows:
            order = row.pop('order')
            d = {k: int(v) for k, v in row.items()}
            m, k, n, w, s, h = (d[t] for t in ('m','k','n','width','stage','holds_enabled'))
            seen.add((m,k,n,order,w,s,h))
            a, b = self.matrices(f'{m}x{k}x{n}.txt')
            origins = [(i,j) for i,j,_,_ in layout(m,n,4,order)]
            for name, budget in [('serial_clocks',0),('whole_clocks',s)]:
                clocks, reads, _, _ = baseline(origins, m,k,n,4,2,w,budget,h)
                self.assertEqual((d[name],d['read_bytes']), (clocks,reads))
            stats = oracle(a,b,4,order,2,w,s,h,'1','1',-1)[3]
            for src, dest in [('cycles','resume_clocks'), ('prefetched','early_bytes'),
                              ('read_bytes','read_bytes'), ('write_bytes','write_bytes'),
                              ('peak_bytes','peak_bytes'), ('resumed','partial_panels')]:
                self.assertEqual(stats[src], d[dest])
        self.assertEqual(len(seen), 180)

    def test_port_recordings(self):
        from pathlib import Path
        path = Path(__file__).resolve().parents[1] / 'examples' / 'service.js'
        data = json.loads(path.read_text().split(' = ')[1].strip().rstrip(';'))
        self.assertEqual(len(data), 4)
        fields = 'phase tile step panel target offset data ready early fill'.split()
        for i, pair in enumerate(data):
            a, b = self.matrices('8x8x12.txt' if i == 1 else 'blocked.txt')
            for config, raw in pair:
                _, _, log, stats = oracle(a,b,4 if i == 1 else 1,'snake',2,
                                          config['bandwidth'],config['stage'],0,
                                          config['read_ready'],config['write_ready'],
                                          [-1,-1,10,4][i])
                self.assertEqual(stats, config['stats'])
                self.assertEqual(len(raw), len(log))
                for row, f in zip(raw, log):
                    self.assertEqual(row, [f[k] for k in fields])
