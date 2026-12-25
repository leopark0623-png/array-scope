import json
import unittest
from pathlib import Path

from examples.handoff import scenario
from verify.diagnose import diagnose
from verify.handoff import make_plan
from verify.publication import publication
from verify.split_k import run


def fixture(name):
    path = Path(__file__).resolve().parents[1]/'examples'/f'handoff-{name}.json'
    return json.loads(path.read_text())


def simulate(mode,t):
    args,opts = scenario(mode,t)
    plan = make_plan(args,opts)
    job = run(*args,**opts,observe=True)
    return job,plan


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.job = fixture('control')
        self.plan = fixture('plan')

    def test_requires_independent_plan(self):
        with self.assertRaisesRegex(ValueError,'requires --plan'):
            diagnose(self.job,10)
        result = diagnose(self.job,10,'both',self.plan)
        self.assertEqual(result['candidates'],['healthy'])
        self.assertEqual(result['publication'],dict(owner=2,clock=199,discarded_bytes=12,
                         checked_merges_by_job=[5,6,6],stale_reads=[99]))
        self.assertEqual(self.job['commit'],[2,199])
        self.assertEqual(self.job['discarded_bytes'],12)

    def test_numerical_error_in_aborted_pass(self):
        bad = fixture('prefix')
        operands = [(j['a'],j['b']) for j in self.plan['jobs']]
        self.assertEqual(publication(bad,operands,self.plan['edges'],self.plan['ready']),[2,199])
        self.assertEqual(bad['c'],self.job['c'])
        with self.assertRaisesRegex(ValueError,'clock 31 job 0 M expected'):
            diagnose(bad,10,'both',self.plan)

    def test_hidden_multiple_misses(self):
        bad = fixture('reset')
        self.assertEqual(diagnose(bad,10,'both',self.plan)['status'],'unexplained')
        fit = diagnose(bad,10,'reset',self.plan,persistent=True)
        self.assertEqual(fit['candidates'],['never-clear-on-reset'])
        self.assertEqual(fit['first'],{'wait':[65,0,1]})
        blind = diagnose(bad,10,'bus',self.plan,persistent=True)
        self.assertEqual(set(blind['candidates']),{'healthy','miss-reset@65','never-clear-on-reset'})

    def test_single_reset_cannot_establish_persistence(self):
        job = json.loads((Path(__file__).resolve().parents[1]/'examples/diagnose-reset.json').read_text())
        report = diagnose(job,10,'reset',persistent=True)
        self.assertEqual(report['status'],'ambiguous')
        self.assertEqual(report['candidates'],['miss-reset@65','never-clear-on-reset'])

    def test_one_edge_changes_the_winner(self):
        for mode,t,owner,clock in [('overlap',151,2,199),('overlap',152,1,151),
                                   ('drain',159,2,215),('drain',160,1,159)]:
            j,p = simulate(mode,t)
            self.assertEqual(j['commit'],[owner,clock])
            self.assertEqual(diagnose(j,10,'both',p)['status'],'consistent')

    def test_interrupted_panel_drains_first(self):
        j,p = simulate('drain',111)
        self.assertEqual(''.join(e[0] for e in j['events'][111:116]),'XDDDZ')
        self.assertEqual(diagnose(j,10,'both',p)['status'],'consistent')
        j['events'][113][5] = 1
        with self.assertRaisesRegex(ValueError,'activity during panel drain'):
            diagnose(j,10,'both',p)

    def test_cancelled_read_crosses_two_resets(self):
        j,p = simulate('overlap',66)
        self.assertTrue(any(r[2]=='R' and r[4] and r[0]>66 for r in j['returns']))
        self.assertEqual(diagnose(j,10,'both',p)['status'],'consistent')
        next(r for r in j['returns'] if r[2]=='R')[4] = 0
        with self.assertRaisesRegex(ValueError,'cancellation flag'):
            diagnose(j,10,'both',p)

    def test_invalid_publication(self):
        for key,value in [('commit',[1,199]),('commit',[2,198]),('discarded_bytes',0),
                          ('staging',16),('scratch',0),('peak_scratch',0),('commit',None)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                diagnose(dict(self.job,**{key:value}),10,'bus',self.plan)
        for t,index,value in [(145,4,1),(146,1,0),(150,3,16),(199,4,0),(199,1,1),
                              (129,1,0),(132,6,1),(31,3,1)]:
            j = fixture('control')
            j['events'][t][index] = value
            with self.subTest(t=t,index=index), self.assertRaises(ValueError):
                diagnose(j,10,'bus',self.plan)

    def test_truncated_before_and_during_handshake(self):
        for n in (133,146,151,199):
            j = dict(self.job,events=self.job['events'][:n],cycles=n,commit=[1,n-1])
            with self.assertRaises(ValueError):
                diagnose(j,10,'both',self.plan)
        j = self.job
        j['events'].pop()
        j['cycles'] -= 1
        del j['commit']
        with self.assertRaises(ValueError):
            diagnose(j,10,'bus',self.plan)
        with self.assertRaises(ValueError):
            diagnose(j,10)

    def test_bad_plans(self):
        for key,value in [('edges',[65,65]),('edges',[65,150]),('ready','1'),('jobs',[]),
                          ('panel_slots',0),('mode','drain'),('ping',True),('budget',130)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                diagnose(self.job,10,'bus',dict(self.plan,**{key:value}))
        for key,value in [('a',[[128]*5]),('b',[[]]),('depth',False)]:
            p = fixture('plan')
            p['jobs'][0][key] = value
            with self.assertRaises(ValueError):
                diagnose(self.job,10,'bus',p)

    def test_fixed_shape_replacement(self):
        args = ([[2]],[[3]],1,10)
        opts = dict(posted=('guarded',1,(1,),'1'),reset=(0,),
                    replace=('overlap','01',[([[-128]],[[127]])]))
        job = run(*args,**opts)
        self.assertEqual(job['c'],[-16256])
        self.assertEqual(diagnose(job,1,'bus',make_plan(args,opts))['status'],'consistent')
