"""Compare sparse attribution with a dense cutoff sweep and negative controls."""
from bisect import bisect_left
from dataclasses import replace
import subprocess
import unittest

from examples.reset_subset import DEMO, Trial, check, encode, probe, report
from examples.retry_guard import Capture, chain, extra, measure
from examples.trace_budget import PROGRAM
from verify.retry_path import attempt, profile, refine
from verify.spill_arrivals import check as audit
from verify.split_k import run


class RetryPath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo = report(DEMO, True)
        cls.full = cls.demo['interventions']['paths'][-1]

    def test_same_net_different_steps(self):
        analysis = self.demo['interventions']
        self.assertEqual(self.demo['shortest'], [67])
        self.assertEqual(analysis['shortest'], [19, 67, 136, 143])
        small, pair, full = analysis['paths']
        self.assertEqual([small['same'], pair['same'], full['same']], [False, False, True])
        self.assertEqual(small['total'], full['total'])
        self.assertEqual(full['total'], [3, 7, 7])
        self.assertEqual([len(p['steps']) for p in (small, pair, full)], [22, 7, 42])
        self.assertEqual(full['steps'][0]['edge'], 91)
        self.assertEqual([(s['edge'], s['fate'], s['delta']) for s in full['steps']
                          if any(s['delta'])],
                         [(95, 'stale', [3, 7, 7]), (142, 'stale', [-10, -14, -14]),
                          (166, 'delivered', [3, 7, 7]), (173, 'delivered', [7, 7, 7])])
        self.assertEqual([s['edge'] for s in small['steps'] if any(s['delta'])], [89])

    def test_all_cutoffs(self):
        # Exhaust even the gaps between waits. A cutoff before the next
        # suppression must give an identical trace, including physical tags.
        edges = [s['edge'] for s in self.full['steps']]
        last = self.full['states'][-1]['clocks'][2]
        previous = None
        reference, _ = probe(DEMO, None)
        for cutoff in range(last+1):
            job, run = probe(DEMO, cutoff)
            trace = job['coupled']
            i = bisect_left(edges, cutoff)
            self.assertEqual(run['waits'], i)
            state = self.full['states'][i]
            self.assertEqual(state['clocks'], [job['publication_clocks'],
                                                run['delivered'][-1]+1, len(trace)])
            self.assertEqual(state['issue'], run['useful'])
            self.assertEqual(state['send'], run['delivered'])
            if cutoff and cutoff-1 not in edges:
                self.assertEqual(trace, previous)
            previous = trace
        self.assertEqual(previous, reference['coupled'])

    def test_reset_avoids_physical_issue(self):
        before, _ = probe(DEMO, 142)
        after, _ = probe(DEMO, 143)
        a, b = before['coupled'], after['coupled']
        self.assertEqual(a[:142], b[:142])
        self.assertEqual(a[142][1:3], [1, 2])
        self.assertEqual(b[142][1], -1)
        self.assertEqual(a[143][0], 1)
        self.assertEqual(a[219][3:6], [1, 2, 1])
        self.assertEqual(b[144][1:3], [0, 2])
        self.assertEqual((len(a), len(b)), (343, 329))
        args, opts = chain()
        wrong = Capture(2, 0, 79, 77, DEMO.ready, DEMO.resets, 4, 'spare', 143)
        with self.assertRaisesRegex(ValueError, 'clock 142 issue'):
            audit(before, args, opts, wrong, 2, 'bounded')

    def test_guarded_suffix(self):
        override, run = probe(DEMO, None, 142)
        normal, target = probe(DEMO, None)
        self.assertEqual(override['coupled'][:142], normal['coupled'][:142])
        self.assertEqual(override['coupled'][142][1:3], [1, 2])
        self.assertEqual((run['joint'], target['joint']), (378, 343))
        self.assertEqual((run['useful'][1], target['useful'][1]), (215, 176))
        self.assertEqual(self.full['steps'][11]['guarded'], [-35, -35, -35])
        self.assertEqual(self.full['steps'][11]['delta'], [-10, -14, -14])
        for edge in (0, 143, 99999):
            self.assertEqual(probe(DEMO, None, edge), (normal, target))
        args, opts = chain()
        cfg = Capture(2, 0, 79, 77, DEMO.ready, DEMO.resets, 4, 'spare')
        with self.assertRaisesRegex(ValueError, 'clock 142 issue'):
            audit(override, args, opts, cfg, 2, 'bounded')
        for edge in (-1, 100000):
            with self.assertRaises(subprocess.CalledProcessError):
                probe(DEMO, None, edge)
        with self.assertRaises(ValueError):
            probe(DEMO, 142, 142)

    def test_no_wait_and_cutoff_limit(self):
        trial = replace(DEMO, resets=(0,), ids=2)
        result = profile(trial, probe)
        self.assertEqual(result['steps'], [])
        self.assertEqual(result['total'], [0, 0, 0])
        self.assertEqual(probe(DEMO, 100000), probe(DEMO, None))

    def test_both_guards_and_id_counts(self):
        for index, (first, retry, ready, resets) in enumerate(extra()):
            if index >= 24:
                break
            ids = 2 + index % 3
            policy = ('spare', 'head')[index % 2]
            trial = Trial(first, retry, ready, resets, ids, policy)
            full, _ = probe(trial, None)
            eager, _ = measure(chain(), Capture(2, 0, first, retry, ready, resets, ids))
            self.assertEqual(probe(trial, 0)[0]['coupled'], eager['coupled'])
            for cutoff in (resets[-1], resets[-1]+1):
                partial, _ = probe(trial, cutoff)
                self.assertEqual(partial['coupled'][:cutoff], full['coupled'][:cutoff])

    def test_trivial_reset_can_be_removed(self):
        trial = replace(DEMO, resets=(0, 67))
        data = report(trial, True)
        self.assertEqual(data['interventions']['shortest'], [67])
        check(encode(data))
        data['interventions']['paths'][0]['steps'][0]['edge'] += 1
        with self.assertRaisesRegex(ValueError, 'does not match'):
            check(encode(data))

    def test_detect_bad_endpoint_and_wait_count(self):
        def bad(case, cutoff):
            job, result = probe(case, cutoff)
            if cutoff is None:
                result['waits'] = 0
            return job, result
        with self.assertRaisesRegex(ValueError, 'endpoint'):
            profile(DEMO, bad)
        trial = replace(DEMO, resets=(67,))
        rows = report(trial)['rows']
        rows[-1]['issues'][0][1] += 1
        with self.assertRaisesRegex(ValueError, 'endpoint mismatch'):
            refine(trial, rows, probe)

    def test_rejected_cutoffs(self):
        args, opts = chain()
        for policy, value in [('eager', 10), ('spare', -1), ('head', 100001)]:
            with self.assertRaises(subprocess.CalledProcessError) as error:
                run(*args, **opts, binary=PROGRAM, capture=Capture(2, 0, 2).prefix(),
                    observe='data', recovery=policy, guard_until=value, capture_errors=True)
            self.assertEqual(error.exception.returncode, 2)
        with self.assertRaises(ValueError):
            probe(DEMO, True)

    def test_return_before_cancellation(self):
        # A completed but undelivered word can be discarded at reset.
        trial = Trial(31, 111, '0000001', (83, 86), 4, 'head')
        job, r = probe(trial, 0)
        fates = [attempt(job['coupled'], t, r['useful']) for t, _, _ in r['launches']]
        self.assertEqual(fates.count('discarded'), 1)
        self.assertEqual(fates.count('delivered'), 4)
        self.assertEqual(fates.count('stale'), r['stale'])
