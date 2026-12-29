"""Exhaustive controls for matched latency changes and constrained selection."""
from functools import lru_cache
from itertools import combinations, product
import json
import subprocess
import sys
import unittest

from corner_plan import Profile, estimate
from examples.fixed_launch import replay
from examples.latency_pair import options, search
from examples.risk_reference import reference
from launch_risk import paired, rules, masks, frontier, select, table, Rule
from test_fixed_launch import trees


@lru_cache(None)
def costs(d,k,job):
    return table(d,k,job)


class RiskTest(unittest.TestCase):
    def test_clock_grid(self):
        # Independent absolute cut pairs. Include both shifts before a
        # grant, coincident grants, a finished peer and changes at commit.
        for mode in ('serial','elastic'):
            p = Profile('101',(1,3),mode)
            result = paired(2,1,'row',p)
            for j in (0,1):
                q = Profile('101',p.latency[j:]+p.latency[:j],mode)
                def scenario(cuts):
                    return tuple(estimate(2,1,'row',q,decision_delay=n+1,
                                          **options(cuts)).cycles for n in (0,3,7))
                base = scenario(())
                one = [scenario(((t,1),)) for t in range(max(base)+1)]
                last = max(map(max,one))
                pairs = [scenario(((a,1),(b,1))) for a,b in combinations(range(last+1),2)]
                if j==0:
                    runs = []
                runs.extend([base]+one+pairs)
            for idx,n in enumerate((0,3,7)):
                self.assertEqual(result[n][0].value,max(t[idx] for t in runs))
                self.assertEqual(result[n][1].value,max(t[idx]-t[0] for t in runs))

    def test_independent_schedules(self):
        for i,row in enumerate(costs(2,1,'row')):
            expected,_ = reference(2,1,'row',i)
            self.assertEqual([[a.value,b.value] for a,b in row],expected)

    def test_tree_search(self):
        self.assertEqual(set(masks()),{m for m,_ in trees()})
        for d,k,job in [(2,1,'row'),(2,3,'column'),(4,3,'row')]:
            data = costs(d,k,job)
            results = rules(data)
            # Use complete history to depth tables, without walking masks.
            oracle = []
            for (mask,depths),delay in product(trees(),(1,2,3)):
                rows = []
                for i,a,b in product(range(5),range(2),range(2)):
                    ticks = [0,1,2+a,3+a+b]
                    bits = ''.join('10001'[(t+i)%5] for t in ticks[1:])
                    n = ticks[depths[int(bits,2)]]+delay-1
                    rows.append(data[i][n])
                oracle.append(Rule(max(x.value for x,y in rows),
                                   max(0,max(y.value for x,y in rows)),mask,delay))
            self.assertEqual(results,sorted(oracle))
            for cap in range(max(r.loss for r in oracle)+2):
                self.assertEqual(select(frontier(results),cap),min(r for r in oracle if r.loss<=cap))

    def test_boundaries(self):
        scores = rules(costs(2,1,'row'))
        self.assertEqual(frontier(scores),[(176,0,0,1),(172,52,5,2),(170,54,0,2)])
        self.assertEqual([select(scores,c).finish for c in (0,51,52,53,54,1000)],
                         [176,176,172,172,170,170])
        self.assertEqual(frontier(rules(costs(2,3,'column'))),[(292,0,0,1),(290,74,5,2)])
        self.assertEqual(frontier(rules(costs(4,3,'row'))),[(520,0,0,1),(514,60,3,2)])

    def test_three_counterexamples(self):
        # READY rotation 1. Each entry covers a subset of load times
        # 3..9. The baseline starts on clock 2 and finishes at 212.
        cases = [((3,4),0,((18,3),(63,1))),
                 ((7,8),0,((45,3),(79,1))),
                 ((5,6,9),2,((33,1),(79,1)))]
        count = 0
        for (mask,depths),delay,g in product(trees(),(1,2,3),('00','01','10','11')):
            if (mask,delay)==(0,1):
                continue
            a,b = map(int,g)
            ticks = [0,1,2+a,3+a+b]
            bits = ''.join('00011'[t%5] for t in ticks[1:])
            start = 1+delay+ticks[depths[int(bits,2)]]
            j,cuts = next((j,c) for starts,j,c in cases if start in starts)
            fixed = replay(j,1,g,0,1,cuts)
            candidate = replay(j,1,g,mask,delay,cuts)
            self.assertEqual((fixed['end'],candidate['start'],candidate['end']),(212,start,286))
            count += 1
        self.assertEqual(count,308)

    def test_no_change_and_single_change(self):
        for p in (Profile('101',(3,)),Profile('1101',(2,1,4),'serial',True)):
            for b in (0,1):
                row = paired(2,1,'column',p,b)
                for n,(peak,loss) in enumerate(row):
                    values = []
                    for phase in range(len(p.latency)):
                        q = Profile(p.response,p.latency[phase:]+p.latency[:phase],p.mode,p.stalls)
                        values.append(search(q,2,1,'column',n+2)[b][0])
                    self.assertEqual(peak.value,max(values))
                    self.assertLessEqual(max(len(w.cuts) for w in (peak,loss)),b)
                    if not n:
                        self.assertEqual(loss.value,0)

    def test_invalid_and_cli(self):
        for value in (-1,False,2.5,'10'):
            with self.assertRaises(ValueError):
                select([],value)
        with self.assertRaises(ValueError):
            select([Rule(290,74,5,2)],73)
        for b in (-1,3,True):
            with self.assertRaises(ValueError):
                table(2,1,'row',b)
        args = [sys.executable,'-B','launch_risk.py','2','1','row']
        self.assertEqual(subprocess.run(args+['-1'],capture_output=True).returncode,2)
        parsed = json.loads(subprocess.check_output(args+['52']))
        self.assertEqual(parsed['selected'],dict(finish=172,loss=52,mask=5,delay=2))
