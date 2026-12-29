"""Timing and causality checks for post-reset READY sampling."""
import subprocess
import unittest
from random import Random

from examples.input_watch import EXE
from examples.ready_check import PROFILES, check, observe
from ready_plan import Profile, estimate, plan


class ReadyPlanTest(unittest.TestCase):
    def test_deadline(self):
        result = plan(4, 5, PROFILES[2])
        self.assertEqual(result.fixed, (620, 0))
        self.assertEqual(result.forced, 632)
        self.assertEqual(result.adaptive.worst, 604)
        self.assertEqual(result.adaptive.select('0'), ('0', 'column'))
        self.assertEqual(result.adaptive.select('11'), ('11', 'column'))

    def test_no_lookahead(self):
        def feed():
            yield '1'
            yield '0'
            self.fail('controller read an unobserved bit')
        root = plan(3, 2, PROFILES[2]).adaptive
        self.assertEqual(root.select(feed()), ('10', 'row'))
        self.assertEqual(root.select('11'), ('11', 'column'))
        for bad in ('', '1', '1x'):
            with self.assertRaises(ValueError):
                root.select(bad)
        with self.assertRaises(ValueError):
            plan(3, 1, PROFILES[3]).adaptive.select('000')

    def test_zero_and_wrap(self):
        p = Profile('1010')
        self.assertEqual(plan(2, 1, p, 0).adaptive.select('')[0], '')
        self.assertEqual(plan(2, 1, p, 5), plan(2, 1, Profile('01'), 5))
        bits = []
        actual = observe(2, 1, p, 'row', samples=64, recorded=bits)
        self.assertEqual(''.join(bits), '01'*32)
        self.assertEqual(actual, estimate(2, 1, 'row', p, samples=64))

    def test_long_ambiguous_prefix(self):
        # The first two phases are indistinguishable for three samples.
        case = check(3, 4, Profile('0000011', (1, 7, 2), 'elastic', True, '10', '001', '01'))
        a, b = case['rows'][:2]
        self.assertEqual(a['bits'], b['bits'])
        self.assertEqual((a['prefix'], a['action']), (b['prefix'], b['action']))

    def test_unseen_schedules(self):
        rng = Random(223)
        for _ in range(8):
            def mask():
                return ''.join(rng.choice('01') for _ in range(4)) + '1'
            q = Profile(mask(), tuple(rng.randint(1, 12) for _ in range(6)),
                        rng.choice(['serial', 'elastic']), True, mask(), mask(), mask())
            check(rng.randint(2, 7), rng.randint(1, 9), q, 2)

    def test_invalid_budget(self):
        for n in (-1, 65, False, 2.5):
            with self.assertRaises(ValueError):
                plan(3, 2, budget=n)
            with self.assertRaises(ValueError):
                estimate(3, 2, 'row', samples=n)

    def test_reject_incompatible_sample(self):
        for n in ('-1', '65', '1'):
            r = subprocess.run([EXE, '--resume', '1', '--trace', '1', '--sample-ready', n],
                               input='', text=True, capture_output=True, timeout=5)
            self.assertEqual(r.returncode, 2)
            self.assertIn('--sample-ready', r.stderr)
