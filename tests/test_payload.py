from copy import deepcopy
import json
from pathlib import Path
import subprocess
import unittest

from examples.payload import control,experiment,scan,faults,inject
from verify.diagnose import diagnose
from verify.split_k import run
from verify.wiring import PROBES,SQUARES,ORDERED,identify,signatures


class DataTest(unittest.TestCase):
    def setUp(self):
        def read(label):
            return json.loads((Path(__file__).resolve().parents[1]/'examples'/('payload-'+label+'.json')).read_text())
        self.good,self.bad,self.plan = map(read,['control','reversed','plan'])

    def test_cancellation(self):
        with self.assertRaisesRegex(ValueError,'clock 9 job 1 pending.M expected 3 got 5'):
            diagnose(self.bad,2,plan=self.plan)
        self.good.pop('descriptor_state')
        self.bad.pop('descriptor_state')
        self.assertEqual(self.good,self.bad)
        self.assertEqual(diagnose(self.good,2,'both',self.plan)['descriptor']['data'],'unobserved')
        with self.assertRaisesRegex(ValueError,'missing descriptor data'):
            diagnose(self.good,2,plan=self.plan,require_data=True)

    def test_reset_during_panel_drain(self):
        args,opts = experiment([(2,2,2,2)]*3,(9,10))
        opts.update(refill='dual',queue=(2,(5,),'1'))
        job,_ = control(args,opts)
        self.assertEqual([e[0] for e in job['events'][8:14]],list('QXXDDD'))
        self.assertEqual(job['descriptor_state'][7:9],
                         [[t,t-8,0,0,0,0,0,0,2,2,2,2] for t in (9,10)])

    def test_final_and_interrupted_install(self):
        for edge in (5,6,7):
            job,_ = control(*experiment([(1,4,2,3),(2,3,1,2)],(edge,)))
            row = job['descriptor_state'][edge]
            self.assertEqual(row[2:7],[0]*5)
            self.assertEqual(row[7:],[-1,0,0,0,0] if edge<=6 else [0,1,4,2,3])
            self.assertEqual(job['descriptor_state'][-1][7:],[1,2,3,1,2])

    def test_mutations(self):
        for clock,field in [(1,3),(5,5),(6,9),(9,2),(10,4),(12,1),(13,6),(17,7),(18,11)]:
            job = deepcopy(self.good)
            job['descriptor_state'][clock][field] += 1
            with self.subTest(clock=clock),self.assertRaisesRegex(ValueError,f'clock {clock} job'):
                diagnose(job,2,plan=self.plan)
        rows = self.good['descriptor_state']
        for bad in (False,[],rows[1:],rows[:-1],rows+rows,[[False]+rows[0][1:]]+rows[1:]):
            with self.assertRaises(ValueError):
                diagnose(dict(self.good,descriptor_state=bad),2,plan=self.plan)

    def test_opt_in(self):
        args,opts = experiment([(1,1,1,1)],())
        self.assertNotIn('descriptor_state',run(*args,**opts,observe=True))
        opts.pop('tags')
        with self.assertRaises(subprocess.CalledProcessError):
            run(*args,**opts,observe='data')


class WiringTest(unittest.TestCase):
    def test_scan(self):
        rows = scan()
        self.assertEqual(rows,list(map(list,PROBES)))
        self.assertEqual(identify(rows),('match',))
        self.assertEqual(len(set(signatures(rows))|{0,63}),33)
        for skip in range(6):
            columns = {(n & ~(1<<skip)) for n in (*signatures(rows),0,63)}
            self.assertLess(len(columns),33)

    def test_fault_dictionary(self):
        probes = list(map(list,PROBES))
        cases = list(faults())
        self.assertEqual(len(set(cases)),1457)
        for case in cases:
            self.assertEqual(identify(inject(probes,case)),case)
        for suite,total in [(ORDERED,1406),(SQUARES,1191)]:
            rows = list(map(list,suite))
            self.assertEqual(sum(inject(rows,c)!=rows for c in cases),total)

    def test_limits(self):
        for bad in (None,[],PROBES[:-1],PROBES+PROBES,[(True,1,1,1)]*6,[(1,1,32,1)]*6,
                    [(1,-1,1,1)]*6,[[1,1]]*6):
            with self.assertRaises(ValueError):
                identify(bad)
        rows = inject(PROBES,('swap','M4','D7'))
        self.assertEqual(identify(inject(rows,('swap','K1','N1'))),('unclassified',))
