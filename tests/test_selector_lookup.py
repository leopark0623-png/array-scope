"""Timing and protocol limits of the synchronous selector model."""
import json
import unittest

from dag_plan import Profile, candidates, frontier
from examples.plan_check import PROFILES, observe
from test_dag import run_graph


class LookupTest(unittest.TestCase):
    def test_reject_and_repair(self):
        profile = PROFILES[2]
        old, image = frontier(candidates(2,2,profile))[-1]
        self.assertEqual(old.worst,182)
        # Clock 0 is reset. 11000 yields 100 at 1,2,3 and 101 at 1,3,5.
        a = run_graph(image.bits,'1000')
        b = run_graph(image.bits,'1000','--lookup-gap','0')
        self.assertEqual(a.returncode,0)
        self.assertEqual(a.stdout,b.stdout)
        self.assertEqual(json.loads(a.stdout)['launch_choice'],'R')
        result = run_graph(image.bits,'1000','--lookup-gap','1')
        self.assertEqual((result.returncode,result.stdout),(2,''))
        self.assertIn('101 at clock 5',result.stderr)
        for gaps in [(1,),(0,1),(1,0,1)]:
            x,r = frontier(candidates(2,2,profile,gaps=gaps))[-1]
            self.assertEqual((x.worst,r.bits),(194,'01'))

    def test_exact_idle_trace(self):
        # Full depth with equal child addresses on every branch.
        for bits,n in [('00',0),('0000',1),('000000011011',2),('000000011011100100',3)]:
            for gap in (0,1,8):
                r = run_graph(bits,'00101','--lookup-gap',str(gap))
                self.assertEqual(r.returncode,0,r.stderr)
                trace = json.loads(r.stdout)['trace']
                phases = ['reset']
                for j in range(n):
                    if j:
                        phases.extend(['lookup']*gap)
                    phases.append('sample')
                phases.append('decide')
                self.assertEqual([e['phase'] for e in trace[:len(phases)]], phases)
                self.assertEqual(trace[len(phases)]['phase'],'load')
                for i,e in enumerate(trace):
                    if e['phase']=='sample':
                        self.assertEqual(e['sample_ready'],'100101'[i%6]=='1')
                    else:
                        self.assertNotIn('sample_ready',e)
                    if e['phase']=='lookup':
                        self.assertFalse(e['valid'] or e['ready'] or e['data'] or
                                         e.get('response') or e.get('grants'))

    def test_ignore_intermediate_levels(self):
        bits='000001011011'
        for h in ('001','011'):
            r=run_graph(bits,h,'--lookup-gap','1')
            self.assertEqual(json.loads(r.stdout)['launch_choice'],'C')

    def test_repeated_period_and_other_gaps(self):
        p=Profile('010101',(1,7,2),'elastic',True,'10','01','101')
        for gap in (2,8):
            seen=[]
            a=observe(3,4,p,'row',program='000000011011100100',rom='dag',
                      recorded=seen,samples=3,gap=gap,decision_delay=0)
            self.assertEqual(seen,list('101'))
            self.assertEqual(a,observe(3,4,p,'row',samples=3+2*gap))

    def test_bad_input(self):
        for gap in (-1,9,True,0.5):
            with self.assertRaises(ValueError):
                list(candidates(2,2,gaps=(gap,)))
        for gaps in [(),None,'1']:
            with self.assertRaises(ValueError):
                list(candidates(2,2,gaps=gaps))
        for x in ('-1','9','1.5','bad'):
            self.assertEqual(run_graph('01','001','--lookup-gap',x).returncode,2)
        from test_rom import execute
        self.assertEqual(execute('10','101','--lookup-gap','1').returncode,2)
