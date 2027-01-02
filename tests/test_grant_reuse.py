"""Check setup traffic, exact mask replacement and repeated decisions."""
import subprocess
import unittest

from batch_pair import EXE, request
from decision_work import cost
from drain_sweep import workloads
from grant_reuse import break_even, experiment, run, sync
from test_tile_forecast import rectangles, validate


def construction(bits):
    # Find the first disagreement with a repeated prefix at each divisor.
    n = len(bits)
    work = 2*n+bits.count('1')
    for d in range(1,n):
        if n%d:
            continue
        tiled = bits[:d]*(n//d)
        mismatch = next((j for j in range(n) if bits[j]!=tiled[j]),None)
        work += 2*(n-d if mismatch is None else mismatch-d+1)
        if mismatch is None:
            break
    return work


def verify_setup(pairs,setup):
    previous = ('','','')
    for k,(_,job) in pairs.items():
        masks = job['read'],job['write'],job['reader_ready']
        expected = [0]*4
        if len(job['a'])<=2 and len(job['b'][0])<=2:
            for i,(old,new) in enumerate(zip(previous,masks)):
                if len(old)==len(new):
                    expected[0] += 2*next((j for j,(a,b) in enumerate(zip(old,new),1)
                                           if a!=b),len(new))
                if old!=new:
                    expected[1] += 2*len(new)
                    expected[2] += construction(new)
                    expected[3] |= 1<<i
            previous = masks
        if setup[k]!=tuple(expected):
            raise AssertionError((k,setup[k],expected))


class Reuse(unittest.TestCase):
    def test_individual_channels(self):
        key,(a,b) = next(workloads())
        pairs = {}
        masks = ['10']*3
        for i in (0,1,2):
            for bits in ('10','01','0101','01','0'*63+'1','0'*62+'11','10'):
                masks[i] = bits
                pairs[(*key[:3],*masks,key[-1],len(pairs))] = (a,dict(
                    b,read=masks[0],write=masks[1],reader_ready=masks[2]))
        fresh = run(pairs,0,2)
        cached = run(pairs,0,3)
        self.assertEqual(cached[:2],fresh[:2])
        verify_setup(pairs,cached[2])
        self.assertEqual([s[3] for s in cached[2].values()],
                         [7]+[1]*6+[0]+[2]*6+[0]+[4]*6)

    def test_mixed(self):
        pairs = dict(rectangles())
        for pause,delay in ((0,0),(17,2),(64,8)):
            rows = run(pairs,pause,0,delay)[0]
            validate(pairs,pause,delay,rows)
            self.assertEqual(run(pairs,pause,1,delay)[0],rows)
            for limit in (0,512,1000000):
                fresh = run(pairs,pause,2,delay,limit)
                cached = run(pairs,pause,3,delay,limit)
                self.assertEqual(cached[:2],fresh[:2])
                verify_setup(pairs,cached[2])
                if limit==1000000:
                    self.assertEqual(cached[0],rows)

    def test_strict(self):
        self.assertEqual(break_even(6,8,12,12,4),7)
        self.assertEqual(break_even(6,8,12,12,6),0)

    def test_bad_method(self):
        a,b = next(workloads())[1]
        for kind in (-1,4):
            data = f'1\n0 0 7 1 1 1 1 1 1 1 1 1 3 2 3 512 {kind}\n'+request(a)+request(b)
            out = subprocess.run([EXE,'--reuse-pair'],input=data,text=True,capture_output=True)
            self.assertEqual(out.returncode,1)
            self.assertIn('decision descriptor',out.stderr)

    def test_sweep(self):
        groups = [experiment(d,validate) for d in (0,4)]
        sync(groups)
        fixtures = dict(workloads())
        for delay,group in zip((0,4),groups):
            self.assertEqual(sum(n for _,n in group['thresholds']),25200)
            self.assertEqual(group['totals'][2][4],75600)
            for pause,key,scan,pop,fresh,build,warm in group['examples']:
                key = (*key[:2],tuple(key[2]),*key[3:6],tuple(map(tuple,key[-1])))
                pair = fixtures[key]
                n = break_even(scan,pop,fresh,build,warm)
                for repeat in {1,2,max(1,n-1),n or 16}:
                    pairs = dict.fromkeys(range(repeat),pair)
                    _,logs,setup = run(pairs,pause,3,delay)
                    actual = sum(cost(logs[k])+sum(setup[k][:3]) for k in pairs)
                    self.assertEqual(actual,build+repeat*warm)
                    self.assertEqual(actual<repeat*min(scan,pop,fresh),bool(n and repeat>=n))
