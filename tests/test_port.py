"""Exercise delayed decisions on the live return channel."""
import subprocess
import unittest

from examples.port_study import (ROOT,check,compile_rom,family,fixture,
                                 paths,records,worlds,GRID)
from test_model import EXE


class PortTests(unittest.TestCase):
    def play(self,edges,lead=0,index=15,world=0):
        job = worlds(index)[world]
        blob = compile_rom(edges,lead,'pruned',indexed=True)[0]
        return [check(EXE,job,GRID[index][0][1],lead,blob,paths(edges),flag,{})['log']
                for flag in (False,True)]

    def test_empty_and_partial_word(self):
        for log in self.play(['0 -1 1 I']):
            self.assertEqual([e[2] for e in log],['M']+['G']*(len(log)-1))
            self.assertTrue(all(e[1]==-1 for e in log))
        for log in self.play(['0 -1 1 W']):
            self.assertEqual(log[:3],[[0,0,'L',-1,1],[0,-1,'W',-1,1],[1,-1,'M',-1,1]])

    def test_live_ready(self):
        # World 1 in family 1 switches READY from 1 to 0 on the first return.
        for log in self.play(['0 -1 1 W'],index=1,world=1):
            self.assertEqual([r[2] for r in log[:2]],['L','M'])
        for log in self.play(['0 -1 0 W'],index=1,world=1):
            self.assertEqual([r[2] for r in log[:2]],['L','W'])

    def test_inconsistent_action_falls_back(self):
        for log in self.play(['0 -1 1 B','1 -1 1 W']):
            self.assertEqual([e[2] for e in log[:3]],['L','M','G'])

    def test_next_state_prefetch(self):
        a,b = self.play(['0 -1 1 W','1 -1 1 W'])
        self.assertEqual([r[2] for r in a[:5]],list('LWLWM'))
        self.assertEqual([r[2] for r in b[:4]],list('LWWM'))
        self.assertEqual(b[1][1],0)

    def test_full_width_after_reset(self):
        for log in self.play(['0 -1 '+'1'*64+' W'],63,90):
            self.assertEqual([r[1] for r in log[:4]],[0,1,2,-1])
            self.assertEqual(log[3][2],'W')

    def test_bad_image(self):
        job = worlds(15)[0]
        edges = ['0 -1 1 W']
        blob = compile_rom(edges,0,'pruned',indexed=True)[0]
        for bad in (compile_rom(edges,0,'tree')[0],blob[:-1],blob+b'\x00',blob[:-1]+b'\x11'):
            for flag in ('--early','--demand'):
                run = subprocess.run([EXE.with_name('preview'),flag],text=True,
                                     input=fixture(job,0,0,bad),capture_output=True,timeout=10)
                self.assertEqual((run.returncode,run.stdout),(2,''))

    def test_prefetch_reversal_and_live_credit(self):
        data = records((ROOT/'preview.html').read_text())
        cases = list(family(EXE,data,15))
        for i,expected in [(6,(16,14,25,19)),(8,(16,14,26,28))]:
            d = cases[i][1][0]
            self.assertEqual((d['immediate'],d['zero'],d['demand']['cycles'],
                              d['early']['cycles']),expected)
        self.assertEqual(cases[6][1][0]['early']['log'][8:11],
                         [[5,3,'L',1,0],[5,4,'L',-1,1],[5,-1,'M',-1,1]])
