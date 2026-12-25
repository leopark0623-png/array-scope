from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
import unittest

from examples.lost_row import without
from examples.payload import inject, scan
from verify.dropout import PROBES, REDUNDANT, LINES, diagnose, distance

ROOT = Path(__file__).resolve().parents[1]


class LossTest(unittest.TestCase):
    def test_design(self):
        for m, k, n, d in REDUNDANT:
            self.assertTrue(1 <= m <= 16 and 1 <= n <= 16 and 1 <= d <= min(k, 128)
                            and k <= 4096)
        for plan, nearest in [(PROBES, 14), (REDUNDANT, 13)]:
            self.assertEqual(min(distance(a,b) for a,b in combinations(plan,2)), nearest)
            signatures = [[(row[f] >> b) & 1 for row in plan] for f,b in LINES]
            if plan == REDUNDANT:
                self.assertEqual(set(map(sum, signatures)), {2,4})
            for skip in range(len(plan)):
                distinct = {tuple(without(bits, skip)) for bits in signatures}
                distinct.update([(v,)*(len(plan)-1) for v in [0,1]])
                self.assertEqual(len(distinct) == 33, plan == REDUNDANT)

    def test_scan(self):
        rows = scan(REDUNDANT)
        self.assertEqual(rows, list(map(list, REDUNDANT)))
        for i in range(7):
            self.assertEqual(diagnose(without(rows, i)), (i+1, [('match',)]))

    def test_hidden(self):
        rows = without(PROBES, 4)
        missing, cases = diagnose(rows, baseline=True)
        self.assertEqual((missing, len(cases)), (5, 35))
        self.assertIn(('match',), cases)
        self.assertEqual(diagnose(PROBES, baseline=True), (None, [('match',)]))

    def test_bad_input(self):
        rows = list(map(list, REDUNDANT))
        for bad in (False, None, rows[:5], rows+rows[:1], rows[::-1], rows[:1]*6,
                    PROBES, [[1,2,3]], [[1,2,3,4]]*6):
            with self.assertRaises(ValueError):
                diagnose(bad)
        for row in ([True,1,1,1], [1,1,1,-2], [32,1,1,1], [1,1,1], None):
            with self.assertRaises(ValueError):
                diagnose([row]+rows[1:])

    def test_unclassified(self):
        rows = inject(inject(REDUNDANT, ('stuck','M0',0)), ('stuck','M1',0))
        self.assertEqual(diagnose(rows), (None, []))

    def test_cli(self):
        for name, flags, status, count in [('six',['--baseline'],3,2), ('seven',[],1,1)]:
            p = subprocess.run([sys.executable,'-B','-m','verify.dropout',*flags,
                                f'examples/lost-{name}.json'], cwd=ROOT, capture_output=True)
            self.assertEqual(p.returncode, status, p.stderr)
            result = json.loads(p.stdout)
            self.assertEqual(result['missing'], 5)
            self.assertEqual(len(result['candidates']), count)
            self.assertIn(['copy','M0','M1'], result['candidates'])
