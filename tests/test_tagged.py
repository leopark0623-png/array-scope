from copy import deepcopy
from itertools import product
import subprocess
import unittest

from examples.fetch import case
from examples.reshape import checked_bounds
from verify.descriptor import audit_setup
from verify.split_k import BINARY, expected, run
from verify.restart_bound import phase_bound, restart_bound


def trial(tags=(2,4,4), pulses=(2,), ack='1', read='1', mode='overlap'):
    args,opts = case(resets=pulses,fetch=None,ack=ack,mode=mode)
    return (*args[:4],(read,'1','1')), dict(opts,tags=tags)


class TaggedTests(unittest.TestCase):
    def test_simultaneous_retire_and_issue(self):
        # Two tags are named on the clock, but only one is live after it.
        args,opts = trial((2,1,2),pulses=(3,))
        j,_ = checked_bounds(args,opts)
        self.assertEqual(j['events'][1],['G',0,8,1,1,0,1,0,0,1,2])
        self.assertEqual(j['fetch_peak'],1)

    def test_stalled_offer_and_out_of_order(self):
        args,opts = trial((2,4,1),(1,),read='1000001')
        j,_ = checked_bounds(args,opts)
        # Tag zero becomes free, but offered tag one must not change.
        self.assertEqual([e[3] for e in j['events'][2:7]],[1]*5)
        self.assertEqual([e[8] for e in j['events'] if e[0]=='G' and e[6]],[0,8,0])
        self.assertEqual(j['c'],[-16256])
        for t,i,v in [(5,3,0),(8,5,1),(10,7,0),(8,10,2)]:
            corrupt = deepcopy(j)
            corrupt['events'][t][i] = v
            with self.assertRaisesRegex(ValueError,f'clock {t} '):
                audit_setup(corrupt,args,opts)

    def test_reuse_and_tie_breaking(self):
        args,opts = trial((2,4,3))
        j,_ = checked_bounds(args,opts)
        self.assertEqual(j['events'][4],['G',1,-1,-1,0,0,1,0,0,1,2])
        self.assertEqual(j['events'][5],['G',1,0,0,1,1,1,0,8,2,1])
        bad = deepcopy(j)
        bad['events'][4][2:5] = [0,0,1]
        with self.assertRaisesRegex(ValueError,'clock 4 tag offer'):
            audit_setup(bad,args,opts)

    def test_both_tags_survive_256_resets(self):
        args,opts = trial((2,64,1),tuple(range(2,258)),ack='1'+'0'*31)
        job,r = checked_bounds(args,opts)
        self.assertEqual(job['events'][288][5:9],[1,1,0,8])
        self.assertEqual(job['events'][289][1:5],[256,0,1,1])
        self.assertEqual(job['events'][320][5:9],[0,1,0,0])
        self.assertEqual(job['stale_fetch'],2)
        self.assertEqual(r.observed,r.phase)
        self.assertEqual(run(*args,**opts,trace=False),expected(*args,**opts,trace=False))

    def test_one_tag_matches_existing_fetch(self):
        for delay,mode in product((1,4,64),('overlap','drain')):
            args,opts = trial((1,delay,delay),(1,4,6,24),ack='010',mode=mode)
            j,r = checked_bounds(args,opts)
            opts.pop('tags')
            old,prior = checked_bounds(args,dict(opts,fetch=delay))
            self.assertEqual(r.observed,prior.observed)
            for key in ('waits','stale_fetch','aborted_bytes','commit','c','bytes'):
                self.assertEqual(j[key],old[key])

    def test_every_reset_cut(self):
        for mode in ('drain','overlap'):
            args,opts = trial((2,7,1),(),ack='001',mode=mode)
            old,_ = checked_bounds(args,opts)
            for t in range(old['cycles']+1):
                args,opts = trial((2,7,1),(t,),ack='001',mode=mode)
                j,r = checked_bounds(args,opts)
                self.assertEqual(j['c'],[-16256] if t<old['cycles'] else [31,36])
                if t<old['cycles']:
                    self.assertEqual(r.observed,r.phase)

    def test_invalid_tags(self):
        args,opts = trial()
        for tags in [(0,1,1),(3,1,1),(2,0,1),(2,1,65),(2,1)]:
            with self.assertRaises(ValueError):
                expected(*args,**dict(opts,tags=tags))
            for fn in (phase_bound,restart_bound):
                kw = {'scratch':20} if fn==phase_bound else {}
                with self.assertRaises(ValueError):
                    fn((1,1,1,1),args[-1],opts['posted'],'1',descriptor=True,tags=tags,**kw)
            cmd = [BINARY,'--posted','address','2','1','1','--reshape','overlap','1',
                   '--descriptor','--tags',*map(str,tags)]
            result = subprocess.run(cmd,input='1 1 1 1 20 1 1 1 -1 1 2 3',text=True,capture_output=True)
            self.assertEqual((result.returncode,result.stdout),(2,''))
        with self.assertRaises(ValueError):
            expected(*args,**dict(opts,fetch=1))
