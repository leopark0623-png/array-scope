"""Bit layout, full action equivalence on small machines and C++ failure paths."""
from itertools import product
import random
import subprocess
import unittest

from examples.launch_study import capture
from examples.preview_study import study,worlds
from examples.rom_study import execute,fixture
from test_model import EXE
from verify.policy_rom import MODES,compile_rom


def decode(blob):
    word = int.from_bytes(blob[:4],'big')
    count = word & 1023
    states = (word>>10)&1023
    lead = (word>>20)&63
    mode = (word>>26)&3
    width = (states-1).bit_length()
    cursor = iter(''.join(format(x,'08b') for x in blob[4:]))

    def get(n):
        return int(''.join(next(cursor) for _ in range(n)),2)

    rows = {}
    for i in range(count):
        key = (get(width),get(2)-1,get(lead+1))
        action = 'BIW'[get(2)]
        rows[key] = action,get(width) if mode else i+1
    return (states-1 if mode else 0),rows


class ROMTests(unittest.TestCase):
    def test_same_suffix(self):
        edges = ['0 -1 0 I','0 -1 1 I','1 0 0 W','2 0 0 W']
        blob,stats = compile_rom(edges,0,'merged')
        self.assertEqual(stats,(3,3,8))
        self.assertEqual(decode(blob),(2,{(2,-1,0):('I',1),(2,-1,1):('I',1),
                                          (1,0,0):('W',0)}))
        # Either a distinct action or a distinct pin prevents this merge.
        for last in ('2 0 0 I','2 1 0 W','2 0 1 W'):
            self.assertEqual(compile_rom(edges[:-1]+[last],0,'merged')[1][:2],(4,4))

    def test_product_equivalence(self):
        rng = random.Random(173)
        for _ in range(40):
            edges,src = [],{}
            for state in range(20):
                if state>len(edges):
                    break
                for slot,bit in rng.sample(list(product((-1,0,1),(0,1))),rng.randint(1,4)):
                    action = rng.choice('BIW')
                    edges.append(f'{state} {slot} {bit} {action}')
                    src[state,slot,bit] = action,len(edges)
            for mode in MODES:
                root,dst = decode(compile_rom(edges,0,mode)[0])
                queue,seen = [(0,root)],set()
                while queue:
                    pair = queue.pop()
                    if pair in seen:
                        continue
                    seen.add(pair)
                    for slot,bit,enabled in product((-1,0,1),(0,1),(False,True)):
                        def step(rows,state):
                            a,nxt = rows.get((state,slot,bit),('?',-1))
                            if a=='?' or enabled!=(a!='B'):
                                return False,-1
                            return a=='W',nxt
                        a,i = step(src,pair[0])
                        b,j = step(dst,pair[1])
                        self.assertEqual(a,b)
                        queue.append((i,j))

    def test_fallback(self):
        j = worlds(15)[0]
        def run(edges,holds,offset):
            expected = capture(EXE,4,j.flight,j.ready,0,2,0,True,holds)[2]
            for mode in MODES:
                blob,_ = compile_rom(edges,0,mode)
                self.assertEqual(execute(EXE.with_name('preview'),j,0,0,blob),(offset,expected))
        # If the controller retries the root after a miss it will wait again.
        run(['0 -1 1 W','1 -1 0 W'],(3,),1)
        run(['0 -1 1 B','1 -1 1 W'],(),0)
        run(['0 -1 0 W'],(),0)
        self.assertEqual(compile_rom(['0 -1 1 I'],0)[1],(1,0,4))

    def test_limit(self):
        j = worlds(15)[0]
        edges = [f'{i} -1 1 W' for i in range(512)]
        expected = capture(EXE,4,j.flight,j.ready,0,2,0,True,tuple(range(3,515)))[2]
        for mode in MODES:
            blob,stats = compile_rom(edges,0,mode)
            self.assertEqual(stats[:2],(513,512))
            self.assertEqual(execute(EXE.with_name('preview'),j,0,0,blob),(512,expected))
        with self.assertRaises(ValueError):
            compile_rom(edges+['512 -1 1 W'],0)

    def test_reject(self):
        for edges in ([],['0 -1 1 W']*2,['1 0 1 I'],['0 0 2 W'],['0 0 1 BW']):
            with self.assertRaises(ValueError):
                compile_rom(edges,0)
        valid,_ = compile_rom(['0 -1 1 W'],0,'merged')
        # One seven-bit row. Flip padding, target, action, slot or source.
        for bad in [valid[:-1],valid+b'0',bytes(4),b'X'+valid[1:],
                    *(valid[:-1]+bytes([valid[-1]^mask]) for mask in (1,2,4,96,128))]:
            raw = fixture(worlds(15)[0],0,0,bad)
            p = subprocess.run([EXE.with_name('preview'),'--rom'],input=raw,text=True,
                               capture_output=True,timeout=10)
            self.assertEqual((p.returncode,p.stdout),(2,''),bad.hex())

    def test_study(self):
        rows = []
        study(EXE,15,rows)
        self.assertEqual(len(rows),9)
        self.assertEqual(rows[5][:11],[15,5,22,21,44,18,20,54,14,14,36])
        self.assertEqual(rows[5][-4:],[10,5,16,16])
        self.assertEqual(rows[-1][1],63)

    def test_late_fallback(self):
        # A single low bit at 18 imitates RX 2 until clock 14. The two
        # previous waits cannot be undone even if issue resumes immediately.
        from dataclasses import replace
        from examples.preview_study import certificate
        from examples.rom_study import follow
        jobs = worlds(101)
        paths = [(12,), (12,13), (12,19,22,25), (12,13)]
        runs = [capture(EXE,8,j.flight,j.ready,6,3,1,False,p)[2]
                for j,p in zip(jobs,paths,strict=True)]
        edges = certificate(jobs,runs,5)
        job = replace(jobs[0],ready='1'*18+'0'+'1'*45)
        args = EXE,8,job.flight,job.ready,6,3,1,False
        _,fast,baseline = capture(*args)
        _,slow,expected = capture(*args,(12,13))
        self.assertEqual((fast[-1][2],slow[-1][2]),(26,34))
        self.assertEqual(baseline['c'],expected['c'])
        self.assertEqual(follow(job,5,edges,expected),(3,(12,13)))
        for mode in MODES:
            blob,_ = compile_rom(edges,5,mode)
            self.assertEqual(execute(EXE.with_name('preview'),job,6,5,blob),(3,expected))
