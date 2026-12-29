"""Exercise per-read waits, failure diagnostics and static launch padding."""
from dataclasses import replace
import json
import subprocess
import sys
import unittest
from itertools import product

from dag_plan import candidates, frontier, timed_frontier
from examples.plan_check import PROFILES, observe
from test_dag import run_graph
from test_rom import execute


class JitterTest(unittest.TestCase):
    def test_missed_bound_and_recovery(self):
        p = PROFILES[3]
        def plan(variable,delay):
            return frontier(candidates(2,3,p,delay,gaps=(0,1),variable=variable))
        x,rom = plan(False,1)[-1]
        self.assertEqual((x.worst,rom.size),(212,18))
        # With waits (1,0) all four possible stopping times miss 212,
        # even if we knew the phase in advance.
        for action,expected in [('row',[224,224,224,224]),('column',[216]*4)]:
            self.assertEqual([observe(2,3,p,action,samples=n,decision_delay=1)[0]
                              for n in (0,1,3,4)],expected)
        for pair,prefix,end in [((0,1),'11',184),((1,0),'100',216)]:
            seen = []
            actual = observe(2,3,p,'column',samples=len(prefix),program=rom.bits,
                             rom='dag',gap=pair,recorded=seen,decision_delay=1)
            self.assertEqual((''.join(seen),actual[0]),(prefix,end))
        self.assertEqual(plan(True,1)[-1][0].worst,216)
        a,b,t = timed_frontier((t,plan(True,t)) for t in (3,2,1))[-1]
        self.assertEqual((a.worst,b.bits,t),(212,'01',3))
        self.assertEqual(observe(2,3,p,'column',program=b.bits,rom='dag',
                                 gap=(1,0),decision_delay=t)[0],184)

    def test_later_grant_earlier_response(self):
        for delay,grant,accept,total in [(1,11,21,216),(3,13,18,184)]:
            detail = {}
            t,n,_ = observe(2,3,PROFILES[3],'column',program='01',rom='dag',gap=(1,0),
                            decision_delay=delay,detail=detail)
            self.assertEqual((t,n,detail['grant'],detail['accept']),(total,20,grant,accept))

    def test_clocks_and_early_stop(self):
        for first,second in product((0,1,8),repeat=2):
            for n,bits in enumerate(('00','0000','000000011011','000000011011100100')):
                r = run_graph(bits,'01010','--lookup-gaps',f'{first},{second}')
                self.assertEqual(r.returncode,0,r.stderr)
                trace = json.loads(r.stdout)['trace']
                reads = [1,2+first,3+first+second][:n]
                self.assertEqual([(e['cycle'],e['sample_ready']) for e in trace if 'sample_ready' in e],
                                 [(t,t%2==0) for t in reads])
                end = reads[-1] if reads else 0
                self.assertEqual(sum(e['phase']=='lookup' for e in trace),end-n)
                self.assertEqual([e['phase'] for e in trace[end+1:end+3]],['decide','load'])
                if first==second:
                    self.assertEqual(r.stdout,run_graph(bits,'01010','--lookup-gap',str(first)).stdout)

    def test_rejection_clock(self):
        bits = '000001011001000010101101100110'
        for pair,mask,t in [('1,0','1001',4),('0,1','1001',4),('8,8','1'+'0'*17+'1',19)]:
            r = run_graph(bits,mask,'--lookup-gaps',pair)
            self.assertEqual((r.returncode,r.stdout),(2,''))
            self.assertIn(f'101 at clock {t}',r.stderr)
        r = run_graph('1010','0','--lookup-gaps','8,8')
        self.assertIn('0 at clock 1',r.stderr)

    def test_invalid(self):
        for arg in ['1','-1,0','1,9','1,2,3','0,','1.0,1',',1','a,b']:
            self.assertEqual(run_graph('01','1','--lookup-gaps',arg).returncode,2)
        for other in ['--lookup-gap','--lookup-gaps']:
            self.assertEqual(run_graph('01','1',other,'0' if other=='--lookup-gap' else '1,1',
                                       '--lookup-gaps','0,1').returncode,2)
        self.assertEqual(execute('10','101','--lookup-gaps','0,0').returncode,2)
        with self.assertRaises(ValueError):
            list(candidates(2,3,variable=1))

    def test_cli(self):
        args = [sys.executable,'-B','dag_plan.py','2','3','--serial-example','--gaps','0,1',
                '--variable','--pad','3']
        self.assertEqual(subprocess.check_output(args,text=True).splitlines()[-1],'2 212 C 01 3')
        for extra in [['--delay','2'],['--response','01'],['--pad','0']]:
            self.assertEqual(subprocess.run(args+extra,capture_output=True).returncode,2)

    def test_unseen_latency_alignment(self):
        p = PROFILES[2]
        x,rom,t = timed_frontier(
            (t,frontier(candidates(4,5,p,t,gaps=(0,1),variable=True))) for t in (1,2,3))[-1]
        self.assertEqual((x.worst,rom.bits,t),(608,'001001011001',2))
        for shift,worst,misses in [(0,608,0),(1,646,12),(2,626,8),(3,652,12)]:
            results = []
            for i,a,b in product(range(5),range(2),range(2)):
                q = replace(p,latency=p.latency[shift:]+p.latency[:shift],
                            response=p.response[i:]+p.response[:i])
                samples = 1 if q.response[1]=='1' else 2
                run = observe(4,5,q,'column',program=rom.bits,rom='dag',gap=(a,b),
                              samples=samples,decision_delay=t)
                control = observe(4,5,q,'column',samples=1 if samples==1 else 2+a,
                                  decision_delay=t)
                self.assertEqual(run,control)
                results.append(run[0])
            self.assertEqual((max(results),sum(r>x.worst for r in results)),(worst,misses))

    def test_single_gap(self):
        for g in (0,1,8):
            self.assertEqual(list(candidates(2,3,gaps=(g,g),variable=True)),
                             list(candidates(2,3,gaps=(g,))))
