import random
import subprocess
import unittest

from examples.job_latency import check_service, fixture, replay
from examples.reshape import checked_bounds
from examples.reset_train import checked
from examples.return_lane import CASE
from examples.spill_banks import POLICIES, audit
from verify.posted import JobDelays
from verify.split_k import BINARY, expected, run


class JobLatencyTests(unittest.TestCase):
    def test_latency_assignment_and_retirement(self):
        for mode,clock,reply in [('order',143,140),('first',80,77),('both',81,77)]:
            a,t = replay('address',mode)
            b,u = replay('alternate',mode)
            self.assertEqual((t,u),(80,clock))
            self.assertEqual(a[2,'R'],(76,77))
            self.assertEqual(b[2,'R'],(76,reply))
            self.assertEqual(b[1,'W'],(16,80 if mode=='both' else 18))
            self.assertNotIn((1,'W'),a)

    def test_wrong_assignment_detected_even_when_value_matches(self):
        args,opts = fixture('alternate','order',64,17,'1')
        j = run(*args,**opts)
        starts = audit(j,opts)
        with self.assertRaisesRegex(ValueError,'clock 77'):
            check_service(j,starts,'first',64,'1')

    def test_skip_job_and_keep_old_due_clock(self):
        args,opts = fixture('alternate','first',12,9,'1')
        opts['posted'] = ('alternate',2,JobDelays(((12,3),(60,61),(4,6))),'1')
        j,_ = checked_bounds(args,opts)
        self.assertEqual([e[0] for e in j['events'][24:26]],['H','R'])
        self.assertEqual([r[0] for r in j['returns']],[19,24,31])
        self.assertEqual(j['returns'][0][4],1)
        self.assertEqual(j['c'],[-127])

    def test_last_pair_and_shared_lane(self):
        # All fifteen resets precede the first request. The final job uses row 15.
        table = JobDelays(((64,64),)*15+((2,5),))
        opts = dict(reset=tuple(range(15)),posted=('alternate',10,table,'0001'),
                    refill='dual',queue=(5,(1,),'0001'),lane='rr')
        j = checked(CASE,**opts)
        self.assertEqual(j['c'],[-55504,3052,-44434,2314,-12372,552])
        self.assertTrue(all(r[3]>=256 for r in j['returns']))
        self.assertEqual(checked(CASE,trace=False,**opts),dict(j,events=[],returns=[],lane=[]))

    def test_stalls_resets_and_forwarding(self):
        rng = random.Random(316)
        for i in range(120):
            args,opts = fixture(POLICIES[i%2],'first',12,rng.randint(9,24),'0001')
            rows = tuple((rng.randint(1,64),rng.randint(1,64)) for _ in range(3))
            policy = ('address','alternate','global','forward','retain')[i%5]
            opts['posted'] = (policy,2,JobDelays(rows),rng.choice(('1','010','0001')))
            opts['replace'] = (rng.choice(('drain','overlap')),'001',*opts['replace'][2:])
            if i%3==0:
                opts['tags'] = (2,3,1)
            j,_ = checked_bounds(args,opts)
            self.assertEqual((j['commit'][0],j['c']),(2,[-127]))

    def test_identical_table_matches_uniform_service(self):
        for policy in POLICIES:
            args,opts = fixture(policy,'order',1,21,'0001')
            uniform = run(*args,**opts)
            opts['posted'] = (policy,2,JobDelays(((1,1),)*3),'0001')
            self.assertEqual(run(*args,**opts),uniform)

    def test_bad_tables(self):
        for bad in [(),((1,),),((0,1),),((64,65),),((True,1),),((1,1),)*17]:
            with self.assertRaises(ValueError):
                JobDelays(bad)
        args,opts = fixture('alternate','first',12,17,'1')
        opts['posted'] = ('alternate',2,JobDelays(((1,1),)),'1')
        for f in (run,expected):
            with self.assertRaisesRegex(ValueError,'per job'):
                f(*args,**opts)
        for spec in ('jobs:','jobs:1','jobs:1,2,3,4','jobs:0,1','jobs:65,1','jobs:2,1,'):
            proc = subprocess.run([BINARY,'--posted','address','2',spec,'1'],
                                  text=True,input='1 2 1 1 18 1 1 1 -1 1 2 3 5 7',capture_output=True)
            self.assertEqual(proc.returncode,2)
            self.assertEqual(proc.stdout,'')

    def test_anchor_preserves_slow_final_read(self):
        a = replay('address','order',12,21)
        b = replay('address','anchor',12,21)
        self.assertEqual(a,b)
        self.assertEqual(a[0][2,'R'],(33,45))
        self.assertEqual(replay('alternate','order',12,21)[1],46)
        self.assertEqual(replay('alternate','anchor',12,21)[1],48)
        self.assertEqual(replay('alternate','first',12,21)[1],37)
