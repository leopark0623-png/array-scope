import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from verify import pins, replay
from verify.edges import ROOT
from verify.sum_moments import candidates, compare, signatures

HERE = ROOT/'examples'


def record(case):
    source = pins.vectors(case)
    def read(flag):
        return subprocess.check_output([ROOT/'build/replay',str(case['size']),flag],
                                       input=source,text=True,timeout=15)
    text = read('--squared')
    prefix = ''.join(row.rsplit(' ',1)[0]+'\n' for row in text.splitlines())
    if prefix!=read('--moments'):
        raise AssertionError('changed baseline')
    return text


class PairFaults(unittest.TestCase):
    def test_limits(self):
        for y in [127,-128]:
            tile = dict(a=[[-128]*128]*16,b=[[y]*16]*128,enable='1'*158+'0')
            case = dict(size=16,epochs=[tile])
            text = record(case)
            endpoint = -128*y*128*255*256*511//6
            self.assertEqual(int(text.split()[-1]),endpoint)
            self.assertIsNone(compare(case,text,squared=True)['first'])

    def test_clipped_pair(self):
        # At the second advance (0,1) adds +6, (1,0) adds -6.
        tile = dict(a=[[2],[-3]],b=[[2,3]],enable='1101')
        clear = dict(tile,enable='')
        case = dict(size=5,epochs=[tile,clear,clear])
        text = record(case)
        self.assertIsNone(compare(case,text,squared=True)['first'])
        lines = text.splitlines()
        lines[2:5] = ['4 0 0','4 0 0','-5 -54 -324']
        result = compare(case,'\r\n'.join(lines)+'\r\n',squared=True)
        f = result['first']
        self.assertEqual((f['clock'],result['mismatches'],f['residual']),(2,3,[0,-24,-144]))
        self.assertEqual(f['determinant'],-576)
        self.assertEqual([(x['row'],x['col'],x['term']) for x in f['candidates'][0]],
                         [(0,1,0),(1,0,0)])
        for t in [0,3,5]:
            lines = text.splitlines()
            lines[t] = '0 0 1'
            f = compare(case,'\n'.join(lines)+'\n',squared=True)['first']
            self.assertEqual((f['action'],f['candidates']),('0' if t==3 else 'R',[]))

    def test_controls(self):
        terms = signatures({0:1,1:2,2:1,3:0},True)
        self.assertEqual(candidates(terms,(2,2,2)),[[1]])
        self.assertEqual(candidates(terms,(2,2,4)),[[0,2]])
        self.assertEqual(candidates(terms,(0,0,0)),[])
        self.assertEqual(candidates(terms,(2,0,0)),[])
        self.assertEqual(candidates(terms,(1,0,0)),[[0]])
        self.assertEqual(candidates(terms,(0,0,2)),[])

    def test_format(self):
        case = dict(size=1,epochs=[dict(a=[[1]],b=[[1]],enable='')])
        for bad in ['0 0 0','0 0\n','0 0 0\n0 0 0\n','0 0 1 0\n','0 0  0\n',
                    '0 0 00\n','0 0 -0\n','0 0 +1\n','0 0 ١\n',
                    f'0 0 {2**44}\n',f'0 0 {-2**44-1}\n']:
            with self.assertRaises(ValueError):
                compare(case,bad,squared=True)
        self.assertEqual(compare(case,'-1073741824 -68719476736 -17592186044416\r\n',
                                 squared=True)['mismatches'],1)
        with self.assertRaises(ValueError):
            compare(case,'0 0 0\n')

    def test_cli(self):
        source = HERE/'pair-pins.txt'
        cmd = [sys.executable,'-B','-m','verify.sum_moments','--squared','4',source]
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'capture'
            path.write_text(record(replay.decode(4,source.read_text())))
            for file,code in ((path,0),(HERE/'pair-recording.txt',1),(source,2)):
                r = subprocess.run([*cmd,file],capture_output=True,cwd=ROOT,timeout=10)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertNotIn(b'Traceback',r.stderr)
                if code==1:
                    f = json.loads(r.stdout)['first']
                    self.assertEqual((f['clock'],f['verdict']),(5,'ambiguous'))
                    self.assertEqual([[x['col'] for x in group] for group in f['candidates']],
                                     [[0,2],[1,3]])

    def test_study(self):
        data = json.loads((HERE/'pair-data.js').read_text().split('=',1)[1].strip()[:-1])
        self.assertEqual([[x['unique'] for x in job['readings']] for job in data['stats']],
                         [[4,32640],[209,31402]])
        self.assertEqual([job['readings'][1]['singleFits'] for job in data['stats']],[0,0])
        self.assertEqual(data['cases'][3]['runs'][7]['options'][1],[[3]])
        self.assertEqual(data['cases'][4]['runs'][15]['samples'][5][:3],
                         data['cases'][4]['runs'][0]['samples'][5][:3])
