import copy
import subprocess
import unittest

from examples.fetch import case
from examples.reshape import checked_bounds
from verify.descriptor import audit_setup
from verify.restart_bound import phase_bound, restart_bound
from verify.split_k import BINARY, expected, run


class FetchTests(unittest.TestCase):
    def test_one_edge_later_can_be_faster(self):
        for delay,span in [(5,17),(6,18),(7,17),(11,18),(64,64)]:
            j,r = checked_bounds(*case(delay))
            self.assertEqual((r.observed,r.phase),(span,span))
            self.assertEqual(j['events'][22],['U',1,0,8,int(delay!=6),1,1])

    def test_reset_on_either_response_or_activation(self):
        for pulses,returned,aborted in [((0,),0,0),((1,2),1,8),((4,),1,8),
                                         ((5,),0,8),((9,),1,16),((10,),0,16)]:
            args,opts = case(resets=pulses)
            job,_ = checked_bounds(args,opts)
            self.assertEqual((job['stale_fetch'],job['aborted_bytes']),(returned,aborted))
            self.assertEqual(job['activations'],1)
            self.assertEqual(job['c'],[-16256])
            self.assertEqual(run(*args,**opts,trace=False),expected(*args,**opts,trace=False))

    def test_256_resets_do_not_free_the_slot(self):
        args,opts = case(resets=tuple(range(1,257)),fetch=64,ack='1'+'0'*31)
        job,bound = checked_bounds(args,opts)
        self.assertEqual(job['events'][288],['O',0,0,8,1,1,2])
        self.assertEqual(job['events'][289],['L',256,0,8,1,0,0])
        self.assertEqual((job['stale_fetch'],job['descriptor_bytes']),(1,24))
        self.assertEqual(bound.observed,bound.phase)

    def test_stale_against_stale(self):
        args,opts = case(resets=(17,19,22))
        job,r = checked_bounds(args,opts)
        self.assertEqual(job['returns'][0][:2],[23,0])
        self.assertEqual(job['events'][23:25],[['O',1,0,8,i,1,1] for i in (0,1)])
        self.assertEqual((r.observed,r.phase),(19,19))
        for t,i,value in [(23,4,1),(24,1,3),(24,0,'U'),(24,5,0),(20,0,'L')]:
            bad = copy.deepcopy(job)
            bad['events'][t][i] = value
            with self.assertRaisesRegex(ValueError,f'clock {t} '):
                audit_setup(bad,args,opts)

    def test_explicit_mask_and_all_cuts(self):
        for mode in ('drain','overlap'):
            args,opts = case(mode=mode,resets=(),ack='00100')
            a = (*args[:4],('001','10','01'))
            old,_ = checked_bounds(a,opts)
            for t in range(old['cycles']+1):
                _,opts = case(mode=mode,resets=(t,),ack='00100')
                job,_ = checked_bounds(a,opts)
                self.assertEqual(job['c'],[-16256] if t<old['cycles'] else [31,36])

    def test_invalid_fetch(self):
        args,opts = case()
        for delay in (0,-1,65):
            with self.assertRaises(ValueError):
                expected(*args,**dict(opts,fetch=delay))
            for fn in (phase_bound,restart_bound):
                with self.assertRaises(ValueError):
                    kw = {'scratch':20} if fn==phase_bound else {}
                    fn((1,1,1,1),args[-1],opts['posted'],'1',descriptor=True,fetch=delay,**kw)
        for tail in [('--fetch','2'),('--descriptor','--fetch','0'),
                     ('--descriptor','--fetch','65'),('--descriptor','--fetch','2x')]:
            cmd = [BINARY,'--posted','address','2','1','1','--reshape','overlap','1',*tail]
            r = subprocess.run(cmd,input='1 1 1 1 20 1 1 1 -1 1 2 3',text=True,capture_output=True)
            self.assertEqual((r.returncode,r.stdout),(2,''))
