"""Independent clock pairs, reset traffic and a matching launch lower bound."""
from dataclasses import replace
from itertools import combinations, product
import unittest

from corner_plan import Profile, estimate
from examples.input_watch import execute, SMALL, matmul
from examples.latency_pair import profile, search, replay, observe, options
from test_dag import run_graph
from verify.return_path import audit


class LatencyPairTest(unittest.TestCase):
    def test_clock_pairs(self):
        # Cover all ordered clock pairs up to a no-effect tail. For each
        # packet history, spend one C++ replay on its first representative.
        for mode,job in product(('serial','elastic'),('row','column')):
            p = Profile('101',(1,3),mode)
            def plan(*cuts):
                events = []
                cost = estimate(2,1,job,p,decision_delay=1,events=events,**options(cuts))
                return cost,tuple(e[1:] for e in events if e[0]=='packet')

            base = plan()[0].cycles
            one = max(plan((t,1))[0].cycles for t in range(base+1))
            seen = set()
            for a,b in combinations(range(one+1),2):
                cuts = ((a,1),(b,1))
                key = plan(*cuts)
                if key not in seen:
                    log = []
                    result = observe(2,1,p,job,decision_delay=1,packet_log=log,**options(cuts))
                    self.assertEqual((result,tuple(log)),key)
                    seen.add(key)
            expected = [base,one,max(key[0].cycles for key in seen)]
            results = search(p,2,1,job)
            self.assertEqual([t for t,_ in results],expected)
            for t,cuts in results:
                self.assertEqual(plan(*cuts)[0].cycles,t)
            if mode=='elastic' and job=='row':
                self.assertEqual(expected,[56,59,61])

    def test_lower_bound(self):
        # READY rotation zero, waits (1,1). An immediate row decision
        # with delay one has no observations and also faces rotation two.
        graphs = {
            'row': ('00','0000','000000011011','000000011011100100'),
            'column': ('01','0101','001001011011','001001011011100100'),
        }
        witnesses = {
            'row': [(3,463,1,578,1)]+[(1,433,1,599,3)]*2+
                   [(1,484,3,589,3)]*4+[(3,475,1,590,1)],
            'column': [(2,59,3,605,1)]+[(1,604,3,629,1)]*2+
                      [(2,139,3,605,1)]*2+[(0,149,1,605,1)]*2+[(3,155,2,605,1)]
        }
        for job,images in graphs.items():
            for reads,elapsed in enumerate((0,1,3,5)):
                for delay in (1,2,3):
                    n = elapsed+delay-1
                    j,t,s,u,r = witnesses[job][n]
                    blind = job=='row' and n==0
                    p = profile(j,2 if blind else 0)
                    cost = observe(4,5,p,job,program=images[reads],rom='dag',gap=(1,1),
                                   samples=reads,decision_delay=delay,latency_step=(t,s),
                                   latency_step2=(u,r))
                    self.assertGreaterEqual(cost[0],676 if not blind else 674)

    def test_moving_boundary(self):
        p = profile(3,0)
        a,b,c = [replay(p,'column',cuts) for _,cuts in search(p)]
        self.assertEqual([a['end'],b['end'],c['end']],[628,658,676])
        self.assertEqual(a['log'][-1][0],597)
        self.assertEqual(c['cuts'],((59,2),(605,1)))
        self.assertEqual(b['log'][:53],c['log'][:53])
        self.assertEqual((b['log'][53],c['log'][53]),((605,609),(605,614)))
        self.assertLess(replay(p,'column',((59,2),(606,1)))['end'],676)

    def test_compose(self):
        p = profile(3,0)
        def run(*cuts):
            r = replay(p,'column',cuts)
            return r['end'],r['log']
        self.assertEqual(run((50,2),(59,3)),run((59,1)))
        self.assertEqual(run((50,2),(59,2)),run())
        self.assertEqual(run((59,2),(10**9,1)),run((59,2)))
        for mode in ('elastic','serial'):
            q = replace(p,latency=tuple(range(1,65)),mode=mode)
            observe(2,2,q,'row',latency_step=(0,63),latency_step2=(1,63))

    def test_held(self):
        for policy,mode,t in product(('tagged','drain'),('elastic','serial'),range(4,21)):
            run = execute(new=None,watch=False,tap=False,mode=mode,policy=policy,
                          extra=['--check-advance','5','--latency-step2',f'{t},1',
                                 '--latency-step','3,2'])
            audit(run,run['responses'])
            self.assertEqual(run['c'],matmul(*SMALL))
            self.assertEqual(run['advance_watch'],dict(matched=len(run['trace']),first=None))
            if policy=='tagged' and mode=='elastic' and t==8:
                self.assertFalse(run['trace'][7]['stale']['ready'])
                self.assertTrue(run['trace'][8]['stale']['ready'])
                self.assertEqual(run['trace'][11]['response']['issued'],6)
                for second in [None,dict(clock=3,shift=1),dict(clock=6,shift=1),
                               dict(clock=8,shift=3),dict(clock=8,shift=True)]:
                    with self.assertRaises(ValueError):
                        audit(dict(run,latency_step2=second),run['responses'])

    def test_invalid(self):
        for first,second in [(None,(3,0)),((4,0),(4,0)),((4,0),(3,0)),
                             ((4,0),(10**9+1,0)),((4,0),(5,1))]:
            with self.assertRaises(ValueError):
                estimate(2,1,'row',Profile(latency=(1,)),latency_step=first,latency_step2=second)
            args = [] if first is None else ['--latency-step','4,0']
            r = run_graph('01','1',*args,'--latency-step2','%d,%d'%second)
            self.assertEqual((r.returncode,r.stdout),(2,''))
