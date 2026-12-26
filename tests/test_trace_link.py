"""Check trace serialization at commit, reset and handoff boundaries."""
from copy import deepcopy
from dataclasses import replace
from itertools import product
import random
import subprocess
import unittest
from unittest.mock import patch

from examples.coupled import workload
from examples.trace_budget import PROGRAM, Capture, chain, measure
from verify.coupled import measure as capture, verify
from verify.split_k import run
from verify.trace_budget import calendar
from verify.trace_link import reassemble


class TraceLink(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = workload()

    def test_full_width_identity(self):
        for slots, stage, ids, policy in product((1, 2), (0, 1), (2, 3, 4),
                                                  ('eager', 'head', 'spare', 'cooldown')):
            cfg = Capture(slots, stage, 19, 63, '10001', (31, 32, 68), ids, policy)
            base = capture(*self.source, cfg, PROGRAM)
            explicit = capture(*self.source, replace(cfg, sink_bits=32), PROGRAM)
            explicit.pop('beats')
            explicit.pop('sink_bits')
            self.assertEqual(base, explicit)

    def test_partial_cancel_and_last_edge(self):
        cfg = Capture(1, 0, 12, 64, '00000001', sink_bits=8)
        for edge, lost in [(31, 0), (39, 1), (47, 2), (55, 3), (56, 0)]:
            case = replace(cfg, resets=(edge,))
            job, info = measure(chain(), case)
            beats = job['beats']
            self.assertEqual(beats[edge], [-1, 0, 0, 0])
            self.assertEqual(sum(b[3] for b in beats), 16 + lost)
            self.assertEqual(job['coupled'][edge][8], int(edge == 56))
            self.assertEqual(next(b[0] for b in beats[edge+1:] if b[3]), 0)
            if edge == 55:
                self.assertEqual([b[1] for b in beats if b[3]][:7], [130, 0, 16, 130, 0, 16, 1])
                self.assertEqual(info['delivered'][0], 151)
                self.assertEqual(info['appended'][1], 151)
                self.assertEqual(beats[48:55], [[3, 1, 1, 0]] * 7)

    def test_byte_order_and_credit(self):
        for width in (8, 16, 32):
            cfg = Capture(1, 0, 12, 64, '00000001', sink_bits=width)
            job, info = measure(chain(), cfg)
            values = [b[1] for b in job['beats'] if b[3]]
            size = width // 8
            raw = b''.join(x.to_bytes(size, 'little') for x in values)
            self.assertEqual(raw.hex(), '82001001'*3+'82001081')
            self.assertEqual(info['holds'], {8: 49, 16: 10, 32: 2}[width])
            self.assertEqual(info['delivered'][1], info['appended'][2])

    def test_one_edge_reversal(self):
        for edge, joint in [(86, [132, 133]), (87, [154, 133]), (88, [155, 158])]:
            summaries = [measure(chain(), Capture(1, 0, 12, 64, '1', (edge,), sink_bits=w))[1]
                         for w in (32, 8)]
            self.assertEqual([s['joint'] for s in summaries], joint)
            self.assertEqual([s['publish'] for s in summaries], [132, 133])
            if edge == 87:
                self.assertEqual([[t for t, i, _ in s['issues'] if i == 3]
                                  for s in summaries], [[86, 88], [88]])

    def test_mixed_shapes_and_repeated_resets(self):
        rng = random.Random(152)
        for width, stage, ids, guard in product((8, 16), (0, 1), (2, 3, 4),
                                                ('eager', 'head', 'spare', 'cooldown')):
            edges = tuple(sorted(set(rng.sample(range(10, 240), 8)) | {36, 37}))
            mask = ''.join(rng.choice('01') for _ in range(12)) + '1'
            cfg = Capture(rng.randint(1, 4), stage, rng.randint(1, 40), rng.randint(1, 92),
                          mask, edges, ids, guard, sink_bits=width)
            j = capture(*self.source, cfg, PROGRAM)
            self.assertEqual(sum(b[2] and b[3] for b in j['beats']), 8)

    def test_slowest_ready(self):
        cfg = Capture(1, 1, 256, 256, '0'*31+'1', (300, 301), sink_bits=8)
        j = capture(*workload([(1, 1, 1, 1)]), cfg, PROGRAM)
        self.assertEqual([i for i, b in enumerate(j['beats']) if b[3]], [287, 575, 607, 639, 671])

    def test_detect_wrong_or_missing_beats(self):
        cfg = Capture(1, 0, 12, 64, '00000001', sink_bits=8)
        job, _ = measure(chain(), cfg)
        words = [0x01100082]*3 + [0x81100082]
        for t in (0, 31, 40, 55, 175):
            for i in range(4):
                bad = deepcopy(job)
                bad['beats'][t][i] ^= 1
                with self.assertRaisesRegex(ValueError, f'clock {t} '):
                    reassemble(bad, cfg, words)
        job['coupled'][31][8] = 1
        with self.assertRaisesRegex(ValueError, 'early or late'):
            reassemble(job, cfg, words)
        j = capture(*self.source, cfg, PROGRAM)
        j['beats'].pop()
        with self.assertRaisesRegex(ValueError, 'beat count'):
            verify(j, self.source[2], cfg)

    def test_invalid_width(self):
        args, opts, _ = self.source
        cfg = Capture(1, 0, 1)
        for w in (0, 7, 24, 64, -8, True, 8.0):
            with self.assertRaises(ValueError):
                calendar([0], replace(cfg, sink_bits=w))
            with self.assertRaises(ValueError):
                capture(*self.source, replace(cfg, sink_bits=w), PROGRAM)
        # Bypass the Python argument check to exercise the native parser.
        invoke = subprocess.check_output
        def corrupt(argv, **kwargs):
            argv[argv.index('--sink-bits')+1] = str(w)
            return invoke(argv, **kwargs)
        for w in (0, 7, 24, 64, -8, '16x'):
            with patch('verify.split_k.subprocess.check_output', corrupt):
                with self.assertRaises(subprocess.CalledProcessError):
                    run(*args, **opts, observe='data', capture=cfg.prefix(), binary=PROGRAM,
                        sink_bits=8, capture_errors=True)
