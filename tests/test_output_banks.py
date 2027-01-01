"""Physical register placement, cancellation, collisions and masks."""
import random
import subprocess
import unittest

from pin_reference import check
from test_model import operands
from test_stream_pins import demo
from output_banks import job, LAYOUTS


class Banks(unittest.TestCase):
    def run_job(self,j):
        r = demo.capture(**j)
        check(j,r)
        reads = r.get('bank_reads',[])
        self.assertEqual(len({(t,b) for t,w,b,a,z in reads}),len(reads))
        return r

    def test_reversal(self):
        for cols,bits,policy,want in [
                (1,'1','reread',[9,10,9]), (2,'1','reread',[13,13,14]),
                (2,'1','reuse',[13,13,13]), (3,'101','reuse',[31,34,31]),
                (3,'0000111','reuse',[34,34,34])]:
            runs = [self.run_job(job(cols,bits,policy,m)) for m in LAYOUTS]
            self.assertEqual([len(r['trace']) for r in runs],want+[want[0]])
            self.assertEqual(runs[1]['c'],runs[2]['c'])
        r = self.run_job(job(2,layout='xor'))
        self.assertEqual(r['bank_reads'][2:4],[[9,1,1,0,1],[10,2,1,1,2]])

    def test_all_physical_slots(self):
        for side in range(1,17):
            # Identical data cannot expose a permuted read by value alone.
            a,b = [[0]]*side,[[0]*side]
            j = dict(job(1),size=side,width=65536,a=a,b=b,replacement=(a,b))
            runs = [self.run_job(dict(j,pack_banks=m)) for m in LAYOUTS[1:]]
            for r in runs:
                reads = r['bank_reads']
                self.assertEqual([z for *_,z in reads],list(range(side**2)))
                self.assertEqual(len({(b,a) for t,w,b,a,z in reads}),side**2)
            if side%2:
                self.assertEqual(runs[0],runs[1])
            self.assertEqual(runs[0],runs[2])

    def test_every_live_width(self):
        # Maximum live height exercises every slot that any shorter
        # tail can use, including odd sides and even live widths.
        for side in range(1,17):
            for cols in range(1,side+1):
                a,b = [[1]]*side,[list(range(cols))]
                j = dict(job(1),size=side,width=65536,a=a,b=b,replacement=(a,b))
                ref = self.run_job(j)
                actual = self.run_job(dict(j,pack_banks='stripe'))
                reads = actual.pop('bank_reads')
                self.assertEqual(actual,ref)
                self.assertEqual(len(reads),side*cols)
                self.assertEqual(len({(b,a) for t,w,b,a,z in reads}),len(reads))

    def test_cut_priority_and_retry(self):
        for cols,m in [(2,'xor'),(3,'linear'),(3,'stripe')]:
            for policy in ('reuse','reread'):
                j = dict(job(cols,'0000111',policy,m),reset=999,
                         replacement=([[-128]],[[127]]),commit='0001')
                base = self.run_job(j)
                end = len(base['trace'])
                for cut in range(end+1):
                    r = self.run_job(dict(j,reset=cut))
                    self.assertEqual([x for x in r['bank_reads'] if x[0]<=cut],
                                     [x for x in base['bank_reads'] if x[0]<cut])
                    if cut<end:
                        self.assertEqual(r['c'],[[-16256]])
                        self.assertEqual(r['bank_reads'][-1][1:],[0,0,0,0])
                    else:
                        self.assertEqual(r,dict(base,reset_at=cut))

    def test_shape_and_stalls(self):
        rng = random.Random(286)
        def pair():
            return operands(rng.randint(1,8),rng.randint(1,6),rng.randint(1,8),rng)
        def ready():
            return ''.join(rng.choices('001',k=rng.randrange(7)))+'1'
        seen = set()
        for _ in range(100):
            a,b = pair()
            j = dict(job(2),a=a,b=b,replacement=pair(),read=ready(),write=ready(),
                     size=rng.randint(2,6),width=rng.choice([1,3,5,7,8,11,15,21,64]),
                     commit=ready(),reset=rng.choice([0,9999,rng.randrange(80)]),
                     order=rng.choice(['row','snake','col']),space=128,
                     mode=rng.choice(['clear','carry']),bus=rng.choice(['parallel','priority']))
            for policy in ('reread','reuse'):
                for m in LAYOUTS[1:]:
                    r = self.run_job(dict(j,ports=policy,pack_banks=m))
                    for e in r['trace']:
                        if e['phase']=='gather' and 'input' in e:
                            seen.add((j['bus'],e['input']['ready']))
        self.assertEqual(seen,{(b,x) for b in ('parallel','priority') for x in (True,False)})

    def test_bad_reads(self):
        j = job(2,layout='xor')
        r = self.run_job(j)
        rows = r.pop('bank_reads')
        with self.assertRaisesRegex(AssertionError,'bank schema'):
            check(j,r)
        for seq in (rows[:-1],rows+[rows[-1]],rows[1:]):
            with self.assertRaisesRegex(AssertionError,'bank read'):
                check(j,dict(r,bank_reads=seq))
        for k in range(5):
            rows[2][k] ^= 1
            with self.assertRaisesRegex(AssertionError,'bank read'):
                check(j,dict(r,bank_reads=rows))
            rows[2][k] ^= 1

    def test_invalid(self):
        for j in (job(2,layout='wrong'), job(1,policy=None,layout='linear')):
            with self.assertRaises(subprocess.CalledProcessError):
                demo.capture(**j)
