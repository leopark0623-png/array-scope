"""Schedule oracle built from independent timestamps and explicit byte beats."""
import itertools
import json
import random
import unittest

from planner import plan
from test_model import encode, expected_cells, invoke, layout, matmul, operands


def oracle(origins, m, k, n, d, slots, width, stage, stalls):
    # Construct the reads that must occur, without using any C++ event field.
    history = {}
    previous = 0
    jobs = []
    for seq, (i, j) in enumerate(origins):
        h, w = min(m-i, d), min(n-j, d)
        reads = {}
        for name, index, size in [('A', i, h*k), ('B', j, w*k)]:
            if (name, index) not in history:
                reads[name] = size
            history[name, index] = 2*seq + int(name == 'B')
        while len(history) > slots:
            del history[min(history, key=history.get)]

        def beats(byte_count):
            return len(range(0, byte_count, width))

        # Exhaust all subsets of this tile's cold inputs.
        options = []
        for count in range(len(reads)+1):
            for chosen in itertools.combinations(reads, count):
                cost = sum(beats(reads[z]) for z in chosen)
                amount = sum(reads[z] for z in chosen)
                if cost <= previous and amount <= stage:
                    options.append((-cost, amount, chosen))
        early = min(options)[2]
        steps = k+h+w-2
        previous = steps + stalls * len(range(2, steps, 5))
        jobs.append((reads, early, previous, 4*h*w))

    events = []
    clock = 0
    for seq, (reads, early, duration, writes) in enumerate(jobs):
        def issue(tile, name, count, ahead):
            nonlocal clock
            start = clock
            remaining = count
            while remaining > 0:
                remaining -= width
                clock += 1
            events.append(dict(begin=start, end=clock, panel=name, bytes=count,
                               tile=tile, early=ahead))
        for name in reads:
            if name not in early:
                issue(seq, name, reads[name], False)
        boundary = clock + duration
        if seq+1 < len(jobs):
            pending, chosen = jobs[seq+1][:2]
            for name in chosen:
                issue(seq+1, name, pending[name], True)
        assert clock <= boundary
        clock = boundary
        issue(seq, 'C', writes, False)
    traffic = sum(e['bytes'] for e in events if e['panel'] != 'C')
    return clock, traffic, origins, events


