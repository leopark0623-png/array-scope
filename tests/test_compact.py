import json
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from verify import compact, pins, replay
from verify.edges import ROOT

HERE = ROOT/'examples'


def capture(case):
    return subprocess.check_output([ROOT/'build/replay',str(case['size']),'--compact'],
                                   input=pins.vectors(case),text=True,timeout=10)


class CompactTests(unittest.TestCase):
    def test_signed_endpoints_and_packing(self):
        for x,y in ((-128,-128),(-128,127),(127,127)):
            tile = dict(a=[[x]*128]*16,b=[[y]*16]*128,enable='1'*158+'00')
            case = dict(size=16,epochs=[tile])
            text = capture(case)
            self.assertIsNone(compact.compare(case,text)['first'])
            cell = x*y*128
            weights = [256,32640,255*256*511//6,32640**2]
            word = sum(((cell*w)%257)<<(9*i) for i,w in enumerate(weights))
            self.assertTrue(text.endswith(f'{word:09x}\n'*3))
        case = dict(size=1,epochs=[dict(a=[[-1]],b=[[1]],enable='10')])
        self.assertEqual(capture(case),'000000000\n000000100\n000000100\n')
        self.assertEqual(compact.unpack(0x804020100),(256,)*4)

    def test_partial_waves(self):
        rng = Random(118)
        for size in range(1,17):
            epochs = []
            for _ in range(12):
                h,k,w = rng.randint(1,size),rng.randint(1,12),rng.randint(1,size)
                def matrix(rows,cols):
                    return [[rng.randrange(-128,128) for _ in range(cols)] for _ in range(rows)]
                mask = ''.join(rng.choice(('01','1','001')) for _ in range(rng.randrange(h+k+w-1)))
                epochs.append(dict(a=matrix(h,k),b=matrix(k,w),enable=mask))
            case = dict(size=size,epochs=epochs)
            decoded = replay.decode(size,pins.vectors(case))
            self.assertIsNone(compact.compare(decoded,capture(case))['first'])

    def test_stride_reset_hold(self):
        tile = dict(a=[[2],[-3]],b=[[2,3]],enable='110')
        reset = dict(tile,enable='')
        case = dict(size=5,epochs=[tile,reset,reset])
        rows = capture(case).splitlines()
        rows[2]=rows[3]=rows[1]
        result = compact.compare(case,'\r\n'.join(rows)+'\r\n')
        f = result['first']
        self.assertEqual((f['clock'],result['mismatches']),(2,2))
        self.assertEqual([(x['row'],x['col'],x['term'],x['product']) for x in f['candidate']],
                         [(0,1,0,6),(1,0,0,-6)])
        for t in (0,3,4,5):
            rows = capture(case).splitlines()
            rows[t]='000000001'
            f = compact.compare(case,'\n'.join(rows)+'\n')['first']
            self.assertEqual((f['clock'],f['candidate'],f['verdict']),(t,[],'no addition scheduled'))

    def test_bad_input(self):
        case = dict(size=1,epochs=[dict(a=[[1]],b=[[1]],enable='')])
        for bad in ('','000000000','000000000\n\n','00000000\n','00000000A\n','0000000000\n',
                    '000000101\n','00000000١\n','000000000 \n','fffffffff\n'):
            with self.assertRaises(ValueError):
                compact.compare(case,bad)
        for d in range(4):
            with self.assertRaises(ValueError):
                compact.unpack(257<<(9*d))
        bad = subprocess.run([ROOT/'build/replay','1','--compact'],input=pins.vectors(case)+'x',
                             text=True,capture_output=True,timeout=10)
        self.assertEqual((bad.returncode,bad.stdout),(2,''))

    def test_all_signed_products(self):
        for x in range(-128,128):
            for y in range(-128,128):
                self.assertEqual(bool((x*y)%257),bool(x*y))
        terms = compact.contributions({0:0,1:-128*127,255:128*128})
        self.assertNotIn(0,terms)
        self.assertEqual(compact.locate(terms,terms[255]),[255])
        self.assertEqual(compact.locate(terms,(1,0,0,0)),[])

    def test_limits_of_model(self):
        data = json.loads((HERE/'compact-data.js').read_text().split('=',1)[1].strip()[:-1])
        self.assertEqual([s['tied'] for s in data['stats']],[0,1238,64])
        first,alias,hidden = [x['runs'] for x in data['cases']]
        self.assertEqual(first[5]['rows'][6][:3],first[10]['rows'][6][:3])
        self.assertNotEqual(first[5]['rows'][6][3],first[10]['rows'][6][3])
        self.assertEqual(alias[7]['candidate'],[3,4])
        self.assertEqual(hidden[31]['rows'][6][3],hidden[0]['rows'][6][3])
        self.assertNotEqual(hidden[31]['rows'][6][4:],hidden[0]['rows'][6][4:])

    def test_cli(self):
        source = HERE/'compact-pins.txt'
        cmd = [sys.executable,'-B','-m','verify.compact','5',source]
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'capture'
            path.write_text(capture(replay.decode(5,source.read_text())))
            for file,code,ids in ((path,0,[]),(source,2,[]),(HERE/'compact-first.txt',1,[0,2]),
                                  (HERE/'compact-switched.txt',1,[1,3])):
                r = subprocess.run([*cmd,file],capture_output=True,cwd=ROOT,timeout=10)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertNotIn(b'Traceback',r.stderr)
                if ids:
                    f = json.loads(r.stdout)['first']
                    self.assertEqual(f['clock'],6)
                    self.assertEqual([x['col'] for x in f['candidate']],ids)
