import json
import unittest
from copy import deepcopy
from pathlib import Path
from examples.shadow import scenario
from verify.diagnose import diagnose
from verify.handoff import make_plan
from verify.posted import JobDelays,LogicalDelays
from verify.split_k import compare,expected,run


class ShadowTest(unittest.TestCase):
    def setUp(self):
        def load(name):
            return json.loads((Path(__file__).resolve().parents[1]/'examples'/('shadow-'+name+'.json')).read_text())
        self.plan,self.good,self.bad = map(load,('plan','control','fault'))

    def capture(self,edges=(1,),latency=(2,),**config):
        args,opts = scenario(edges,**config)
        opts['posted'] = ('guarded',2,latency,opts['posted'][3])
        plan = json.loads(json.dumps(make_plan(args,opts)))
        job = run(*args,**opts,observe=True)
        compare(job,expected(*args,**opts))
        result = diagnose(job,2,'both',plan,require_shadow=bool(opts['tags']))
        self.assertEqual(result['candidates'],['healthy'])
        return job,plan

    def test_matching_output_does_not_certify_gate(self):
        job,plan = self.capture()
        self.assertEqual((job,plan),(self.good,self.plan))
        with self.assertRaisesRegex(ValueError,'clock 4 tag 0 owner 0 active 1 shadow enable'):
            diagnose(self.bad,2,plan=plan)
        self.bad.pop('shadow_writes')
        self.good.pop('shadow_writes')
        self.assertEqual(self.good,self.bad)
        self.assertEqual(diagnose(self.bad,2,'both',plan)['descriptor']['shadow'],'unobserved')
        with self.assertRaisesRegex(ValueError,'missing tagged'):
            diagnose(self.bad,2,'both',plan,require_shadow=True)

    def test_opt_in_only(self):
        args,opts = scenario()
        for mode in (False,'reset'):
            job = run(*args,**opts,observe=mode)
            self.assertNotIn('shadow_writes',job)
            self.assertEqual(diagnose(job,2,plan=self.plan)['descriptor']['shadow'],'unobserved')

    def test_sample_alignment(self):
        for rows in (None,[],[[4,False],[6,1],[7,1]],[[4,0],[6,0],[7,1]],
                     [[3,0],[6,1],[7,1]],[[4,0],[4,0],[7,1]],[[4,0],[6,1],[7,1],[8,0]]):
            with self.subTest(rows=rows),self.assertRaises(ValueError):
                diagnose(dict(self.good,shadow_writes=rows),2,plan=self.plan)

    def test_reconstruct_owner_before_trusting_probe(self):
        for clock,field,value in [(4,7,1),(4,9,2),(4,6,0),(5,3,1),(8,1,0),(8,6,23)]:
            job = deepcopy(self.good)
            job['events'][clock][field] = value
            job['shadow_writes'][0][1] = 1
            with self.subTest(clock=clock,field=field),self.assertRaisesRegex(ValueError,f'clock {clock} (tag|layout)'):
                diagnose(job,2,plan=self.plan)

    def test_counters_and_plan(self):
        for k,v in [('aborted_bytes',0),('activations',True),('stale_fetch',0),('fetch_peak',3),
                    ('descriptor_bytes',16),('setup_port',{}),('staging',12)]:
            with self.subTest(k=k),self.assertRaises(ValueError):
                diagnose(dict(self.good,**{k:v}),2,plan=self.plan)
        for k,v in [('tags',[2,True,2]),('tags',1),('fetch',4),('read','0'),('ack',''),
                    ('delays',[65]),('index','jobs'),('defer',1),('setup_port',['rr','1']),
                    ('forecast',[]),('feedback',0),('bogus',1)]:
            plan = deepcopy(self.plan)
            plan['descriptor'][k] = v
            with self.subTest(k=k),self.assertRaises(ValueError):
                diagnose(self.good,2,plan=plan)

    def test_untyped_fetch(self):
        for delay in (None,4):
            job,plan = self.capture(tags=None,fetch=delay)
            self.assertNotIn('shadow_writes',job)
            op = 'O' if delay else 'L'
            row = next(e for e in job['events'] if e[0]==op)
            row[5] += 1
            with self.assertRaisesRegex(ValueError,'descriptor'):
                diagnose(job,2,plan=plan)

    def test_generation_and_install_boundary(self):
        job,_ = self.capture((1,2,3))
        self.assertEqual(job['commit'][0],3)
        self.assertIn([4,0],job['shadow_writes'])
        job,_ = self.capture((1,8))
        self.assertEqual(job['events'][8][0],'X')
        self.assertEqual((job['aborted_bytes'],job['activations']),(24,1))

    def test_policy_and_return_stalls(self):
        for cfg in (dict(tags=(1,64,1)),dict(defer=True),dict(feedback=4),dict(forecast='100')):
            self.capture((2,3,7),latency=LogicalDelays((3,4)),read='10',ack='001',**cfg)
        for policy in ('rr','fixed-p','fixed-r'):
            job,plan = self.capture((1,3),latency=JobDelays(((1,4),(4,2),(5,2))),
                                    mode='drain',setup_port=(policy,'101'),feedback=2)
            job['setup_port']['closed'] += 1
            with self.assertRaisesRegex(ValueError,'shared setup'):
                diagnose(job,2,plan=plan)
