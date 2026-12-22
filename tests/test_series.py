"""Splice independent tile schedules and retain memory state across reset pulses."""
from copy import deepcopy
import json
import random
import unittest

from test_model import encode, invoke, operands
from test_bank_reset import CAPTURE
from test_replace import calendar
from test_stream import sample
from test_credits import annotate
from verify import recycle, residency, stores
from verify.return_path import reservation


BASE = ('--resume 1 --replace 1 --order snake --banks 4 --bandwidth 4 --copy-width 1 '
        '--stage 0 --recycle 1 --split-words 1 --response elastic --return-path tagged --credits 2')
JOBS = [([[2,3]],[[4,1],[5,-2]]), ([[6,-7]],[[8,-3],[9,4]]),
        ([[-128,127]],[[127,2],[-128,-2]])]
MASK = '1111111111100011'


def delays(a):
    lat = [1]*64
    lat[2:4] = [a,a-1]
    lat[7:9] = [64,63]
    return lat


def csv(values):
    return ','.join(map(str,values))


def predict(jobs,cuts,tags,lat,mask,d,holds,read,write,commit,stage,width,skew):
    trace = []
    old = {}
    for gen,job in enumerate(jobs):
        start = len(trace)
        state = dict(credits=2,policy='tagged',latency=lat,aborted=list(old))
        port = reservation(state,mask,-1,start,origin=start)
        port['blocked'] = {i-start for i,g in old.items() if g%tags==gen%tags}
        result,_,part = calendar(job,start,gen,d,'snake',2,width,stage,holds,read,write,commit,
                                 banks=4,copy_width=1,recycle=True,split_words=True,
                                 response='elastic',response_ready=mask,skew_a=skew,link=port)
        if gen<len(cuts):
            assert start<=cuts[gen]<start+len(part)
            part = part[:cuts[gen]-start]
        # A stale packet can be offered only on edges without a current offer.
        for row in part:
            t = row['cycle']
            if old and 'response' not in row:
                due,i = min((s+lat[s%len(lat)],s) for s in old)
                if due<=t:
                    ready = mask[t%len(mask)]=='1'
                    lanes = [[g[0],g[3]] for g in trace[i]['grants']]
                    row['stale'] = dict(issued=i,ready=ready,lanes=lanes)
                    if ready:
                        del old[i]
        old.update((i,gen) for i in annotate(part))
        trace.extend(part)
        if gen<len(cuts):
            trace.append(dict(sample(cuts[gen],'reset'),generation=gen,pending=0,visible=-1))
    return result,trace


