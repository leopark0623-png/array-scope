import json
from itertools import product
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from verify import edges, pins
from verify.phase_evidence import diagnose, predict


def job(h, k, w, enable):
    return dict(a=[[1]*k for _ in range(h)], b=[[1]*w for _ in range(k)], enable=enable)


def flip(bits, t):
    return bits[:t] + str(1-int(bits[t])) + bits[t+1:]


class EvidenceTest(unittest.TestCase):
    def test_prefix_activity(self):
        # Compute activity using only cell validity and changes to positive sums.
        for h,k,w in product(range(1,5), range(1,7), range(1,5)):
            case = dict(size=4, epochs=[job(h,k,w,'01'*(h+k+w-2)+'0')])
            incoming, corner = [], []
            last = 0
            for _,control,count,grid in edges.expected(case):
                touched = any(grid[4*r][0] for r in range(h)) or any(grid[c][2] for c in range(w))
                incoming.append(str(int(control=='1' and touched)))
                total = grid[(h-1)*4+w-1][4]
                corner.append(str(int(last!=total)))
                last = total
            self.assertEqual(predict(case,'corner')[1], ''.join(corner))
            self.assertEqual(predict(case,'ingress')[1], ''.join(incoming))
            combined = ''.join(map(max,incoming,corner))
            self.assertEqual(predict(case,'either')[1], combined)
            self.assertEqual(combined.count('1'), h+k+w-2-max(0,min(h,w)-k-1))

    def test_adjacent_pairs(self):
        for h,k,w in product(range(1,4),range(1,5),range(1,4)):
            for i in range(h+k+w-2):
                for pair in ('10','01'):
                    mask = '1'*i+pair+'1'*(h+k+w-3-i)
                    case = dict(size=3,epochs=[job(1,1,1,'1'),job(h,k,w,mask)])
                    moved = dict(size=3,epochs=[case['epochs'][0],job(h,k,w,mask[:i]+pair[::-1]+mask[i+2:])])
                    t = 3+i
                    for mode in ('ingress','corner','either'):
                        bits, activity, _ = predict(case,mode)
                        observed, shifted, _ = predict(moved,mode)
                        self.assertEqual(flip(bits,t),observed)
                        self.assertEqual(diagnose(case,bits,activity,mode)['verdict'],'clean')
                        for actual, label in [(shifted,'shift'),(activity,'bit')]:
                            result = diagnose(case,observed,actual,mode)
                            self.assertEqual(result['clock'],t)
                            self.assertEqual(result['verdict'],'ambiguous' if shifted==activity else label)
                            unknown = actual[:t]+'??'+actual[t+2:]
                            self.assertEqual(diagnose(case,observed,unknown,mode)['matches'],['bit','shift'])
                            partial = unknown[:t]+actual[t]+unknown[t+1:]
                            self.assertEqual(diagnose(case,observed,partial,mode),result)

    def test_resets_and_corruption(self):
        case = dict(size=1,epochs=[job(1,1,1,''), job(1,1,1,'01'), job(1,1,1,'0')])
        bits, activity, _ = predict(case,'either')
        self.assertEqual(bits,'000100')
        for i in (3,5):
            self.assertEqual(diagnose(case,flip(bits,i),activity)['matches'],['bit'])
        self.assertEqual(diagnose(case,'001000',activity)['verdict'],'inconsistent')
        self.assertEqual(diagnose(case,'001100','001100')['matches'],[])
        self.assertEqual(diagnose(case,bits,'000000')['matches'],[])
        for bad in ('', bits+'0', '000X00','100100','010100','000110',None):
            with self.assertRaises(ValueError):
                diagnose(case,bad,activity)
            with self.assertRaises(ValueError):
                diagnose(case,bits,bad)
        with self.assertRaises(ValueError):
            diagnose(case,bits,'?00100')
        with self.assertRaises(ValueError):
            diagnose(case,bits,activity,'other')

    def test_packed_activity(self):
        case = dict(size=16, epochs=[job(16,1,16,'10'*31), job(1,1,1,'1'),
                                    job(2,3,1,''), job(1,128,16,'01'*143)])
        drive = pins.vectors(case)
        for source in (drive,drive+'0\n',drive[:-1]):
            result = subprocess.run([edges.ROOT/'build/replay','16','--activity'], input=source,
                                    capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0 if source==drive else 2)
            self.assertEqual(result.stdout,predict(case,'either')[1]+'\n' if source==drive else '')

    def test_command(self):
        examples = edges.ROOT/'examples'
        cmd = [sys.executable,'-B','-m','verify.phase_evidence','3',examples/'phase-request.txt',
               examples/'phase-observed.txt']
        for name in ('shift','bit'):
            result = subprocess.run([*cmd, examples/f'activity-{name}.txt'],cwd=edges.ROOT,
                                    capture_output=True,timeout=10)
            self.assertEqual(result.returncode,1,result.stderr)
            self.assertEqual(json.loads(result.stdout),dict(clock=9,matches=[name],verdict=name))
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'invalid'
            for bad in (b'0'*60,b'0'*61+b'\n\n',b'0'*60+b'\xff'):
                path.write_bytes(bad)
                result = subprocess.run([*cmd,path],cwd=edges.ROOT,capture_output=True,timeout=10)
                self.assertEqual(result.returncode,2)
                self.assertNotIn(b'Traceback',result.stderr)
