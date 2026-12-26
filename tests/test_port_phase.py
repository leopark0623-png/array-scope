"""Shared service slots, reset ownership and differential controls."""
from copy import deepcopy
from dataclasses import replace
from itertools import product
from random import Random
import subprocess
import unittest
from unittest.mock import patch

from examples.coupled import workload
from examples.keep_slots import LOSS, BURST, pair
from examples.port_phase import compare, pulse, transactions
from examples.trace_budget import PROGRAM
from verify.coupled import measure, verify
from verify.keep_slots import audit


class PortPhase(unittest.TestCase):
    def test_open_ports_match_original_including_retry_order(self):
        for base in (LOSS, BURST, replace(BURST, resets=())):
            for a, b in zip(pair(base), pair(replace(base, service=('1', '1'))), strict=True):
                b[0].pop('service')
                self.assertEqual(a, b)

    def test_one_edge_phase_reversal(self):
        win, loss = compare(0, 0), compare(1, 0)
        self.assertEqual([s['finish'] for s in win+loss], [364, 350, 406, 420])
        self.assertEqual([s['publish'] for s in win+loss], [132]*4)
        self.assertIn([1, 0, 216, 216, 319, 320, 0], win[1]['rows'])
        self.assertIn([1, 0, 211, 217, 320, 320, 1], loss[1]['rows'])
        self.assertIn([1, 2, 221, 225, 328, 330, 0], loss[0]['rows'])
        self.assertIn([1, 2, 276, 281, 384, 385, 0], loss[1]['rows'])

    def test_same_finish_different_bottlenecks(self):
        base = replace(LOSS, first=1, retry=1, resets=(14, 18))
        for ports, costs in [(('1', pulse(32, 0)), [0, 6, 339]),
                             ((pulse(32, 31), '1'), [339, 6, 0])]:
            cfg = replace(base, service=ports)
            j, s, _ = pair(cfg)[1]
            self.assertEqual(s['joint'], 196)
            self.assertEqual(transactions(j, cfg)['costs'], costs)
            self.assertEqual(s['stale'], [32, 64])
            self.assertEqual(max(max(r[3:]) for r in j['service']), 3)

    def test_reset_on_grant_does_not_withdraw_request(self):
        cfg = replace(LOSS, resets=(12, 13, 16), service=(pulse(8, 0), '1'))
        j = pair(cfg)[1][0]
        self.assertEqual([r[:3] for r in j['service'][11:17]], [[0, 0, 0]]*5+[[0, 0, 1]])
        self.assertEqual(j['coupled'][28][3:6], [0, 0, 1])
        transactions(j, cfg)

    def test_mixed_shapes_and_nonperiodic_gaps_within_masks(self):
        rng = Random(155)
        source = workload()
        for width, stage, ids, policy in product((8, 16, 32), (0, 1), (2, 3, 4),
                                                  ('head', 'spare', 'cooldown', 'eager')):
            masks = tuple(''.join(rng.choices('0001', k=rng.randrange(1, 32)))+'1'
                          for _ in range(2))
            cfg = replace(BURST, stage=stage, first=rng.choice((1, 9, 256)),
                          retry=rng.choice((1, 37, 256)), reader_tags=ids, service=masks,
                          sink_bits=width, keep_head=True, keep_slots=bool(rng.randrange(2)),
                          resets=tuple(sorted(rng.sample(range(10, 440), 15))), recovery=policy)
            j = measure(*source, cfg, PROGRAM)
            self.assertEqual(audit(j, cfg)[-1]['accepted'], 32)
            result = transactions(j, cfg)
            self.assertEqual(sum(result['costs']), sum(r[5]-r[2] for r in result['rows']))

    def test_faults_detected_by_both_checkers(self):
        source = workload()
        cfg = replace(BURST, service=(pulse(16, 0), pulse(7, 2)))
        j = measure(*source, cfg, PROGRAM)
        t = next(i for i, r in enumerate(j['service']) if r[2])
        for col in range(5):
            bad = deepcopy(j)
            bad['service'][t][col] += 1
            for check in (lambda: verify(bad, source[2], cfg), lambda: transactions(bad, cfg)):
                with self.assertRaisesRegex(ValueError, f'clock {t} '):
                    check()
        for bad in (None, [], j['service'][:-1]):
            with self.assertRaises(ValueError):
                verify(dict(j, service=bad), source[2], cfg)

    def test_invalid_masks(self):
        source = workload()
        for masks in ((), ('1',), ('', '1'), ('1', '000'), ('x', '1'), ('1', '1'*33)):
            with self.assertRaises(ValueError):
                measure(*source, replace(BURST, service=masks), PROGRAM)
        invoke = subprocess.check_output

        def corrupt(argv, **kwargs):
            argv[argv.index('--service')+1] = '000'
            kwargs['stderr'] = subprocess.PIPE
            return invoke(argv, **kwargs)

        with patch('verify.split_k.subprocess.check_output', corrupt):
            with self.assertRaises(subprocess.CalledProcessError) as err:
                measure(*source, replace(BURST, service=('1', '1')), PROGRAM)
        self.assertIn('invalid service mask', err.exception.stderr)
