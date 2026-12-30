"""Reset priority through the first memory acceptance."""
import subprocess
import unittest
from copy import deepcopy
from examples import launch_restart as lr
from examples.input_watch import encode


class Restart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['make', 'build/flight'], check=True, stdout=subprocess.PIPE)

    def test_would_accept(self):
        before = lr.run('10', '00101')
        self.assertEqual(lr.audit_prefix(before, '10', '00101', (), lr.DEMO), (5, 6))
        times, r = lr.verify('10', '00101', (6,))
        self.assertEqual(times, (13, 14))
        self.assertEqual(r['trace'][5]['data'], '0405')
        self.assertEqual(r['trace'][6]['phase'], 'reset')
        self.assertEqual(r['transaction']['commit_cycle'], 31)
        self.assertEqual(r['c'], [[59]])
        with self.assertRaises(AssertionError):
            lr.audit_suffix(r, before, (6,), lr.DIFFERENT)

    def test_held_offer_and_consecutive_resets(self):
        config = (0, 0, 0, 0, 0)
        times, r = lr.verify('10000000', '01', (5, 6, 7, 8), config)
        self.assertEqual(times, (9, 16))
        self.assertEqual(r['stats']['resets'], 5)
        self.assertTrue(all(not e['ready'] for e in r['trace'][:16]))
        broken = deepcopy(r)
        broken['trace'][3]['data'] = '0000'
        with self.assertRaisesRegex(AssertionError, 'held payload'):
            lr.audit_prefix(broken, '10000000', '01', (5, 6, 7, 8), config)

    def test_last_decision(self):
        config = (127, 64, 8, 8, 2)
        # Low read at 1, then 3 samples, 16 waits, and 64 decision edges.
        times, r = lr.verify('10', '111', (84,), config, lr.SIGNED)
        self.assertEqual(times, (169, 170))
        self.assertEqual(r['trace'][83]['phase'], 'decide')
        self.assertEqual(len(r['origins']), 4)

    def test_reset_limit(self):
        _, r = lr.verify('01', '101', tuple(range(1, 33)), job=lr.SIGNED)
        self.assertEqual(r['transaction']['generation'], 33)
        self.assertEqual(r['transaction']['discarded_bytes'], 0)

    def test_bad_timing_and_options(self):
        def reject(arg, mask=True):
            args = [lr.EXE, *'--resume 1 --trace 1 --order snake --banks 2 --bandwidth 2 --copy-width 2 --size 2 --response elastic --response-ready 1 --reset-at 0 --return-path tagged --latency 1 --check-inputs 3 --replace 1'.split()]
            if mask:
                args += ['--start-mask', '0']
            r = subprocess.run(args + ['--launch-resets', arg], capture_output=True,
                               text=True, input=encode(*lr.SMALL)+encode(*lr.DIFFERENT))
            self.assertEqual((r.returncode, r.stdout), (2, ''), arg)
            return r.stderr

        for arg in ('', '0', '-1', '1,', '1,1', '1,,2', '2,1', '100000', '1x',
                    ','.join(map(str, range(1, 34)))):
            self.assertIn('Input error', reject(arg))
        self.assertIn('requires --start-mask', reject('1', False))
        for late in ('2', '1,3', '99999'):
            self.assertIn('after first accepted read', reject(late))

    def test_reject_corrupted_trace(self):
        _, r = lr.verify('10', '00101', (6,))
        fresh = lr.run('10', '00101', offset=6)
        broken = deepcopy(r)
        broken['trace'][6]['ready'] = True
        with self.assertRaisesRegex(AssertionError, 'prefix'):
            lr.audit_prefix(broken, '10', '00101', (6,), lr.DEMO)
        packet = next(e['response'] for e in r['trace'] if 'response' in e)
        packet['issued'] -= 1
        with self.assertRaisesRegex(AssertionError, 'suffix'):
            lr.audit_suffix(r, fresh, (6,), lr.DIFFERENT)
