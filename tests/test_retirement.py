"""Check the commit boundary, packet lifetime and ownership after a reset."""
from copy import deepcopy
import json
from random import Random
import subprocess
import unittest

from examples import retirement as r
from examples.response_restart import grant, DEMO
from test_model import operands
from verify.return_path import audit


class Retirement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['make','build/flight'],check=True,stdout=subprocess.PIPE)

    def test_tie_and_one_clock_later(self):
        tied = r.replay(13,reply=r.SPARSE)
        later = r.replay(14,reply=r.SPARSE)
        self.assertEqual(tied['trace'][24]['stale']['issued'],11)
        self.assertEqual(later['trace'][24]['response']['issued'],23)
        self.assertEqual(tied['transaction']['commit_cycle'],91)
        self.assertEqual(later['transaction']['commit_cycle'],27)
        self.assertEqual(tied['retirement'],dict(quiet_cycle=91,edges=[]))
        self.assertEqual(later['retirement']['quiet_cycle'],88)
        self.assertEqual(tied['c'],later['c'])
        self.assertEqual(later['c'],[[-16256]])
        self.assertEqual(later['return_path']['outstanding'],11)
        self.assertEqual(later['return_path']['drop'],-1)
        held = later['trace'][27]['stale']
        self.assertFalse(held['ready'])
        for t,row in enumerate(later['retirement']['edges'],28):
            self.assertEqual(row,{**held,'cycle':t,'visible':2,'ready':t==88})

    def test_arrival_and_ready_are_distinct(self):
        run = r.replay(64)
        self.assertEqual(r.summary(run)['states'],'I'*47+'H'*5+'D')
        self.assertEqual(run['retirement']['edges'][4],dict(cycle=32,ready=True,visible=2))
        self.assertEqual(run['stats']['cycles'],28)
        self.assertEqual(run['retirement']['quiet_cycle'],80)

    def test_same_edge_and_next_edge(self):
        for lag,states in [(16,''),(17,'D')]:
            run = r.replay(lag,reply='1')
            self.assertEqual(run['transaction']['commit_cycle'],25)
            self.assertEqual(r.summary(run)['states'],states)
            self.assertEqual(r.summary(run)['drop'],9+lag)

    def test_drain(self):
        pair = r.compare(64)
        self.assertEqual(pair['drain']['quiet'],91)
        self.assertEqual(pair['drain']['first'],pair['drain']['drop'])
        self.assertEqual(pair['tagged']['commit'],27)
        self.assertEqual(pair['tagged']['quiet'],80)

    def test_invalid_or_disabled(self):
        _,latency = r.pattern(4,r.DEFAULT,64,r.SIGNED)
        args = r.arguments(4,r.DEFAULT,latency,'tagged',12)
        def invoke(cmd):
            return subprocess.run(cmd,input=r.encode(*r.SIGNED)*2,capture_output=True,
                                  text=True,timeout=10)
        self.assertEqual(invoke(args).stdout,invoke([*args,'--trace-retirement','0']).stdout)
        for cmd in (args[:-2]+['--trace-retirement','1'],args+['--trace-retirement','2'],
                    args+['--trace-retirement','1']*2):
            proc = invoke(cmd)
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
            self.assertIn('Input error',proc.stderr)

    def test_latched_latency(self):
        # Shift subsequent grants at reset. The old packet keeps its due clock.
        _,latency = r.pattern(4,r.DEFAULT,64,r.SIGNED)
        args = r.arguments(4,r.DEFAULT,latency,'tagged',12)
        out = json.loads(subprocess.check_output([*args,'--trace-retirement','1',
                         '--latency-step','12,1'],input=r.encode(*r.SIGNED)*2,text=True))
        audit(out,out['responses'])
        self.assertEqual(out['retirement']['quiet_cycle'],80)

    def test_corrupted_tail(self):
        original = r.replay(64)
        for fault in ('quiet','lost','extra','early','data','owner','ready','generation','clock','commit'):
            out = deepcopy(original)
            tail = out['retirement']
            edges = tail['edges']
            if fault=='quiet': tail['quiet_cycle'] += 1
            if fault=='lost': edges.pop()
            if fault=='extra': edges.append(edges[-1])
            if fault=='early': edges[0].update(issued=11,lanes=[[0,-128],[2,127]])
            if fault=='data': edges[-2]['lanes'][1][1] = -127
            if fault=='owner': edges[-1]['issued'] = 23
            if fault=='ready': edges[-1]['ready'] = False
            if fault=='generation': edges[-1]['visible'] = 1
            if fault=='clock': edges[-2]['cycle'] -= 1
            if fault=='commit': out['stats']['cycles'] = 81
            with self.assertRaises(ValueError,msg=fault):
                audit(out,out['responses'])

    def test_seeded_short_jobs(self):
        rng = Random(240)
        for i in range(64):
            job = operands(1,rng.randint(1,3),rng.randint(1,2),rng)
            mask = '0'*rng.randint(0,20)+'1'+'0'*rng.randint(0,20)
            width = rng.choice((1,2,4))
            issue = grant(width,('10',mask),DEMO,job,0)
            lag = rng.randint(1,64)
            run = r.replay(lag,reply=mask,width=width,job=job)
            tail = run['retirement']
            commit = len(run['trace'])-1
            expected = commit
            if run['return_path']['outstanding']>=0:
                t = max(commit+1,issue+lag)
                expected = t+(mask.index('1')-t)%len(mask)
            self.assertEqual(tail['quiet_cycle'],expected,i)
