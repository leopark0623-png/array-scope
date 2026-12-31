"""Check the extra timing bit, the collision certificate and the full sweep."""
from itertools import product
import json
import subprocess
import unittest

from examples.calendar_switch import timeline
from examples.late_feedback import ROOT, source, stationary, table
from examples.sample_time import calendar
from examples.window_pair import dataset, PLANS
from test_pause_frontier import optimum

BINARY = ROOT/'build/late-feedback'
KEYS = {(57,v) for v in [2241,2242,2243,2246,2247,2248,2249,2253]}
KEYS.update((60,v) for v in (2249,2250,2251))


class Window(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = table(),stationary()
        cls.data = source(cls.c)

    def execute(self,records,mode='--windowed'):
        return subprocess.check_output([BINARY,mode],text=True,
                                       input=self.data+records).splitlines()

    def test_certificate(self):
        pair = dataset(optimum)
        page = (ROOT/'window-pair.html').read_text(encoding='utf-8')
        self.assertEqual(json.loads(page.split('id="data">')[1].split('</script>')[0]),pair)
        for case,span in zip(pair,[26868,26688],strict=True):
            e = case['elapsed']
            self.assertEqual((e[32]-e[31],e[38],e[34]-e[5]),(924,35966,span))
        x,y = (case['loss'] for case in pair)
        feasible = [v for u,v in zip(x,y,strict=True) if u<=1570]
        self.assertEqual((len(x),len(feasible),min(feasible)),(276,149,866))
        self.assertEqual(min(y),668)
        self.assertEqual((x[PLANS.index((43,57))],y[PLANS.index((40,51))]),(1288,668))

    def test_intervals_and_missing(self):
        requests = {(57,2196):47,(57,2197):47,(57,2199):48,(55,2207):55}
        base,records,apply = [],[],[]
        for d,e in product([-1,*range(54,62)],[-1,*range(2140,2384)]):
            job = requests.get((d,e),0)
            first = -1 if d<0 else d*16
            second = -1 if e<0 else e*16
            for span in [-1,26839,26840,26871,26872,65535]:
                sample = 940 if job else -1
                base.append(f'{first} {second} {job} {sample}\n')
                records.append(f'{first} {second} {span} {job} {sample}\n')
                apply.append((d,e) in KEYS and 26840<=span<=26871)
        old = self.execute(''.join(base),'--guarded')
        new = self.execute(''.join(records))
        self.assertEqual(len(old),len(apply))
        for original,actual,change in zip(old,new,apply,strict=True):
            if change:
                self.assertEqual(original.split(),['20','40','51'])
                self.assertEqual(actual.split(),['20','43','57'])
            else:
                self.assertEqual(actual,original)

    def test_errors(self):
        for line in ['924 35966 0 0 -1','924 35966 65536 0 -1','924 35966 -2 0 -1',
                     '924 35966 26868 47 924','924 35966 26868 0','924 35966 26868 0 4']:
            r = subprocess.run([BINARY,'--windowed'],input=self.data+line+'\n',
                               text=True,capture_output=True)
            self.assertEqual((r.returncode,r.stdout),(2,''))

    def test_flights(self):
        records,expected = [],[]
        for p,a,b,old,new in [(1962,6,7,1714,1288),(146,37,39,668,668),
                              (1868,6,7,1714,1288),(1956,2,4,1524,1524),
                              (1994,2,4,1524,1524),(1703,2,7,1378,1378)]:
            rows = calendar(self.c,0,a,b)
            ideal = optimum(rows,p)
            trace = timeline(rows,p,True,(20,40,51),self.c)
            self.assertEqual(trace[-1][2]+1-p-ideal,old)
            d,e,t = trace[32][1],trace[38][2]+1-p,trace[34][2]-trace[5][2]
            costs = {(20,40,51):old}
            for i,j,k in product(range(-2,3),repeat=3):
                key = (d+i)//16,(e+j)//16
                plan = (20,43,57) if key in KEYS and 26840<=t+k<26872 else (20,40,51)
                records.append(f'{d+i} {e+j} {t+k} 0 -1\n')
                expected.append(plan)
                if plan not in costs:
                    costs[plan] = timeline(rows,p,True,plan,self.c)[-1][2]+1-p-ideal
            self.assertEqual(max(costs[q] for q in expected[-125:]),new)
        self.assertEqual([tuple(map(int,r.split())) for r in self.execute(''.join(records))],expected)

    def test_full_grid(self):
        lines = self.execute('','--window-audit')
        self.assertEqual(lines[:7],[
            'design 990 0 990 0 0 710 2017 28 35 710 2017 28 35 458620 710 458620 710 0 0 0 0',
            'other 2089890 64 2089826 0 1612069 1570 36 42 46 1570 36 42 46 '
            '1431236560 1312 1431230160 1312 0 0 0 0',
            'early 901 0 901 0 288 1188 2017 2 5 1188 2017 2 5 373734 1188 373734 1188 0 0 0 0',
            'rest 1902011 208 1901803 0 1503888 1714 1868 6 7 1524 1956 2 4 '
            '1051206732 1164 1051122046 1164 0 0 0 0',
            'fit 296 31 1288 43 57','peaks 1452 1714 span 26844 26868','paths 50555 1845 0'])
        counts = [5,5,2,10,8,12,8,8,3,1,2]
        self.assertEqual(lines[7:],[f'violations {d} {e} {n}'
                                    for (d,e),n in zip(sorted(KEYS),counts,strict=True)])

    def test_outside_interval_contract(self):
        # A +4 clock bias can suppress a good change or cause a bad one.
        records,expected = [],[]
        for p,a,b,offset,targets in [(1962,6,7,0,[1288,1714]),
                                     (1663,38,61,-2,[770,1146])]:
            rows = calendar(self.c,0,a,b)
            trace = timeline(rows,p,True,(20,40,51))
            ideal = optimum(rows,p)
            d,e,t = trace[32][1],trace[38][2]+1-p,trace[34][2]-trace[5][2]
            for bias,target in zip([2,4],targets,strict=True):
                records.append(f'{d} {e+offset} {t+bias} 0 -1\n')
                expected.append((rows,p,ideal,target))
        plans = self.execute(''.join(records))
        for line,(rows,p,ideal,target) in zip(plans,expected,strict=True):
            plan = tuple(map(int,line.split()))
            self.assertEqual(timeline(rows,p,True,plan)[-1][2]+1-p-ideal,target)
