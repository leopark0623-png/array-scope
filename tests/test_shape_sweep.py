"""Check shape contracts with absolute calendars and a search over service times."""
from functools import lru_cache
import subprocess
import unittest

from batch_pair import EXE, request, differences
from shape_sweep import matrix, workloads, sweep, report
from test_batch_pair import model, fixed
from tail_policy import optimum


def separation(bits):
    ids = [i for i,b in enumerate(bits) if b=='1']
    return min(b-a for a,b in zip(ids,ids[1:]+[ids[0]+len(bits)]))


@lru_cache(None)
def minimum(shape,r,w):
    m,k,n = shape
    h,width = min(2,m),min(2,n)
    t = 1
    for _ in range(k*(h+width)-1):
        t += separation(r)
    t += k+h+width-2
    t += 1
    for _ in range(4*m*n-1):
        t += separation(w)
    return t+2


@lru_cache(None)
def choose(arm,pause,delay,policy,shape,r,w):
    normal = fixed(arm)
    floor = (0,8+separation(r),minimum(shape,r,w),minimum(shape,r,w))[policy]
    for t in range(arm//32*32+optimum(arm%32,delay),normal+1):
        shifts = tuple((normal+i*8,t+i*9) for i in range(normal-t))
        if policy and any(a>=t+pause+floor for a,b in shifts):
            continue
        if policy==3 and max(shape[0],shape[2])>2:
            def first(x):
                return next(j for j in range(x+1,x+1+len(r)) if r[j%len(r)]=='1')
            if first(t+pause)!=first(normal+pause):
                continue
        return t,shifts
    raise AssertionError('no legal publication')


def validate(pairs,pause,delay,results):
    left = {k[:2]:a for k,(a,b) in pairs.items()}
    right = {k[2:]:b for k,(a,b) in pairs.items()}

    @lru_cache(None)
    def initial(key):
        return model(left[key],0,lambda i,t:fixed(t))

    @lru_cache(None)
    def following(key,start,shifts):
        def select(i,arm):
            clocks = dict(shifts)
            return next(s for s in (clocks.get(t,t) for t in range(fixed(arm),arm+24,8)) if s>=arm)
        return model(right[key],start,select,allow_retired=True)

    for key in pairs:
        _,_,shape,r,w,u = key
        a = initial(key[:2])
        for rows,(mode,d) in zip(results,[(0,-1),(0,delay),(1,delay),(2,delay),(3,delay)]):
            t,shifts = choose(a[-1]+2,pause,d,mode,shape,r,w)
            b = following(key[2:],t+pause+1,shifts)
            expected = ((*a[:2],t,*a[3:]),b)
            if rows[key]!=expected:
                raise AssertionError((key,pause,d,mode,rows[key],expected))
            if b[5]+2<t+pause+minimum(shape,r,w):
                raise AssertionError(('bound',key,b))
            if mode==3 and max(shape[0],shape[2])>2 and b!=results[0][key][1]:
                raise AssertionError(('launch',key,b))


class Shapes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = dict(workloads())
        cls.data = {p:sweep(cls.pairs,p) for p in (0,2,11)}

    def test_calendar(self):
        for pause,rows in self.data.items():
            validate(self.pairs,pause,0,rows)

    def test_totals(self):
        self.assertEqual(len(self.pairs),4800)
        totals = []
        for j in range(1,5):
            pub = [differences(rs[0],rs[j]) for rs in self.data.values()]
            end = [report(rs[0],rs[j]) for rs in self.data.values()]
            totals.append((sum(x[4] for x in pub),-sum(x[6] for x in pub),
                           sum(x[1] for x in end),sum(x[3] for x in end)))
        self.assertEqual(totals,[(33,29048,39,29222),(3,21384,9,21500),
                                 (6,27360,12,27534),(0,16424,0,16424)])
        for rs in self.data.values():
            self.assertTrue(any(b[3]>b[2] for a,b in rs[4].values()))

    def test_witnesses(self):
        import json
        from batch_recovery_page import PAGE
        examples = [(11,(3,4,(3,2,3),'10000','10','1')),
                    (0,(2,2,(3,2,3),'0100011','1','1'))]
        captures = []
        for pause,key in examples:
            rows = [self.data[pause][i][key] for i in (0,3,4)]
            (base,left),(early,right),(_,safe) = rows
            recovery = early[2]+9*(base[2]-early[2])
            self.assertLess(recovery,right[5]+2)
            self.assertLess(right[4],left[4])
            self.assertGreater(right[2],left[2])
            self.assertEqual(left,safe)
            captures.append([[a[2],b[4],b[5],b[5]+2,b[0],b[1],b[2]] for a,b in rows])
        payload = PAGE.read_text(encoding='utf8').split('const witnesses=')[1].splitlines()[0]
        self.assertEqual(json.loads(payload),captures)

    def test_all_extents(self):
        from itertools import product
        left,seed = next(iter(self.pairs.values()))
        pairs = {}
        for dims in product(range(1,5),range(1,6),range(1,6)):
            a,b = matrix(*dims)
            pairs[1,0,dims,'1','1','1'] = left,dict(seed,a=a,b=b)
        rows = sweep(pairs,0,1)
        validate(pairs,0,1,rows)
        for key,(a,b) in rows[0].items():
            m,k,n = key[2]
            if max(m,n)<=2:
                self.assertEqual(b[5]+2-a[2],minimum(key[2],'1','1'))

    def test_descriptor(self):
        a,b = next(iter(self.pairs.values()))
        for invalid in ('3 1 1 1 10 1','3 1 1 1 1 01','3 2 1 1 1 1',
                        '4 1 1 1 1 1','3 1 0 1 1 1','3 1 1 6 1 1',
                        '3 1 1 1 00 1','3 1 1 1 1 x'):
            data = f'1\n0 0 {invalid}\n'+request(a)+request(b)
            res = subprocess.run([EXE,'--shape-pair'],input=data,text=True,capture_output=True)
            self.assertEqual(res.returncode,1,invalid)
            self.assertRegex(res.stderr,'mismatch|descriptor|contract|binary mask')
