"""Registered output bank response and absolute-time handshake checks."""
import random
import subprocess
import unittest

from pin_reference import check
from test_model import operands
from test_stream_pins import demo
from bank_timing import workload, TIMINGS
from output_banks import job, LAYOUTS


class Timing(unittest.TestCase):
    def run_job(self,j):
        r = demo.capture(**j)
        check(j,r)
        if j['bank_timing']:
            # Every read has a unique fate. Reset kills all slots due on
            # that edge, even if the corresponding output was ready.
            received = [(t,w,b,a,z) for _,t,g,i,w,b,a,z,v in r['bank_returns']]
            self.assertEqual(received,[tuple(x) for x in r['bank_reads']
                                       if r['trace'][x[0]+1]['phase']!='reset'])
            issued = {x[0] for x in r['bank_reads']}
            delivered = {x[0] for x in r['bank_returns']}
            if j['bank_timing']=='serial':
                self.assertFalse(issued & delivered)
            held = {t for t,g,start,i,off in r['offers'] if t!=start}
            self.assertFalse(held & (issued|delivered))
        return r

    def test_schedule(self):
        for layout,mask,expected in [
                ('linear','1',[20,28,22]),('stripe','1',[18,24,20]),
                ('stripe','1000000',[23,30,23]),('stripe','0000111',[20,27,27])]:
            runs = [self.run_job(workload(mask,t,layout)) for t in TIMINGS]
            self.assertEqual([len(r['trace']) for r in runs],expected)
            for r in runs[1:]:
                self.assertEqual(r['c'],runs[0]['c'])
                self.assertEqual(len(r['bank_returns']),12)
        p = self.run_job(workload(timing='pipeline'))
        self.assertEqual(p['collections'][1],[12,1,0,0,2,2,3])
        self.assertEqual(p['bank_returns'][2],[13,12,1,0,2,0,1,2,2**32-254])
        self.assertEqual([x[0] for x in p['offers']],[14,18])

    def test_cancel_every_edge(self):
        for timing in TIMINGS[1:]:
            for layout in ('stripe','linear'):
                j = dict(workload('0010000',timing,layout),reset=999,
                         replacement=([[-128]],[[127]]),commit='00001')
                full = self.run_job(j)
                n = len(full['trace'])
                for cut in range(n+1):
                    with self.subTest(mode=timing,layout=layout,cut=cut):
                        r = self.run_job(dict(j,reset=cut))
                        for key in ('bank_reads','bank_returns','collections','offers','routes'):
                            self.assertEqual([x for x in r[key] if x[0]<=cut],
                                             [x for x in full[key] if x[0]<cut])
                        if cut<n:
                            self.assertEqual(r['c'],[[-16256]])
                            self.assertEqual(r['bank_returns'][-1][2:],[1,0,0,0,0,0,2**32-16256])
                        else:
                            self.assertEqual(r,dict(full,reset_at=cut))

    def test_retained_only(self):
        for timing in TIMINGS[1:]:
            j = dict(job(2,'1','reuse','stripe'),width=1,bank_timing=timing)
            r = self.run_job(j)
            self.assertEqual(len(r['bank_returns']),4)
            self.assertEqual(len(r['offers']),16)
            self.assertEqual(len(r['collections']),20)
            self.assertEqual([x[0] for x in r['bank_returns']],
                             [x[0] for x in r['offers'][::4]])

    def test_capacity(self):
        a,b = [[-128]]*16,[[127]*16]
        for timing,expected in [('pipeline',129),('serial',256)]:
            j = dict(workload(timing=timing),size=16,width=65536,a=a,b=b,replacement=(a,b))
            r = self.run_job(j)
            self.assertEqual(len(r['collections']),expected)
            self.assertEqual(len(r['bank_returns']),256)
            self.assertEqual(r['collections'][-1][4:],[256,-1,-1])

    def test_random_restart(self):
        rng = random.Random(287)
        def pair():
            return operands(rng.randrange(1,8),rng.randrange(1,6),rng.randrange(1,8),rng)
        def mask():
            return ''.join(rng.choices('001',k=rng.randrange(7)))+'1'
        seen = set()
        for _ in range(120):
            a,b = pair()
            j = dict(workload(),a=a,b=b,replacement=pair(),size=rng.randint(1,6),
                     width=rng.choice([1,3,5,7,12,13,15,19,24,33,64]),
                     space=128,reset=rng.choice([0,9999,rng.randrange(100)]),
                     write=mask(),read=mask(),commit=mask(),mode=rng.choice(['clear','carry']),
                     bus=rng.choice(['parallel','priority']),order=rng.choice(['row','col','snake']),
                     pack_banks=rng.choice(LAYOUTS[1:]))
            for p in ('reread','reuse'):
                for timing in TIMINGS[1:]:
                    r = self.run_job(dict(j,ports=p,bank_timing=timing))
                    for t in {x[0] for x in r['bank_returns']}:
                        if 'input' in r['trace'][t]:
                            seen.add((j['bus'],r['trace'][t]['input']['ready']))
        self.assertEqual(seen,{(b,x) for b in ('parallel','priority') for x in (True,False)})

    def test_bad_records(self):
        j = workload(timing='pipeline')
        r = self.run_job(j)
        rows = r.pop('bank_returns')
        with self.assertRaisesRegex(AssertionError,'return schema'):
            check(j,r)
        for seq in (rows[:-1],rows+[rows[-1]],rows[1:]):
            with self.assertRaisesRegex(AssertionError,'bank return'):
                check(j,dict(r,bank_returns=seq))
        for k in range(9):
            rows[0][k] ^= 1
            with self.assertRaisesRegex(AssertionError,'clock 12 bank return'):
                check(j,dict(r,bank_returns=rows))
            rows[0][k] ^= 1

    def test_invalid(self):
        for j in (workload(timing='late'),workload(timing='pipeline',layout=None),
                  dict(workload(timing='serial'),ports=None)):
            with self.assertRaises(subprocess.CalledProcessError):
                demo.capture(**j)
