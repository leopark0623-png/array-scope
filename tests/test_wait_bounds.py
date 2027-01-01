"""Check the latency envelope against reachable traffic and matrix pin captures."""
import itertools
import random
import subprocess
import unittest

from fair_sweep import audit, check, chain
from fair_bus import capture
from wait_bounds import monitor, rotations, table, workload


def checked(job):
    run = capture(**job)
    check(job, run)
    audit(job, run)
    return run, monitor(job, run)


class WaitTests(unittest.TestCase):
    def test_reachability(self):
        masks = [format(k, f'0{n}b') for n in range(1, 6) for k in range(1, 2**n)]
        pairs = list(itertools.product(masks, repeat=2))
        pairs.extend([('1' + '0'*63, '1' + '0'*63),
                      ('101'*21, '0110'*16), ('11001', '00000110101')])
        data = ''.join(f'{r} {w}\n' for r, w in pairs)
        rows = subprocess.check_output(['build/wait-states'], input=data, text=True).splitlines()
        self.assertEqual(len(rows), len(pairs))
        phases = 0
        for (r, w), row in zip(pairs, rows):
            cold, steady = table(r, w, 0), table(r, w)
            expected = [v for a, b in zip(cold, steady) for v in a+b]
            self.assertEqual(list(map(int, row.split())), expected, (r, w))
            phases += len(cold)
        print(f'{len(rows)} mask pairs, {phases} launch phases, {4*phases} bounds')

    def test_start_phase(self):
        self.assertEqual(table('1', '1', 0), [(2, 1)])
        self.assertEqual(table('1', '1'), [(2, 2)])
        self.assertEqual(table('11', '1000'), [(2, 1), (1, 4), (1, 3), (1, 2)])
        self.assertEqual(table('010', '010', 1)[0], (4, 1))
        self.assertEqual(table('010', '010', 2)[0], (6, 3))
        self.assertEqual(table('010', '010', 1), table('010', '010', 10))

    def test_matrix_rotations(self):
        bits = '10000000'
        results = {}
        for _, shift, w, rmax, wmax in rotations(bits, bits):
            run, (g, c) = checked(workload(bits, w))
            self.assertFalse(c)
            self.assertEqual(run['c'], [[2*i for i in range(1, 8)], [4*i for i in range(1, 8)]])
            peaks = [max(t-x.launch+1 for x, t in g if x.channel == k) for k in 'RW']
            self.assertEqual(peaks, [rmax, wmax])
            results[shift] = len(run['trace'])
        self.assertEqual([results[i] for i in range(8)], [290, 249, 248, 255, 254, 253, 252, 251])

    def test_longest_wait_and_cancel(self):
        bits = '1' + '0'*63
        for reset in (1663, 1664, 1665, 9999):
            run, (g, c) = checked(workload(bits, bits, reset))
            match = [(x.deadline, t) for x, t in (c if reset <= 1664 else g)
                     if x.channel == 'W' and x.launch == 1537]
            self.assertEqual(match, [(1664, min(reset, 1664))])
            self.assertIn(('R', 1473, 1600), [(x.channel, x.launch, t) for x, t in g])
            if reset >= 1665:
                run['trace'][1664]['ready'] = False
                if reset == 9999:
                    del run['trace'][1665:]
                with self.assertRaisesRegex(AssertionError, '1664 missed W deadline'):
                    monitor(workload(bits, bits, reset), run)

    def test_pipelined_input(self):
        job = dict(chain(), bus='fair', pack_ahead='guarded', read='1'+'0'*15, write='1', reset=9999)
        run, (g, _) = checked(job)
        self.assertIn(('R', 145, 176), [(x.channel, x.launch, t) for x, t in g])
        e = run['trace'][146]
        e.get('input', e)['offset'] += 1
        with self.assertRaisesRegex(AssertionError, '146 unstable'):
            monitor(job, run)

    def test_mixed_masks_and_resets(self):
        rng = random.Random(291)
        def bits():
            n = rng.randrange(1, 18)
            return format(rng.randrange(1, 2**n), f'0{n}b')
        for i in range(120):
            job = dict(chain(), bus='fair', pack_ahead='guarded', read=bits(), write=bits(),
                       reset=rng.randrange(1, 130) if i % 2 else 9999)
            checked(job)

    def test_errors(self):
        for bad in ('', '0', '00', 'x1', '1 ', '1'*65, None):
            with self.assertRaises(ValueError):
                table(bad, '1')
            with self.assertRaises(ValueError):
                rotations('1', bad)
        with self.assertRaises(ValueError):
            monitor({'bus': 'priority'}, {})
        job = workload('0100', '0100')
        run = capture(**job)
        with self.assertRaisesRegex(AssertionError, 'missing'):
            monitor(job, {'trace': run['trace'][1:]})
        with self.assertRaisesRegex(AssertionError, 'unfinished'):
            monitor(job, {'trace': run['trace'][:1]})
        run['trace'][0]['ready'] = True
        with self.assertRaisesRegex(AssertionError, 'grant without slot'):
            monitor(job, run)
