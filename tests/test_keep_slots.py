"""Reset collisions, non-contiguous reservations and finite-ID pressure."""
from copy import deepcopy
from dataclasses import replace
from itertools import product
import random
import subprocess
import unittest
from unittest.mock import patch

from examples.coupled import workload
from examples.keep_head import SINGLE, wire
from examples.keep_slots import BOTH, BURST, LOSS, pair
from examples.trace_budget import PROGRAM
from verify.coupled import measure as capture, verify
from verify.keep_slots import audit


class KeepSlots(unittest.TestCase):
    def test_younger_survives_two_head_cancellations(self):
        (a, x, _), (b, y, _) = pair(BURST)
        self.assertEqual([x['joint'], y['joint'], x['publish'], y['publish']], [306, 252, 132, 132])
        self.assertEqual(x['issues'], y['issues']+[[215, 3, 1]])
        self.assertEqual(y['stale'], [79, 148, 214])
        self.assertEqual(y['delivered'], [41, 74, 239, 251])
        self.assertEqual(wire(b), bytes.fromhex('82 00 10 01 '*3+'82 00 10 81'))
        for t in (134, 148):
            self.assertEqual(a['coupled'][t][9:11], [0, 0])
            self.assertEqual(b['coupled'][t][9:11], [1, 1])
            self.assertEqual(b['coupled'][t+1][1], 2)
        self.assertTrue(all(r[6] == -1 for r in b['coupled'][104:229]))

    def test_reset_does_not_save_an_incoming_reply(self):
        for t, end, count in ((104, 240, 2), (105, 210, 1)):
            (_, x, _), (j, y, _) = pair(replace(BURST, resets=(68, t)))
            self.assertEqual(j['coupled'][104][3:6], [3, 1, int(t == 104)])
            self.assertEqual((x['joint'], y['joint']), (240, end))
            self.assertEqual(sum(seq == 3 for _, seq, _ in y['issues']), count)

    def test_stalled_pair_and_final_byte_during_reset(self):
        (_, x, _), (j, y, _) = pair(BOTH)
        self.assertEqual((x['joint'], y['joint']), (224, 144))
        for t in range(74, 79):
            self.assertEqual(j['coupled'][t][8:11], [1, 2, 2])
        self.assertEqual(j['beats'][79], [3, 1, 1, 1])
        self.assertEqual(j['coupled'][79][8:11], [2, 1, 1])
        self.assertEqual(j['coupled'][80][6], 2)

    def test_head_repair_never_guarded(self):
        for policy in ('eager', 'cooldown', 'head', 'spare'):
            j, _, _ = pair(replace(BURST, recovery=policy, resets=(68, 134, 135, 136)))[1]
            self.assertEqual(j['coupled'][137][1], 2)
            self.assertEqual(j['coupled'][137][9:11], [1, 2])

    def test_fewer_reads_can_finish_later(self):
        (_, x, _), (_, y, events) = pair(LOSS)
        self.assertEqual([len(s['issues']) for s in (x, y)], [11, 10])
        self.assertEqual([x['joint'], y['joint']], [392, 406])
        self.assertEqual(next(e for e in events if e['t'] == 215)['cancelled'], [0, 1, 2])
        self.assertIn([216, 1, 2], x['issues'])
        self.assertIn([268, 1, 1], y['issues'])

    def test_equivalent_when_no_younger_slot(self):
        for cfg in (SINGLE, replace(BURST, resets=()), replace(BURST, resets=(68, 104))):
            (a, _, _), (b, _, _) = pair(cfg)
            self.assertIs(b.pop('keep_slots'), True)
            self.assertEqual(a, b)

    def test_mixed_shapes_ring_wrap_and_max_delay(self):
        source = workload()
        rng = random.Random(154)
        for bits, stage, ids, guard in product((8, 16, 32), (0, 1), (2, 3, 4),
                                                ('eager', 'head', 'spare', 'cooldown')):
            cfg = replace(BURST, stage=stage, reader_tags=ids, recovery=guard,
                          keep_head=True, keep_slots=True, sink_bits=bits,
                          first=rng.choice([1, 9, 256]), retry=rng.choice([1, 37, 256]),
                          ready='010000100', resets=tuple(sorted(rng.sample(range(12, 400), 12))))
            j = capture(*source, cfg, PROGRAM)
            self.assertEqual(audit(j, cfg)[-1]['accepted'], 32)
            with self.assertRaises(ValueError):
                verify(j, source[2], replace(cfg, keep_slots=False))

    def test_mutated_event_streams(self):
        j = pair(BURST)[1][0]
        cfg = replace(BURST, keep_head=True, keep_slots=True)
        for t, col, bad in [(134, 9, 0), (135, 1, 3), (135, 2, 0), (148, 5, 0),
                            (214, 5, 0), (228, 14, 0), (235, 8, 3), (237, 6, 3)]:
            fault = deepcopy(j)
            fault['coupled'][t][col] = bad
            with self.assertRaisesRegex(ValueError, f'clock {t} '):
                audit(fault, cfg)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            audit(dict(j, coupled=j['coupled'][:-1], beats=j['beats'][:-1]), cfg)

    def test_bad_contract(self):
        source = workload()
        cfg = replace(BURST, keep_head=True, keep_slots=True)
        for invalid in (replace(cfg, keep_head=False), replace(cfg, keep_slots=1)):
            with self.assertRaises(ValueError):
                capture(*source, invalid, PROGRAM)
        invoke = subprocess.check_output

        def strip_head(argv, **kwargs):
            argv.remove('--keep-head')
            kwargs['stderr'] = subprocess.PIPE
            return invoke(argv, **kwargs)

        with patch('verify.split_k.subprocess.check_output', strip_head):
            with self.assertRaises(subprocess.CalledProcessError) as failure:
                capture(*source, cfg, PROGRAM)
        self.assertIn('--keep-slots requires --keep-head', failure.exception.stderr)
