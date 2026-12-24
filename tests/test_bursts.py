"""Checks for sparse peak grants, observational equivalence and false witnesses."""
from dataclasses import replace
import subprocess
import unittest

from examples.reduce_bursts import WATCH, classify, conflict, parse, replay, signature, wide
from examples.read_delay import capture
from verify.return_credits import check_returns


class BurstTests(unittest.TestCase):
    def setUp(self):
        self.base = replace(conflict(), delay=21)

    def test_distinguish_delay_issue_and_bus(self):
        c = self.base
        a, b, one, two, four, late = replay(
            [c, wide(c), wide(c, (85,)), wide(c, (85, 128)),
             wide(c, (63, 85, 110, 128)), wide(c, (93,))], 0)
        self.assertEqual((a.result, b.result, a.idle, b.idle), (175, 176, 176, 176))
        self.assertEqual(signature(a, b), (25, 1, '1 1 1', '1 1 1'))
        self.assertEqual([classify(a, b, r) for r in [a, one, two, four]], [0, 1, 2, 3])
        self.assertEqual(late.result, b.result)
        self.assertEqual(signature(a, late)[0], 33)
        self.assertEqual(classify(a, b, late), 0)
        self.assertEqual([i for i,(x,y) in enumerate(zip(two.pins.splitlines(),
                            b.pins.splitlines(), strict=True)) if x != y], [69, 117])
        self.assertEqual(four.doubles, [63, 85, 110, 128])
        self.assertEqual(one.issues[-1], (171, '0 0 0'))
        with self.assertRaisesRegex(ValueError, 'different work'):
            classify(a, b, replace(one, values=()))

    def test_window_control(self):
        c = self.base
        a, b = replay([c, wide(c, (85,))], None)
        self.assertEqual((a.result, b.result, a.idle, b.idle), (175, 172, 176, 174))
        self.assertIsNone(signature(a, b))

    def test_enabled_does_not_imply_two_arrivals(self):
        c = self.base
        # Include reset, the final edge and a legal grant beyond this capture.
        peak = wide(c, (0, 175, 65535))
        self.assertEqual(capture(c, False, 0), capture(peak, False, 0))
        data = ((127,-128)*27,)*3
        full = replace(wide(c), data=data)
        all_open = tuple(i for i in range(180) if i % 5 in (0,3))
        listed = replace(full, bursts=all_open)
        self.assertEqual(parse(listed.line()), listed)
        self.assertEqual(capture(full, True, 0), capture(listed, True, 0))

    def test_wrong_service_calendar(self):
        c = wide(self.base, (85,))
        events, _ = capture(c, False, 0)
        self.assertEqual(check_returns(c, events)['batches'], 1)
        with self.assertRaisesRegex(ValueError, 'credit timing'):
            check_returns(wide(self.base, (88,)), events)

    def test_invalid_schedules(self):
        c = wide(self.base)
        for suffix in ('0','1 -1','2 85','1 86','2 85 85','2 90 85',
                       '1 65536','1 85 burst 1 90','257 '+' '.join(str(i*5) for i in range(257))):
            line = c.line().strip()+' burst '+suffix+'\n'
            with self.assertRaises(ValueError):
                parse(line)
            self.assertEqual(subprocess.run([WATCH], input=line, text=True,
                                             capture_output=True, timeout=10).returncode, 2)
        for bad in ((False,), (1.5,), [85]):
            with self.assertRaises(ValueError):
                replace(c, bursts=bad)
        with self.assertRaises(ValueError):
            replace(self.base, bursts=(85,))
