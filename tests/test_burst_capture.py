"""Independent edit script enumeration and counterexample replay."""
from collections import defaultdict
from itertools import product
import json
from math import comb
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples import burst_capture as demo
from verify import burst_capture as decoder


def enumerate_logs(x, cuts=()):
    groups = defaultdict(set)
    for copies in product(range(3), repeat=len(x)):
        if copies.count(0)>3 or copies.count(2)>1:
            continue
        y = tuple(v for v,n in zip(x,copies) for _ in range(n))
        offsets = tuple(sum(copies[:c])-c for c in cuts)
        groups[y,offsets].add((tuple(i for i,n in enumerate(copies) if n==0),
                              copies.index(2) if 2 in copies else None))
    return groups


def witness(report):
    return {(tuple(w['drop']),w['repeat']) for w in report['witnesses']}


class BurstCapture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref, data = demo.capture()
        cls.x = demo.project(data,2)

    def check_paths(self, x, y, offsets, expected):
        report = decoder.analyze(x,y,offsets)
        self.assertEqual(report['histories'],len(expected))
        self.assertEqual(len(witness(report)),min(2,len(expected)))
        self.assertTrue(witness(report) <= expected)

    def test_all_small_logs(self):
        for n in range(1,6):
            for x in product((0,1),repeat=n):
                groups = enumerate_logs(x)
                for m in range(max(0,n-3),n+2):
                    for y in product((0,1),repeat=m):
                        self.check_paths(x,y,{},groups.get((y,()),set()))
                cuts = decoder.boundaries(x)
                for (y,ds), paths in enumerate_logs(x,cuts).items():
                    self.assertEqual(len(paths),1)
                    self.check_paths(x,y,dict(zip(cuts,ds)),paths)

    def test_budget_and_unknown_input(self):
        x = self.x
        self.assertEqual(decoder.analyze(x,x)['status'],'clean')
        self.assertEqual(decoder.analyze(x,x[4:])['histories'],0)
        self.assertEqual(decoder.analyze(x,x+x[:2])['histories'],0)
        self.assertEqual(decoder.analyze(x,x,{6:1})['histories'],0)
        self.assertEqual(decoder.analyze(x, x[:4]+[(1,0,0,0)]+x[5:])['histories'],0)
        self.assertEqual(decoder.analyze([1,1],[1,1])['status'],'ambiguous')
        self.assertEqual(decoder.analyze(x[:3],[])['histories'],1)
        # Maximum legal length with many matching paths.
        n = 8192
        self.assertEqual(decoder.analyze([0]*n,[0]*(n-2))['histories'],
                         comb(n,2)+comb(n,3)*(n-3))
        self.assertEqual(decoder.analyze([0]*n,[0]*(n+1))['histories'],n)

    def test_offsets(self):
        read = decoder.read_offsets
        self.assertEqual(read('before,offset\r\n3,-3\r\n5,0\r\n'),{3:-3,5:0})
        for row in ['2,-4','2,2','0,0','2,-0','1,1\n1,0','4,0\n3,1','2,','2,0,0','2,X']:
            with self.assertRaises(ValueError):
                read('before,offset\n'+row)
        for hints in [{128:0},{0:1},{5:-4},{False:0},{7:True}]:
            with self.assertRaises(ValueError):
                decoder.analyze(self.x,self.x,hints)

    def test_minimum_cuts(self):
        x = self.x
        cuts = decoder.boundaries(x)
        self.assertEqual(len(cuts),24)
        # One disjoint interval per witness. Any plan must hit every interval.
        last = 0
        for c in cuts:
            self.assertGreaterEqual(c-4,last)
            self.assertEqual(x[c-4],x[c])
            a = demo.record(x,c-3,c-4)
            b = demo.record(x,c-3,c)
            self.assertEqual(a,b)
            separating = [i for i in range(1,len(x)) if
                          demo.offset(i,c-3,c-4)!=demo.offset(i,c-3,c)]
            self.assertEqual(separating,list(range(c-3,c+1)))
            last = c
        for a,b in zip([0]+cuts,cuts+[len(x)]):
            self.assertEqual(len(set(x[a:b])),b-a)

    def test_all_bursts(self):
        x = self.x
        groups = demo.sweep(x)
        self.assertEqual(sum(map(len,groups.values())),15750)
        self.assertEqual(len(groups),15243)
        self.assertEqual([demo.ambiguous(groups,range(k,128,k))
                          for k in (128,16,8,4)], [1014,1014,242,0])
        self.assertEqual(len(set(demo.partitions())),52)
        cuts = decoder.boundaries(x)
        for y, edits in groups.items():
            paths = {(tuple(range(d,d+3)),r) for d,r in edits}
            self.check_paths(x,y,{},paths)
            for d,r in edits:
                # Simulate a separate counter directly on emitted rows.
                writes = [0 if d<=i<d+3 else 1+(i==r) for i in range(len(x))]
                counts = {i:sum(writes[:i])-i for i in cuts}
                self.check_paths(x,y,counts,{(tuple(range(d,d+3)),r)})

    def test_untrusted_phase(self):
        # An unexpected marker restart at the last row can fit a false edit.
        x = self.x[:6]
        y = x[:-1]+[(*x[-1][:3],0)]
        self.assertEqual(witness(decoder.analyze(x,y)),{((5,),4)})
        self.assertEqual(decoder.analyze(x,y,{5:0})['histories'],0)

    def test_cli(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)/'case'
            cmd = [sys.executable,'-B']
            subprocess.run(cmd+['examples/burst_capture.py','--example',root],check=True)
            base = cmd+['-m','verify.burst_capture',root/'reference.csv',root/'samples.csv']
            for r in (None,2,6):
                opt = ['--offsets',root/f'repeat{r}.csv'] if r else []
                p = subprocess.run(base+opt,capture_output=True)
                self.assertEqual(p.returncode,1)
                self.assertEqual(witness(json.loads(p.stdout)),
                                 {((3,4,5),k) for k in ([r] if r else [2,6])})
            p = subprocess.run(base+['--offsets',root/'samples.csv'],capture_output=True)
            self.assertEqual(p.returncode,2)


if __name__ == '__main__':
    unittest.main()
