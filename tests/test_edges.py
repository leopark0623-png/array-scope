"""Compare the mesh probe and the external CSV path against prefix arithmetic."""
import json
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from test_model import operands, matmul
from verify.edges import ROOT, compare, drive, witness, validate

EX = ROOT/'examples'
CASE = json.loads((EX/'edges.json').read_text())


class EdgeTests(unittest.TestCase):
    def test_reset_hold_and_clipping(self):
        rng = random.Random(31987)
        for d in range(1, 9):
            epochs = []
            for i in range(16):
                h, k, w = rng.randint(1,d), rng.randint(1,16), rng.randint(1,d)
                a,b = operands(h,k,w,rng)
                steps = h+k+w-2
                # Half of these tiles are interrupted by the next reset.
                n = rng.randrange(steps) if i%2 == 0 else steps
                mask = ''.join('0'*rng.randrange(4)+'1' for _ in range(n))+'00'
                epochs.append(dict(a=a,b=b,enable=mask))
            case = dict(size=d, epochs=epochs)
            result = compare(case, drive(case))
            self.assertIsNone(result['first'])
            idx = 0
            for i, e in enumerate(epochs):
                self.assertEqual(result['frames'][idx][3], [[0]*5]*(d*d))
                idx += len(e['enable'])+1
                if i%2:
                    rows = matmul(e['a'],e['b'])
                    end = result['frames'][idx-1][3]
                    for r, row in enumerate(rows):
                        self.assertEqual([p[4] for p in end[r*d:r*d+len(row)]],row)

    def test_full_mesh_bound(self):
        e = dict(a=[[-128]*128]*16,b=[[-128]*16]*128,enable='1'*158)
        case = dict(size=16,epochs=[e])
        out = compare(case, drive(case))
        self.assertIsNone(out['first'])
        self.assertEqual(out['samples'],40704)
        self.assertTrue(all(p[4]==2097152 for p in out['frames'][-1][3]))

    def test_empty_epoch_and_reset_collision(self):
        blank = dict(a=[[1]],b=[[2]],enable='')
        case = dict(size=3,epochs=[blank,CASE['epochs'][0],blank,blank])
        result = compare(case,drive(case))
        self.assertEqual(result['mismatches'],0)

    def test_cancelled_error(self):
        result = compare(CASE,(EX/'sign.csv').read_text())
        self.assertEqual(witness(result),json.loads((EX/'sign-prefix.json').read_text()))
        self.assertEqual(result['mismatches'],3)
        self.assertEqual([j for j,f in enumerate(result['frames']) if f[4]], [2,3,4])
        self.assertEqual(result['frames'][9][4],{})
        self.assertEqual(result['first']['expected'][-1],-384)
        self.assertEqual(result['first']['observed'][-1],384)

    def test_all_signals_and_ordering(self):
        lines = drive(CASE).splitlines()
        for n, name in enumerate(['e_valid','east','s_valid','south','sum']):
            # Flip the last sample and an earlier one to check first-error ordering.
            bad = lines.copy()
            for at in [-1, 23]:
                row = bad[at].split(',')
                row[3+n] = str(int(row[3+n]) ^ 1)
                bad[at] = ','.join(row)
            result = compare(CASE,'\n'.join(bad))
            self.assertEqual(result['mismatches'],2)
            self.assertEqual(result['first']['fields'],[name])
            self.assertEqual((result['first']['clock'],result['first']['row'],
                              result['first']['col']),(2,1,1))
            self.assertEqual(len(witness(result)['case']['epochs']),1)

    def test_reject_bad_csv_even_after_mismatch(self):
        lines = (EX/'sign.csv').read_text().splitlines()
        for bad in [lines[1:],lines[:-1],lines+lines[-1:],lines[:-1]+lines[-2:-1],
                    lines[:-1]+['13,2,2,1,128,0,0,1'],lines[:-1]+['13,2,2,0,0,0,0,X'],
                    lines[:-1]+['13,2,2,0,0,0,0,2147483648']]:
            with self.assertRaises(ValueError):
                compare(CASE,'\n'.join(bad))

    def test_reject_bad_stimulus(self):
        one = dict(a=[[1]],b=[[1]],enable='1')
        for e in [dict(one, enable='11'),dict(one,enable='0X'),dict(one,a=[[True]]),
                  dict(one,b=[[128]]),dict(one,enable='0'*200000),dict(one,b=[]),
                  dict(one,a=[[1,2]]),dict(one,extra=0)]:
            with self.assertRaises(ValueError):
                validate(dict(size=1,epochs=[e]))
        for source in ['0', '1 1 1 1 1 -128 127 2 1 1', '1 1 1 1 1 128 0 0',
                       '1 1 1 1 1 0 0 1 0 x']:
            self.assertEqual(subprocess.run([ROOT/'build'/'probe'],input=source,
                                           text=True,capture_output=True).returncode,2)

    def test_cli(self):
        with TemporaryDirectory() as tmp:
            prefix = Path(tmp)/'fail.json'
            page = Path(tmp)/'trace.html'
            clean = Path(tmp)/'clean.csv'
            def cli(*args):
                return subprocess.run([sys.executable,'-B',ROOT/'verify'/'edges.py',
                                       EX/'edges.json',*args],capture_output=True).returncode
            self.assertEqual(cli('--capture', clean),0)
            self.assertEqual(cli('--compare', clean),0)
            self.assertEqual(cli('--capture', clean),2)
            self.assertEqual(cli('--compare',EX/'sign.csv','--witness',prefix,'--html',page),1)
            self.assertEqual(prefix.read_bytes(),(EX/'sign-prefix.json').read_bytes())
            self.assertNotIn('src="examples/',page.read_text())
            self.assertIn('"mismatches":3',page.read_text())
