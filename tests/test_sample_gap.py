"""Compare compact diagnoses with full recorder edits, including collisions."""
from collections import defaultdict
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples import sample_gap as demo
from examples.peer_audit import DATA as CAPTURES
from verify import sample_gap as gap


def brute(x):
    # Build observations by actually removing and inserting rows. Keys include
    # every sample, so equal keys mean identical recordings.
    groups = defaultdict(set)
    for d in range(len(x)):
        shorter = x[:d]+x[d+1:]
        groups[shorter].add((d,None))
        groups[x[:d]+x[d:d+1]+x[d:]].add((None,d))
        for r in range(len(x)):
            if r == d:
                continue
            pos = r-int(r > d)
            groups[shorter[:pos]+x[r:r+1]+shorter[pos:]].add((d,r))
    return groups


def expand(blocks):
    for b in blocks:
        def values(k):
            return range(b[k][0],b[k][1]+1) if k in b else [None]
        for d,r in product(values('drop'), values('repeat')):
            if d != r:
                yield d,r


class SampleGap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref, cls.rows = demo.capture()

    def check_result(self, x, y, expected):
        blocks = gap.candidates(x,y)
        self.assertEqual(sum(map(gap.count,blocks)), len(expected))
        self.assertEqual(set(expand(blocks)), expected)

    def test_exhaustive_small_alphabet(self):
        # Include impossible observations to detect false positives.
        for n in range(1,7):
            for x in product((0,1),repeat=n):
                solutions = brute(x)
                for m in (n-1,n,n+1):
                    for y in product((0,1),repeat=m):
                        self.check_result(x,y,solutions.get(y,set()))

    def test_all_edits(self):
        for bits, totals in enumerate([(1628,14572,56),(0,1406,14850),(0,0,16256)]):
            x = gap.reference(self.ref,bits)
            self.assertEqual(demo.project(self.rows,bits), x)
            groups = brute(tuple(x))
            for y, pairs in groups.items():
                self.check_result(x,y,pairs)
            self.assertEqual(len(groups.get(tuple(x),set())),totals[0])
            self.assertEqual(sum(len(y)==128 and len(p)==1 for y,p in groups.items()), totals[2])
            self.assertEqual(sum(totals),128*127)

    def test_marker_never_restarts(self):
        for mask in ('1','000001','1010'):
            cfg = replace(demo.REFILL, resets=(2,3,15,16,34), service=('101','1001'),
                          peer=('rr',17,0,3,2,4,mask,'ordered',(3,1,7,2),'buffer'))
            ref, rows = demo.capture(cfg)
            for bits in range(3):
                x = demo.project(rows,bits)
                self.assertEqual(x,gap.reference(ref,bits))
                self.assertEqual(gap.read_samples(demo.csv(bits,x).replace('\n','\r\n')), (bits,x))
            self.assertEqual([r[3] for r in rows[:5]], [0,1,3,2,0])

    def test_first_change_and_transfer(self):
        x = gap.reference(self.ref,2)
        r = gap.diagnose(x,demo.inject(x,5,17))
        self.assertEqual((r['first_sample']['index'],r['first_transfer']['index']), (5,14))
        self.assertEqual([h['index'] for h in r['first_transfer']['history']], [11,12,13,14])
        self.assertIsNone(gap.diagnose(x,demo.inject(x,5,10))['first_transfer'])
        for t in (0,15,127):
            self.assertEqual(gap.diagnose(x,demo.inject(x,t))['ranges'],[{'drop':[t,t]}])
            self.assertEqual(gap.diagnose(x,demo.inject(x,None,t))['ranges'],[{'repeat':[t,t]}])
        wrong = x.copy()
        wrong[15] = (1,1,0,x[15][-1])
        result = gap.diagnose(x,wrong)
        self.assertEqual(result['status'],'unexplained')
        self.assertEqual(result['first_transfer']['index'],15)
        self.assertEqual(gap.diagnose(x,x[2:])['status'],'unexplained')

    def test_stale_word_is_not_a_row_edit(self):
        # The existing C++ fault injection corrupts the output register.
        # Only its clean sibling is allowed to serve as a reference.
        data = json.loads(CAPTURES.read_text().removeprefix('const peerAuditData = ').removesuffix(';\n'))
        self.assertEqual(data['refill'],self.ref)
        meta, _, rows = gap.parse(data['refillFault'])
        valid, word = map(gap.FIELDS.index, ('sink_id','word'))
        observed = [(int(r[valid]>=0),int(meta[8][i%len(meta[8])]),r[word])
                    for i,(_,_,r) in enumerate(rows)]
        report = gap.diagnose(gap.reference(self.ref,0),observed)
        self.assertEqual(report['status'],'unexplained')
        self.assertEqual(report['first_sample']['index'],16)
        self.assertEqual(report['first_transfer']['index'],31)
        self.assertEqual([h['index'] for h in report['first_transfer']['history']], [28,29,30,31])

    def test_limits(self):
        x = [(0,0,0)]*8192
        result = gap.diagnose(x,x)
        self.assertEqual(result['edits'],8192*8191)
        self.assertEqual(len(result['ranges']),1)
        for line in ('1,0,X','0,1,2','1,1,4294967296','1,0,-1','2,1,10','1,0,1,1','1,1,01'):
            with self.assertRaises(ValueError):
                gap.read_samples(gap.COLUMNS[0]+'\n'+line)
        for b in (1,2):
            with self.assertRaises(ValueError):
                gap.read_samples(gap.COLUMNS[b]+f'\n1,0,1,{1<<b}')
        for bad in (self.ref.replace(',full,',',prefix,'),
                    self.ref.replace('2768240895','2768240896',1)):
            with self.assertRaises(ValueError):
                gap.reference(bad,2)

    def test_cli(self):
        with TemporaryDirectory() as d:
            path = Path(d)
            ref, samples = path/'ref.csv',path/'samples.csv'
            ref.write_text(self.ref)
            for bits,d,r,code,status in [(0,5,10,0,'identical'),(1,5,10,1,'ambiguous'),
                                         (2,5,10,1,'unique'),(2,None,None,0,'identical')]:
                x = demo.project(self.rows,bits)
                samples.write_text(demo.csv(bits,demo.inject(x,d,r)))
                cmd = [sys.executable,'-B','-m','verify.sample_gap',ref,samples]
                proc = subprocess.run(cmd,text=True,capture_output=True,cwd=demo.ROOT)
                self.assertEqual(proc.returncode,code)
                self.assertEqual(json.loads(proc.stdout)['status'],status)
            samples.write_text('valid,ready,word\n1,0,Z')
            self.assertEqual(subprocess.run(cmd,capture_output=True,cwd=demo.ROOT).returncode,2)
