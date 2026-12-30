"""Check traffic conservation, signed tails and reset priority at a bank grant."""
import subprocess
import unittest
from copy import deepcopy

from examples import panel_restart as p


class PanelRestart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['make', 'build/flight'], check=True, stdout=subprocess.PIPE)

    def test_edge_reversal(self):
        for cut, expected in [(16, (6,4,34,24,35,42,153)), (17, (6,6,36,20,31,32,141))]:
            r = p.verify((cut,))
            sample = p.summary(r)
            self.assertEqual(tuple(sample[k] for k in ('a','b','reads','accepted','grant','advance','commit')),
                             expected)
            self.assertEqual(r['trace'][cut]['phase'], 'reset')
            self.assertNotIn('grants', r['trace'][cut])
            self.assertEqual(r['c'][0], [-32507, 32508, -257])

    def test_control(self):
        for policy, commits in [((3,2,1,0,0), [141,153]), ((0,0,0,0,0), [141,141])]:
            actual = [p.simulate(2, p.PINS, policy, p.SIGNED, (), t, p.EXE)['transaction']['commit_cycle']+t
                      for t in (16,17)]
            self.assertEqual(actual, commits)

    def test_short_tail(self):
        r = p.verify((9,), job=p.ODD)
        self.assertEqual(r['discarded_input_bytes'], 3)
        self.assertEqual(r['stats']['read_bytes'], 9)
        self.assertEqual(r['trace'][8]['data'], '03')

    def test_repeated_full_panels(self):
        cuts = []
        for _ in range(32):
            cuts.append(p.grant(2, p.PINS, p.DEMO, p.SIGNED, cuts[-1] if cuts else 0))
        r = p.verify(cuts)
        self.assertEqual(r['discarded_input_bytes'], 384)
        self.assertEqual(r['stats']['read_bytes'], 408)
        self.assertEqual(r['transaction']['generation'], 33)

    def test_hold_and_consecutive_resets(self):
        r = p.verify((3, 7, 8, 9), pins=('10000000','1'), config=(0,0,0,0,0))
        self.assertEqual([row['a_bytes'] for row in r['panel_resets']], [0]*4)
        self.assertEqual(r['stats']['read_bytes'], 24)

    def test_rejected_options(self):
        def reject(cuts, extra=()):
            args = p.command(2, p.PINS, p.DEMO, cuts, 0, p.EXE)
            result = subprocess.run([*args,*extra], input=p.encode(*p.SIGNED)*2,
                                    capture_output=True, text=True)
            self.assertEqual((result.returncode,result.stdout), (2,''), cuts)
            return result.stderr

        self.assertIn('after first bank grant', reject((18,)))
        self.assertIn('after first bank grant', reject((1, 99)))
        self.assertIn('either', reject((2,), ('--launch-resets','1')))
        self.assertIn('after first accepted read', reject((), ('--launch-resets','7')))
        for cuts in [(0,), (-1,), (2,2), (3,2), ('1x',), tuple(range(1,34))]:
            self.assertIn('Input error', reject(cuts))

    def test_checker_rejects_corruption(self):
        r = p.verify((16,))
        fresh = p.simulate(2, p.PINS, p.DEMO, p.SIGNED, (), 16, p.EXE)
        for field in ('payload','ledger','total','reads','grant'):
            altered = deepcopy(r)
            if field == 'payload':
                altered['trace'][6]['data'] = '0000'
            elif field == 'ledger':
                # Same total but wrong panel.
                altered['panel_resets'][0].update(a_bytes=4,b_bytes=6)
            elif field == 'total':
                altered['discarded_input_bytes'] += 2
            elif field == 'reads':
                altered['stats']['read_bytes'] -= 2
            else:
                altered['trace'][16]['grants'] = [[0,0,0,0]]
            with self.assertRaises(AssertionError, msg=field):
                p.audit(altered, fresh, 2, p.PINS, p.DEMO, p.SIGNED, (16,))
