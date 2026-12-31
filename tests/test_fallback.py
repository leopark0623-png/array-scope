"""Rebuild the fallback decision and check its limit without the C++ solver."""
from itertools import combinations, product
import subprocess
import unittest

from examples.calendar_switch import timeline
from examples.late_feedback import ROOT, compile_table, source, stationary, table
from examples.sample_time import calendar
from test_pause_frontier import optimum

BINARY = ROOT/'build/late-feedback'
SPECIAL = {(57,e): (20,47,55) for e in [2252,2254,2255,2256,2257]}
SPECIAL.update({(60,e): (20,41,43) for e in range(2237,2249)})


class Fallback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = table(),stationary()
        _,cls.policy,_ = compile_table(cls.c)
        cls.data = source(cls.c)

    def execute(self,mode,records=''):
        return subprocess.check_output([BINARY,mode],text=True,
                                       input=self.data+records).splitlines()

    def test_search(self):
        lines = self.execute('--fallback-search')
        self.assertEqual(lines[0],'unseen 365 cap 1570 common 1608 43 57')
        self.assertEqual(lines[1:-2],[f'required {d} {e} {1658 if d==57 else 1616}'
                                      for d,e in sorted(SPECIAL)])
        self.assertEqual(lines[-2:],['replace 57 47 55 370 -338458',
                                     'replace 60 41 43 394 -5432272'])

    def test_guard_only_changes_required_keys(self):
        self.assertFalse(SPECIAL.keys() & self.policy.keys())
        records,keys = [],[]
        requests = {(57,2196):47,(57,2197):47,(57,2199):48,(55,2207):55}
        # Cover both ends of every bin, including the hole at (57,2253).
        for d,e in product([-1,*range(54,62)],[-1,*range(2140,2384)]):
            job = requests.get((d,e),0)
            for x,y in product((0,15),repeat=2):
                first = -1 if d<0 else 16*d+x
                second = -1 if e<0 else 16*e+y
                for t in ([-1,886,887,940] if job else [-1]):
                    records.append(f'{first} {second} {job} {t}\n')
                    keys.append((d,e))
        raw = ''.join(records)
        before = self.execute('--adaptive',raw)
        after = self.execute('--guarded',raw)
        self.assertEqual(len(before),len(keys))
        self.assertEqual(len(after),len(keys))
        changes = set()
        for key,left,right in zip(keys,before,after,strict=True):
            if left!=right:
                changes.add(key)
            if key in SPECIAL:
                self.assertEqual(left.split(),['20','40','51'])
                self.assertEqual(tuple(map(int,right.split())),SPECIAL[key])
            else:
                self.assertEqual(left,right)
        self.assertEqual(changes,set(SPECIAL))
        print(len(keys),'paired input records checked')

    def test_invalid_reports(self):
        for line in ['924 36078 47 940','924 36078 0 940','0 36078 0 -1',
                     '924 65536 0 -1','924 36078 0']:
            r = subprocess.run([BINARY,'--guarded'],input=self.data+line+'\n',
                               capture_output=True,text=True)
            self.assertEqual((r.returncode,r.stdout),(2,''))

    def test_indistinguishable_futures(self):
        plans = list(combinations(range(40,64),2))
        costs = []
        for a,b in [(38,41),(42,48),(43,47),(43,51),(43,54),(45,50),(57,63)]:
            rows = calendar(self.c,0,a,b)
            trace = timeline(rows,74,True,(20,62,63))
            self.assertEqual((trace[32][1],trace[38][2]+1-74),(924,36078))
            ideal = optimum(rows,74)
            row = [timeline(rows,74,True,(20,y,z))[-1][2]+1-74-ideal for y,z in plans]
            self.assertLess(min(row),1570)
            costs.append(row)
        self.assertEqual(min(map(max,zip(*costs))),1570)
        self.assertEqual(max(r[plans.index((47,55))] for r in costs),1570)

    def test_witness_flights(self):
        for p,a,b,old,new in [(36,57,63,1658,1526),(36,42,46,1348,1570),
                              (36,37,46,1282,1206),(996,37,49,444,838)]:
            rows = calendar(self.c,0,a,b)
            ideal = optimum(rows,p)
            trace = timeline(rows,p,True,(20,62,63))
            d,e = trace[32][1],trace[38][2]+1-p
            inputs = ''.join(f'{d+i} {e+j} 0 -1\n' for i,j in product(range(-2,3),repeat=2))
            for mode,target in [('--adaptive',old),('--guarded',new)]:
                plans = {tuple(map(int,l.split())) for l in self.execute(mode,inputs)}
                self.assertEqual(len(plans),1)
                verified = timeline(rows,p,True,plans.pop(),self.c)
                self.assertEqual(verified[-1][2]+1-p-ideal,target)

    def test_phase_sweep(self):
        self.assertEqual(self.execute('--fallback-audit'),[
            'design 990 0 990 0 0 710 2017 28 35 710 2017 28 35 458620 710 458620 710 0 0 0 0',
            'other 2089890 29697 2046927 13266 1612069 1658 36 57 63 1570 36 42 46 '
            '1435440784 1350 1431236560 1312 394 996 37 49',
            'early 901 0 901 0 288 1188 2017 2 5 1188 2017 2 5 373734 1188 373734 1188 0 0 0 0'])
