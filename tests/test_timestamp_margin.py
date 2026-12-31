"""Differential checks of wrapping timestamps and the six-clock obstruction."""
from itertools import product
import json
import subprocess
import unittest

from examples.calendar_switch import timeline
from examples.late_feedback import ROOT, source, stationary, table
from examples.sample_time import calendar
from examples.timestamp_margin import BASE, PLANS, WITNESSES, cases, reports, survivors
from test_pause_frontier import optimum
from test_window_pair import KEYS

BINARY = ROOT/'build/late-feedback'
DEFAULT, HIT = (20,40,51), (20,43,57)


class TimestampMargin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = table(),stationary()
        cls.prefix = source(cls.c)

    def replay(self,records,mode='--timestamps'):
        result = subprocess.check_output([BINARY,mode],text=True,input=self.prefix+records)
        return [tuple(map(int,line.split())) for line in result.splitlines()]

    def test_small_certificate(self):
        data = list(cases(self.c,optimum))
        base,hit = [],[]
        for elapsed,_ in data:
            # Each witness admits at least one legal report that can activate
            # the bit. Check its actual fallback, including the optional read.
            d,e = next((d,e) for d,e in reports(elapsed) if (d//16,e//16) in KEYS)
            base.append(f'{d} {e} 0 -1\n')
            hit.append(f'{d} {e} 0 29580 0 -1\n')
        self.assertEqual(self.replay(''.join(base),'--guarded'),[DEFAULT]*12)
        self.assertEqual(self.replay(''.join(hit)),[HIT]*12)
        self.assertEqual(list(survivors(data,6)),[])
        viable = {(i,j):(lo,hi,plans) for i,j,lo,hi,plans in survivors(data,5)}
        self.assertEqual(set(viable),{(2,19),(2,35),(3,19),(3,35)})
        lo,hi,plans = viable[3,35]
        self.assertEqual((lo,hi),(29575,29645))
        self.assertIn(HIT[1:],plans)

    def test_wrap_and_both_error_signs(self):
        records,expected = [],[]
        data = list(cases(self.c,optimum))
        for (t,costs),(p,a,b) in zip(data,WITNESSES,strict=True):
            span = t[34]-t[2]
            # Verify both possible paths by running the cycle model per job
            # on one mandatory hit and one harmful near miss.
            if p in (1873,2066):
                rows = calendar(self.c,0,a,b)
                for plan in (DEFAULT,HIT):
                    trace = timeline(rows,p,True,plan,self.c)
                    loss = trace[-1][2]+1-p-optimum(rows,p)
                    self.assertEqual(loss,costs[PLANS.index(plan[1:])])
            for d,e in reports(t):
                if (d//16,e//16) not in KEYS:
                    continue
                for x,y in product(range(-2,3),repeat=2):
                    for origin in (0,50000,-t[2],-t[34]):
                        start = (origin+t[2]+x)%65536
                        stop = (origin+t[34]+y)%65536
                        records.append(f'{d} {e} {start} {stop} 0 -1\n')
                        plan = HIT if 29575<=span+y-x<=29645 else DEFAULT
                        self.assertLessEqual(costs[PLANS.index(plan[1:])],min(1570,costs[BASE]))
                        expected.append(plan)
        self.assertEqual(self.replay(''.join(records)),expected)

    def test_boundary_missing_and_unrelated_keys(self):
        spans = (29574,29575,29645,29646)
        records = ''.join(f'924 35966 65535 {n-1} 0 -1\n' for n in spans)
        self.assertEqual(self.replay(records),[DEFAULT,HIT,HIT,DEFAULT])
        for start,stop in [(-1,29580),(0,-1),(-1,-1),(65535,65535)]:
            self.assertEqual(self.replay(f'924 35966 {start} {stop} 0 -1\n'),[DEFAULT])
        keys = [(924,2196*16,47,940),(924,2199*16,48,887),(880,2207*16,55,-1),
                (-1,35966,0,-1),(924,-1,0,-1),(924,2252*16,0,-1),(964,2248*16,0,-1)]
        for d,e,job,v in keys:
            old = self.replay(f'{d} {e} {job} {v}\n','--guarded')
            self.assertEqual(self.replay(f'{d} {e} 0 29580 {job} {v}\n'),old)

    def test_demo(self):
        html = (ROOT/'timestamp-margin.html').read_text(encoding='utf-8')
        records = json.loads(html.split('id="data">')[1].split('</script>')[0])
        self.assertEqual(len(records),4)
        for p,a,b,t3,t6,t35,d,e,base,hit in records:
            t,costs = next(cases(self.c,optimum,[(p,a,b)]))
            self.assertEqual([t3,t6,t35],[t[2],t[5],t[34]])
            self.assertIn((d,e),reports(t))
            self.assertIn((d//16,e//16),KEYS)
            self.assertEqual([base,hit],[costs[BASE],costs[PLANS.index(HIT[1:])]])
            self.assertEqual(self.replay(f'{d} {e} 0 29580 0 -1\n'),[HIT])
            self.assertEqual(self.replay(f'{d} {e} 0 -1\n','--guarded'),[DEFAULT])

    def test_duration_outside_contract(self):
        # A duration derived from two noisy reads can cross a bin boundary
        # even when the new interval itself is exact.
        for p,a,b,d,e,plans,loss in [
                (2039,18,20,956,36021,[DEFAULT,HIT],[1236,1350]),
                (1868,6,7,924,36060,[HIT,DEFAULT],[1288,1714])]:
            t,costs = next(cases(self.c,optimum,[(p,a,b)]))
            self.assertEqual((t[32]-t[31],t[38]),(d,e))
            records = ''.join(f'{d+k} {e} {t[2]} {t[34]} 0 -1\n' for k in (2,4))
            actual = self.replay(records)
            self.assertEqual(actual,plans)
            self.assertEqual([costs[PLANS.index(plan[1:])] for plan in actual],loss)

    def test_malformed(self):
        for tail in ['-2 0 0 -1','0 -3 0 -1','65536 0 0 -1','0 65536 0 -1',
                     '0 29580 47 910','0 29580 0','0 29580 0 55','0 bad 0 -1']:
            result = subprocess.run([BINARY,'--timestamps'],text=True,capture_output=True,
                                    input=self.prefix+'924 35966 '+tail+'\n')
            self.assertEqual((result.returncode,result.stdout),(2,''))

    def test_sweep(self):
        lines = subprocess.check_output([BINARY,'--timestamp-audit'],text=True,
                                        input=self.prefix).splitlines()
        self.assertEqual(len(lines),8)
        for k,(name,wins,losses,peak,harm,early) in enumerate([
                ('interval4',85,1496,1714,1810,1714),('stamp4',163,0,1570,0,1524),
                ('stamp5',163,0,1570,0,1524),('stamp6',102,0,1714,0,1714)]):
            label,*numbers = lines[2*k].split()
            row = list(map(int,numbers))
            self.assertEqual(label,name)
            self.assertEqual(row[:5],[3993792,wins,3993792-wins-losses,losses,3116245])
            self.assertEqual((row[5],row[9],row[14],row[16]),(1714,peak,1278,1278))
            self.assertEqual(row[-4:],[376,1663,38,61] if k==0 else [0]*4)
            self.assertEqual(lines[2*k+1],f'keys 50555 {harm} early {early}')
