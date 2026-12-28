from dataclasses import replace
import os
from pathlib import Path
import shlex
import subprocess
from tempfile import TemporaryDirectory
import unittest

from examples.mutations import replace_once
from examples.port_capture import CASES, ROOT, run
from verify.port_capture import Job, audit, capture, replay


class PortCaptureTests(unittest.TestCase):
    def test_matrix(self):
        for width in range(1, 17):
            for stage in (0, 8, 9, 16, 32):
                for read, write in [('1', '1'), ('101', '001'), ('10000', '1000')]:
                    job = Job(width, stage, read, write)
                    with self.subTest(job=job):
                        self.assertEqual(len(audit(job, run(job))), 184)

    def test_interrupt_every_phase(self):
        base = CASES[4]
        for t in range(457):
            job = replace(base, reset=t)
            with self.subTest(reset=t):
                audit(job, run(job))

    def test_different_clocks(self):
        runs = [run(job) for job in CASES]
        self.assertEqual([r['stats']['cycles'] for r in runs], [381,399,381,234,457,573])
        self.assertEqual([r['stats']['prefetched'] for r in runs[:3]], [88,8,98])
        records = [audit(j, r) for j, r in zip(CASES, runs)]
        self.assertEqual(records[0], records[2])  # Different payload beats, same mesh timing.
        self.assertNotEqual(records[0], records[1])
        with self.assertRaisesRegex(ValueError, 'gap'):
            replay(CASES[1], records[0])
        self.assertEqual(len(records[-1]), 234)
        long_gap = Job(1, 0, '1', '00001')
        self.assertEqual(len(audit(long_gap, run(long_gap))), 184)

    def test_record_errors(self):
        job = Job()
        data = capture(run(job))
        for end in range(len(data)):
            with self.assertRaises(ValueError):
                replay(job, data[:end])
        for pos, detail in [(0,'gap'), (2,'tag'), (3,'length'), (4,'mesh byte'), (-1,'tag')]:
            bad = bytearray(data)
            bad[pos] ^= 1
            with self.assertRaisesRegex(ValueError, detail):
                replay(job, bad)
        with self.assertRaisesRegex(ValueError, 'end'):
            replay(job, data+b'x')
        for kw in [dict(read='00'), dict(write='21'), dict(width=0), dict(stage=-1)]:
            with self.assertRaises(ValueError):
                Job(**kw)

    def test_clipped_or_repeated_sample(self):
        job = Job(reset=16)
        trace = run(job)
        data = audit(job, trace)
        self.assertEqual(data[3], 10)
        trace['inspection'].pop(2)
        with self.assertRaisesRegex(ValueError, 'clock 8'):
            capture(trace)
        trace = run(job)
        trace['inspection'][2]['cells'][0][4] += 2
        self.assertEqual(capture(trace), data)
        with self.assertRaisesRegex(ValueError, 'clock 8: mesh'):
            audit(job, trace)
        trace = run(job)
        trace['trace'][4]['cycle'] -= 1
        with self.assertRaisesRegex(ValueError, 'clock 4'):
            capture(trace)

    def test_held_write_mutant(self):
        # Two refusals flip the same bit twice. Acceptance sees corrected data.
        src = ROOT/'src'
        anchor = '            if (loaded) input = Beat{};'
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            modified = replace_once((src/'stream.hpp').read_text(), anchor,
                                    anchor+'\n            if (!fire && id==0 && sent==0) port.bytes.at(0) ^= 1;')
            (base/'stream.hpp').write_text(modified)
            (base/'main.cpp').write_text((src/'main.cpp').read_text())
            exe = base/'mutant'
            subprocess.run([*shlex.split(os.environ.get('CXX', 'c++')), '-std=c++17',
                            '-I', str(src), str(base/'main.cpp'), '-o', str(exe)], check=True)
            clean, bad = run(Job()), run(Job(), exe)
        self.assertEqual(clean['c'], bad['c'])
        self.assertEqual(capture(clean), capture(bad))
        self.assertEqual([x['data'] for x in clean['trace'] if x['ready']],
                         [x['data'] for x in bad['trace'] if x['ready']])
        with self.assertRaisesRegex(ValueError, 'clock 19: port'):
            audit(Job(), bad)
