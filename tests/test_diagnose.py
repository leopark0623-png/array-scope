import json
from pathlib import Path
import subprocess
import unittest

from examples.wide import workload, LogicalDelays
from verify.diagnose import SIGNALS, diagnose
from verify.split_k import run

ROOT = Path(__file__).resolve().parents[1]


def capture(name='reset'):
    return json.loads((ROOT/'examples'/f'diagnose-{name}.json').read_text())


class DiagnosisTests(unittest.TestCase):
    def test_external_ambiguity(self):
        left,right = capture(),capture('drop')
        for job in (left,right):
            del job['probes']
        self.assertEqual(left,right)
        self.assertEqual(diagnose(left,10),dict(status='ambiguous',
                         candidates=['drop-upgrade@129','miss-reset@65'],
                         first={'source':[141,'K','R',7]}))

    def test_slot_does_not_prove_cause(self):
        a,b = (diagnose(capture(x),10,'slot') for x in ('drop','reset'))
        self.assertEqual(a,b)
        self.assertEqual(a['status'],'ambiguous')
        self.assertEqual(a['first']['slot'],[129,7,8])

    def test_one_bit_is_sufficient_here(self):
        for name,label,bit in [('reset','miss-reset@65',1),('drop','drop-upgrade@129',0)]:
            job = capture(name)
            full = diagnose(job,10,'both')
            self.assertEqual(full['candidates'],[label])
            self.assertEqual(full['first'].get('wait'),[65,0,1] if bit else None)
            job['probes'] = [[65,bit]]
            self.assertEqual(diagnose(job,10,'reset')['candidates'],[label])
            with self.assertRaisesRegex(ValueError,'probe'):
                diagnose(job,10,'both')

    def test_correct_control(self):
        for mode in SIGNALS:
            self.assertEqual(diagnose(capture('good'),10,mode),
                             dict(status='consistent',candidates=['healthy'],first={}))

    def test_unexplained_bit(self):
        job = capture()
        job['probes'][0][1] = 1
        result = diagnose(job,10,'both')
        self.assertEqual(result['first']['wait'],[39,0,1])
        self.assertEqual(result['status'],'unexplained')
        self.assertFalse(result['candidates'])

    def test_missing_end_even_with_rewritten_length(self):
        job = capture()
        job['events'].pop()
        with self.assertRaisesRegex(ValueError,'full trace'):
            diagnose(job,10)
        job['cycles'] -= 1
        with self.assertRaisesRegex(ValueError,'output'):
            diagnose(job,10)

    def test_bad_samples(self):
        for data in ([],[[65,2]],[[65,True]],[[64,0]],[[65,0],[65,1]],[[65]],None):
            with self.assertRaisesRegex(ValueError,'probe'):
                diagnose(dict(capture(),probes=data),10,'reset')
        job = capture()
        p = job['probes']
        for data in (p[:-1],p[::-1],p[:1]+p):
            with self.assertRaisesRegex(ValueError,'probe'):
                diagnose(dict(job,probes=data),10,'slot')

    def test_history_and_blocking(self):
        for key,index,field in [('returns',0,5),('returns',0,4),('events',142,5),
                                ('events',141,3),('events',141,2)]:
            with self.subTest(key=key,index=index,field=field):
                job = capture()
                job[key][index][field] += 1
                with self.assertRaises(ValueError):
                    diagnose(job,10)
        job = capture()
        job['returns'].pop()
        with self.assertRaisesRegex(ValueError,'incomplete'):
            diagnose(job,10)

    def test_invalid_configuration_and_rows(self):
        for slots,signals in [(0,'bus'),(True,'slot'),(33,'both'),(10,'bad'),(1,'bus')]:
            with self.assertRaises(ValueError):
                diagnose(capture(),slots,signals)
        for row in (None,['R'],[],['?',0,0,0,0,0,0]):
            job = capture()
            job['events'][0] = row
            with self.assertRaises(ValueError):
                diagnose(job,10)

    def test_masked_fault_does_not_convict_healthy_model(self):
        a,b,d,budget = workload(3,8)
        job = run(a,b,d,budget-8,masks=('101','011','110'),reset=(34,35),
                  refill='dual',queue=(6,(1,),'00011'),lane='rr',observe=True,
                  posted=('guarded',9,(10,2,24,16,18,15,10),'00011'))
        self.assertEqual(diagnose(job,9)['candidates'],['healthy','miss-reset@34'])
        self.assertEqual(diagnose(job,9,'reset')['candidates'],['healthy'])

    def test_acceptance_and_reply_same_edge(self):
        job = run(*workload(9,5),refill='dual',queue=(6,(1,),'00011'),lane='rr',
                  posted=('guarded',10,LogicalDelays((2,12,20,8,24,13,1)),'00011'),observe=True)
        self.assertEqual(job['events'][98][0],'R')
        self.assertIn([98,0,10],job['probes'])
        self.assertEqual(diagnose(job,10,'both')['candidates'],['healthy'])

    def test_compact_capture(self):
        opts = dict(posted=('guarded',10,(2,),'1'),reset=(0,1,35))
        job = run(*workload(5,5),observe='reset',**opts)
        self.assertEqual(job['probes'],[[0,0],[1,0],[35,0]])
        for mode in ('bus','reset'):
            self.assertIn('healthy',diagnose(job,10,mode)['candidates'])
        with self.assertRaisesRegex(ValueError,'probe'):
            diagnose(job,10,'both')
        with self.assertRaisesRegex(ValueError,'probe mode'):
            run(*workload(5,5),observe='typo',**opts)

    def test_observation_requires_traced_guarded_model(self):
        for policy,trace in [('guarded',False),('wide',True)]:
            with self.assertRaises(subprocess.CalledProcessError) as err:
                run(*workload(5,5),trace=trace,posted=(policy,10,(1,),'1'),observe=True)
            self.assertEqual(err.exception.returncode,2)
