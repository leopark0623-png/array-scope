"""Feed planned tile permutations back into the compiled register model."""
import json
from pathlib import Path
import random
import unittest

from planner import plan
from test_model import encode, invoke, matmul, operands


class PathTests(unittest.TestCase):
    def test_replay_random_optima(self):
        rng = random.Random(471)
        for case in range(24):
            d = rng.randint(1, 7)
            m, k, n = rng.randint(1, 2*d), rng.randint(1, 18), rng.randint(1, 3*d)
            width, cache = rng.randint(1, 32), rng.randint(2, 5)
            a, b = operands(m, k, n, rng)
            sol = plan(m, k, n, size=d, bandwidth=width, cache=cache)['optimal']
            cols = (n+d-1)//d
            path = ','.join(str((i//d)*cols+j//d) for i, j in sol['order'])
            with self.subTest(case=case, path=path):
                proc = invoke(encode(a, b), '--path', path, '--size', str(d),
                              '--cache', str(cache), '--bandwidth', str(width),
                              '--trace', '1', '--stalls', str(case % 2))
                self.assertEqual(proc.returncode, 0, proc.stderr)
                run = json.loads(proc.stdout)
                self.assertEqual(run['c'], matmul(a, b))
                self.assertEqual(run['order'], 'custom')
                self.assertEqual(len(run['trace']), sol['cycles'] + run['stats']['stall'])
                self.assertEqual([[t['i'], t['j']] for t in run['tiles']], sol['order'])
                for key in ('read_bytes', 'write_bytes', 'compute', 'load', 'store', 'hits', 'misses'):
                    self.assertEqual(run['stats'][key], sol[key], key)

    def test_bad_paths_produce_no_json(self):
        for args in [('--path', bad) for bad in ('0,', ',0', '-1', '1', '', '0,0', '1e0')] + [
            ('--path', '0', '--order', 'col'), ('--order', 'row', '--path', '0'),
            ('--path', '0', '--path', '0'), ('--order', 'custom')]:
            with self.subTest(args=args):
                bad = invoke('1 1 1 -1 7', *args)
                self.assertEqual((bad.returncode, bad.stdout), (2, ''))
        for bad in ('0,0', '0,2', '1'):
            self.assertEqual(invoke('2 1 1 9 8 7', '--size', '1', '--path', bad).returncode, 2)

    def test_equal_misses_different_cost(self):
        problem = (Path(__file__).resolve().parents[1] / 'examples' / '5x7x10.txt').read_text()
        fixed = json.loads(invoke(problem, '--order', 'snake').stdout)
        better = json.loads(invoke(problem, '--path', '3,0,2,1,4,5').stdout)
        self.assertEqual(fixed['c'], better['c'])
        keys = ('misses', 'read_bytes', 'cycles', 'macs')
        self.assertEqual([fixed['stats'][k] for k in keys], [7, 161, 113, 350])
        self.assertEqual([better['stats'][k] for k in keys], [7, 126, 108, 350])
