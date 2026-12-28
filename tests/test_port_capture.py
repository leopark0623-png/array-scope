import json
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
                        self.assertEqual(len(audit(job, run(job, watch=True))), 184)

    def test_interrupt_every_phase(self):
        base = CASES[4]
        for t in range(457):
            job = replace(base, reset=t)
            with self.subTest(reset=t):
                checked = run(job, watch=True)
                self.assertIn('store_watch', checked)
                audit(job, checked)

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
        # Two refusals restore the bit mask before acceptance. Limit the
        # mutation to the original generation so a retry can be clean.
        for mask in (1, 15):
            with self.subTest(mask=mask):
                self.check_mutant(mask)

    def check_mutant(self, mask):
        src = ROOT/'src'
        anchor = '            if (loaded) input = Beat{};'
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            fault = f'if (!fire && generation==0 && id==0 && sent==0) port.bytes.at(0) ^= {mask};'
            modified = replace_once((src/'stream.hpp').read_text(), anchor, anchor+'\n            '+fault)
            (base/'stream.hpp').write_text(modified)
            (base/'main.cpp').write_text((src/'main.cpp').read_text())
            exe = base/'mutant'
            subprocess.run([*shlex.split(os.environ.get('CXX', 'c++')), '-std=c++17',
                            '-I', str(src), str(base/'main.cpp'), '-o', str(exe)], check=True)
            clean, bad = run(Job()), run(Job(), exe, watch=True)
            live = run(Job(), exe, trace=False, watch=True)
            self.assertEqual(live['trace'], [])
            self.assertEqual(live['store_watch'], bad['store_watch'])
            self.assertEqual(live['store_watch']['first'],
                             dict(clock=19, field='data', lane=0, expected=4, actual=4 ^ mask))
            compact = run(Job(), exe, watch=2, trace=False)
            error = compact['store_watch']['first']
            if mask == 1:
                self.assertEqual((error['clock'], error['field']), (19, 'signature'))
                self.assertEqual(error['expected'] ^ error['actual'], 1)
            else:
                self.assertIsNone(error)
            early = run(Job(reset=19), exe, trace=False, watch=True)
            self.assertEqual(early['store_watch']['cancelled'], 1)
            self.assertIsNone(early['store_watch']['first'])
            later = run(Job(reset=20), exe, trace=False, watch=True)
            self.assertEqual(later['store_watch']['first'], live['store_watch']['first'])
        self.assertEqual(clean['c'], bad['c'])
        self.assertEqual(capture(clean), capture(bad))
        self.assertEqual([x['data'] for x in clean['trace'] if x['ready']],
                         [x['data'] for x in bad['trace'] if x['ready']])
        with self.assertRaisesRegex(ValueError, 'clock 19: port'):
            audit(Job(), bad)

    def test_live_without_trace(self):
        for job in (*CASES, Job(reset=19), Job(reset=20), Job(1, 0, '1', '00001')):
            with self.subTest(job=job):
                full = run(job, watch=True)
                audit(job, full)
                live = run(job, watch=True, trace=False)
                self.assertEqual(live['trace'], [])
                self.assertNotIn('inspection', live)
                self.assertEqual(live['store_watch'], full['store_watch'])
                if job.reset in (19, 20):
                    self.assertEqual(live['store_watch']['cancelled'], 1)
                compact = run(job, watch=2)
                audit(job, compact)
                self.assertEqual(compact['store_watch']['mode'], 2)
                del live['store_watch']
                self.assertEqual(live, run(job, trace=False))

    def test_live_limits(self):
        exe = ROOT/'build'/'arrayscope'
        for args in (['--watch-store','1'], ['--resume','1','--watch-store','3']):
            result = subprocess.run([exe,*args], input='1 1 1 3 7', text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('--watch-store', result.stderr)
        # The regular JSON log has a 100,000-edge limit. The monitor does not.
        payload = '128 1 128 ' + '1 '*256
        args = [exe,'--resume','1','--watch-store','1','--bandwidth','1',
                '--size','16','--write-ready','01']
        result = subprocess.run(args, input=payload, text=True, capture_output=True, check=True)
        live = json.loads(result.stdout)
        self.assertEqual(live["stats"]["cycles"], 134144)
        self.assertEqual(live["store_watch"]["comparisons"], 65472)
        self.assertEqual(live['c'], [[1]*128 for _ in range(128)])
        self.assertEqual(live['trace'], [])
        self.assertEqual(live['store_watch']['peak_beat_bytes'], 1)
        self.assertEqual(live['store_watch']['first'], None)
        clipped = subprocess.run([*args, '--trace', '1'], input=payload, text=True, capture_output=True)
        self.assertNotEqual(clipped.returncode, 0)
        self.assertIn('stream trace limit exceeded', clipped.stderr)
