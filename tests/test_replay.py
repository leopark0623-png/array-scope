"""Run both packed decoders and the matrix driver against synthetic streams."""
import json
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from verify import edges, pins, replay

ROOT = edges.ROOT
RESET = '1 0 2 2 0 0 0 0'
HOLD = '0 0 2 2 0 0 0 0'
START = '0 1 2 2 1 1 80 7f'
LAST = '0 1 2 2 2 2 8000 7f00'
DRAIN = '0 1 2 2 0 0 0 0'


def source(*rows):
    return str(len(rows))+'\n'+'\n'.join(rows)+'\n'


class ReplayTests(unittest.TestCase):
    def check_case(self, case):
        p = case['size']
        raw = pins.vectors(case)
        actual = replay.drive(p,raw)
        self.assertEqual(actual,edges.drive(case))
        reconstructed = replay.decode(p,raw)
        self.assertEqual(raw,pins.vectors(reconstructed))
        self.assertIsNone(edges.compare(reconstructed,actual)['first'])
        return actual

    def reject(self, raw, p=2):
        with self.assertRaises(ValueError):
            replay.decode(p,raw)
        proc = subprocess.run([ROOT/'build/replay',str(p)],input=raw.encode(),
                              capture_output=True,timeout=10)
        self.assertEqual((proc.returncode,proc.stdout),(2,b''))
        self.assertTrue(proc.stderr)

    def test_signed_bus_and_deepest_pipeline(self):
        epoch = dict(a=[[-128]*128]*16,b=[[-128]*16]*128,enable='0'+'1'*158+'00')
        csv = self.check_case(dict(size=16,epochs=[epoch]))
        self.assertTrue(csv.endswith('161,15,15,1,-128,1,-128,2097152\n'))

    def test_every_signed_pair(self):
        # Two batches of 256 resets. Check every product by differencing
        # successive sums instead of using either implementation's tags.
        for start in (-128,0):
            epochs = [dict(a=[[a]*128],b=[[b] for b in range(b0,b0+128)],enable='1'*128)
                      for a in range(start,start+128) for b0 in (-128,0)]
            rows = iter(replay.drive(1,pins.vectors(dict(size=1,epochs=epochs))).splitlines()[1:])
            for epoch in epochs:
                total = 0
                self.assertTrue(next(rows).endswith(',0,0,0,0,0'))
                for a,(b,) in zip(epoch['a'][0],epoch['b']):
                    _,_,_,ev,x,sv,y,new = map(int,next(rows).split(','))
                    self.assertEqual((ev,x,sv,y,new-total),(1,a,1,b,a*b))
                    total = new
            self.assertIsNone(next(rows,None))

    def test_early_reset_and_shape_changes(self):
        rng = random.Random(3918)
        for p in (1,2,3,5,11,16):
            epochs = []
            for length in (0,0,1,2,3,4,5,8,12,17,23,37):
                h,w,k = rng.randint(1,p),rng.randint(1,p),rng.randint(1,18)
                def matrix(rows,cols):
                    return [[rng.randint(-128,127) for _ in range(cols)] for _ in range(rows)]
                enable = ''.join(rng.choice(('1','01','001')) for _ in range(min(h+k+w-2,length)))
                epochs.append(dict(a=matrix(h,k),b=matrix(k,w),enable=enable))
            self.check_case(dict(size=p,epochs=epochs))

    def test_depth_and_empty_drain(self):
        raw = source(RESET,HOLD,START,HOLD,LAST,DRAIN,HOLD)
        case = replay.decode(2,raw)
        self.assertEqual(len(case['epochs'][0]['b']),1)
        self.assertEqual(pins.vectors(case),raw)
        self.assertTrue(self.check_case(case).endswith('6,1,1,1,-128,1,127,-16256\n'))
        for rows in [(START,),(RESET,DRAIN),(RESET,START,LAST,START),
                     (RESET,START,LAST,DRAIN,DRAIN),(RESET,START,DRAIN),
                     (RESET,START,'0 1 2 2 3 2 8000 7f00'),
                     (RESET,'0 1 2 2 1 1 100 2'),(RESET,'0 0 2 1 0 0 0 0'),
                     (RESET,'1 1 2 2 1 1 1 1'),(RESET,'0 0 2 2 0 0 0 1'),
                     (RESET,'0 1 2 2 5 1 80 7f'),(RESET,'0 1 2 2 1 1 80 10000')]:
            self.reject(source(*rows))

    def test_canonical_and_all_or_nothing(self):
        good = source(RESET,START,LAST,DRAIN)
        for raw in [good[:-1], good+'\n',good+'junk',good.replace('\n','\r\n'),
                    '0'+good,good.replace('4\n','3\n'),good.replace(' ','  '),
                    good.replace('7f00','X'),good.replace('7f00','0'*200),
                    good.replace('7f00','7F00'),good.replace('7f00','07f00'),
                    good.replace('7f00','-1'),good.replace('7f00','7f00\0'),
                    good.replace('7f00','0x7f00'),'0\n','',source(*([RESET]*257))]:
            self.reject(raw)
        for p in (0,17):
            self.reject(good,p)
        self.reject(source(RESET,*([HOLD]*781)),16)
        self.reject(source('1 0 1 1 0 0 0 0',*(['0 1 1 1 1 1 a c']*129)),1)

    def test_saved_discrepancy_and_cli(self):
        with TemporaryDirectory() as tmp:
            prefix = Path(tmp)/'prefix.txt'
            page = Path(tmp)/'capture.html'
            csv = ROOT/'examples/cancel.csv'
            def run(*args):
                return subprocess.run([sys.executable,'-B','-m','verify.replay','1',
                                       'examples/cancel.txt',*args],cwd=ROOT,text=True,
                                      capture_output=True,timeout=20)
            self.assertEqual(run().returncode,0)
            proc = run('--compare',csv,'--prefix',prefix,'--html',page)
            self.assertEqual(proc.returncode,1,proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(result['mismatches'],2)
            self.assertEqual(result['first']['clock'],7)
            self.assertEqual(result['first']['fields'],['east','sum'])
            self.assertNotIn('<script src=',page.read_text())
            data = prefix.read_bytes()
            self.assertEqual(data.splitlines()[0],b'8')
            self.assertTrue(replay.drive(1,data.decode()).endswith('7,0,0,1,-7,1,1,-7\n'))
            self.assertEqual(run('--compare',csv,'--prefix',prefix).returncode,2)
            self.assertEqual(data,prefix.read_bytes())
            broken = Path(tmp)/'broken.csv'
            broken.write_text(csv.read_text()+'invalid\n')
            fresh = Path(tmp)/'unwritten'
            self.assertEqual(run('--compare',broken,'--html',fresh).returncode,2)
            self.assertFalse(fresh.exists())
