"""Activation, cancellation, staging and publication have distinct boundaries."""
from copy import deepcopy
import unittest

from examples.generations import PROBE, CFG, audit, control, inputs, measure
from examples.payload import experiment


def observed(args,opts):
    baseline,_ = control(args,opts)
    return measure(args,opts,baseline,CFG,PROBE)


class Generations(unittest.TestCase):
    def test_windows(self):
        for paced,stage,ready in ((False,37,47),(True,83,95)):
            for cut,words in ((6,0),(stage,0),(stage+1,2),(ready,6)):
                args,opts = inputs(cut,paced,True)
                job = observed(args,opts)
                result = audit(job,args,opts)
                old,new = result['jobs']
                self.assertEqual(old['staged'],words)
                self.assertEqual(job['discarded_bytes'],4*words)
                self.assertEqual(old['cancel'],cut)
                self.assertNotIn('publish',old)
                self.assertEqual(job['commit'][0],1)
                self.assertEqual(new['products'],42)
                self.assertEqual(result['misrouted'],[])
                self.assertEqual(result['wrong'],[])
            args,opts = inputs(None,paced,True)
            self.assertEqual(observed(args,opts)['commit'],[0,ready])

    def test_partial_wave_and_clock_gating(self):
        for paced,count in ((False,32),(True,14)):
            args,opts = inputs(25,paced,False)
            job = observed(args,opts)
            old,new = audit(job,args,opts)['jobs']
            self.assertEqual(old['products'],count)
            self.assertEqual(new['install'],38)
            self.assertGreater(new['publish'],job['commit'][1])
            for change in ('lost','duplicate','sum','operand','wall','hold','stage','discard'):
                bad = deepcopy(job)
                if change=='lost':
                    bad['updates'].pop(0)
                elif change=='duplicate':
                    bad['updates'].append(bad['updates'][0])
                elif change=='sum':
                    bad['updates'][0][-1] += 1
                elif change=='operand':
                    bad['updates'][0][3] *= -1
                elif change=='wall':
                    bad['coupled'][6][19] = 0
                elif change=='hold':
                    bad['updates'][0][0] = 25
                elif change=='stage':
                    bad['events'][bad['origins'][0][1]][5] += 1
                else:
                    bad['discarded_bytes'] += 4
                with self.assertRaises(ValueError,msg=change):
                    audit(bad,args,opts)

    def test_alias_and_invalid_origin(self):
        args,opts = inputs(47,False,True)
        job = observed(args,opts)
        job['origins'][0] = [0,37,0]
        result = audit(job,args,opts)
        self.assertEqual(result['wrong'],[])
        self.assertEqual(result['misrouted'],[0])
        for source in ([0,37,1],[0,36,0],[False,37,0],[1,37,0],[-1,37,0],[]):
            job['origins'][0] = source
            with self.assertRaises(ValueError):
                audit(job,args,opts)

    def test_two_restarts_odd_tail_and_extremes(self):
        args,opts = experiment([(3,7,2,3),(1,1,1,1),(3,5,3,2)],(41,53),tags=(2,4,1))
        a,b = opts['replace'][2][-1]
        for row in a+b:
            row[:] = [-128]*len(row)
        job = observed(args,opts)
        result = audit(job,args,opts)
        self.assertEqual([j['staged'] for j in result['jobs']],[4,1,9])
        self.assertEqual(job['c'],[81920]*9)
        self.assertEqual(result['misrouted'],[])
        self.assertEqual(result['wrong'],[])
        job['origins'][8] = [*job['origins'][0][:2],1]
        self.assertEqual(audit(job,args,opts)['misrouted'],[8])
