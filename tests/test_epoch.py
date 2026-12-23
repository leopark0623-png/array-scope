"""Compare a full history to the three-state policy and audit both cost models."""
from collections import Counter
from fractions import Fraction
from itertools import product
import subprocess
import unittest

from examples.epoch_study import (ALL, JOBS, PHASES, budget_rows, certificates, evidence,
                                  outcome, panel, reference, replay, safe_mask, study,
                                  useful_mask, words)
from examples.filter_study import STRESS
from test_model import EXE
from verify.epoch import Profile, closure, correlated, costs, decision, distribution


class EpochTests(unittest.TestCase):
    def test_all_classes(self):
        _, _, edges, samples = study()
        self.assertEqual(len(edges), 838)
        self.assertEqual({e[0] for e in edges}, {ALL, *samples})
        self.assertEqual(len(samples), 73)
        certificates(EXE)

    def test_need_for_a_certificate(self):
        # Two mixed classes with distinct losing alternatives can identify
        # a useful phase together. A three-state reduction would miss it.
        with self.assertRaisesRegex(ValueError, 'lost information'):
            closure({0b011, 0b101}, 1, 1)

    def test_repeated_joint(self):
        for i, row in enumerate(study()[1]):
            phase, _, _, rival = row[:4]
            if not rival:
                continue
            for width in (1, 8):
                counts = Counter()
                for word in words(width):
                    mask = evidence(word)[i][1]
                    mixed = decision(mask, useful_mask(), safe_mask()) == 'O'
                    gain = outcome(phase, word)[1]-outcome(phase, word, True)[1]
                    counts[mixed, gain] += 1
                self.assertEqual(counts, correlated(JOBS[i], JOBS[PHASES.index(rival)], width))

    def test_small_cartesian_cost(self):
        table = words(2)
        for phase in ('412', '414', '422', '424', '444', '211'):
            i = PHASES.index(phase)
            mixed = total = repeated = 0
            joint = Counter()
            for w in table:
                action = decision(evidence(w)[i][1], useful_mask(), safe_mask())
                gain = outcome(phase, w)[1]-outcome(phase, w, True)[1]
                mixed += action == 'O'
                joint[action == 'O', gain if useful_mask() & (1 << i) else 0] += 1
                total += gain if useful_mask() & (1 << i) else 0
                repeated += gain if action == 'P' else 0
            profile = Profile(*(Fraction(x, len(table)) for x in (mixed, total, repeated, 0)))
            for repeat, k in product((False, True), range(4)):
                panel_words = [(w,)*4 for w in table] if repeat else list(product(table, repeat=4))
                saved = reads = 0
                net = Counter()
                for stream in panel_words:
                    rows = reference([(t > 0, t < k, phase, w) for t, w in enumerate(stream)])
                    net[sum(x-y-(a == 'O') for a, _, x, y in rows)] += 1
                    saved += sum(x-y for _, _, x, y in rows)
                    reads += sum(a == 'O' for a, *_ in rows)
                self.assertEqual(distribution(joint, 4, k, repeat), net)
                self.assertEqual(costs([profile], 4, k, repeat),
                                 (Fraction(saved, len(panel_words)), Fraction(reads, len(panel_words))))

    def test_fee_and_threshold(self):
        profiles = study()[0]
        def positive(n, k, repeat):
            gain, reads = costs(profiles, n, k, repeat)
            return gain > reads
        self.assertEqual(next(n for n in range(2, 17) if positive(n, n-1, False)), 9)
        self.assertEqual(next(n for n in range(2, 17) if positive(n, 1, False)), 12)
        self.assertEqual(next(n for n in range(2, 17) if positive(n, 1, True)), 11)
        self.assertFalse(positive(32, 31, True))
        self.assertEqual(max(budget_rows(profiles, 16), key=lambda row: row[-1])[0], 2)
        self.assertEqual(costs(profiles, 1, 0), (0, 0))

    def test_repeat_extremes(self):
        words24 = ['111111111110000000000000', '00000011' + '1'*16]
        streams = [[(t > 0, t < k, '414', w) for t in range(16)]
                   for k in (2, 15) for w in words24]
        scores = [sum(x-y-(a == 'O') for a, _, x, y in rows)
                  for rows in replay(EXE, streams)]
        self.assertEqual(scores, [224, -2, 224, -15])

    def test_retry_and_change(self):
        prefix = [(False, True, '414', '00000011'), (True, True, '414', '1'),
                  (True, False, '414', '1')]
        cold, stale = replay(EXE, [prefix+[(flag, False, '241', STRESS)] for flag in (0, 1)])
        self.assertEqual(''.join(x[0] for x in cold), 'OOPB')
        self.assertEqual(cold[-1][-2:], (19, 19))
        self.assertEqual(stale[-1][-2:], (19, 36))
        self.assertEqual(stale[2][-2:], (23, 21))

    def test_all_boundaries(self):
        streams = [[(False, True, a, '1'), (True, True, a, '1'),
                    (False, True, b, '1'), (True, False, b, STRESS)]
                   for a, b in product(PHASES, repeat=2)]
        for rows in replay(EXE, streams):
            self.assertEqual(rows[2][0], 'O')
            self.assertLessEqual(rows[-1][-1], rows[-1][-2])

    def test_bad_stream(self):
        for raw in ('', '1 0 414', '2 0 414 1', '0 x 414 1', '0 1 411 1 1',
                    '1 1 434 10', '1 1 412 10x', '0 0 412 '+'1'*25):
            p = subprocess.run([EXE.with_name('epoch')], input=raw+'\n',
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 2)
        for n, k in ((1, 1), (3, -1), (0, 0), (2, True)):
            with self.assertRaises(ValueError):
                costs(study()[0], n, k)
        with self.assertRaises(ValueError):
            list(panel(EXE, 0))
