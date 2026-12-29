"""Verify atomic hit selection, reset boundaries and trace consistency."""
from copy import deepcopy
from random import Random
import unittest

from examples.cache_boundary import cases, execute
from test_model import operands
from test_stream import oracle
from verify.cadence import audit, tiled


class BoundaryTests(unittest.TestCase):
    def clean(self,job,layout,policy):
        got = execute(job,layout,policy)
        self.assertEqual(got['advance_watch'],dict(matched=len(got['trace']),first=None))
        size,cache,order = layout
        width,read,write,reset,holds = policy
        expected = oracle(*job,size,order,cache,width,0,holds,read,write,reset)
        self.assertEqual((got['trace'],got['stats']),expected[2:])
        return got

    def test_last_write(self):
        transitions = dict(A=0,B=0,immediate=0)
        for job,layout,policy in cases():
            run = self.clean(job,layout,policy)
            trace = run['trace']
            for t,row in enumerate(trace[:-1]):
                if row['panel']=='C' and row['ready'] and trace[t+1]['panel']!='C':
                    key = trace[t+1]['panel']
                    transitions['immediate' if key=='-' else key] += 1
                    for reset in range(t-1,t+3):
                        self.clean(job,layout,(*policy[:3],reset,True))
        self.assertEqual(transitions,dict(A=84,B=82,immediate=32))

    def test_custom_order_and_limits(self):
        rng = Random(214)
        for size in (1,2,4,16):
            job = operands(2*size+1,5,size+1,rng)
            job[0][0][0],job[1][-1][-1] = -128,127
            order = list(range(6))
            for cache in (2,3,4,128):
                rng.shuffle(order)
                layout = (size,cache,order)
                for policy in [(1,'1','1',-1,False),(7,'1001','001',43,True)]:
                    got = self.clean(job,layout,policy)
                    got.pop('advance_watch')
                    self.assertEqual(got,execute(job,layout,policy,watch=0))

    def test_two_hits(self):
        job = ([[1],[2]],[[3,4]])
        policy = (8,'1','1',-1,False)
        both = self.clean(job,(1,4,'row'),policy)
        self.assertEqual(both['stats']['cycles'],12)
        self.assertEqual([s[0] for s in both['flight']['samples']],[2,5,8,10])
        self.assertEqual(both['trace'][9]['panel'],'C')
        self.assertEqual(both['c'],[[3,4],[6,8]])
        for reset in range(14):
            self.clean(job,(1,4,'row'),(8,'1','1',reset,False))

    def test_tampered_capture(self):
        job,layout,policy = next(cases())
        good = self.clean(job,layout,policy)
        for row in good['trace']:
            row.update(phase='wrong',tile=-1,step=-1)
        audit(good,*job,*policy,13,layout=layout)
        for field,value in [('offset',-1),('target',False),('early',True),('panel','C'),
                            ('ready',True),('data',''),('data','ff'*4),('valid',False)]:
            bad = deepcopy(good)
            bad['trace'][0][field] = value
            with self.assertRaises(ValueError):
                audit(bad,*job,*policy,13,layout=layout)
        for probe in ('tile','drop','duplicate','order','clock','tail'):
            bad = deepcopy(good)
            rows = bad['flight']['samples']
            if probe=='tile':
                rows[-1][2] = 0
            elif probe=='drop':
                rows.pop()
            elif probe=='duplicate':
                rows.append(rows[-1])
            elif probe=='order':
                rows.reverse()
            elif probe=='clock':
                rows[-1][0] = len(bad['trace'])
            else:
                bad['trace'].pop()
            with self.assertRaises(ValueError):
                audit(bad,*job,*policy,13,layout=layout)

    def test_bad_layout(self):
        job = ([[1],[2]],[[3,4]])
        for layout in [(1,1,'row'),(0,2,'col'),(1,2,[1,1,2,3]),(1,2,[0,1,2]),
                       (1,2,[0,1,2,True]),(1,2,'unknown')]:
            with self.assertRaises(ValueError):
                list(tiled(*job,8,'1','1',-1,True,*layout))
