import json
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from verify import pins, replay
from verify.edges import ROOT
from verify.sum_moments import compare, explain

HERE = ROOT/'examples'


def capture(case):
    return subprocess.check_output([ROOT/'build/replay',str(case['size']),'--moments'],
                                   input=pins.vectors(case),text=True,timeout=10)


class Moments(unittest.TestCase):
    def test_extremes(self):
        for y in (-128,127):
            tile = dict(a=[[-128]*128]*16,b=[[y]*16]*128,enable='1'*158+'0')
            case = dict(size=16,epochs=[tile])
            actual = capture(case)
            cell = -128*y*128
            self.assertTrue(actual.endswith(f'{256*cell} {32640*cell}\n'*2))
            self.assertIsNone(compare(case,actual)['first'])

    def test_partial_waves(self):
        rng = Random(724)
        for p in range(1,17):
            case = dict(size=p,epochs=[])
            for _ in range(9):
                h,w,k = rng.randint(1,p),rng.randint(1,p),rng.randint(1,12)
                matrix = lambda r,c:[[rng.randrange(-128,128) for _ in range(c)] for _ in range(r)]
                mask = ''.join(rng.choice(['1','01','001']) for _ in range(rng.randrange(h+w+k-1)))
                case['epochs'].append(dict(a=matrix(h,k),b=matrix(k,w),enable=mask))
            self.assertIsNone(compare(replay.decode(p,pins.vectors(case)),capture(case))['first'])

    def test_stride_persistence_and_reset(self):
        tile = dict(a=[[2],[-3]],b=[[5]],enable='1100')
        clear = dict(tile,enable='')
        case = dict(size=5,epochs=[tile,clear,clear])
        self.assertEqual(capture(case),'0 0\n10 0\n'+'-5 -75\n'*3+'0 0\n'*2)
        text = '0 0\n'+'10 0\n'*4+'0 0\n'*2
        result = compare(case,text.replace('\n','\r\n'))
        f = result['first']
        self.assertEqual((result['mismatches'],f['clock'],f['row'],f['col'],f['term']),
                         (3,2,1,0,0))
        for t in [0,3,5]:
            rows = capture(case).splitlines()
            rows[t] = '10 0'
            issue = compare(case,'\n'.join(rows)+'\n')['first']
            self.assertNotIn('row',issue)

    def test_filters(self):
        tile = dict(a=[[3,1]],b=[[7,-2],[3,1]],enable='111')
        for residual in ([0,1],[2,1],[3,-3],[3,6],[3,3],[-1,-1]):
            self.assertNotIn('row',explain(2,tile,'1',2,residual,[0,0]))
        self.assertEqual(explain(2,tile,'1',2,[-6,-6],[0,0])['col'],1)

    def test_input(self):
        case = dict(size=1,epochs=[dict(a=[[1]],b=[[1]],enable='')])
        for x in ('','0 0','0 0\n0 0\n','00 0\n','0 -0\n','+1 0\n','0 ١\n','0  1\n',
                  '0 68719476736\n','-1073741825 0\n','1073741824 0\n','0 -68719476737\n'):
            with self.assertRaises(ValueError):
                compare(case,x)
        self.assertEqual(compare(case,'-1073741824 -68719476736\r\n')['mismatches'],1)
        bad = subprocess.run([ROOT/'build/replay','1','--moments'],input=pins.vectors(case)+'x',
                             text=True,capture_output=True,timeout=5)
        self.assertEqual((bad.returncode,bad.stdout),(2,''))

    def test_cli(self):
        source = HERE/'moment-pins.txt'
        cmd = [sys.executable,'-B','-m','verify.sum_moments','4',source]
        with TemporaryDirectory() as folder:
            path = Path(folder)/'trace'
            path.write_text(capture(replay.decode(4,source.read_text())))
            for file,code in ((path,0),(HERE/'moment-pair.txt',1),(source,2)):
                r = subprocess.run([*cmd,file],capture_output=True,cwd=ROOT,timeout=10)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertNotIn(b'Traceback',r.stderr)
                if code==1:
                    f = json.loads(r.stdout)['first']
                    self.assertEqual((f['clock'],f['residual']),(5,[0,-3]))
                    self.assertNotIn('row',f)
