from copy import deepcopy
from itertools import product
import os
from pathlib import Path
import subprocess
import unittest

from examples.ring import scenarios, score, POLICIES, source
from verify.trace_reader import BINARY, Case, RingCase, batch, check, delivery

PROGRAM = Path(os.environ.get('READER_BINARY',BINARY))
MAX = (16,4096,16,128)


def play(i,policy):
    records,cap,mask,rst = list(scenarios(source()[1]))[i]
    case = RingCase(records,capacity=cap,policy=policy,ready=mask,resets=rst)
    return case,next(batch([case],PROGRAM))


class RingTest(unittest.TestCase):
    def test_two_wraps_and_late_reply(self):
        _,pin = play(0,'pin')
        case,t = play(0,'commit')
        self.assertEqual((delivery(pin),delivery(t),len(t)),(25,9,21))
        self.assertEqual(pin[4][17],2)
        self.assertEqual(pin[20][12:15],[1,2,0])  # read before overwrite
        self.assertEqual(t[4][12],1)
        self.assertEqual(t[6][12],2)
        self.assertEqual(t[20][3:6],[0,0,1])
        self.assertEqual(t[20][14:17],[2,2156134433,0])
        self.assertFalse(score(case,t)['changed stream'])
        with self.assertRaisesRegex(ValueError,'unfinished'):
            check(case,t[:9])

    def test_identical_words_mask_alias(self):
        case,t = play(1,'early')
        self.assertTrue(score(case,t)['equal alias'])
        self.assertFalse(score(case,t)['changed stream'])
        self.assertEqual((t[2][3],t[2][14]),(0,1))
        self.assertEqual(t[2][15],8650785)
        for col in range(18):
            wrong = deepcopy(t)
            wrong[2][col] ^= 1
            with self.assertRaisesRegex(ValueError,'clock 2'):
                check(case,wrong)

    def test_rollback_after_response(self):
        case,t = play(2,'early')
        self.assertTrue(score(case,t)['false marker'])
        self.assertEqual([r[7] for r in t if r[6]>=0 and r[8]>r[6]],[2156134433]*2)
        self.assertEqual(t[1][12],1)
        self.assertEqual(t[2][0],1)
        self.assertEqual(t[4][16],1)
        for policy in ('commit','pin'):
            c,s = play(2,policy)
            self.assertEqual(delivery(s),15)
            self.assertFalse(score(c,s)['live alias'])

    def test_projected_release_times(self):
        # Removing physical addresses must preserve the reader at fixed append times.
        log = source()[1]
        cases = [RingCase(rows,capacity=cap,ready=mask,resets=rst,policy=p)
                 for rows,_,mask,rst in scenarios(log)
                 for cap,p in product((1,2,3,8,256),('commit','pin'))]
        traces = list(batch(cases,PROGRAM))
        projected = []
        for c,t in zip(cases,traces,strict=True):
            clocks = [k for k,r in enumerate(t) if r[12]>=0]
            records = tuple((k,*row[1:]) for k,row in zip(clocks,c.records,strict=True))
            if c.capacity>=len(records):
                self.assertEqual(records,c.records)
            projected.append(Case(records,depth=c.depth,ready=c.ready,resets=c.resets))
        for t,original in zip(traces,batch(projected,PROGRAM),strict=True):
            self.assertEqual([r[:12] for r in t],original)

    def test_short_streams(self):
        total = 0
        for delays in product((1,2,5),repeat=3):
            rows = tuple((i,MAX,d,2) for i,d in enumerate(delays))
            cases = [RingCase(rows,depth=depth,ready=ready,resets=rst,capacity=cap,policy=p)
                     for cap,depth,ready,rst,p in product((1,2,3),(1,3),('1','001','110'),
                             [(),(0,),(1,),(2,),(3,),(4,),(1,2),(2,4)],POLICIES)]
            for c,t in zip(cases,batch(cases,PROGRAM),strict=True):
                if c.policy!='early':
                    self.assertFalse(score(c,t)['live alias'])
                    self.assertFalse(score(c,t)['changed stream'])
                    self.assertEqual(t[-1][8],3)
                total += 1
        self.assertEqual(total,11664)

    def test_invalid_inputs(self):
        row = ((0,MAX,1,1),)
        for kwargs in [dict(capacity=0),dict(capacity=257),dict(policy='other'),
                       dict(mode='serial'),dict(mode='blind')]:
            p = subprocess.run([PROGRAM,'--ring'],input=RingCase(row,**kwargs).encode()+'\n',
                               text=True,capture_output=True)
            self.assertEqual((p.returncode,p.stdout),(2,''))
        with self.assertRaisesRegex(ValueError,'mixed'):
            list(batch([Case(row),RingCase(row)],PROGRAM))
