"""Partition weights, closed-loop choices and negative controls."""
import random
import subprocess
import unittest

from examples.filter_study import (JOBS, PHASES, STRESS, audit, batch, brute, check,
                                   names, outcome, paired, partitions, safe_mask, words)
from test_model import EXE


class PhaseTests(unittest.TestCase):
    def test_ambiguous_last_grant(self):
        records = brute('1')
        for p in ('414', '444'):
            a, b, _ = records[PHASES.index(p)]
            self.assertEqual(names(a), ['414', '424', '444'])
            self.assertEqual(names(b), [p])
        self.assertEqual(names(records[PHASES.index('242')][1]), ['212', '222', '242'])

    def test_residual_ambiguity(self):
        last, full, _ = brute('1')[PHASES.index('212')]
        self.assertTrue(full & safe_mask())
        self.assertTrue(full & ~safe_mask())
        self.assertFalse(full & ~last)

    def test_small_exhaustive_cost(self):
        width = 4
        counts, _ = partitions(JOBS, width)
        table = list(paired(counts, width))
        raw = [brute(w) for w in words(width)]
        for i, p in enumerate(PHASES):
            sums = [0]*5
            for record in raw:
                a, b, train = record[i]
                for bits in words(width):
                    x, y = [outcome(p, bits, flag)[1] for flag in (False, True)]
                    sums[0] += x+train
                    for k, mask in enumerate((a, b)):
                        if not mask & ~safe_mask():
                            self.assertLessEqual(y, x)
                            sums[1+k] += y < x
                            sums[3+k] += x-y
            self.assertEqual(table[i][6:], sums, p)

    def test_stream_panel(self):
        a, b = audit(EXE, 5)
        self.assertEqual(sum(b.values()), 27*32)
        self.assertLess(b[0], a[0])
        self.assertEqual(max(b), 0)

    def test_reset_change(self):
        cases = [('414', '1', '241', STRESS, flag) for flag in '10']
        rows = batch(EXE, cases)
        self.assertEqual(rows[0][3:6], (19, 19, 36))
        self.assertEqual(rows[1][3:6], (19, 19, 19))
        with self.assertRaises(ValueError):
            check(rows[0], brute('1')[PHASES.index('414')], (19, 36), False)

    def test_invalidation_matrix(self):
        # Full-width masks exercise held replies and their release. No history
        # should affect a new job without the external continuity guarantee.
        rng = random.Random(413)
        panel = ['1'*24, '0'*24, '01'*12, STRESS]
        panel.extend(format(rng.getrandbits(24), '024b') for _ in range(4))
        for bits in panel:
            predictions = brute(bits)
            target = bits[::-1]
            cases = [(p, bits, q, target, '0') for p in PHASES for q in PHASES]
            for row, (p, _, q, _, _) in zip(batch(EXE, cases), cases, strict=True):
                cycles = [outcome(q, target, flag)[1] for flag in (False, True)]
                check(row, predictions[PHASES.index(p)], cycles, False)

    def test_terminal_weight(self):
        counts, witnesses = partitions(JOBS, 24)
        self.assertEqual(len(counts), 203)
        self.assertEqual(len(witnesses), len(counts))
        self.assertEqual(sum(b.bit_count()*n for (_, b), n in counts.items()), 27 << 24)
        self.assertEqual(sum(b.bit_count()*n for (_, b), n in counts.items()
                             if not b & ~safe_mask()), 54432038)

    def test_bad_input(self):
        for width in (-1, 25, True):
            with self.assertRaises(ValueError):
                partitions(JOBS, width)
        for line in ['414 1 444 1 2', '414 x 444 1 1', '414 1 433 1 0',
                     '414 1 414 1 0 extra', '414 1 414 '+'0'*25+' 0']:
            proc = subprocess.run([EXE.with_name('phase-filter')], input=line+'\n',
                                  text=True, capture_output=True)
            self.assertEqual(proc.returncode, 2)
