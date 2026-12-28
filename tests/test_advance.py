"""Check self-test stimulus, timing fault, observability and CLI boundaries."""
from collections import Counter
from itertools import combinations
import json
import random
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples import advance as demo
from verify import edges
from verify.advance import check


class AdvanceTests(unittest.TestCase):
    def test_square_family(self):
        rng = random.Random(2193)
        for n in range(1,17):
            ones = '1'*(3*n-2)
            bits = list(ones+'0'*8)
            rng.shuffle(bits)
            schedules = [ones,'0'+ones+'00','01'*len(ones),''.join(bits),
                         ones+'0'*(256-len(ones))]
            traces,_ = demo.capture(n,True,schedules)
            demo.replay(n,True,schedules,traces)
            for control,trace in zip(schedules,traces):
                self.assertEqual(check(n,control,trace)['recovered'],control)

    def test_all_tap_subsets(self):
        # Extract transitions directly from the C++ sums without assuming
        # which PE is active. Test all 65,536 fixed XOR masks per stimulus.
        for calibrated in (False,True):
            a,b = demo.operands(4,calibrated)
            case = dict(size=4,epochs=[dict(a=a,b=b,enable='1'*10)])
            rows = edges.drive(case).splitlines()[1:]
            changes = []
            for i in range(16):
                sums = [int(line.split(',')[-1]) for line in rows[i::16]]
                changes.append(sum(((u-v)%2)<<t for t,(u,v) in enumerate(zip(sums,sums[1:]))))
            answers = Counter()
            for k in range(17):
                for indices in combinations(range(16),k):
                    syndrome = 0
                    for i in indices:
                        syndrome ^= changes[i]
                    if syndrome==1023:
                        answers[k] += 1
            if calibrated:
                self.assertEqual(min(answers),3)
            else:
                self.assertFalse(answers)

    def test_timing_collision(self):
        expected = demo.DEMO
        for calibrated in (False,True):
            ok,matrix = demo.capture(4,calibrated,[expected])
            bad,after = demo.capture(4,calibrated,[expected],3)
            self.assertEqual(matrix,after)
            self.assertEqual(ok==bad,not calibrated)
            if calibrated:
                report = check(4,expected,bad[0])
                self.assertEqual(report['clocks'],[4,5])
                self.assertEqual(report['status'],'shifted')
            a,b = demo.operands(4,calibrated)
            case = dict(size=4,epochs=[dict(a=a,b=b,enable=expected)])
            other = dict(size=4,epochs=[dict(a=a,b=b,enable='11101111111000')])
            delta = edges.compare(case,edges.drive(other))
            self.assertEqual([i for i,f in enumerate(delta['frames']) if f[4]], [4])

    def test_every_adjacent_shift(self):
        for n in (1,2,4,16):
            for i in range(3*n-2):
                control = '1'*(i+1)+'0'+'1'*(3*n-3-i)
                signature = demo.capture(n,True,[control],i)[0][0]
                self.assertEqual(check(n,control,signature)['clocks'],[i+1,i+2])

    def test_inconsistent_or_corrupt(self):
        self.assertEqual(check(1,'10','000')['status'],'inconsistent')
        # A single flipped sample can impersonate a delayed advance.
        self.assertEqual(check(1,'10','001')['recovered'],'01')
        self.assertEqual(check(1,'10','011')['status'],'match')
        for args in [(0,'1','01'),(True,'1','01'),(17,'1','01'),(1,'11','011'),
                     (1,'1X','011'),(1,'1','0Z'),(1,'1','11'),(1,'1','0'),
                     (1,'1','010'),(1,'1'+'0'*256,'0'*258)]:
            with self.assertRaises(ValueError):
                check(*args)
        for data in ['1 0 0\n01','2 1 -1\n1','4 1 -1\n1111111111X','17 1 -1\n1','1 1 -1\n']:
            p = subprocess.run([edges.ROOT/'build'/'advance'],input=data,text=True,capture_output=True)
            self.assertEqual(p.returncode,2)

    def test_cli(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'timing.bits'
            for data,code in [('011\r\n',0),('001\n',1),('01X',2),('01'*1000,2)]:
                path.write_bytes(data.encode())
                p = subprocess.run([sys.executable,'-B','-m','verify.advance','1','10',path],
                                   cwd=edges.ROOT,capture_output=True)
                self.assertEqual(p.returncode,code)
                if code==1:
                    self.assertEqual(json.loads(p.stdout)['first'],1)


if __name__=='__main__':
    unittest.main()
