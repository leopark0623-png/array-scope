"""Exercise every granted byte, PE hold and accepted beat under bank contention."""
from copy import deepcopy
import json
import random
import unittest

from test_copy import fixture
from test_model import encode, invoke, operands
from test_stream import oracle
from verify import recycle, residency


class BankingTests(unittest.TestCase):
    def compare(self, job, d, banks, a, b, width=1, rate=1, stage=0, policy='idle',
                read='1', write='1', holds=0, split_words=False, align_reads=False,
                response=None, response_ready='1'):
        reuse = policy != 'fixed'
        order = policy if reuse else 'defer'
        args = (f'--resume 1 --order snake --size {d} --stage {stage} --bandwidth {width} '
                f'--recycle {int(reuse)} --copy-width {rate} --copy-order {order} '
                f'--read-ready {read} --write-ready {write} --stalls {holds} '
                f'--banks {banks} --skew-a {a} --skew-b {b} --trace 1 --inspect 1 --tap 1')
        if response:
            args += f' --response {response} --response-ready {response_ready}'
        if split_words:
            args += f' --split-words 1 --align-reads {int(align_reads)}'
        p = invoke(encode(*job), *args.split())
        self.assertEqual(p.returncode, 0, p.stderr)
        run = json.loads(p.stdout)
        c, origins, log, stats = oracle(*job,d,'snake',2,width,stage,holds,read,write,-1,
                                       recycle=reuse,copy_width=rate,copy_order=order,
                                       banks=banks,skew_a=a,skew_b=b,split_words=split_words,align_reads=align_reads,
                                       response=response,response_ready=response_ready)
        self.assertEqual(run['c'],c)
        self.assertEqual(run['origins'],origins)
        self.assertEqual(run['stats'],stats)
        self.assertEqual(len(run['trace']),len(log))
        for got, want in zip(run['trace'],log):
            self.assertEqual(got,want)
        m,k,n = len(job[0]),len(job[1]),len(job[1][0])
        reads = k*(m*((n+d-1)//d)+n*((m+d-1)//d))
        self.assertEqual(run['banking']['reads'],reads)
        self.assertEqual(residency.check(run,[job])['mismatches'],[])
        recycle.check(run)
        return run

    def test_full_jobs_and_service_phase(self):
        read,write = [''.join('0' if i in slots else '1' for i in range(62))
                      for slots in ((1,56),(16,19))]
        for k,n,cycles,waits in [
                (9,24,[2136,1633,2136,2136],[504,0,504,504]),
                (16,24,[1984,2046,2925,2925],[0,63,945,945]),
                (9,21,[1952,1492,1783,1952],[504,42,336,504])]:
            job = fixture(f'scale-24x{k}x{n}')
            for i,(a,b) in enumerate([(0,0),(1,0),(1,1),(0,1)]):
                with self.subTest(k=k,n=n,a=a,b=b):
                    run = self.compare(job,8,8,a,b,2,2,20,'idle',read,write)
                    self.assertEqual(run['stats']['cycles'],cycles[i])
                    self.assertEqual(run['banking']['waits'],waits[i])
                    if (k,n,b)==(9,24,0):
                        phases = [e['phase'] for e in run['trace']]
                        self.assertEqual(phases.count('load'),235-a)
                        self.assertEqual(phases.count('store'),1190+2*a)

    def test_fringe_masks_and_shared_writes(self):
        rng = random.Random(361828)
        coverage = set()
        for i in range(96):
            count = 1+i%9
            widths = [x for x in range(1,count+1) if count%x==0]
            job = operands(rng.randint(1,12),rng.randint(1,10),rng.randint(1,12),rng)
            with self.subTest(case=i):
                run = self.compare(job,1+(i//3)%8,count,rng.randrange(count),rng.randrange(count),
                                   rng.choice(widths),rng.choice(widths),rng.randrange(16),
                                   ('first','idle','defer','fixed')[i%4],'00101','0101',(i//4)%2)
                for e in run['trace']:
                    if e['phase']=='stall' and e.get('grants'):
                        coverage.add('busy' if e['valid'] else 'quiet')
                        if e['valid']:
                            coverage.add('transfer' if e['ready'] else 'blocked')
        self.assertEqual(coverage,{'busy','quiet','transfer','blocked'})

    def test_signed_maximum_fan_in_and_flush(self):
        job = ([[-128,127]*8 for _ in range(16)], [[-128]*16 for _ in range(16)])
        run = self.compare(job,16,1,0,0)
        self.assertEqual(run['banking']['rounds_max'],16)
        self.assertEqual(run['banking']['waits'],225)
        self.assertEqual(run['c'][0][0],1024)
        self.assertEqual(self.compare(job,16,16,0,0,16,16)['banking']['waits'],0)

    def test_which_operand_to_rotate(self):
        for k, counts in [(9,[56,0,56,56]),(16,[0,7,105,105])]:
            job = operands(8,k,8,random.Random(k))
            for (a,b),want in zip([(0,0),(1,0),(1,1),(0,1)],counts):
                run = self.compare(job,8,8,a,b,2,2)
                self.assertEqual(run['banking']['waits'],want)

    def test_corrupt_grants_and_holds(self):
        job = operands(4,5,4,random.Random(36))
        run = self.compare(job,4,4,0,0)
        t = next(e['cycle'] for e in run['trace'] if e['phase']=='stall')
        for field in range(4):
            bad = deepcopy(run)
            bad['trace'][t]['grants'][0][field] ^= 1
            with self.assertRaisesRegex(ValueError,'bank grant'):
                residency.check(bad,[job])
            if field:
                with self.assertRaises(ValueError):
                    recycle.check(bad)
        bad = deepcopy(run)
        bad['trace'][t]['grants'] *= 2
        with self.assertRaises(ValueError):
            recycle.check(bad)
        bad = deepcopy(run)
        bad['trace'][t]['phase'] = 'mac'
        with self.assertRaisesRegex(ValueError,'mesh control'):
            residency.check(bad,[job])
        bad = deepcopy(run)
        next(f for f in bad['inspection'] if f['cycle']==t)['cells'][0][-1] ^= 1
        self.assertEqual(residency.check(bad,[job])['mismatches'][0]['cycle'],t)
        bad = deepcopy(run)
        next(f for f in bad['boundary'] if f['cycle']==t)['lanes'][0] = [1,1]
        with self.assertRaisesRegex(ValueError,'injection while stalled'):
            recycle.check(bad)
        bad = deepcopy(run)
        bad['trace'][0]['grants'] = [[0,0,0,1]]
        with self.assertRaisesRegex(ValueError,'unexpected bank grants'):
            residency.check(bad,[job])
        bad = deepcopy(run)
        bad['banking']['waits'] -= 1
        with self.assertRaisesRegex(ValueError,'bank totals'):
            residency.check(bad,[job])

    def test_invalid_configuration(self):
        job = encode([[1]],[[1]])
        for args in ['--banks 8','--skew-a 0','--skew-b 1','--banks 0','--banks 17',
                     '--banks 4 --copy-width 3','--banks 4 --copy-width 2 --bandwidth 3',
                     '--banks 2 --copy-width 1 --skew-a 2','--banks 4 --copy-width 1 --skew-b -1']:
            p = invoke(job,'--resume','1','--order','snake',*args.split())
            self.assertNotEqual(p.returncode,0,args)
            self.assertFalse(p.stdout)
