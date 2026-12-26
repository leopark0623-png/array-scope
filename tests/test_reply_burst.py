"""One reply path, including pinned offers, address reuse and local clock gating."""
from copy import deepcopy
import random
import subprocess
import unittest

from examples.payload import experiment
from examples.reply_burst import (SLOW, JobDelays, capture_control, check_waits, compare_ports, fence_case,
                                  install, milestone, replay, times, workload)
from verify.descriptor import audit_setup
from verify.shadow import decode, setup_plan
from verify.split_k import compare, expected, run


class ReplyBurst(unittest.TestCase):
    def test_two_word_service(self):
        jobs = replay()
        self.assertEqual(times(jobs),[112,112,107,102])
        self.assertEqual(list(map(install,jobs)),[66,66,61,56])
        for i,owners in [(1,[0,1,0,1]),(2,[0,1,1])]:
            rows = jobs[i]['reply_mux']
            self.assertEqual([r[3] for r in rows if r[0]>45 and r[4]],owners)
            self.assertEqual(check_waits(jobs[i],i),[i,1])

    def test_pinned_spill(self):
        j = replay((44,*SLOW[1:]))[2]
        rows = [r for r in j['reply_mux'] if 46<=r[0]<=50]
        self.assertEqual(rows[0],[46,5,-1,0,0])
        self.assertEqual(rows[-1],[50,5,1,0,1])
        self.assertEqual(j['publication_clocks'],107)
        rows[-1][3] = 1
        with self.assertRaisesRegex(ValueError,'changed winner'):
            check_waits(j,2)

    def test_cancel_selection_keep_requests(self):
        a,o = experiment([(2,4,4,2)]*3,(45,49),tags=(2,4,1))
        a = (*a[:3],44,('1','1','1'))
        o.update(posted=('guarded',4,JobDelays(((1,1),)*3),'10000'),reply_burst=1)
        j = run(*a,**o)
        compare(j,expected(*a,**o))
        audit_setup(j,a,o)
        self.assertEqual([r for r in j['reply_mux'] if 48<=r[0]<=50],
                         [[48,4,1,0,0],[50,4,1,1,1]])
        self.assertEqual(j['events'][50][6:8],[1,1])
        self.assertIn([55,4,'R',2,1,53,5],j['returns'])
        check_waits(j,1)
        bad = deepcopy(j)
        bad['reply_mux'].pop()
        with self.assertRaisesRegex(ValueError,'wrong reply arbitration'):
            audit_setup(bad,a,o)

    def test_two_resets_and_forwarding(self):
        jobs = compare_ports(*fence_case(32),12,'bounded')
        self.assertEqual(times(jobs),[127,107,103,107])
        self.assertEqual([[e[0] for e in j['events'] if e[0] in ('K','R','Y')]
                          for j in jobs[2:]], [list('KKKY'),list('KRRK')])
        jobs = compare_ports(*fence_case(64),12,'bounded')
        self.assertEqual(times(jobs),[122]*4)
        self.assertEqual(milestone(jobs[2]),[61,85,86,15,122])

    def test_trace_holds_reverse_gain(self):
        case = (38,'100000000',1,1,1,64)
        jobs = replay(case)
        self.assertEqual(capture_control(case,jobs),[
            [[128,2,130,150],[119,20,139,150]],
            [[128,0,128,150],[119,0,119,150]],
            [[128,0,128,148],[119,0,119,130]]])
        self.assertEqual(times(jobs),[130,130,139,130])
        self.assertEqual([j['cycles'] for j in jobs],[128,119,119,101])
        for j in jobs:
            enabled = [t for t,r in enumerate(j['coupled']) if r[19]]
            self.assertEqual(enabled[install(j)],84)

    def test_missed_opportunities(self):
        fake = dict(reply_mux=[[1,3,0,1,1],[2,3,1,1,1]])
        with self.assertRaisesRegex(ValueError,'unfair grant'):
            check_waits(fake,1)
        self.assertEqual(check_waits(fake,2),[2,0])

    def test_irregular_grants_and_resets(self):
        rng = random.Random(146)

        def mask():
            return rng.choice(('1','101','10000','1001100','00101','010','110001','0000001'))

        for i in range(1600):
            burst = rng.randrange(1,3)
            tags = rng.randrange(1,3)
            first = rng.randrange(1,45)
            edges = (first,first+rng.randrange(1,12))
            a,o = experiment([(2,4,4,2)]*3,edges,tags=(tags,rng.randint(1,10),rng.randint(1,10)))
            a = (*a[:3],44,(mask(),'1','1'))
            delays = JobDelays(tuple((rng.randint(1,25),rng.randint(1,10)) for _ in range(3)))
            o.update(posted=('guarded',4,delays,mask()),reply_burst=burst)
            if tags==2:
                o.update(rng.choice(({},dict(feedback=3),dict(defer=True),dict(forecast='0101'))))
            with self.subTest(index=i,edges=edges,burst=burst):
                j = run(*a,**o)
                compare(j,expected(*a,**o))
                audit_setup(j,a,o)
                check_waits(j,burst)

    def test_invalid_modes(self):
        a,o = workload()
        for overrides in [dict(tags=None),dict(dedicated=True),dict(setup_port=('rr','1')),
                          dict(reply_burst=0),dict(reply_burst=3)]:
            opts = dict(o,reply_burst=1)
            opts.update(overrides)
            with self.assertRaises(ValueError):
                expected(*a,**opts)
            with self.assertRaises(subprocess.CalledProcessError) as exc:
                run(*a,**opts,capture_errors=True)
            self.assertEqual(exc.exception.returncode,2)
        for value in (True,0,3,'1'):
            with self.assertRaisesRegex(ValueError,'burst plan'):
                decode(dict(setup_plan(a,o),reply_burst=value),o['replace'])

    def test_tag_and_issue_policies(self):
        a,o = workload(45,JobDelays(((1,1),(18,2))),'10000')
        a = (*a[:4],('1','1','1'))
        for controls in [dict(tags=(1,4,1)),dict(defer=True),dict(feedback=3),dict(forecast='101')]:
            for burst in (1,2):
                opts = dict(o,reply_burst=burst,**controls)
                j = run(*a,**opts)
                compare(j,expected(*a,**opts))
                audit_setup(j,a,opts)
                check_waits(j,burst)
