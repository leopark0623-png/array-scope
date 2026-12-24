"""Test the packed VCD boundary with synthetic samples only."""
from io import StringIO
import json
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.wave_study import encode, pack, sweep
from verify import edges, pins, wave

EX = edges.ROOT/'examples'
CASE = json.loads((EX/'wave.json').read_text())
FAULT = (EX/'transient.vcd').read_text()


def trace(case, csv=None):
    return encode(case['size'],pins.vectors(case),pack(case,csv or edges.drive(case)))


def check(data, case=CASE, **kwargs):
    return wave.check(case,StringIO(data),5000,**kwargs)


class WaveTests(unittest.TestCase):
    def test_literal_and_round_trip(self):
        csv = edges.drive(CASE)
        self.assertEqual(FAULT,trace(CASE,csv.replace(',6059\n',',6060\n')))
        report, got = check(FAULT)
        self.assertEqual(report['wave']['first_tick'],15000)
        self.assertEqual(report['first']['observed'],[1,73,1,83,6060])
        self.assertEqual(got,csv.replace(',6059\n',',6060\n'))
        self.assertEqual(sweep(CASE,pins.vectors(CASE),pack(CASE,csv)),400)

    def test_timestamp_order_and_nested_scope(self):
        # Updates at a common timestamp can appear before the clock in the dump.
        data = FAULT.replace('1A\nb1 J','b1 J\n#15000\n1A')
        data = data.replace('$scope module tb', '$scope module top $end\n$scope module tb')
        data = data.replace('$upscope', '$upscope $end\n$upscope')
        data = data.replace('b0 J','b0000 J')
        report,csv = check(data,scope='top.tb')
        other,reference = check(FAULT)
        self.assertEqual(report['wave']['scope'],'top.tb')
        self.assertEqual(csv,reference)
        self.assertEqual(report['first'],other['first'])
        with self.assertRaisesRegex(ValueError,'missing signals'):
            check(data)

    def test_all_unknowns_and_input_bits(self):
        sizes = dict(zip('ABCDEFGHIJKLMN', wave.widths(2).values(), strict=True))
        for line in FAULT.split('#5000')[0].split('$dumpvars')[1].splitlines():
            if not line or line.startswith(('$','bx','0A')):
                continue
            for bit in ('x','Z'):
                with self.assertRaisesRegex(ValueError,'unknown'):
                    check(FAULT.replace(line+'\n',('b'+bit+' ' if line.startswith('b') else bit)+line[-1]+'\n',1))
            for shift in range(sizes[line[-1]]):
                value = int(line[1:-2] if line.startswith('b') else line[0],2) ^ (1<<shift)
                with self.assertRaisesRegex(ValueError,'expected'):
                    check(FAULT.replace(line+'\n',f'b{value:b} {line[-1]}\n',1))
        for code in 'JKLMN':
            for bit in ('x','z'):
                with self.assertRaisesRegex(ValueError,'unknown'):
                    check(FAULT.replace('b0 '+code,'b1'+bit+' '+code))

    def test_reject_capture_even_after_mismatch(self):
        for before,after in [
            ('[127:0]','[0:127]'),('128 N','127 N'),('wire 1 B','wire 1 A'),
            ('#5000','#5001'),('#10000','#4999'),('#15000',''),('#20000\n0A',''),
            ('0B\n1C','0B'),('0B\n1C','1C'),('#15000','#15000\n0B'),
            ('#5000','#3000\n1A\n#5000'),('1A','1A\n0A'),
            ('#20000','#16000\nb0 N\n#20000'),('#20000','#20000\nbx N'),
            ('#0','#1'),('b1 J','b10000 J'),('b0 I','b0 UNKNOWN'),
            ('$dumpvars','$dumpoff'),('1 ps','0 ps')]:
            self.assertIn(before,FAULT)
            with self.subTest(after=after), self.assertRaises(ValueError):
                check(FAULT.replace(before,after,1))
        for tail in ('#25000\n1A','#20000\n1A','b11','0?'):
            with self.assertRaises(ValueError):
                check(FAULT+tail)
        for half in (0,-1,4999,2**53):
            with self.assertRaises(ValueError):
                wave.decode(CASE,StringIO(FAULT),half)

    def test_signed_clipped_and_held(self):
        case = json.loads((EX/'edges.json').read_text())
        for csv in (edges.drive(case),(EX/'sign.csv').read_text()):
            report, restored = check(trace(case,csv),case)
            self.assertEqual(csv,restored)
            self.assertEqual(report['first'],edges.compare(case,csv)['first'])
        # A dropped valid byte on a hold must be visible even if the sum agrees.
        csv = edges.drive(case)
        row = next(x for x in csv.splitlines() if x.startswith('3,0,1,'))
        fields = row.split(',')
        fields[4] = '0'
        report,_ = check(trace(case,csv.replace(row,','.join(fields))),case)
        self.assertEqual(report['first']['fields'],['east'])
        self.assertEqual(report['first']['control'],'0')

    def test_seeded_meshes(self):
        rng = random.Random(9901)
        for p in (1,2,3,4,8,16):
            epochs = []
            for j in range(10):
                h,k,w = rng.randint(1,p),rng.randint(1,6),rng.randint(1,p)
                def matrix(m,n):
                    return [[rng.choice((-128,127,-1,0,rng.randint(-128,127)))
                             for _ in range(n)] for _ in range(m)]
                steps = h+k+w-2
                if j<2:
                    steps = 0
                elif j%2:
                    steps = rng.randrange(steps)
                epochs.append(dict(a=matrix(h,k),b=matrix(k,w),enable='010'*steps))
            case = dict(size=p,epochs=epochs)
            report,_ = check(trace(case),case)
            self.assertEqual(report['mismatches'],0)

    def test_cli(self):
        with TemporaryDirectory() as tmp:
            prefix = Path(tmp)/'prefix.json'
            page = Path(tmp)/'view.html'
            path = Path(tmp)/'input.vcd'
            def run(data,*args):
                path.write_text(data)
                return subprocess.run([sys.executable,'-B','-m','verify.wave',EX/'wave.json',
                                       path,'--half','5000',*args],cwd=edges.ROOT,
                                      capture_output=True).returncode
            self.assertEqual(run(trace(CASE)),0)
            self.assertEqual(run(FAULT,'--html',page,'--witness',prefix),1)
            self.assertEqual(json.loads(prefix.read_text())['wave']['first_tick'],15000)
            html = page.read_text()
            self.assertNotIn('<script src=',html)
            self.assertEqual(run(FAULT,'--html',page),2)
            self.assertEqual(html,page.read_text())
            self.assertEqual(run(FAULT.replace('0A','xA')),2)
