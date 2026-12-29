"""Limits of the hidden latency model and an independent per-tree check."""
from dataclasses import replace
import subprocess
import sys
import unittest

from dag_plan import alignments, candidates, frontier, timed_frontier
from examples.plan_check import PROFILES, observe
from examples.selector_jitter import SPANS


def plans(k,p,j):
    return timed_frontier((t,frontier(candidates(4,k,p,t,gaps=(0,1),variable=True,
                                                latency_phase=j))) for t in (1,2,3))


class PhaseTest(unittest.TestCase):
    def test_known_vs_hidden(self):
        for k,index,expected in [(5,2,[608,622,610,628,628]),(4,3,[404,396])]:
            p = PROFILES[index]
            known = [plans(k,p,j)[-1][0].worst for j in range(len(p.latency))]
            common = plans(k,p,None)[-1][0].worst
            if index==2:
                self.assertEqual(known+[common],expected)
            else:
                self.assertEqual([common,max(known)],expected)

    def test_each_policy_has_one_timing(self):
        # The maximum must be taken before selecting the winning graph.
        p = PROFILES[0]
        def choices(j):
            return {x.tree:x.worst for x in candidates(4,5,p,2,gaps=(0,1),variable=True,
                                                      latency_phase=j)}
        known = [choices(j) for j in range(len(p.latency))]
        self.assertEqual(choices(None),{tree:max(v[tree] for v in known) for tree in known[0]})

    def test_control_and_trace(self):
        q = replace(PROFILES[2],latency=(9,7,1,2),response='00011')
        for bits,t,reads,total,start in [('001001011001',2,2,652,(45,53)),('01',1,0,592,(41,48))]:
            trace = []
            result = observe(4,5,q,'column',samples=reads,program=bits,rom='dag',gap=(1,1),
                             decision_delay=t,packet_log=trace)
            control = []
            self.assertEqual(result,observe(4,5,q,'column',samples=3 if reads else 0,
                                            decision_delay=t,packet_log=control))
            self.assertEqual(trace,control)
            self.assertEqual((result[0],trace[0],len(trace)),(total,start,result[1]))

    def test_repeated_latency_and_limits(self):
        for pattern in [(1,), (1,64,1,64), (2,)*64]:
            p = replace(PROFILES[1],latency=pattern)
            self.assertEqual(alignments(p,None),tuple(dict.fromkeys(
                pattern[j:]+pattern[:j] for j in range(len(pattern)))))
            self.assertEqual(list(candidates(3,1,p)),list(candidates(3,1,p,latency_phase=0)))
            self.assertEqual(alignments(p,len(pattern)-1),(pattern[-1:]+pattern[:-1],))
            if len(set(pattern))==1:
                self.assertEqual(list(candidates(3,1,p)),list(candidates(3,1,p,latency_phase=None)))
            for j in (-1,len(pattern),True,1.0,'all'):
                with self.assertRaises(ValueError):
                    list(candidates(3,1,p,latency_phase=j))

    def test_cli(self):
        args = [sys.executable,'-B','dag_plan.py','4','5','--variable','--gaps','0,1',
                '--pad','3','--latency-phase']
        for j,last in [('all','2 628 C 01 1'),('0','12 608 00C,01C,1C 001001011001 2')]:
            self.assertEqual(subprocess.check_output(args+[j],text=True).splitlines()[-1],last)
        for j in ('-1','4','1.0','unknown'):
            r = subprocess.run(args+[j],capture_output=True,text=True)
            self.assertEqual((r.returncode,r.stdout),(2,''))
            self.assertNotIn('Traceback',r.stderr)
