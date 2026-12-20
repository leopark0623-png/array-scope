"""Trace synthetic probe errors to accepted reads, including after replacement."""
from copy import deepcopy
from dataclasses import replace
import json
import random
import unittest

from test_model import encode, invoke, operands
from verify.lineage import locate
from verify.shrink import Case, reduce_case, signature


class OriginTests(unittest.TestCase):
    def capture(self,jobs,*args):
        proc = invoke(''.join(encode(*job) for job in jobs),'--resume','1','--trace','1',
                      '--inspect','1','--size','2','--stage','8','--bandwidth','3',
                      '--stalls','1','--read-ready','001','--write-ready','10',*args)
        self.assertEqual(proc.returncode,0,proc.stderr)
        run = json.loads(proc.stdout)
        self.assertIsNone(locate(run,jobs))
        return run

    def test_all_active_links(self):
        rng = random.Random(217)
        jobs = [operands(3,4,5,rng)]
        run = self.capture(jobs,'--order','snake')
        kinds = set()
        for frame in run['inspection']:
            e = run['trace'][frame['cycle']]
            for pos,cell in enumerate(frame['cells']):
                if not cell[0]:
                    continue
                i,j = frame['origin']
                r,c = divmod(pos,2)
                q = e['step']-r-c-int(e['phase']=='stall')
                cell[1] ^= 1
                issue = locate(run,jobs)
                cell[1] ^= 1
                for side,coord in [('A',[i+r,q]),('B',[q,j+c])]:
                    src = issue['sources'][side]
                    self.assertEqual(src['coord'],coord)
                    event = run['trace'][src['accepted']]
                    self.assertTrue(event['ready'] and event['panel']==side)
                    self.assertEqual(bytes.fromhex(event['data'])[src['lane']],src['byte']%256)
                    self.assertLess(src['accepted'],frame['cycle'])
                    kinds.add((side,src['hit'],src['early']))
        self.assertTrue(any(hit and early for _,hit,early in kinds))
        self.assertTrue(any(hit and not early for _,hit,early in kinds))

    def test_reset_cancels_held_reads(self):
        rng = random.Random(242)
        jobs = [operands(3,4,4,rng),operands(4,3,3,rng)]
        old = self.capture(jobs[:1])
        for reset in range(len(old['trace'])+1):
            run = self.capture(jobs,'--replace','1','--reset-at',str(reset))
            frame = next(x for x in run['inspection'] if x['generation']==1)
            frame['cells'][0][3] ^= 1
            fault = locate(run,jobs)
            self.assertEqual(fault['fields'],['south'])
            self.assertEqual(fault['generation'],1)
            self.assertGreater(fault['sources']['B']['offer'],reset)

    def test_reject_corruption(self):
        jobs = [operands(3,4,4,random.Random(54))]
        run = self.capture(jobs)
        for idx,key,value in [(0,'data','00'),(1,'target',1),(2,'ready',False),
                              (0,'valid',False),(1,'generation',1)]:
            bad = deepcopy(run)
            bad['trace'][idx][key] = value
            with self.assertRaises(ValueError):
                locate(bad,jobs)
        for event in run['trace'][:3]:
            event['data'] = '000000'
        with self.assertRaisesRegex(ValueError,'wrong accepted panel'):
            locate(run,jobs)


class ReductionTests(unittest.TestCase):
    def test_input_contract(self):
        c = Case(((0,),),((1,),),(0,),(0,0),(0,0,0,0))
        c.validate()
        for bad in [replace(c,a=((128,),)),replace(c,b=((0,1),)),replace(c,path=(1,)),
                    replace(c,reads=(0,64)),replace(c,writes=()),replace(c,reads=(False,0))]:
            with self.assertRaises(ValueError):
                bad.validate()
        with self.assertRaisesRegex(ValueError,'no active operand'):
            reduce_case(c,lambda _: dict(first=None))

    def test_nonmonotone_wait(self):
        c = Case(((1,),),((1,),),(0,),(4,0),(0,0,0,0))
        def replay(case):
            src = dict(byte=1,observed=0,hit=False,early=False)
            bad = dict(fields=['east'],sources={'A':src})
            return dict(first=bad if case.reads[0] in (1,4) else None,output_matches=False)
        small,steps = reduce_case(c,replay)
        self.assertEqual(small.reads,(1,0))
        self.assertEqual(signature(steps[0]),signature(steps[-1]))
