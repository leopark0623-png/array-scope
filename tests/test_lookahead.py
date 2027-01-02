"""Score each legal candidate with full, independently scheduled transfers."""
from functools import lru_cache
from random import Random
import subprocess
import unittest

from batch_pair import EXE, capture, request
from drain_sweep import PAUSES, READER, SCALAR, stats, workloads
from lookahead import finish, groups, run, sync
from pin_reference import calendar
from shape_sweep import matrix
from test_batch_pair import model, fixed
from test_drain_sweep import period
from test_shape_sweep import choose


def validate(pairs,pause,delay,rows):
    left = {k[:2]:a for k,(a,b) in pairs.items()}
    right = {k[2:]:b for k,(a,b) in pairs.items()}

    @lru_cache(None)
    def prefix(key):
        return model(left[key],0,lambda i,t:fixed(t),drain=True)

    @lru_cache(None)
    def replay(key,end):
        return model(right[key],end+pause+1,lambda i,t:fixed(t),allow_retired=True,drain=True)

    @lru_cache(None)
    def first_offer(dims,r,w,pub):
        # Isolate one tile with no prefetch and no reader to obtain the
        # earliest store grant before either source of contention.
        m,k,n = dims
        clipped = matrix(min(m,2),k,min(n,2))
        job = dict(next(iter(right.values())),replacement=clipped,read=r,write=w,commit='1')
        events = calendar(job,pub+1)[3]
        return next(e['cycle'] for e in events if e['panel']=='C' and e['ready'])

    def allowed(key,b,ref):
        dims,r,w,u,rest = key
        delta = ref[0]-b[0]
        if delta<0:
            return False
        if all(delta%period(mask)==0 for mask in (r,w,u)):
            return True
        for i,shape in enumerate(rest):
            if max(shape[::2])<=2:
                continue
            shift = ref[6+2*i]-b[6+2*i]
            return (shift>=0 and shift%8==shift%period(r)==shift%period(w)==0
                    and b[3]<=ref[3] and all(x[3]<first_offer(shape,r,w,x[i]) for x in (b,ref)))
        return b[2]<=ref[2] and b[3]<=ref[3]

    for key,(a,b) in rows.items():
        base = prefix(key[:2])
        ref = replay(key[2:],base[2])
        start,_ = choose(base[9]+2,pause,delay,3,*key[2:5])
        for t in range(start,base[2]+1):
            trial = replay(key[2:],t)
            if allowed(key[2:],trial,ref):
                break
        if (a,b)!=((*base[:2],t,*base[3:]),trial):
            raise AssertionError((key,pause,delay,a[2],t,b,trial))
        if b[2]>ref[2] or b[3]>ref[3]:
            raise AssertionError(('regression',key,pause,b,ref))


def stress(count):
    rng = Random(309)
    left = {k[:2]:a for k,(a,b) in workloads()}
    def mask():
        n = rng.choice((1,3,7,11,16,23,41,64))
        slots = rng.sample(range(n),rng.choice((1,2 if n>1 else 1,n//2+1,n)))
        return ''.join('1' if i in slots else '0' for i in range(n))
    def dims(maximum):
        return rng.randint(1,min(4,maximum)),rng.randint(1,5),rng.randint(1,maximum)
    for i in range(count):
        first = dims(5 if i%8==0 else 2)
        suffix = (dims(5 if i%5==0 else 2),dims(5 if i%3==0 else 2))
        r,w,u = mask(),mask(),mask()
        key = rng.choice(list(left))
        a,b = matrix(*first)
        job = dict(left[key],a=a,b=b,read=r,write=w,reader_ready=u,
                   update=matrix(*suffix[0]),replacement=matrix(*suffix[1]))
        yield (*key,first,r,w,u,suffix),(left[key],job)


class Lookahead(unittest.TestCase):
    def test_policy(self):
        pairs = dict(workloads())
        data = []
        for pause,wins,saved in zip(PAUSES,(318,269,352),(4211,3433,4764)):
            tables = run(pairs,pause)
            fixed_rows,launch,drain,finite = tables
            self.assertEqual(len(finite),8400)
            validate(pairs,pause,0,finite)
            self.assertEqual(stats(fixed_rows,finite)[1:7],(0,wins,0,0,0,saved))
            self.assertTrue(all(finish(finite[k])<=finish(drain[k]) for k in pairs))
            data.extend(groups(pause,tables))
        sync(data)

    def test_stress(self):
        pairs = dict(stress(384))
        self.assertEqual(len(pairs),384)
        for pause,delay in ((0,0),(1,1),(17,2),(64,8)):
            rows = capture(pairs,pause,delay,6,matrix=True,drain=True)
            validate(pairs,pause,delay,rows)

    def test_owed_slot(self):
        key = (3,4,SCALAR,'1','1',READER[2],(SCALAR,SCALAR))
        pairs = {key:dict(workloads())[key]}
        base,launch,_,finite = run(pairs,0)
        self.assertEqual(launch[key][1][-1],((344,0),(367,1)))
        self.assertEqual(base[key],finite[key])

    def test_contract(self):
        a,b = next(workloads())[1]
        for suffix in ('1 1 1 1 1 1','2 1 1 3 2 3','1 1 1 3 0 3','1 1 1 3 2 6','0 1 1 3 2 3',''):
            data = f'1\n0 0 6 1 1 1 1 1 1 {suffix}\n'+request(a)+request(b)
            res = subprocess.run([EXE,'--drain-pair'],input=data,text=True,capture_output=True)
            self.assertEqual(res.returncode,1)
            self.assertRegex(res.stderr,'suffix mismatch|suffix descriptor')

    def test_protected_reader_consumes_store_slot(self):
        # Store wins 335, then the protected reader wins 336. The next
        # write must wait for 342. Reusing 336 rejects a valid advance.
        key = (2,2,(2,3,2),'1','1000001','101',(SCALAR,(3,3,1)))
        left,seed = next(workloads())[1]
        a,b = matrix(2,3,2)
        job = dict(seed,a=a,b=b,write='1000001',reader_ready='101',
                   update=matrix(*SCALAR),replacement=matrix(3,3,1))
        pairs = {key:(left,job)}
        rows = capture(pairs,17,2,6,matrix=True,drain=True)
        validate(pairs,17,2,rows)
        first,second = rows[key]
        self.assertEqual(first[2],238)
        self.assertEqual(second[-1][-2:],((335,0),(336,1)))
        self.assertEqual((second[7],second[1]),(349,354))
