"""Check the live observer against independently packed output words and clocks."""
import json
import random
import unittest

from examples.store_reference import execute, mutant
from test_model import encode, invoke, layout, matmul, operands
from test_replace import calendar
from verify.port_capture import C, Job, schedule


def work(trace, depths, mode):
    """Count distinct touched words per beat or per generation, never per stall."""
    seen = set()
    checked = dots = products = discarded = peak = pending = 0
    for edge in trace:
        if edge['phase'] == 'reset':
            discarded += pending % 4
            pending = 0
        if edge['panel'] != 'C' or not edge['ready']:
            continue
        gen = edge.get('generation', 0)
        start = edge['offset']
        count = len(edge['data'])//2
        words = {(gen, edge['tile'], i//4) for i in range(start, start+count)}
        n = len(words) if mode == 1 else len(words-seen)
        seen.update(words)
        dots += n
        products += depths[gen]*n
        checked += count
        pending += count
        if mode == 2:
            peak = max(peak, -pending % 4)
    return dict(mode=mode, checked_bytes=checked, wrong_bytes=0, dot_products=dots,
                products=products, peak_suffix_bytes=peak, discarded_prefix_bytes=discarded,
                first=None, final_job_first=None)


class ReferenceTests(unittest.TestCase):
    def test_every_width(self):
        for width in range(1, 33):
            job = Job(width)
            trace = [edge for edge, _ in schedule(job)]
            for mode in (1, 2):
                r = execute(job, mode)
                self.assertEqual(r['store_reference'], work(trace, [4], mode))
                self.assertEqual(r['c'], C)
                self.assertEqual(r['stats']['cycles'], len(trace))
                self.assertEqual(r['trace'], [])

    def test_replacement_at_every_edge(self):
        rng = random.Random(608)
        old, new = operands(2,5,4,rng), operands(3,2,1,rng)
        opts = (2,'snake',2,3,10,1,'10000','001','00001')
        prior = calendar(old, 0, 0, *opts)[2]
        self.assertEqual(len(prior), 100)
        cuts = set()
        for t in range(len(prior)):
            result, _, after = calendar(new, t+1, 1, *opts)
            trace = prior[:t]+[dict(phase='reset', panel='-')]+after
            for mode in (1, 2):
                p = invoke(encode(*old)+encode(*new), '--resume','1','--replace','1',
                           '--reset-at',str(t),'--size','2','--order','snake','--bandwidth','3',
                           '--stage','10','--stalls','1','--read-ready','10000','--write-ready','001',
                           '--commit-ready','00001','--check-store',str(mode))
                self.assertEqual(p.returncode, 0, p.stderr)
                r = json.loads(p.stdout)
                expected = work(trace, [5,2], mode)
                cuts.add(expected['discarded_prefix_bytes'])
                self.assertEqual(r['store_reference'], expected, (mode,t))
                self.assertEqual(r['stats']['cycles'], len(trace))
                self.assertEqual(r['c'], result)
        self.assertEqual(cuts, {0,1,2,3})

    def test_orders_and_extremes(self):
        rng = random.Random(1217)
        for m,k,n,d in [(5,7,8,3),(2,5,7,1),(16,128,16,16)]:
            a,b = operands(m,k,n,rng)
            if k == 128:
                a = [[-128]*k for _ in range(m)]
                b = [[-128,127]*(n//2) for _ in range(k)]
            ids = list(range(len(list(layout(m,n,d,'row')))))
            rng.shuffle(ids)
            for order in ('row','col','snake','custom'):
                route = ['--path',','.join(map(str,ids))] if order == 'custom' else ['--order',order]
                for width in (1,5,65536):
                    p = invoke(encode(a,b), '--resume','1','--size',str(d),'--bandwidth',str(width),
                               '--write-ready','001','--check-store','2',*route)
                    self.assertEqual(p.returncode, 0, p.stderr)
                    r = json.loads(p.stdout)
                    self.assertEqual(r['c'], matmul(a,b))
                    ref = r['store_reference']
                    self.assertEqual((ref['first'],ref['products'],ref['checked_bytes']),
                                     (None,m*n*k,4*m*n))

    def test_bad_modes(self):
        for flags in (['--check-store','2'], ['--check-store','3','--resume','1']):
            p = invoke('1 1 1 2 3',*flags)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn('--check-store',p.stderr)

    def test_each_stable_byte_and_reset(self):
        job = Job(3)
        # Flatten the global coordinates in transfer order before assigning
        # byte positions to service clocks. No C++ tile metadata is reused.
        expected = []
        for i,j,h,w in layout(14,11,4,'row'):
            for r in range(i,i+h):
                for c in range(j,j+w):
                    for b in C[r][c].to_bytes(4,'little',signed=True):
                        expected.append((r,c,b))
        events = []
        for edge,_ in schedule(job):
            if edge['panel'] == 'C' and edge['ready']:
                for lane in range(len(edge['data'])//2):
                    r,c,b = expected[len(events)]
                    events.append(dict(clock=edge['cycle'], generation=0, tile=edge['tile'],
                                       offset=edge['offset']+lane, row=r, col=c, expected=b, actual=b^1))
        self.assertEqual(len(events),616)
        with mutant() as exe:
            for mode in (1,2):
                for i,event in enumerate(events):
                    run = execute(job, mode, exe=exe, index=i)
                    result = run['store_reference']
                    self.assertIsNone(run['store_watch']['first'])
                    self.assertEqual(result['first'], event)
                    self.assertEqual(result['final_job_first'], event)
                    self.assertEqual(result['wrong_bytes'], 1)
                    r,c = event['row'],event['col']
                    self.assertEqual(run['c'][r][c], C[r][c] ^ (1 << (8*(i%4))))
                for t in (35,36):
                    run = execute(Job(3,reset=t), mode, exe=exe, index=4)
                    result = run['store_reference']
                    self.assertEqual(result['first'], events[4] if t == 36 else None)
                    self.assertIsNone(result['final_job_first'])
                    self.assertEqual(run['c'], C)
                pulse = execute(job, mode, exe=exe, pulse=True)
                self.assertEqual(pulse['store_watch']['first']['clock'], 34)
                self.assertIsNone(pulse['store_reference']['first'])
                self.assertEqual(pulse['c'], C)
