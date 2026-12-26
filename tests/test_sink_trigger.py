"""Independent frame checks and predictions under repeated reset."""
from dataclasses import replace
from itertools import product
import subprocess
import unittest

from examples.sink_trigger import BINARY, TINY, batch, reference, trigger, workload
from verify.coupled import measure
from verify.sink_probes import sample


class Frames(unittest.TestCase):
    def check(self, rows, depth):
        actual = trigger(rows, depth)
        self.assertEqual(actual, batch(rows, depth))
        return actual

    def test_one_wire_at_a_time(self):
        # Hold the same byte, change only the wire being checked.
        for bit in range(13):
            held = 0xA84
            rows = [[t, 0, held, held ^ ((1 << bit) if t == 7 else 0)]
                    for t in range(10)]
            report = self.check(rows, 4)
            self.assertEqual((report['first'], report['parity']), (7,7))
            self.assertIsNone(report['anchor'])

    def test_late_parity_and_frozen_anchor(self):
        rows = [[t, int(t in (0, 1, 12)), 0xA84, 0xA84] for t in range(16)]
        rows[11][3] = 0xA21
        rows[13][3] ^= 1
        for depth in (1, 4, 10, 11, 12, 64):
            report = self.check(rows, depth)
            self.assertEqual(report['anchor'], rows[1])
            self.assertEqual((report['first'], report['parity']), (11,13))

    def test_reset_on_first_edge(self):
        rows = [[0, 1, 0, 0x800]]
        self.assertEqual(self.check(rows, 1)['anchor'], rows[0])
        self.check([[0, 1, 0, 0]], 1)

    def test_long_wrap(self):
        rows = [[t, int(t == 3), 0, 0] for t in range(100000)]
        rows[-1][3] = 8191
        self.check(rows, 64)

    def test_reject_even_after_trigger(self):
        head = '2 4\n0 1 0 1\n'
        for frame in ['', '0 1\n', '100001 1\n', '1 0\n0 0 0 0\n',
                      '1 65\n0 0 0 0\n', head, head+'1 0 0 0\n2 0 0 0\n',
                      *(head+tail+'\n' for tail in (
                          '0 0 0 0', '2 1 0 0', '1 2 0 0', '1 0 0 -1',
                          '1 0 8192 0', '1 0 0 8192', '1 0 0', '1 0 0 0 0',
                          '1 0 0 0\x00x', '1 0 0 0'+' '*121, '1+0 0 0'))]:
            result = subprocess.run([BINARY], input=frame, text=True, capture_output=True)
            self.assertEqual((result.returncode, result.stdout), (2, ''), frame)


class Predictions(unittest.TestCase):
    def test_consecutive_resets(self):
        source = workload()
        for resets in [(12,13), (13,14,15), (12,24,25), (0,1,90)]:
            for mode in ('drop','head','all'):
                cfg = replace(TINY, words=8, sink_bits=8, ready='1011', resets=resets,
                              keep_head=mode!='drop', keep_slots=mode=='all')
                self.assertEqual(list(reference(*source[:2], cfg)), measure(*source, cfg)['beats'])

    def test_shared_port_stress(self):
        source = workload()
        for arb, stage, tags, words, mode in product(
                ('rr','fixed'), (0,1), (2,3,4), (1,2), ('drop','head','all')):
            cfg = replace(TINY, words=words, stage=stage, reader_tags=tags, sink_bits=8,
                          ready='000101', resets=(14,15,41,68,69), first=11, retry=3,
                          service=('001','10000'), peer=(arb, *TINY.peer[1:]),
                          keep_head=mode!='drop', keep_slots=mode=='all')
            with self.subTest(cfg=cfg):
                expected = list(reference(*source[:2], cfg))
                actual = measure(*source, cfg)['beats']
                self.assertEqual(expected, actual)
                rows = [[t, int(t in cfg.resets), sample(a), sample(b)]
                        for t, (a,b) in enumerate(zip(expected, actual, strict=True))]
                self.assertEqual(trigger(rows, 1)['first'], -1)

    def test_held_byte_order_and_width(self):
        source = workload()
        cfg = replace(TINY, words=8, sink_bits=8, keep_head=True, ready='1011', resets=(13,))
        self.assertEqual(list(reference(*source[:2], cfg))[11:16],
                         [[0,33,0,1],[1,0,0,1],[2,132,0,0],[2,132,0,1],[3,0,1,1]])
        with self.assertRaisesRegex(ValueError, 'byte sink'):
            list(reference(*source[:2], replace(cfg, sink_bits=16)))
