"""Regression checks independent of the reducer's choice of winners."""
import csv
import json
import unittest
from dataclasses import replace

from examples.reduce_reply import ROOT, WATCH, SEED, audit, reference, screen
from examples.reused_reply import stimulus
from verify.witness import parse, restore


def read(name):
    return json.loads((ROOT/'examples'/f'{name}.json').read_text())


TARGET = read('cancelled')['first']['reference_request']


def candidate(shape, first, second):
    c = replace(SEED, shape=shape, first=first, second=second, data=())
    lines = reference(c)
    return lines if isinstance(lines, str) else screen(c, TARGET, lines)


class ReduceReply(unittest.TestCase):
    def test_boundary_and_exclusions(self):
        self.assertEqual(candidate((1, 2, 1), 0, 1), 'no_drop')
        self.assertEqual(candidate((1, 2, 1), 0, 10), 'late_reset')
        self.assertEqual(candidate((2, 5, 2), 7, 13), 'unproven')
        self.assertEqual(candidate((2, 5, 2), 7, 21), 'no_take')
        # The ID returns but the two lane-zero samples have different coordinates.
        self.assertEqual(candidate((1, 4, 3), 0, 19), 'other_operand')

    def test_preserve_seed(self):
        trial = candidate(SEED.shape, SEED.first, SEED.second)
        self.assertTrue(trial.exact)
        self.assertEqual(list(trial.controls()), [stimulus(0), stimulus(1)])

    def test_crop_preserves_each_retained_byte(self):
        trial = candidate((1, 5, 3), 9, 20)
        self.assertTrue(trial.exact)
        for scale, c in enumerate(trial.controls()):
            for data, original in zip(c.data, stimulus(scale).data, strict=True):
                self.assertEqual(data, original[:5]+original[25:])

    def test_replay_and_scalar_product(self):
        for name, k, q, clocks, size, edges in [
                ('crop', 5, 2, 53, 177, [44]), ('flex', 4, 3, 45, 158, [41, 42])]:
            cases = []
            for scale, label in enumerate(('masked', 'exposed')):
                doc = read(f'reply_{name}_{label}')
                c = parse(doc['stimulus'])
                cases.append(c)
                self.assertEqual(c.shape, (1, k, 3))
                clean, fault = reference(c), restore(doc, WATCH)
                self.assertEqual(len(fault), size)
                self.assertEqual(len(clean), size)
                t, bad = 0, []
                for x, y in zip(clean[:-1], fault[:-1], strict=True):
                    if x != y:
                        bad.append(t)
                        self.assertEqual(x.split()[1:5], ['1', '1', '0', '0'])
                        self.assertEqual(int(y.split()[5]), c.data[1][q])
                    t += x.split()[0] in ('reset', 'tail', 'tick')
                self.assertEqual(bad, edges)
                a, b = c.data[2][:k], c.data[2][k:]
                self.assertEqual(b[q*3+2], scale)
                for lines, byte in [(clean, a[q]), (fault, c.data[1][q])]:
                    result = [sum((byte if j == 2 and i == q else a[i])*b[i*3+j]
                                  for i in range(k)) for j in range(3)]
                    self.assertEqual(lines[-1].split(), ['end', str(clocks), *map(str, result)])
            zero, one = cases
            self.assertEqual(replace(zero, data=one.data), one)
            self.assertEqual(zero.data[:2], one.data[:2])
            self.assertEqual([i for i, (a, b) in enumerate(zip(zero.data[2], one.data[2]))
                              if a != b], [k+3*q+2])

    def test_hold_and_take_are_both_required(self):
        trial = candidate((1, 4, 3), 7, 18)
        self.assertFalse(trial.exact)
        c, exposed = trial.controls()
        for scale, case, label in [(0, c, 'masked'), (1, exposed, 'exposed')]:
            clean = reference(case)
            fault = restore(read('reply_flex_'+label), WATCH)
            self.assertEqual([clean[i].split()[0] for i in trial.offers], ['hold', 'take'])
            for i in (*trial.offers, -1):
                wrong = fault.copy()
                wrong[i] = clean[i] if i >= 0 else fault[i]+' 1'
                with self.assertRaisesRegex(ValueError, 'unexpected fault'):
                    audit(trial, case, scale, clean, wrong)
            opposite = reference(c if scale else exposed)
            with self.assertRaisesRegex(ValueError, 'unexpected fault'):
                audit(trial, case, scale, clean, fault[:-1]+[opposite[-1]])

    def test_counts(self):
        with (ROOT/'examples/reply_search.csv').open() as fp:
            rows = list(csv.DictReader(fp))
        self.assertEqual(sum(int(v) for r in rows for k, v in r.items()
                             if k != 'input_bytes'), 60*234)
        for key, total, first in [('exact', 10, 60), ('retargeted', 43, 48)]:
            self.assertEqual(sum(int(r[key]) for r in rows), total)
            self.assertEqual(min(int(r['input_bytes']) for r in rows if int(r[key])), first)
