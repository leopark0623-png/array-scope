"""Exercise the packed graph using the public flight command line."""
import json
from itertools import product
import subprocess
import unittest

from examples.input_watch import EXE, encode, SMALL, DIFFERENT, matmul
from examples.plan_check import PROFILES
from dag_plan import candidates, frontier, compile_dag, Tree
from rom_plan import frontier as original


def run_graph(bits, history='000', *extra):
    options = ('--resume 1 --trace 1 --order snake --banks 2 --bandwidth 2 --copy-width 2 '
               '--size 2 --response elastic --reset-at 0 --return-path tagged --latency 1 '
               '--check-inputs 3 --replace 1 --decision-delay 1').split()
    return subprocess.run([EXE,*options,'--response-ready','1'+history,'--launch-dag',bits,*extra],
                          input=encode(*SMALL)+encode(*DIFFERENT),text=True,
                          capture_output=True,timeout=10)


class DagTest(unittest.TestCase):
    def check(self, bits, history, samples, action):
        r = run_graph(bits,history)
        if action=='!':
            self.assertEqual((r.returncode,r.stdout),(2,''))
            self.assertIn('rejected observed history',r.stderr)
            return
        self.assertEqual(r.returncode,0,r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out['launch_choice'],action)
        self.assertEqual(out['c'],matmul(*(SMALL if action=='R' else DIFFERENT)))
        self.assertEqual(sum(e['phase']=='sample' for e in out['trace']),samples)

    def test_unconditional_and_one_read(self):
        for i,a in enumerate('RC!'):
            self.check(format(i,'02b'),'000',0,a)
            for j,b in enumerate('RC!'):
                bits = format(i,'02b') + format(j,'02b')
                self.check(bits,'0',1,a)
                self.check(bits,'1',1,b)

    def test_shared_at_different_depths(self):
        p = PROFILES[2]
        choices = list(candidates(6,2,p))
        opt = frontier(choices)
        self.assertEqual([(r.size,t.worst) for t,r in opt],[(2,560),(18,548)])
        for control in (frontier(choices,False),frontier(original(6,2,p))):
            self.assertEqual([(r.size,t.worst) for t,r in control],[(2,560),(18,550),(24,548)])
        bits = opt[-1][1].bits
        self.assertEqual(bits, '001000' '011001' '100011')
        for h in map(''.join,product('01',repeat=3)):
            t = 3 if h.startswith('00') else 2
            self.check(bits,h,t,'C' if h[:t] in ('000','01','10') else 'R')

    def test_cannot_elide_equal_targets(self):
        _,r = frontier(candidates(2,2,PROFILES[2]))[-1]
        self.assertEqual(r.nodes,((0,1),(3,1),(0,2),(5,5),(4,6)))
        for h in ('100','110'):
            self.check(r.bits,h,3,'R')
            self.check(r.bits[:18]+'100101',h,2,'R' if h=='100' else '!')
        for h in ('101','111'):
            self.check(r.bits,h,3,'!')

    def test_largest_image(self):
        bits = '00000001'*4 + '00110100' '01010110' '01111000'
        self.assertEqual(len(bits),56)
        for h in map(''.join,product('01',repeat=3)):
            self.check(bits,h,3,'RC'[int(h[-1])])

    def test_malformed(self):
        for bits in ('','0','0x','11','1111','1'*57,'00101',
                     '000001' '011100',  # self reference on untaken edge
                     '000001' '011111',  # invalid address
                     '000100' '011001',  # forward reference
                     '000001' '000001',  # disconnected branch
                     '000001' '011001' '100001' '101001'):  # depth four
            with self.subTest(bits=bits):
                r = run_graph(bits)
                self.assertEqual((r.returncode,r.stdout),(2,''))
        for args in [('--valid-only','1'),('--launch-rom','10'),('--launch-tree','C'),
                     ('--sample-ready','1'),('--dense-rom','01')]:
            self.assertEqual(run_graph('00','1',*args).returncode,2)

    def test_limits(self):
        tree = Tree('R')
        for _ in range(4):
            tree = Tree('?',tree.leaves+1,(tree,Tree('C')))
        with self.assertRaises(ValueError):
            compile_dag(tree)
        for delay in (-1,65,False):
            with self.assertRaises(ValueError):
                list(candidates(2,2,delay=delay))
