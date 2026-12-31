"""Check achievable costs and rule out any better policy with no future access."""
from itertools import combinations, product
import subprocess
import unittest

from examples.late_feedback import ROOT, PHASE, source, compile_table, table, stationary
from examples.sample_time import calendar
from examples.calendar_switch import timeline
from test_pause_frontier import optimum

BINARY = ROOT/'build/late-feedback'
WORLDS = [(28,38),(28,40),(38,41),(39,41),(39,45)]
ERRORS = (None,-2,-1,0,1,2)


def common(left,right,job):
    # A causal controller must take identical actions through the last job
    # shared by these two histories, even if it senses every memory mode.
    def project(plans):
        return {tuple(i for i in plan if i<=job) for plan in plans}
    return project(left) & project(right)


def choices(costs,bound):
    a,b,c,d,e = [{p for p,v in row.items() if v<=bound} for row in costs]
    left = common(a,b,38)
    right = common(c,common(d,e,41),38)
    return len(left),len(right),common(left,right,28)


def sensor(value,error):
    return -1 if error is None else value+error


def actions(rows,p,policy,errors):
    # Sample on a trace with no final gap before any possible request.
    base = timeline(rows,p,True,(20,62,63))
    d = sensor(base[32][1],errors[0])
    e = sensor(base[38][2]+1-p,errors[1])
    key = d//16,e//16
    original = policy.get(key,policy[-1,-1])[1:]
    job = {(57,2196):47,(57,2197):47,(57,2199):48,(55,2207):55}.get(key,0)
    report = -1
    plan = original.copy()
    if job:
        trace = timeline(rows,p,True,(20,original[1],63))
        report = sensor(trace[job-1][1],errors[2])
        if report!=-1:
            if job==47:
                plan[2] = 50 if report//16 in (58,59) else 62
            elif job==48:
                plan[2] = 54 if report<=886 else 59
            else:
                plan[2] = 62 if report<=886 else 60
        if plan[:2]!=original[:2] or min(plan[2],original[2])<=job:
            raise AssertionError('changed the past')
    return (d,e,job,report),tuple(plan),tuple(original)


class Causal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = table(),stationary()
        cls.cases,cls.policy,_ = compile_table(cls.c)
        cls.data = source(cls.c)

    def replay(self,text):
        return subprocess.run([BINARY,'--adaptive'],input=self.data+text,
                              text=True,capture_output=True)

    def test_no_future_information(self):
        costs = []
        for a,b in WORLDS:
            rows = calendar(self.c,0,a,b)
            ideal = optimum(rows,PHASE)
            costs.append({p:timeline(rows,PHASE,True,p)[-1][2]+1-PHASE-ideal
                          for p in combinations(range(19,64),3)})
        self.assertEqual(choices(costs,709),(81,30,set()))
        self.assertEqual(choices(costs,710),(84,32,{(),(19,),(20,),(21,)}))

    def test_all_reports(self):
        requests,answers = [],[]
        outcomes,asked = [],set()
        peaks = {}
        for (a,b),(ideal,*_) in self.cases.items():
            rows = calendar(self.c,0,a,b)
            before = after = 0
            cache = {}
            def loss(plan):
                if plan not in cache:
                    cache[plan] = timeline(rows,PHASE,True,plan)[-1][2]+1-PHASE-ideal
                return cache[plan]
            for i,j in product(ERRORS,repeat=2):
                probe = actions(rows,PHASE,self.policy,(i,j,None))
                for k in ERRORS if probe[0][2] else (None,):
                    q,plan,old = probe if k is None else actions(rows,PHASE,self.policy,(i,j,k))
                    requests.append('%d %d %d %d\n'%q)
                    answers.append(plan)
                    if q[2]:
                        asked.add((a,b))
                    if k is None:
                        self.assertEqual(plan,old)
                    if k is None and q[2]:
                        continue
                    key = (i is None,j is None)
                    peaks[key] = max(peaks.get(key,0),loss(plan))
                    if not any(key):
                        before = max(before,loss(old))
                        after = max(after,loss(plan))
            outcomes.append(before-after)
        result = self.replay(''.join(requests))
        self.assertEqual(result.returncode,0)
        self.assertEqual([tuple(map(int,line.split())) for line in result.stdout.splitlines()],answers)
        self.assertEqual(peaks,{(False,False):710,(True,False):750,(False,True):858,(True,True):858})
        self.assertEqual([sum((v>0)-(v<0)==k for v in outcomes) for k in [1,0,-1]],[276,511,203])
        print(len(requests),'C++ streams,',len(asked),'pairs requesting a third report')

    def test_protocol(self):
        for row in ['924 35151 48 944','924 35151 0 -1','924 35151 47 0',
                    '924 35151 47 65536','-1 -1 0 44','884 35325 55']:
            self.assertEqual(self.replay(row+'\n').returncode,2)
        text = ''
        expected = []
        for d,e,t,edges in [(924,35151,47,[(927,62),(928,50),(959,50),(960,62)]),
                            (924,35191,48,[(886,54),(887,59)]),
                            (884,35325,55,[(886,62),(887,60)])]:
            for report,z in edges:
                text += f'{d} {e} {t} {report}\n'
                expected.append(z)
        actual = self.replay(text)
        self.assertEqual([int(line.split()[-1]) for line in actual.stdout.splitlines()],expected)

    def test_transfer(self):
        raw = subprocess.check_output([BINARY,'--audit'],text=True,input=self.data)
        self.assertEqual(raw.splitlines(),[
            'design 990 276 511 203 0 732 2017 28 40 710 2017 28 35',
            'other 2089890 19757 2050093 20040 1612069 1658 36 57 63 1658 36 57 63',
            'early 901 0 860 41 288 1188 2017 2 5 1188 2017 2 5'])
        for p,a,b,target in [(2017,28,35,710),(36,57,63,1658),(2017,2,5,1188),
                             (2017,39,43,460),(2017,33,47,476),(2017,28,40,700)]:
            rows = calendar(self.c,0,a,b)
            ideal = optimum(rows,p)
            plans = {actions(rows,p,self.policy,err)[1] for err in product(range(-2,3),repeat=3)}
            self.assertEqual(max(timeline(rows,p,True,plan,self.c)[-1][2]+1-p-ideal
                                 for plan in plans),target)
