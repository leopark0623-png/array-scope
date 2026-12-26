"""Use bit masks and explicit clock comparisons to audit the reducer."""
from copy import deepcopy
from dataclasses import replace
import unittest
from unittest.mock import patch

from examples.reset_subset import DEMO, Trial, check, encode, replay, report
from examples.trace_budget import simulate
from verify.reset_subset import reduce_trial, signature


class ResetSubset(unittest.TestCase):
    def test_local_minimum(self):
        seen = set()

        def observe(case, ids):
            self.assertNotIn(case[-1], seen)
            seen.add(case[-1])
            return replay(case, ids)

        result = reduce_trial(DEMO, observe)
        self.assertEqual(len(seen), 16)
        self.assertEqual(result['greedy'], [19, 67, 136, 143])
        self.assertEqual(result['shortest'], [67])
        self.assertEqual(result['matches'], 3)
        self.assertEqual([r['edges'] for r in result['rows'] if r['match']],
                         [[67], [19, 67], list(DEMO.resets)])
        self.assertEqual(result['rows'][2]['issues'], [[68, 69, 146, 171], [68, 91, 146, 174]])
        self.assertEqual(result['rows'][2]['deliveries'], [[146, 153, 230, 251], [146, 174, 230, 258]])
        self.assertEqual(result['rows'][2]['clocks'], [[217, 252, 252], [220, 259, 259]])
        self.assertEqual(result['rows'][-1]['clocks'], [[301, 336, 336], [304, 343, 343]])

    def test_opposite_rankings(self):
        trial = Trial(89, 33, '001', (35, 46, 76, 83, 124, 141), 4, 'head')
        result = report(trial)
        self.assertEqual(result['greedy'], [46, 76, 83, 124])
        self.assertEqual(result['shortest'], [35, 76, 83])
        self.assertEqual(result['matches'], 5)
        for r in result['rows']:
            (a, b, c), (x, y, z) = r['clocks']
            self.assertEqual(r['match'], x < a < b < y and x < y and b == c and y == z)

    def test_tie_break_and_single_deletions(self):
        trial = Trial(31, 111, '0000001', (77, 98, 130, 131, 132, 136), 4, 'head')
        result = report(trial)
        rows = {tuple(r['edges']): r for r in result['rows']}
        valid = []
        for mask in range(64):
            edges = tuple(t for i, t in enumerate(trial.resets) if mask & (1 << i))
            (a, b, c), (x, y, z) = rows[edges]['clocks']
            if b < a == c == x < y == z:
                valid.append(edges)
        self.assertEqual(len(valid), 17)
        self.assertEqual(sum(len(e) == 2 for e in valid), 5)
        self.assertEqual(min((len(e), e) for e in valid), (2, (77, 98)))
        self.assertEqual(result['shortest'], [77, 98])
        for key in ('greedy', 'shortest'):
            kept = tuple(result[key])
            self.assertIn(kept, valid)
            for t in kept:
                self.assertNotIn(tuple(e for e in kept if e != t), valid)

    def test_drain_order_matters(self):
        target = signature([[10, 12, 12], [11, 13, 13]])
        for other in ([[10, 12, 12], [11, 13, 15]], [[10, 10, 10], [11, 13, 13]]):
            self.assertNotEqual(signature(other), target)

    def test_limit_and_absolute_edges(self):
        case = replace(DEMO, resets=(0, 1, 2, 3, 4, 5, 67, 100000000))
        result = report(case)
        self.assertEqual(len(result['rows']), 256)
        self.assertEqual(result['shortest'], [67])
        self.assertEqual(result['matches'], 128)

    def test_invalid(self):
        for key, values in dict(first=[0, True, 257], retry=[-1, 1.5], ready=['', '00', '1x', '1'*33],
                                ids=[1, 5, 3.0], policy=['eager', 'unknown'],
                                resets=[(), (-1,), (1, 1), (2, 1), (False,), (100000001,),
                                        tuple(range(9))]).items():
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    reduce_trial(replace(DEMO, **{key: value}), lambda *_: self.fail())
        with self.assertRaisesRegex(ValueError, 'finish later'):
            report(replace(DEMO, resets=(19,)))

    def test_numerical_error_aborts_search(self):
        def corrupt(args, opts, cfg, *tail):
            job = simulate(args, opts, cfg, *tail)
            if not cfg.resets:
                job['c'][0] *= -1
            return job

        with patch('examples.trace_budget.simulate', corrupt):
            with self.assertRaisesRegex(ValueError, 'incorrect product'):
                report(DEMO)

    def test_report_replay(self):
        good = report(replace(DEMO, resets=(67,)))
        check(encode(good))
        for mutate in (lambda d: d['rows'].pop(0),
                       lambda d: d['rows'][1]['clocks'][0].reverse(),
                       lambda d: d['rows'][1]['issues'][0].reverse(),
                       lambda d: d.update(shortest=[]),
                       lambda d: d.update(matches=True),
                       lambda d: d['inputs'].update(resets=None)):
            bad = deepcopy(good)
            mutate(bad)
            with self.assertRaises(ValueError):
                check(encode(bad))
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            check('{"inputs":0,"inputs":1}')
