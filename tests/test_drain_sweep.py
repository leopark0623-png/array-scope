"""Use the transfer calendar to score every admissible earlier publication."""
from functools import lru_cache
from itertools import product
import subprocess
import unittest

from batch_pair import EXE, request
from drain_sweep import PAUSES, READER, SCALAR, WIDE, stats, sweep, workloads
from pin_reference import calendar
from shape_sweep import matrix
from test_batch_pair import model, fixed
from test_shape_sweep import choose


def period(bits):
    return next(n for n in range(1,len(bits)+1) if bits[n:]+bits[:n]==bits)


def validate(pairs,pause,delay,rows):
    left = {k[:2]:a for k,(a,b) in pairs.items()}
    right = {k[2:]:b for k,(a,b) in pairs.items()}

    @lru_cache(None)
    def initial(key):
        return model(left[key],0,lambda i,t:fixed(t),drain=True)

    @lru_cache(None)
    def first(dims,r,w,end):
        # Run the complete first product with no publication stalls.
        job = dict(next(iter(right.values())),replacement=matrix(*dims),read=r,write=w,commit='1')
        return fixed(calendar(job,end+pause+1)[3][-1]['cycle'])

    @lru_cache(None)
    def following(key,end):
        return model(right[key],end+pause+1,lambda i,t:fixed(t),allow_retired=True,drain=True)

    @lru_cache(None)
    def select(arm,dims,r,w,u,mode):
        normal = fixed(arm)
        candidate,_ = choose(arm,pause,delay,3,dims,r,w)
        if mode==3 or max(dims[::2])>2:
            return candidate
        ref = first(dims,r,w,normal)
        def drained(pub):
            return sum(u[t%len(u)]=='1' for t in range(pub,pub+4))>=dims[0]*dims[2]
        for t in range(candidate,normal+1):
            pub = first(dims,r,w,t)
            gain = ref-pub
            if gain<0 or gain%period(r) or gain%period(w):
                continue
            if gain%period(u)==0 or (mode==5 and drained(ref) and drained(pub)):
                return t
        raise AssertionError('missing fixed fallback')

    for key in pairs:
        _,_,dims,r,w,u,suffix = key
        a = initial(key[:2])
        for table,mode in zip(rows,(0,3,4,5)):
            end = select(a[9]+2,dims,r,w,u,mode) if mode else a[2]
            b = following(key[2:],end)
            # The recovery bound must keep displaced slots out of B1.
            if end!=a[2] and end+9*(a[2]-end)-8>=b[5]+2:
                raise AssertionError(('recovery',key,end,b))
            expected = ((*a[:2],end,*a[3:]),b)
            if table[key]!=expected:
                raise AssertionError((key,pause,mode,table[key],expected))
            if mode>=4:
                ref = rows[0][key][1]
                gain = ref[0]-b[0]
                if b[3]>ref[3] or gain<0 or any(ref[i]-b[i]!=gain for i in (1,2,6,7,8,9)):
                    raise AssertionError(('suffix',key,b,ref))


class Drain(unittest.TestCase):
    def test_calendars(self):
        pairs = dict(workloads())
        self.assertEqual(len(pairs),8400)
        totals = [[],[],[]]
        for pause in PAUSES:
            rows = sweep(pairs,pause)
            validate(pairs,pause,0,rows)
            for bucket,table in zip(totals,rows[1:]):
                bucket.append(stats(rows[0],table))
        sums = [tuple(map(sum,zip(*bucket))) for bucket in totals]
        self.assertEqual([s[1:5] for s in sums],[(12,4045,177,165),(0,175,0,0),(0,180,0,0)])
        self.assertEqual([s[6] for s in sums],[42555,1400,1440])
        self.assertEqual(max(s[5] for s in totals[0]),41)

    def test_collision(self):
        k = (3,4,SCALAR,'1','1',READER[2],(SCALAR,SCALAR))
        pairs = {k:dict(workloads())[k]}
        base,launch,_,safe = sweep(pairs,0)
        self.assertEqual(base[k][1][2:4],(362,344))
        self.assertEqual(launch[k][1][2:4],(354,367))
        self.assertEqual(launch[k][1][-1],((344,0),(367,1)))
        self.assertEqual(base[k],safe[k])

    def test_masks_and_shapes(self):
        left,seed = next(workloads())[1]
        pairs = {}
        for dims,r,w,u in product((SCALAR,(2,5,2),WIDE,(4,5,5)),
                                  ('10'*32,'0'*63+'1'),('0011'*16,'1'+'0'*63),
                                  ('01'*32,'0'*63+'1')):
            a,b = matrix(*dims)
            key = 2,2,dims,r,w,u,(SCALAR,WIDE)
            pairs[key] = left,dict(seed,a=a,b=b,read=r,write=w,reader_ready=u)
        for pause,delay in ((0,1),(64,8)):
            validate(pairs,pause,delay,sweep(pairs,pause,delay))

    def test_reader_contract(self):
        a,b = next(workloads())[1]
        for bits in ('10','0','x','1'*65):
            data = f'1\n0 0 5 1 1 1 1 1 {bits}\n'+request(a)+request(b)
            res = subprocess.run([EXE,'--drain-pair'],input=data,text=True,capture_output=True)
            self.assertEqual(res.returncode,1)
            self.assertRegex(res.stderr,'mismatch|binary mask')

    def test_offline_reader(self):
        from drain_page import examples, check
        pairs = dict(examples())
        self.assertEqual(len(pairs),528)
        rows = sweep(pairs,0)
        validate(pairs,0,0,rows)
        check(rows)
