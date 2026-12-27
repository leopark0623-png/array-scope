from dataclasses import replace
from random import Random
import unittest

from examples.buffered_read import inputs, PROBE
from examples.coupled import workload
from examples.ring_size import config, verify_depth
from verify.buffered_read import audit
from verify.coupled import Capture, measure
from verify.spill_arrivals import simulate
from verify.trace_budget import account, calendar, minimum_words, schedule_records


class Sizing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = workload()
        cls.local = list(range(5, 55, 7))

    def test_grant_boundary(self):
        for req, expected in [('101', (4, 32, 46, 51, 96)), ('011', (3, 31, 43, 46, 92))]:
            cfg = replace(config(32, 0, req, '0011', 1), words=3)
            word = schedule_records(self.local, cfg)[3]
            run = verify_depth(self.source, self.local, cfg, 3)
            self.assertEqual((minimum_words(self.local, cfg), word.grant, word.reply,
                              word.deliver, run['publish']), expected)

    def test_two_credits(self):
        stage = schedule_records([0, 1, 2], Capture(2, 1, 5))
        ring = schedule_records([0, 1, 2], Capture(3, 0, 5))
        self.assertEqual([stage[-1].append, ring[-1].append], [6, 2])
        self.assertEqual([r.issue for r in ring], [0, 1, 6])
        self.assertEqual(stage[-1].deliver, ring[-1].deliver)
        self.assertEqual(calendar([0, 1, 2], Capture(3, 0, 5))[-1], (2, 2, 12))
        self.assertEqual(minimum_words([0, 1], Capture(1, 1, 256)), 1)
        self.assertEqual(minimum_words([0, 1, 2], Capture(1, 1, 5)), 2)

    def test_replay_after_replacement(self):
        # Same two payload words. Staging can hide an append after publication.
        args, opts = inputs(88)
        for policy, publish in [('split', 202), ('bounded', 189)]:
            for w, s, append, joint in [(1, 1, 275, 406), (2, 0, 145, 276)]:
                cfg = Capture(w, s, 128, ready='10000')
                job = simulate(args, opts, cfg, 2, PROBE, policy)
                audit(job)
                result = account(job, cfg)
                self.assertEqual((result['publish'], result['appended'][-1], result['joint']),
                                 (publish, append, joint))
                self.assertEqual(job['c'], [96, -39, 54, 14, 54, -39, 96, -35])

    def test_irregular_dates(self):
        rng = Random(173)
        for _ in range(500):
            local = sorted(rng.sample(range(140), rng.randint(1, 20)))
            mask = lambda: '0'*rng.randrange(7)+'1'+'0'*rng.randrange(5)
            cfg = Capture(1, rng.randrange(2), rng.randint(1, 64), ready=mask(),
                          sink_bits=rng.choice((8, 16, 32)), service=(mask(), mask()))
            brute = next(w for w in range(1, len(local)+1)
                         if calendar(local, replace(cfg, words=w))[-1][0] == local[-1])
            self.assertEqual(minimum_words(local, cfg), brute)

    def test_invalid_dates_and_corrupt_service(self):
        cfg = config(32, 0, '101', '0011', 1)
        for bad in (replace(cfg, peer=(1,)), replace(cfg, service=('00', '1')),
                    replace(cfg, resets=(2,)), replace(cfg, sink_bits=True)):
            with self.assertRaises(ValueError):
                minimum_words([2], bad)
        for dates in ([], [0, 0], [True], list(range(258))):
            with self.assertRaises(ValueError):
                minimum_words(dates, cfg)
        impossible = Capture(1, 0, 256, ready='1', sink_bits=8)
        with self.assertRaisesRegex(ValueError, 'no feasible'):
            minimum_words(range(257), impossible)
        self.assertEqual(minimum_words(range(257), replace(impossible, stage=1)), 256)
        job = measure(*self.source, cfg)
        job['service'][5][2] ^= 1
        with self.assertRaisesRegex(ValueError, 'grant mismatch'):
            account(job, cfg)
