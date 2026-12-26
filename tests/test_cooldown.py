"""Audit ID age, information available at issue and failure replay."""
from dataclasses import replace
from itertools import product
import unittest

from examples.cooldown import RULES, evaluate, families, stats, stress
from examples.reset_subset import Trial, check, encode, report
from examples.retry_guard import Capture, chain, extra, measure, original, replay
from verify.spill_arrivals import check as audit


class Cooldown(unittest.TestCase):
    def test_holdout_inputs(self):
        base = set(original()) | set(extra())
        paired = set()
        for first, retry, ready, schedules in families():
            (a,), (b, near), (c, far) = schedules
            self.assertEqual(a, b)
            self.assertEqual(a, c)
            self.assertTrue(3 <= near-a <= 8 < far-a <= 63)
            paired.update((first, retry, ready, e) for e in schedules)
        other = {(d, r, m, e) for d, r, m, rows in stress() for e in rows}
        self.assertEqual((len(paired), len(other)), (432, 256))
        self.assertTrue(base.isdisjoint(paired | other))
        self.assertTrue(paired.isdisjoint(other))

    def test_expiry_and_no_renewal(self):
        for resets, waits in [((50,), 6), ((50, 51), 5)]:
            cfg = Capture(2, 0, 83, 71, '1', resets, 4, 'cooldown')
            job, summary = measure(chain(), cfg)
            self.assertEqual(summary['stale'], [94, 129])
            self.assertEqual(job['recovery_waits'], waits)
            # The head bypasses the gate. Record 1 can use ID 3 on edge
            # 58 even when the two old requests saw a second reset at 51.
            self.assertEqual(summary['issues'][2:4], [[resets[-1]+1, 0, 2], [58, 1, 3]])
            for rule in ('spare', 'eager'):
                with self.assertRaisesRegex(ValueError, 'issue'):
                    audit(job, *chain(), replace(cfg, recovery=rule), 2, 'bounded')

    def test_retirement_and_reuse(self):
        # Two cancelled requests. Returning ID 0 cannot be used on the
        # same edge. At exactly age eight the other cancelled ID is old.
        for d, edge, tag in [(45, 57, 0), (46, 58, 0), (47, 58, 3)]:
            cfg = Capture(2, 0, d, 71, '1', (50,), 4, 'cooldown')
            _, summary = measure(chain(), cfg)
            self.assertEqual(summary['issues'][3], [edge, 1, tag])

    def test_last_cancellation_retires(self):
        cfg = Capture(2, 0, 16, 71, '1', (55,), 3, 'cooldown')
        job, summary = measure(chain(), cfg)
        self.assertEqual(summary['stale'], [62])
        self.assertEqual(job['recovery_waits'], 1)
        # At age seven ID 0 returns stale. ID 2 was already free.
        self.assertEqual(job['coupled'][62][1:6], [2, 2, 1, 0, 1])

    def test_gain_and_loss(self):
        runs = replay((19, 179, '00000001', (62, 70)), 3, RULES)
        self.assertEqual([r['joint'] for r in runs], [432, 432, 432, 301])
        self.assertEqual([r['useful'][2] for r in runs], [243, 242, 242, 81])
        self.assertEqual(runs[-1]['delivered'][-1], 279)
        trial = Trial(37, 42, '10010', (53, 99), 3, 'cooldown')
        data = report(trial, True)
        self.assertEqual(data['rows'][-1]['clocks'], [[144, 146, 146], [144, 151, 151]])
        self.assertEqual(data['interventions']['shortest'], [99])
        check(encode(data))

    def test_future_sink_and_reset(self):
        # Record zero first becomes deliverable on edge 31.
        for ids in (2, 3, 4):
            cfg = Capture(2, 0, 57, 10, '1'*32, (19,), ids, 'cooldown')
            base, _ = measure(chain(), cfg)
            other, _ = measure(chain(), replace(cfg, ready='1'*31+'0'))
            self.assertEqual(base['coupled'][:31], other['coupled'][:31])
            self.assertNotEqual(base['coupled'][31], other['coupled'][31])
            evaluate((57, 71, '1', ((50,), (50, 53), (50, 57), (50, 58))), ids)

    def test_extremes_and_progress(self):
        for ids, first, retry in product((2, 3, 4), (1, 256), (1, 256)):
            case = first, retry, '0'*31+'1', (11, 12, 13, 49, 50, 51, 62, 63)
            run, = replay(case, ids, ('cooldown',))
            self.assertEqual(len(run['delivered']), 4)
            self.assertLessEqual(run['waits'], 7*len(case[-1]))

    def test_regret_is_per_input(self):
        rows = [dict(results=[[a, 1, 0, 1], [b, 1, 0, 0]]) for a, b in [(30, 10), (40, 50)]]
        result = stats(rows, 1)
        self.assertEqual((result['total'], result['regret'], result['worst']), (60, 10, 10))
        self.assertEqual((result['faster'], result['slower']), (1, 1))
