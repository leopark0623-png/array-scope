"""Exercise the input guard at launch, response and cancellation edges."""
import random
import subprocess
import unittest

from guard_sweep import compare, demo, check, shared, chain, gain, pending
from test_model import operands


class Guarded(unittest.TestCase):
    def run_guard(self, j):
        job = dict(j, pack_ahead='guarded')
        r = demo.capture(**job)
        check(job, r)
        return r

    def test_phase_shift(self):
        for case, expected in [(shared, [73, 77, 73]), (gain, [254, 254, 246]),
                               (chain, [115, 102, 117])]:
            runs = compare(case())
            self.assertEqual([len(r['trace']) for r in runs], expected)
        rows = runs[2]['trace']
        self.assertEqual([e['cycle'] for e in rows if e.get('input', {}).get('contended')],
                         [55, 62, 83, 90, 97])
        for t in (83, 90, 97):
            self.assertEqual(rows[t]['input']['target'], 3)
            self.assertEqual(rows[t]['input']['offset'], 0)
            self.assertTrue(rows[t]['ready'])
        self.assertEqual((rows[104]['phase'], rows[104]['panel'], rows[104]['ready']),
                         ('drain', 'B', True))

    def test_in_flight(self):
        r = self.run_guard(pending())
        states = {s[0]: s[3:] for s in r['pack_state']}
        self.assertEqual([states[t] for t in range(296, 300)],
                         [[12, 12, 0, 0, 0], [12, 12, 0, 2, 0],
                          [12, 12, 2, 1, 0], [12, 12, 3, 0, 1]])
        self.assertFalse(r['trace'][297]['input']['ready'])
        for cut in range(295, 302):
            actual = self.run_guard(dict(pending(), reset=cut))
            self.assertEqual([v for v in actual['bank_returns'] if v[0] <= cut],
                             [v for v in r['bank_returns'] if v[0] < cut])

    def test_abort(self):
        for job in (chain(), shared(), dict(chain(), width=1, space=0, ports='reread')):
            r = self.run_guard(job)
            n = len(r['trace'])
            for t in range(n+1):
                after = self.run_guard(dict(job, reset=t))
                for key in ('pack_state', 'collections', 'bank_reads', 'bank_returns', 'offers'):
                    self.assertEqual([v for v in after[key] if v[0] <= t],
                                     [v for v in r[key] if v[0] < t])
                self.assertEqual(after['c'], [[-16256]] if t < n else r['c'])

    def test_random(self):
        rng = random.Random(289)
        def mask():
            return ''.join(rng.choices('001', k=rng.randrange(9)))+'1'
        def matrices():
            return operands(rng.randint(1, 8), rng.randint(1, 9), rng.randint(1, 9), rng)
        for i in range(400):
            a, b = matrices()
            j = dict(shared(), a=a, b=b, replacement=matrices(),
                     size=rng.randint(1, 6), order=rng.choice(['row', 'col', 'snake']),
                     cache=rng.choice([2, 3, 8]), space=rng.choice([0, 4, 16, 128]),
                     width=rng.choice([1, 2, 3, 5, 7, 9, 12, 23, 64]), holds=i%2,
                     read=mask(), write=mask(), commit=mask(),
                     reset=rng.choice([0, 9999, rng.randrange(100)]),
                     mode=rng.choice(['clear', 'carry']), ports=rng.choice(['reuse', 'reread']),
                     pack_banks=rng.choice(['stripe', 'xor', 'linear']))
            self.run_guard(j)
            if i%5 == 0:
                j['bus'] = 'parallel'
                self.assertEqual(self.run_guard(j), demo.capture(**dict(j, pack_ahead=1)))

    def test_negative(self):
        # Bypassing the guard changes the bank issue before the bus diverges.
        j = shared(ahead='guarded', cut=55)
        eager = demo.capture(**shared(ahead=1, cut=55))
        with self.assertRaisesRegex(AssertionError, 'clock 54 pack state'):
            check(j, eager)
        for args in (dict(pack_ahead='guard'), dict(bank_timing='serial'), dict(bank_timing=None)):
            with self.assertRaises(subprocess.CalledProcessError):
                demo.capture(**dict(j, **args))