class OverlapTests(unittest.TestCase):
    def compare(self, shape, d, slots, width, stage, stalls, order, seed=73):
        m, k, n = shape
        a, b = operands(m, k, n, random.Random(seed))
        if isinstance(order, str):
            route = [(i, j) for i, j, _, _ in layout(m, n, d, order)]
            flags = ['--order', order]
        else:
            route = order
            ids = [(i//d)*((n+d-1)//d) + j//d for i, j in route]
            flags = ['--path', ','.join(map(str, ids))]
        args = [*flags, '--size', str(d), '--cache', str(slots), '--bandwidth', str(width),
                '--stalls', str(stalls), '--trace', '1']
        def run(*extra):
            result = invoke(encode(a, b), *args, *extra)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        serial = run()
        data = run('--stage', str(stage))
        total, volume, _, events = oracle(route, *shape, d, slots, width, stage, stalls)
        self.assertEqual(data['transfers'], events)
        self.assertEqual(data['stage'], stage)
        self.assertEqual(data['c'], matmul(a, b))
        self.assertEqual(data['c'], serial['c'])
        self.assertEqual(data['stats']['read_bytes'], volume)
        self.assertEqual(data['stats']['cycles'], total)
        self.assertEqual(len(data['trace']), total)
        self.assertEqual(data['hidden'], serial['stats']['cycles'] - total)
        self.assertEqual(data['hidden'], sum(e['end']-e['begin'] for e in events if e['early']))
        for key in ('compute', 'stall', 'store', 'read_bytes', 'write_bytes', 'macs', 'hits', 'misses'):
            self.assertEqual(data['stats'][key], serial['stats'][key])
        self.assertEqual(data['stats']['load'] + data['hidden'], serial['stats']['load'])
        self.assertEqual([(t['i'], t['j']) for t in data['tiles']], route)

        # Reconstruct bus ownership and staging occupancy at each clock boundary.
        bus = {}
        for e in events:
            remaining = e['bytes']
            for tick in range(e['begin'], e['end']):
                self.assertNotIn(tick, bus)
                bus[tick] = (e, min(width, remaining))
                remaining -= bus[tick][1]
            self.assertEqual(remaining, 0)
        occupied = peak = 0
        for tick, frame in enumerate(data['trace']):
            tile = frame['tile']
            t = data['tiles'][tile]
            if tick == t['begin']:
                occupied = 0
            if tick in bus:
                e, amount = bus[tick]
                if e['early']:
                    self.assertIn(frame['phase'], ('mac', 'stall'))
                    self.assertEqual(e['tile'], tile+1)
                    self.assertLessEqual(e['end'], data['tiles'][tile+1]['begin'])
                    occupied += amount
                    self.assertLessEqual(occupied, stage)
                    peak = max(peak, occupied)
                else:
                    self.assertEqual(e['tile'], tile)
                    self.assertEqual(frame['phase'], 'store' if e['panel']=='C' else 'load'+e['panel'])
            else:
                self.assertIn(frame['phase'], ('mac', 'stall'))
        self.assertEqual(data['peak_bytes'], peak)
        for tile in data['tiles']:
            frames = data['trace'][tile['begin']:tile['end']]
            reference = expected_cells(a,b,d,tile['i'],tile['j'],tile['h'],tile['w'])
            self.assertEqual([f['cells'] for f in frames if f['phase']=='mac'], reference)
        return data

    def test_stream_and_admission_boundary(self):
        for size, saved in [(31,0),(32,20),(64,20)]:
            r = self.compare((8,8,12),4,2,8,size,0,'snake')
            self.assertEqual((r['hidden'], r['stats']['cycles']), (saved,160-saved))
        self.assertEqual(self.compare((2,1,4),4,2,5,32,0,'row')['hidden'], 0)
        self.assertEqual(self.compare((8,8,12),4,2,1,64,0,'snake')['hidden'], 0)

    def test_held_mesh_still_allows_bus_progress(self):
        # 16 beats fit only after the three holds expand the window from 14 to 17.
        for stalls, saved in [(0,0),(1,80)]:
            data = self.compare((8,8,12),4,2,2,32,stalls,'snake')
            self.assertEqual(data['hidden'], saved)

    def test_both_panels_and_partial_tail(self):
        r = self.compare((5,7,10),4,2,8,56,0,'row')
        self.assertEqual(r['peak_bytes'], 35)
        self.assertEqual([e['panel'] for e in r['transfers'] if e['tile']==3 and e['early']], ['A','B'])

    def test_seeded_replay(self):
        rng = random.Random(0xA133)
        for case in range(80):
            shape = tuple(rng.randint(1,10) for _ in range(3))
            params = (shape, rng.randint(1,7), rng.randint(2,6), rng.choice([1,3,8,32,65536]),
                      rng.choice([1,7,16,33,64,4096]), case%2, rng.choice(['snake','row','col']))
            with self.subTest(case=case, params=params):
                self.compare(*params, seed=case)

    def test_exact_search_with_overlap(self):
        shape = 5,7,10
        tiles = list(itertools.product((0,4),(0,4,8)))
        for slots, width, stage, stalls in [(2,8,28,0),(5,8,28,0),(2,3,35,1),(3,2,29,0),(3,5,56,0)]:
            with self.subTest(config=(slots,width,stage,stalls)):
                want = min(oracle(path,*shape,4,slots,width,stage,stalls)[:3]
                           for path in itertools.permutations(tiles))
                opt = plan(*shape,cache=slots,bandwidth=width,stage=stage,stalls=stalls)['optimal']
                route = [tuple(x) for x in opt['order']]
                self.assertEqual((opt['cycles'],opt['read_bytes'],tuple(route)),want)
                actual = self.compare(shape,4,slots,width,stage,stalls,route)
                self.assertEqual(actual['hidden'],opt['hidden'])
                for key in ('cycles','load','store','stall','hits','misses','read_bytes'):
                    self.assertEqual(actual['stats'][key],opt[key])

    def test_contract(self):
        raw = '1 1 1 1 1'
        self.assertEqual(invoke(raw).stdout,invoke(raw,'--stage','0').stdout)
        for arg in ('-1','4097','x','1.5'):
            proc = invoke(raw,'--stage',arg)
            self.assertEqual((proc.returncode,proc.stdout), (2,''))
        with self.assertRaises(ValueError):
            plan(2,1,3,stage=-1)
