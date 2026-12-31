"""Certify both minimax peaks by eliminating every strictly better plan."""
from itertools import combinations, product
from math import comb
import subprocess
import unittest

from examples.late_feedback import ROOT, PHASE, EXTRA, source, compile_table, payload
from examples.sample_time import calendar, table, stationary, PERIOD
from examples.calendar_switch import timeline
from test_pause_frontier import optimum

BIN = ROOT/'build/late-feedback'
PLANS = list(combinations(range(19,64),3))
OFFSET = {(j,k):comb(j-19,k) for j in range(19,64) for k in range(1,4)}


def bit(plan):
    return 1 << sum(OFFSET[j,k] for k,j in enumerate(plan,1))


def masks(rows,ideal):
    # Forward propagation. A partial plan of k gaps has a unique colex rank.
    # Appending boundary j shifts every such bit by C(j-19,k+1).
    states = [{PHASE:1},{},{},{}]
    def advance(group,j):
        result = {}
        for now,bits in group.items():
            end = now + rows[j-1][now%PERIOD][3 if j==1 else 1]
            result[end] = result.get(end,0) | bits
        return result
    for j in range(1,65):
        states = [advance(s,j) for s in states]
        if 19<=j<=63:
            for k in range(3,0,-1):
                for end,bits in states[k-1].items():
                    key = end+2
                    states[k][key] = states[k].get(key,0) | (bits << OFFSET[j,k])
    # Each plan ends at exactly one time, so addition is set union here.
    if sum(states[3].values()) != (1<<len(PLANS))-1:
        raise AssertionError('lost a plan')
    return (min(states[3])-PHASE-ideal,
            *(sum(bits for end,bits in states[3].items() if end<PHASE+ideal+limit)
              for limit in (858,732)))


def run(data):
    return subprocess.run([BIN,'--replay'],input=data,text=True,capture_output=True)


class Feedback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = table(),stationary()
        cls.compiled = compile_table(cls.c)
        cls.cases,cls.policy,cls.fixed = cls.compiled

    def test_lower_bounds(self):
        self.assertEqual(sum(map(bit,PLANS)),(1<<14190)-1)
        fixed = -1
        valid = {}
        for (a,b),(ref,delayed,_,_) in self.cases.items():
            rows = calendar(self.c,0,a,b)
            self.assertEqual(optimum(rows,PHASE),ref)
            best,f,v = masks(rows,ref)
            self.assertEqual(best,delayed)
            fixed &= f
            valid[a,b] = v
        self.assertEqual(fixed,0)
        # Grant exact calendar history through t, even if sensing is impossible.
        # Futures in each class must receive the same last two pauses.
        for t in range(19,62):
            groups = {}
            for (a,b),v in valid.items():
                key = min(a,t),min(b,t)
                groups[key] = groups.get(key,-1) & v
            for x in range(19,t+1):
                allowed = sum(bit((x,y,z)) for y,z in combinations(range(t+1,64),2))
                self.assertTrue(any(not v & allowed for v in groups.values()),(x,t))

    def test_pair(self):
        losses = []
        for a,b in ((19,20),(28,36)):
            rows = calendar(self.c,0,a,b)
            ref = optimum(rows,PHASE)
            losses.append([timeline(rows,PHASE,True,p)[-1][2]+1-PHASE-ref for p in PLANS])
        self.assertEqual([sum(v<=588 for v in s) for s in losses],[899,140])
        self.assertEqual(min((max(v),p) for p,v in zip(PLANS,zip(*losses))),(624,(29,42,63)))

    def test_stream_and_peaks(self):
        self.assertEqual(self.fixed,[858,20,40,51])
        actual = {}
        queries,plans = [],[]
        outcomes = []
        for (a,b),(ref,_,duration,elapsed) in self.cases.items():
            rows = calendar(self.c,0,a,b)
            base = timeline(rows,PHASE,True,self.fixed[1:])
            self.assertEqual((base[32][1],base[38][2]+1-PHASE),(duration,elapsed))
            fixed = base[-1][2]+1-PHASE-ref
            cache = {}
            peak = 0
            for i,j in product([None,-2,-1,0,1,2],repeat=2):
                d = duration+i if i is not None else -1
                e = elapsed+j if j is not None else -1
                key = d//16,e//16
                plan = tuple(self.policy[key][1:])
                self.assertTrue(plan[0]==20 and 39<plan[1]<plan[2]<64)
                if plan not in cache:
                    cache[plan] = timeline(rows,PHASE,True,plan)[-1][2]+1-PHASE-ref
                actual[key] = max(actual.get(key,0),cache[plan])
                if d>=0 and e>=0:
                    peak = max(peak,cache[plan])
                queries.append(f'{d} {e}\n')
                plans.append(plan)
            outcomes.append(fixed-peak)
        self.assertEqual(actual,{k:v[0] for k,v in self.policy.items()})
        self.assertEqual([sum((x>0)-(x<0)==k for x in outcomes) for k in (1,0,-1)],[604,127,259])
        for d,e,n,peak in [(1,1,46,732),(0,1,22,750),(1,0,5,858),(0,0,1,858)]:
            values = [v for (x,y),v in actual.items() if (x>=0,y>=0)==(d,e)]
            self.assertEqual((len(values),max(values)),(n,peak))
        result = run(source(self.c)+''.join(queries)+'1 65535\n')
        self.assertEqual(result.returncode,0)
        self.assertEqual([tuple(map(int,s.split())) for s in result.stdout.splitlines()],
                         plans+[(20,40,51)])

    def test_early_switches(self):
        peaks = []
        for a,b in EXTRA:
            rows = calendar(self.c,0,a,b)
            base = timeline(rows,PHASE,True,self.fixed[1:])
            ref = optimum(rows,PHASE)
            keys = {((base[32][1]+i)//16,(base[38][2]+1-PHASE+j)//16)
                    for i,j in product(range(-2,3),repeat=2)}
            plans = [self.policy.get(k,self.policy[-1,-1])[1:] for k in keys]
            peaks.append(max(timeline(rows,PHASE,True,p)[-1][2]+1-PHASE-ref for p in plans))
        self.assertEqual(peaks,[146,630,1072,394,146,274,428])

    def test_direct(self):
        for a,b in ((28,40),(39,43),(23,30)):
            rows = calendar(self.c,0,a,b)
            _,_,d,e = self.cases[a,b]
            for error in (0,1):
                plan = self.policy[d//16,(e+error)//16][1:]
                timeline(rows,PHASE,True,plan,self.c)

    def test_invalid(self):
        data = source(self.c)
        for s in ('','0 '+data,data+'0 200',data+'1 -2',data+'65536 1',data+'1'):
            self.assertEqual(run(s).returncode,2)

    def test_demo(self):
        html = (ROOT/'late-feedback.html').read_text()
        self.assertEqual(html.split('id="data">')[1].split('</script>')[0],payload(self.c,self.compiled))
