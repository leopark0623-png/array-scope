"""Registered launch, prefix isolation and malformed program controls."""
import json
import subprocess
import unittest
from random import Random

from examples.input_watch import EXE, encode, SMALL, DIFFERENT, matmul
from examples.registered_check import PROFILES, experiment, observe
from ready_plan import Profile, plan, estimate


def flight(tree, mask='101', *extra):
    args = ('--resume 1 --trace 1 --order snake --banks 2 --bandwidth 2 --copy-width 2 '
            '--size 2 --response elastic --reset-at 0 --return-path tagged --latency 1 '
            '--check-inputs 3 --replace 1').split()
    return subprocess.run([EXE, *args, '--response-ready', mask, '--launch-tree', tree, *extra],
                          input=encode(*SMALL)+encode(*DIFFERENT), text=True,
                          capture_output=True, timeout=10)


class TestSelector(unittest.TestCase):
    def test_registered(self):
        case = experiment(4, 5, PROFILES[2])
        self.assertEqual(case['worst'], [620, 604, 620, 632, 608, 620])
        self.assertEqual(case['programs'][4], '00C,011C,1C')
        row = next(r for r in case['rows'] if r['mask']=='00110')
        self.assertEqual([(x['prefix'], x['read'], x['grant'], x['cycles'])
                          for x in row['results'][3:5]], [('0',4,43,632), ('011',6,45,578)])

    def test_future_does_not_change_selection(self):
        # Both masks give 0 at clock 1. They differ during the decision.
        for mask in ('100', '101', '011'):
            r = flight('0R,1C', mask, '--decision-delay', '1')
            self.assertEqual(r.returncode, 0, r.stderr)
            run = json.loads(r.stdout)
            expected = SMALL if mask[1]=='0' else DIFFERENT
            self.assertEqual(run['c'], matmul(*expected))
            self.assertEqual(run['trace'][2]['phase'], 'decide')
            self.assertNotIn('sample_ready', run['trace'][2])

    def test_blind_and_maximum(self):
        p = Profile('01')
        captured = []
        actual = observe(2, 1, p, 'row', samples=64, recorded=captured,
                         decision_delay=64, valid_only=True, program='x'*64+'R')
        self.assertEqual(''.join(captured), 'x'*64)
        self.assertEqual(actual, estimate(2, 1, 'row', p, samples=64, decision_delay=64))

    def test_reject_programs(self):
        for table in ('', '0', '0Z', '0C,0R', '0C,01C', '01C,0C', 'R,', 'xC',
                      '2C', '1R', '0'*65+'R', ','.join(f'{i:07b}R' for i in range(65))):
            with self.subTest(table=table):
                r = flight(table)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertEqual(r.stdout, '')
        for args in [('--sample-ready','0'), ('--decision-delay','-1'),
                     ('--decision-delay','65'), ('--valid-only','1')]:
            self.assertEqual(flight('0C,1R','101',*args).returncode, 2)

    def test_bounds(self):
        for n in (-1, 65, 1.5, False):
            with self.assertRaises(ValueError):
                plan(2, 1, decision_delay=n)
        with self.assertRaises(ValueError):
            plan(2, 1, valid_only='no')
        for delay in (0, 1, 2, 64):
            case = experiment(2, 2, Profile('101'), delay, 0)
            self.assertEqual(len(set(case['worst'][2:])), 1)

    def test_seeded(self):
        rng = Random(224)
        for delay in (0, 1, 2, 4, 7, 13):
            p = Profile('01001', tuple(rng.randint(1,9) for _ in range(4)),
                        rng.choice(['serial','elastic']), True, '110', '0001', '101')
            experiment(rng.randint(2,6), rng.randint(1,7), p, delay, 2)
