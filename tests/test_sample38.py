"""Conditional maxima, observable inputs, failure witnesses and boundaries."""
import subprocess
import unittest

from examples import sample38 as demo
from examples.sink_stall import MASKS
from verify.shared_deadline import finish


class Sample38(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grid = demo.model.load()
        cls.early = demo.fixed()
        cls.src = demo.baseline()

    def test_compiled_controller(self):
        self.assertEqual(demo.certify(self.grid, self.early), (149, 52))
        launches = demo.launches()
        self.assertEqual(len(launches), 55*65)
        for (a, p, t), s in launches.items():
            # Construct the delayed signal by inserting a low, independently
            # of the modular arithmetic used to supply the controller.
            bits = ''.join(str(int(i % 5 == p)) for i in range(61))
            if t is not None:
                bits = bits[:t]+'0'+bits[t:60]
            self.assertEqual(demo.ready(p, t), bits)
            self.assertEqual(s, next(k for k in (8,15,23,32,33,39,41,48,54)
                                     if k >= a and (k != 39 or bits[38] == '1')))
        self.assertEqual([a for a in range(55) if launches[a,3,38] != launches[a,3,None]],
                         list(range(34, 40)))
        # Identical visible waveform despite distinct initial phase.
        self.assertEqual(demo.ready(2, 2), demo.ready(3, None))

    def test_unmerged(self):
        total = 0
        for t, row in demo.fixed(audit=True).items():
            def clock(resets):
                return finish(41, 3, resets, MASKS, 2, extra=True, onset=t)
            first = clock(())
            results = [first] + [clock((i,)) for i in range(first[0])]
            self.assertEqual((row[0], row[4], row[8]),
                             (*map(max, zip(*results)), len(results)))
            total += len(results)
        self.assertEqual(total, 744)

    def test_fixed_witnesses(self):
        for t, row in self.early.items():
            for offset, key in [(0, 'joint'), (5, 'peer')]:
                end, a, b, mask, code = row[offset:offset+5]
                r = demo.run(self.src, 41, t, tuple(v for v in (a,b) if v >= 0), mask, code)
                self.assertEqual(r[key], end)
        self.assertEqual([r[5] for r in self.early.values()], [84]*4+[86]*4)
        self.assertEqual(max(r[0] for r in self.early.values()), 145)

    def test_lower_bound(self):
        self.assertEqual(demo.lower_bound(self.grid, self.src), 40)
        # Through 37 neither decision can observe a difference. After 38
        # a new sample cannot guide the launch at edge 39.
        early, late = (demo.ready(3, t) for t in (38, 68))
        self.assertEqual(early[:38], late[:38])
        self.assertNotEqual(early[38], late[38])
        self.assertEqual(self.grid[41][3][18], 88)
        self.assertEqual(self.grid[41][3][23], 68)
        self.assertEqual(demo.model.worst(demo.model.plan(self.grid,149)), 54)

    def test_controls(self):
        rows = demo.contrast(self.src)
        self.assertEqual(demo.encode(rows), demo.DATA.read_text())
        self.assertEqual([(r['joint'], r['peer']-34) for r in rows],
                         [(150,37),(145,41),(145,37),(145,41),
                          (125,44),(125,48),(125,44),(125,54)])
        for r in rows:
            if r['start'] == (41 if r['onset'] == 38 else 39):
                self.assertLessEqual(r['joint'], 149)
                self.assertLessEqual(r['peer']-34, 52)

    def test_reject_bad_inputs(self):
        for p, t in [(5, None), (3, 0), (2, True), (0, 4)]:
            with self.assertRaises(ValueError):
                demo.ready(p, t)
        for mode, data in [('--fixed-pulse', '41 3 8 0'), ('--fixed-pulse','41 3 8 39'),
                           ('--fixed-pulse','38 3 8 38'), ('--fixed-audit','41 3 8 38'),
                           ('--fixed-pulse','41 3 8')]:
            result = subprocess.run([demo.model.BINARY, mode], input=data, text=True)
            self.assertEqual(result.returncode, 2)
        result = subprocess.run([demo.driver.BINARY, '--sample38'], input='55 '+'0'*61, text=True)
        self.assertEqual(result.returncode, 2)