class SeriesTests(unittest.TestCase):
    def replay(self,jobs=JOBS,cuts=(4,9),tags=2,lat=None,mask=MASK,d=1,holds=0,
               read='1',write='1',commit='1',stage=0,width=4,skew=0):
        lat = lat or delays(9)
        flags = BASE.replace('--stage 0',f'--stage {stage}').replace('--bandwidth 4',f'--bandwidth {width}')
        flags += (f' {CAPTURE} --audit-output 1 --size {d} --stalls {holds} --skew-a {skew} '
                  f'--read-ready {read} --write-ready {write} --commit-ready {commit} '
                  f'--response-ready {mask} --tags {tags} --latency {csv(lat)} --reset-list {csv(cuts)}')
        raw = ''.join(encode(*job) for job in jobs)
        proc = invoke(raw,*flags.split())
        self.assertEqual(proc.returncode,0,proc.stderr)
        actual = invoke(raw,*flags.split(),'--wire','1')
        self.assertEqual(actual.returncode,0,actual.stderr)
        run = json.loads(actual.stdout)
        self.assertIn('wire',run)
        self.assertEqual({k:v for k,v in run.items() if k!='wire'},json.loads(proc.stdout))
        link = run['return_path']
        self.assertEqual((link['tags'],link['resets'],link['latency']),(tags,list(cuts),lat))
        out,trace = predict(jobs,cuts,tags,lat,mask,d,holds,read,write,commit,stage,width,skew)
        self.assertEqual(len(run['trace']),len(trace))
        for row,want in zip(run['trace'],trace):
            self.assertEqual(row,want)
        self.assertEqual(run['c'],out)
        self.assertFalse(residency.check(run,jobs)['mismatches'])
        recycle.check(run)
        audit = stores.audit(run,jobs)
        self.assertFalse(audit['first_store'] or audit['visible_errors'] or audit['snapshot_drift'])
        return run

    def test_alias_and_quiet(self):
        run = self.replay()
        self.assertEqual(run['c'],[[-32512,-510]])
        link = run['return_path']
        self.assertEqual((link['peak'],link['tag_wait']),(4,3))
        self.assertEqual(link['drops'],[[2,14],[3,15]])
        self.assertEqual(link['tail_drops'],[[7,71],[8,72]])
        self.assertEqual((run['transaction']['commit_cycle'],link['quiet_cycle']),(24,72))
        self.assertTrue(run['trace'][15]['grants'])
        self.assertFalse(any('grants' in run['trace'][t] for t in range(12,15)))

    def test_every_second_reset(self):
        for tags in range(1,5):
            baseline = self.replay(JOBS[:2],[4],tags)
            for t in range(5,len(baseline['trace'])):
                with self.subTest(tags=tags,cut=t):
                    self.replay(cuts=[4,t],tags=tags)

    def test_consecutive_and_flushed(self):
        self.replay(JOBS*11,range(32),1)
        run = self.replay(cuts=(5,6),mask='1',lat=[1,1,64,1]+[1]*60)
        self.assertEqual(run['return_path']['flushed'],[3])
        self.assertEqual(run['return_path']['aborted'],[2])

    def test_discard_multiple_partial_outputs(self):
        run = self.replay(cuts=(8,17),mask='1',lat=[1])
        self.assertEqual(run['transaction']['discarded_bytes'],8)

    def test_seeded(self):
        rng = random.Random(4404)
        for i in range(96):
            cuts = sorted(rng.sample(range(55),rng.randint(2,7)))
            jobs = [operands(4,3,5,rng) for _ in range(len(cuts)+1)]
            with self.subTest(case=i):
                self.replay(jobs,cuts,1+i%4,[rng.choice([1,3,16,64]) for _ in range(9)],
                            rng.choice(['1','10011','0001']),3,i%2,'101','01','001',
                            rng.randrange(7),rng.randint(1,4),rng.randrange(4))

    def test_corruption(self):
        run = self.replay()
        for key in ['tags','quiet_cycle','tag_wait','payload_bytes','tail_drops','aborted','drops']:
            bad = deepcopy(run)
            bad['return_path'][key] = 0
            with self.assertRaises(ValueError):
                residency.check(bad,JOBS)
        bad = deepcopy(run)
        bad['trace'][12]['grants'] = bad['trace'][15].pop('grants')
        with self.assertRaisesRegex(ValueError,'live tag'):
            recycle.check(bad)

    def test_invalid_and_summary(self):
        args = BASE+' --size 1 --tags 2 --reset-list 4,9 --latency 4'
        raw = ''.join(encode(*job) for job in JOBS)
        out = json.loads(invoke(raw,*args.split()).stdout)
        self.assertEqual(out['return_path'],self.replay(mask='1',lat=[4])['return_path'])
        for a,b in [('4,9','4,4'),('4,9','9,4'),('4,9','4,'),('4,9','4,999'),
                    ('--tags 2',''),('--tags 2','--tags 5'),('tagged','drain'),
                    ('--credits 2','--credits 1'),('--reset-list','--reset-at 0 --reset-list'),
                    ('4,9',csv(range(33)))]:
            proc = invoke(raw,*args.replace(a,b).split())
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
        for data in [raw+raw,raw[:-12],encode([[1,2],[3,4]],[[5],[6]])+raw[len(encode(*JOBS[0])):]]:
            self.assertEqual(invoke(data,*args.split()).returncode,2)

    def test_held_offer_across_wrap(self):
        run = self.replay(mask='1111111100001',lat=delays(6))
        trace = run['trace']
        self.assertFalse(trace[8]['stale']['ready'])
        self.assertNotIn('stale',trace[9])
        self.assertEqual(trace[8]['stale'],trace[10]['stale'])
        self.assertEqual(trace[8]['stale'],trace[11]['stale'])
        self.assertEqual(run['return_path']['drops'],[[2,12],[3,13]])

    def test_all_eight_slots_busy(self):
        run = self.replay(tags=4,jobs=(JOBS*2)[:5],cuts=[4,9,14,19],lat=[64],mask='1')
        self.assertEqual(run['return_path']['peak'],8)
        self.assertEqual(run['return_path']['tag_wait'],45)
        self.assertEqual(run['return_path']['aborted'],[2,3,7,8,12,13,17,18])
        self.assertEqual(run['trace'][67]['stale']['issued'],3)
        self.assertTrue(run['trace'][67]['grants'])
