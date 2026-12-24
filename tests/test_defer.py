from copy import deepcopy
from itertools import product
import subprocess
import unittest

from examples.defer import compare
from examples.fetch import case
from examples.reshape import checked_bounds
from verify.descriptor import audit_setup
from verify.restart_bound import restart_bound
from verify.split_k import BINARY, expected, run


def setup(ack='00001',read='101',delays=(12,12),edges=(6,10)):
    args,opts = case(resets=edges,fetch=None,ack=ack)
    return (*args[:4],(read,'1','1')),dict(opts,tags=(2,*delays),defer=True)


class DeferTests(unittest.TestCase):
    def test_second_reset_reverses_gain(self):
        cfg = '00001','101',(12,12)
        self.assertEqual(compare(*cfg,(6,)),[(46,24,1),(36,32,2),(31,24,1)])
        self.assertEqual(compare(*cfg,(6,10)),[(42,24,1),(32,32,2),(36,32,2)])
        args,opts = setup()
        job,_ = checked_bounds(args,opts)
        stale = [(t,e[7]) for t,e in enumerate(job['events'])
                 if e[0]=='G' and e[6] and e[7]!=e[1]]
        self.assertEqual(stale,[(14,0),(24,1)])
        self.assertEqual(run(*args,**opts,trace=False),expected(*args,**opts,trace=False))

    def test_reset_is_not_an_input_to_issue_planning(self):
        baseline = checked_bounds(*setup(edges=()))[0]['events']
        for edge in range(21):
            args,opts = setup(edges=(edge,))
            job,r = checked_bounds(args,opts)
            self.assertEqual(job['events'][:edge],baseline[:edge])
            self.assertEqual(job['events'][edge][0],'X')
            self.assertEqual(job['c'],[-16256])
            self.assertEqual(r.observed,r.phase)

    def test_early_offer_without_handshake_rejected(self):
        args,opts = setup()
        job,_ = checked_bounds(args,opts)
        bad = deepcopy(job)
        bad['events'][1][2:4] = [8,1]
        with self.assertRaisesRegex(ValueError,'clock 1 tag offer'):
            audit_setup(bad,args,opts)

    def test_last_slot(self):
        args,opts = setup('0'*31+'1','1',(1,1),())
        job,_ = checked_bounds(args,opts)
        self.assertEqual([t for t,e in enumerate(job['events']) if e[0]=='G' and e[4]],[0,62])
        self.assertEqual(job['fetch_peak'],1)
        self.assertEqual(job['events'][63][5:7],[0,1])

    def test_nominal_returns(self):
        masks = [format(i,'03b') for i in range(1,8)] + ['1'+'0'*31]
        for read,ack,d in product(masks,masks,[(1,1),(8,1),(1,64),(64,1),(4,4)]):
            args,opts = setup(ack,read,d,())
            def dates(defer):
                job,_ = checked_bounds(args,dict(opts,defer=defer))
                return [t for t,e in enumerate(job['events']) if e[0]=='G' and e[6]]
            self.assertEqual(dates(True),dates(False),(read,ack,d))

    def test_independent_panel_mask(self):
        for panel in ('1','001','000001'):
            budget = restart_bound((1,1,1,1),('1','1','1'),('address',2,(1,),'0001'),
                                   '1',(2,(1,),panel),descriptor=True,tags=(2,4,4))
            self.assertEqual(budget['tag_returns'],28)
            self.assertEqual(budget['panel_returns'],4*(1+len(panel)))

    def test_requires_two_slots(self):
        args,opts = setup()
        for tags in (None,(1,4,4)):
            with self.assertRaises(ValueError):
                expected(*args,**dict(opts,tags=tags))
            cmd = [BINARY,'--posted','address','2','1','1','--reshape','overlap','1',
                   '--descriptor'] + (['--tags','1','4','4'] if tags else []) + ['--defer']
            p = subprocess.run(cmd,input='1 1 1 1 20 1 1 1 -1 1 2 3',text=True,capture_output=True)
            self.assertEqual((p.returncode,p.stdout),(2,''))
