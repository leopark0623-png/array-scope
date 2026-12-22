"""Check packed end offsets, address bounds, stalls and trace-level read counts."""
import random
import subprocess
import unittest

from examples.directory_study import family,records,profile,oracle,paths,ROOT
from examples.preview_study import worlds
from examples.rom_study import fixture
from examples.launch_study import capture
from test_model import EXE
from verify.policy_rom import compile_rom


class DirectoryTests(unittest.TestCase):
    def compare(self,edges,k=0,index=15):
        job = worlds(index)[0]
        cut = 6 if index==101 else 0
        results = []
        for indexed in (False,True):
            blob,_ = compile_rom(edges,k,'pruned',indexed=indexed)
            miss,log,run = profile(EXE,job,cut,k,blob)
            self.assertEqual((miss,log),oracle(paths(edges),job,k,run,indexed))
            results.append((miss,run))
        self.assertEqual(*results)
        return miss,log,run

    def test_empty_and_single(self):
        miss,log,_ = self.compare(['0 -1 1 I'])
        self.assertEqual(miss,0)
        self.assertEqual(log,[[0,0,0]]*len(log))
        miss,log,run = self.compare(['0 -1 1 W'])
        self.assertEqual((miss,log[0],run['defer_issue']),(1,[1,0,1],[3]))
        self.assertFalse(any(map(any,log[1:])))

    def test_largest(self):
        bits = '1'*64
        edges = [f'{i} -1 {bits} W' for i in range(512)]
        blob,stats = compile_rom(edges,63,'pruned',indexed=True)
        self.assertEqual(stats,(513,512,4+(5110+512*68+7)//8))
        job = worlds(15)[0]
        miss,log,run = profile(EXE,job,0,63,blob)
        expected = capture(EXE,4,job.flight,job.ready,0,2,0,True,tuple(range(3,515)))[2]
        self.assertEqual(run,expected)
        self.assertEqual((miss,log),oracle(paths(edges),job,63,run,True))
        self.assertEqual(miss,512)
        self.assertEqual(log[512],[0,0,0])

    def test_reordered_children_and_empty_bucket(self):
        edges = ['0 0 0 W','1 1 0 W','0 -1 1 W','3 -1 1 W','2 -1 1 W','4 -1 1 W']
        miss,log,run = self.compare(edges)
        self.assertEqual((miss,run['defer_issue']),(3,[3,4,5]))
        self.assertEqual(log[0],[2,1,1])
        self.assertEqual(log[3][0],0)
        self.assertEqual(self.compare(['0 -1 1 B','1 -1 1 W'])[0],0)

    def test_bad_directory(self):
        edges = ['0 -1 1 W','1 -1 1 W','2 -1 1 W']
        image,_ = compile_rom(edges,0,'pruned',indexed=True)
        self.assertEqual(image[4]>>4,6)
        # Four states require two two-bit ends. Reject unreachable children,
        # decreasing offsets, a duplicate key, nonzero padding and truncation.
        def patch(n):
            return image[:4]+bytes([(n<<4)|(image[4]&15)])+image[5:]
        for blob in (patch(2),patch(5),patch(14),patch(10),image[:-1],image+b'0',
                     image[:-1]+bytes([image[-1]|1])):
            raw = fixture(worlds(15)[0],0,0,blob)
            p = subprocess.run([EXE.with_name('preview'),'--profile'],input=raw,
                               capture_output=True,text=True,timeout=10)
            self.assertEqual((p.returncode,p.stdout),(2,''))
        with self.assertRaises(ValueError):
            compile_rom(edges,0,'merged',indexed=True)

    def test_irregular_trees(self):
        rng = random.Random(610)
        for k in (0,1,7,31,63):
            for i in range(20):
                edges = []
                used = set()
                for _ in range(64):
                    node = rng.randrange(len(edges)+1)
                    bits = '1'*(k+1) if rng.randrange(2) else format(rng.getrandbits(k+1),f'0{k+1}b')
                    key = node,rng.choice([-1,-1,0,1]),bits
                    if key in used:
                        continue
                    used.add(key)
                    edges.append('%d %d %s %s'%(*key,rng.choice('IWBBW')))
                self.compare(edges,k,101 if i%2 else 15)

    def test_published_witness(self):
        data = records((ROOT/'preview.html').read_text())
        row,detail = list(family(EXE,data,15))[5]
        self.assertEqual(row,[15,5,14,29,28,52,32,248,28,49,124,62,14,2,7,3,6,9,7])
        self.assertEqual(len(detail),5)
