from dataclasses import replace
from random import Random
import unittest

from examples.coupled import workload
from examples.reset_depth import check
from verify.coupled import Capture, measure
from verify.reset_depth import feasible, predict, required_words
from verify.trace_budget import schedule_records


class ReaderReset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = workload()
        cls.local = tuple(range(5, 55, 7))
        cls.cfg = Capture(2, 0, 12, 32, '01000', (57,), sink_bits=32)

    def replay(self, cfg):
        run = predict(self.local, 92, cfg)
        check(measure(*self.source, cfg), cfg, run)
        return run

    def test_bound(self):
        for resets, expected in [((),3), ((21,),8), ((42,),4), ((57,),3)]:
            cfg = replace(self.cfg, resets=resets)
            self.assertEqual(required_words(self.local, 92, cfg), expected)
        self.assertEqual(required_words([0,3], 4, Capture(1,0,2)), 1)
        with self.assertRaises(ValueError):
            required_words(range(257), 300, self.cfg)

    def test_deadline_holes(self):
        for edge, limit, depths in [(57, 100, (2,)), (42, 121, (2,4,5,6,7,8))]:
            runs = [self.replay(replace(self.cfg, words=n, resets=(edge,))) for n in range(1,9)]
            self.assertEqual(feasible(runs, limit), depths)
            self.assertEqual(feasible(runs, 91), ())
            self.assertEqual(feasible(runs, 500), tuple(range(1,9)))

    def test_cancel_before_last_issue(self):
        a = self.replay(self.cfg)
        b = self.replay(replace(self.cfg, words=3))
        self.assertEqual((a.publish, a.joint, b.publish, b.joint), (96,97,92,107))
        self.assertEqual(a.issues[-2:], ((58,6,1), (64,7,0)))
        self.assertEqual(b.issues[-3:], ((56,7,1), (64,6,0), (69,7,1)))
        self.assertEqual(b.replies[-4:-2], ((63,6,0,1), (68,7,1,1)))
        self.assertEqual([r[1] for r in a.replies[-2:]], [7,6])
        self.assertEqual(a.deliveries[-2:], (91,96))

    def test_no_reset_calendar(self):
        for n in (1,2,3,8):
            cfg = replace(self.cfg, words=n, resets=(), service=('101','0011'))
            dates = schedule_records(self.local, cfg)
            run = self.replay(cfg)
            self.assertEqual(tuple(r.deliver for r in dates), run.deliveries)
            self.assertEqual(tuple(r.issue for r in dates), tuple(i[0] for i in run.issues))

    def test_reset_priority_and_sparse_edges(self):
        # Reset on reply, reset on delivery, two consecutive resets.
        for resets in ((17,), (21,), (17,18), (5,6,7), (0,91), (91,)):
            self.replay(replace(self.cfg, resets=resets))
        self.assertEqual(predict([99999999], 100000000,
                                 replace(self.cfg, resets=())).writes, (99999999,))

    def test_generated(self):
        rng = Random(1987)
        for _ in range(96):
            def mask():
                return rng.choice(('1','0001','01001','00010001','110'))
            cfg = Capture(rng.randint(1,8), 0, rng.randint(1,48), rng.randint(1,48),
                          mask(), tuple(sorted(rng.sample(range(92),rng.randrange(1,9)))),
                          service=(mask(),mask()), sink_bits=32)
            with self.subTest(cfg=cfg):
                run = self.replay(cfg)
                self.assertEqual(run.holds == 0, cfg.words >= required_words(self.local, 92, cfg))

    def test_corruption(self):
        run = predict(self.local, 92, self.cfg)
        job = measure(*self.source, self.cfg)
        for key in ('writes','issues','grants','replies','deliveries','publish','joint','holds'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError,key):
                check(job, self.cfg, replace(run, **{key: -1}))

    def test_invalid(self):
        for kw in [dict(stage=1),dict(words=0),dict(first=True),dict(retry=257),
                   dict(ready='0'),dict(service=('1','')),dict(resets=(9,9)),
                   dict(keep_slots=True),dict(reader_tags=5),dict(sink_bits=16)]:
            with self.assertRaises(ValueError):
                predict(self.local, 92, replace(self.cfg,**kw))
        for local in ([], [0,0], [-1], [92], [5,4]):
            with self.assertRaises(ValueError):
                predict(local, 92, self.cfg)
        for limit in (0, True, 12.5):
            with self.assertRaises(ValueError):
                feasible([], limit)
