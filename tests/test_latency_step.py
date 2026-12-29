"""A step changes new grants even on the edge that retires an older packet."""
from copy import deepcopy
from dataclasses import replace
from itertools import product
import subprocess
import sys
import unittest

from examples.input_watch import execute, SMALL, matmul
from examples.latency_step import flight, profile, predict
from examples.plan_check import observe, PROFILES
from test_dag import run_graph
from verify.return_path import audit


class LatencyStepTest(unittest.TestCase):
    def test_lower_bound(self):
        # A constant-job graph for each possible stopping depth. Both
        # outgoing edges agree, so the history cannot change the depth.
        graphs = {
            'row': ('00','0000','000000011011','000000011011100100'),
            'column': ('01','0101','001001011011','001001011011100100'),
        }
        # Index by elapsed pre-load clocks excluding reset and one mandatory
        # decision clock. Entries give latency rotation, step clock and shift.
        witnesses = {
            'row': [(2,546,3)] + [(1,433,2)]*2 + [(1,465,1)]*5,
            'column': [(2,50,3)] + [(0,43,1)]*2 + [(2,71,3)]*2 + [(0,59,1)]*2 + [(0,50,1)],
        }
        for name,images in graphs.items():
            for reads,elapsed in enumerate((0,1,3,5)):
                for delay in (1,2,3):
                    n = elapsed+delay-1
                    j,t,s = witnesses[name][n]
                    # Only the no-read immediate row action needs a different
                    # READY phase. That action is chosen without observing it.
                    blind_row = name=='row' and n==0
                    q = profile(j,4 if blind_row else 0)
                    result = observe(4,5,q,name,program=images[reads],rom='dag',gap=(1,1),
                                     samples=reads,decision_delay=delay,latency_step=(t,s))
                    self.assertEqual(result[0],662 if blind_row else 658)

    def test_same_edge(self):
        p = profile(3,0)
        base,log = flight(p)
        self.assertEqual((base[0],log[:3]),(628,[(41,49),(49,59),(59,64)]))
        for t in (50,56,58,59):
            cost,changed = flight(p,(t,2))
            self.assertEqual((cost[0],changed[:3]),(658,[(41,49),(49,59),(59,69)]))
        cost,changed = flight(p,(60,2))
        self.assertEqual((cost[0],changed[:3]),(598,log[:3]))

    def test_boundaries(self):
        p = profile(3,0)
        base,log = flight(p)
        self.assertEqual(flight(p,(0,2)),flight(profile(1,0)))
        self.assertEqual(flight(p,(log[0][0],2)),flight(profile(1,0)))
        for pair in [(0,0),(59,0),(log[-1][0]+1,2),(10**9,3)]:
            self.assertEqual(flight(p,pair),(base,log))
        self.assertEqual(flight(p,(log[-1][0],2)),predict(p,(log[-1][0],2)))

    def test_period_limits_and_serial(self):
        for mode,period in product(('elastic','serial'),(1,2,64)):
            p = replace(PROFILES[3],latency=tuple(range(1,period+1)),mode=mode)
            for t in (0,1,17,66,10**9):
                observe(2,2,p,'row',samples=2,decision_delay=1,latency_step=(t,period-1))

    def test_reset_and_backpressure(self):
        for policy,mode,cut in product(('tagged','drain'),('elastic','serial'),range(21)):
            run = execute(new=None,watch=False,tap=False,mode=mode,policy=policy,
                          extra=['--check-advance','5','--latency-step',f'{cut},1'])
            audit(run,run['responses'])
            self.assertEqual(run['c'],matmul(*SMALL))
            self.assertEqual(run['advance_watch'],dict(matched=len(run['trace']),first=None))
            if policy=='tagged' and cut==8:
                stale = [(e['cycle'],e['stale']['issued'],e['stale']['ready'])
                         for e in run['trace'] if 'stale' in e]
                self.assertEqual(stale,[(7,2,False),(8,2,True)])

    def test_auditor_rejects_retiming(self):
        run = execute(new=None,watch=False,tap=False,extra=['--latency-step','3,1'])
        audit(run,run['responses'])
        for step in [None,{'clock':2,'shift':1},{'clock':False,'shift':0},
                     {'clock':3,'shift':3},{'shift':1}]:
            with self.assertRaises(ValueError):
                audit(dict(run,latency_step=step),run['responses'])
        broken = deepcopy(run)
        del broken['trace'][7]['stale']
        with self.assertRaises(ValueError):
            audit(broken,broken['responses'])

    def test_invalid(self):
        for step in [(-1,0),(10**9+1,0),(1,-1),(1,4),(True,2),(0,False),[1,2],(3,)]:
            with self.assertRaises(ValueError):
                predict(profile(0,0),step)
        # The run_graph fixture has a one-entry latency table.
        for arg in ['1','-1,0','1000000001,0','1,1','1,0,0','0,','a,b',',1','1,-2']:
            r = run_graph('01','1','--latency-step',arg)
            self.assertEqual((r.returncode,r.stdout),(2,''))
        args = [sys.executable,'-B','examples/latency_step.py','--replay','4','1','2','59']
        self.assertEqual(subprocess.run(args,capture_output=True).returncode,2)
