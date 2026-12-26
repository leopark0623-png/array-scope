"""Independent byte-stream, ownership, compatibility and adversarial checks."""
from copy import deepcopy
from dataclasses import replace
from itertools import product
import random
import subprocess
import unittest
from unittest.mock import patch

from examples.keep_head import BURST, SINGLE, pair, wire
from examples.coupled import workload
from examples.trace_budget import PROGRAM, chain, measure
from verify.coupled import measure as capture, verify
from verify.trace_link import check_stream

WORDS = [0x01100082]*3 + [0x81100082]


class KeepHead(unittest.TestCase):
    def test_live_receiver_cannot_consume_shared_replay(self):
        (old, before), (new, after) = pair(SINGLE)
        self.assertEqual(wire(old), bytes.fromhex('82 00 10') + wire(new))
        self.assertEqual((before['joint'], after['joint']), (277, 181))
        with self.assertRaisesRegex(ValueError, 'clock 55 withdrew.*byte 3'):
            check_stream(old['beats'], SINGLE.ready, 8, WORDS)
        self.assertEqual(check_stream(new['beats'], SINGLE.ready, 8, WORDS), 16)
        self.assertEqual(new['coupled'][55][12], 1)
        self.assertEqual(after['issues'][1], [56, 1, 0])

    def test_reset_on_return_or_first_offer(self):
        (a, _), (b, _) = pair(replace(SINGLE, resets=(23,)))
        self.assertEqual(a['beats'], b['beats'])
        self.assertEqual(b['coupled'][23][3:7], [0, 0, 1, -1])
        (a, _), (b, _) = pair(replace(SINGLE, resets=tuple(range(24, 32))))
        self.assertEqual(b['beats'][24:31], [[0, 130, 0, 0]]*7)
        self.assertEqual(b['beats'][31], [0, 130, 0, 1])
        self.assertEqual(wire(a), wire(b))

    def test_two_buffered_replies_only_head_survives(self):
        cfg = replace(BURST, first=6, ready='00000001', resets=tuple(range(74, 80)))
        j, info = pair(cfg)[1]
        self.assertEqual(j['coupled'][73][9:11], [2, 2])
        for t in range(74, 79):
            self.assertEqual(j['coupled'][t][9:11], [1, 1])
            self.assertEqual(j['beats'][t], [3, 1, 1, 0])
        self.assertEqual(j['beats'][79], [3, 1, 1, 1])
        self.assertEqual(j['coupled'][79][8:11], [2, 0, 0])
        self.assertEqual(info['issues'][3], [80, 2, 0])

    def test_every_subset_around_last_part(self):
        baseline, _ = measure(chain(), replace(SINGLE, keep_head=True, resets=()))
        for mask in range(64):
            resets = tuple(50+i for i in range(6) if mask & (1 << i))
            j, info = measure(chain(), replace(SINGLE, keep_head=True, resets=resets))
            # Reset on 55 suppresses the next issue, delaying its first
            # stalled offer by one edge without missing the ready pulse.
            changed = [i for i, (a, b) in enumerate(zip(j['beats'], baseline['beats'], strict=True))
                       if a != b]
            self.assertEqual(changed, [68] if 55 in resets else [])
            self.assertEqual(wire(j), wire(baseline))
            self.assertEqual(info['delivered'][0], 55)
            self.assertEqual(info['issues'][1][0], 56 if 55 in resets else 55)

    def test_later_issue_can_be_cheaper(self):
        (_, old), (_, new) = pair(BURST)
        self.assertEqual([old['joint'], new['joint']], [270, 306])
        self.assertEqual(old['publish'], new['publish'])
        self.assertEqual([[t for t, seq, _ in r['issues'] if seq == 3] for r in (old, new)],
                         [[239], [86, 215]])
        self.assertEqual(new['stale'][-1], 214)

    def test_mixed_shapes_and_policies(self):
        source = workload()
        rng = random.Random(153)
        for bits, stage, tags, policy in product((8, 16, 32), (0, 1), (2, 3, 4),
                                                  ('eager', 'head', 'spare', 'cooldown')):
            cfg = replace(BURST, stage=stage, reader_tags=tags, recovery=policy,
                          sink_bits=bits, keep_head=True, first=rng.randint(1, 40),
                          ready='1001010', resets=tuple(sorted(rng.sample(range(5, 240), 14))))
            j = capture(*source, cfg, PROGRAM)
            self.assertEqual(len(wire(j)), 32)
            with self.assertRaises(ValueError):
                verify(j, source[2], replace(cfg, keep_head=False))

    def test_no_reset_equivalence(self):
        for width in (8, 16, 32):
            (a, _), (b, _) = pair(replace(SINGLE, sink_bits=width, resets=()))
            self.assertIs(b.pop('keep_head'), True)
            self.assertEqual(a, b)

    def test_monitor_rejects_faults_without_reset_oracle(self):
        beats = pair(SINGLE)[1][0]['beats']
        for t, bad in [(25, [-1, 0, 0, 0]), (31, [0, 130, 0, 0]),
                       (48, [3, 0, 1, 0]), (55, [0, 130, 0, 1]),
                       (55, [3, 1, 0, 1]), (176, [0, 130, 0, 0])]:
            copy = deepcopy(beats)
            copy[t] = bad
            with self.assertRaisesRegex(ValueError, f'clock {t} '):
                check_stream(copy, SINGLE.ready, 8, WORDS)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            check_stream(beats[:175], SINGLE.ready, 8, WORDS)

    def test_missing_width(self):
        source = workload()
        for cfg in (replace(SINGLE, sink_bits=None, keep_head=True),
                    replace(SINGLE, keep_head=1)):
            with self.assertRaises(ValueError):
                capture(*source, cfg, PROGRAM)
        invoke = subprocess.check_output

        def strip_width(argv, **kwargs):
            i = argv.index('--sink-bits')
            del argv[i:i+2]
            kwargs['stderr'] = subprocess.PIPE
            return invoke(argv, **kwargs)

        with patch('verify.split_k.subprocess.check_output', strip_width):
            with self.assertRaises(subprocess.CalledProcessError) as failure:
                capture(*source, replace(SINGLE, keep_head=True), PROGRAM)
        self.assertIn('--keep-head requires --sink-bits', failure.exception.stderr)
