"""Check compact accumulation independently across depths and stream controls."""
import json
import random
import subprocess
import unittest

from examples.accumulator import BUILD, activity, run_pair, workload
from verify import edges


class ResidueTests(unittest.TestCase):
    def compare(self,case):
        compact = edges.drive(case,BUILD/'probe22')
        self.assertEqual(compact,edges.drive(case))
        audit = edges.compare(case,compact)
        self.assertIsNone(audit['first'])
        return audit

    def test_every_depth_and_extreme(self):
        rng = random.Random(12288)
        epochs = []
        for k in range(1,129):
            a = [[-128]*k,[rng.randrange(-128,128) for _ in range(k)]]
            b = [[-128,127] for _ in range(k)]
            epochs.append(dict(a=a,b=b,enable='10'*(k+2)))
        report = self.compare(dict(size=2,epochs=epochs))
        self.assertEqual(report['frames'][-1][3][0][4],2097152)
        self.assertEqual(report['frames'][-1][3][1][4],-2080768)

    def test_reset_clipping_and_interrupted_tile(self):
        a,b = workload('Maximum',16)
        case = dict(size=16,epochs=[
            dict(a=a,b=b,enable='1'*128+'00'),
            dict(a=[[1]],b=[[1]],enable=''),
            dict(a=[[-128]*128],b=[[127]]*128,enable='01'*128),
            dict(a=[[-128]*128],b=[[-128]]*128,enable='1'*128)])
        report = self.compare(case)
        self.assertEqual(report['frames'][-1][3][1:],[[0]*5]*255)

    def test_stream_reset_and_partial_prefetch(self):
        a,b = workload('Maximum',4)
        for t in (107,220):
            result = run_pair(a,b,3,['--reset-at',str(t)])
            self.assertEqual(result['stats']['resets'],1)
        result = run_pair(a,b,3,['--stage','32','--order','snake'])
        self.assertGreater(result['stats']['resumed'],0)
        with self.assertRaisesRegex(ValueError,'one uninterrupted'):
            activity(result)

    def test_cancellation_collision_and_sign(self):
        # Same low 21 bits with the same K and the same A vector.
        a = [[-128]*128]
        b = [[-128,127]]*64 + [[0,64]] + [[0,0]]*63
        out = run_pair(a,b,2)['c'][0]
        self.assertEqual(out,[1048576,-1048576])
        self.assertEqual(out[0]%(1<<21),out[1]%(1<<21))
        row,track = activity(run_pair(*workload('Cross zero',1),1))
        self.assertEqual(track[-1][6],0)
        self.assertEqual(row['flips'],[3136,1984,1856])
        # A held sample preserves both data and transition counts.
        holds = [t for t,r in enumerate(track) if r[1]]
        self.assertTrue(holds)
        for t in holds:
            self.assertEqual(track[t][2:],track[t-1][2:])

    def test_bad_depth_and_operands(self):
        for exe in ('probe22','arrayscope22'):
            for depth,x in [(129,0),(0,0),(1,-129),(1,128)]:
                prefix = '1 1 ' if exe=='probe22' else ''
                body = f'1 {depth} 1 ' + f'{x} 1 '*depth
                suffix = '1 1' if exe=='probe22' else ''
                r = subprocess.run([BUILD/exe],input=prefix+body+suffix,
                                   text=True,capture_output=True,timeout=10)
                self.assertEqual(r.returncode,2)

    def test_unchanged_serial_interface(self):
        raw = '1 128 1 '+'-128 '*256
        def run(exe):
            return subprocess.check_output([BUILD/exe],input=raw,text=True,timeout=10)
        output = run('arrayscope22')
        self.assertEqual(output,run('arrayscope'))
        self.assertEqual(json.loads(output)['c'],[[2097152]])
