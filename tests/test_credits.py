"""Check prefetch, retire order and memory ownership across tile replacement."""
from collections import deque
from copy import deepcopy
import json
import random
import unittest

from test_model import encode, invoke, operands
from test_bank_reset import jobs, BASE, CAPTURE, CLOCKS, options
from test_replace import calendar
from test_stream import sample
from verify import recycle, residency, stores
from verify.return_path import reservation


def annotate(trace):
    queue = deque()
    ready = set()
    for e in trace:
        if e.get('response',{}).get('ready'):
            ready.add(e['response']['issued'])
        if queue and queue[0] in ready:
            e['collect'] = queue.popleft()
            ready.remove(e['collect'])
        if e.get('grants'):
            queue.append(e['cycle'])
    return [i for i in queue if i not in ready]


def predict(pair, cut, clocks, local, link):
    mask = local['response_ready']
    original,_,before = calendar(pair[0],0,0,*clocks,**local,
                                 link=reservation(link,mask,-1,0))
    complete = cut >= len(before)
    before = before[:cut]
    aborted = annotate(before)
    if complete:
        return original,before
    start = cut+1
    old = reservation(dict(link,aborted=aborted),mask,-1,start,origin=start)
    result,_,after = calendar(pair[1],start,1,*clocks,**local,link=old)
    annotate(after)
    latency = link['latency']
    orphan = sorted((i+latency[i%len(latency)],i) for i in aborted)
    for t,e in enumerate(after,start):
        if orphan and orphan[0][0] <= t and 'response' not in e:
            issued = orphan[0][1]
            ready = mask[t%len(mask)] == '1'
            lanes = [[g[0],g[3]] for g in before[issued]['grants']]
            e['stale'] = dict(issued=issued,ready=ready,lanes=lanes)
            if ready:
                orphan.pop(0)
    reset = dict(sample(cut,'reset'),generation=0,pending=0,visible=-1)
    return result,before+[reset]+after


class CreditTests(unittest.TestCase):
    def replay(self, pair, cut, clocks, local, policy, latency, flags):
        args = (f'{flags} {CAPTURE} --replace 1 --reset-at {cut} --audit-output 1 '
                f'--commit-ready {clocks[-1]} --response elastic --credits 2 '
                f'--return-path {policy} --latency '+','.join(map(str,latency)))
        proc = invoke(''.join(encode(*job) for job in pair),*args.split())
        self.assertEqual(proc.returncode,0,proc.stderr)
        run = json.loads(proc.stdout)
        link = dict(policy=policy,latency=latency,credits=2)
        self.assertEqual({k:run['return_path'][k] for k in link},link)
        result,trace = predict(pair,cut,clocks,local,link)
        self.assertEqual(len(run['trace']),len(trace))
        for e,want in zip(run['trace'],trace):
            self.assertEqual(e,want)
        self.assertEqual(run['c'],result)
        self.assertFalse(residency.check(run,pair)['mismatches'])
        recycle.check(run)
        audit = stores.audit(run,pair)
        self.assertFalse(audit['first_store'] or audit['visible_errors'] or audit['snapshot_drift'])
        return run

    def fixed(self, policy, cut, latency):
        clocks = 3,'snake',2,3,3,0,'101','01','001'
        return self.replay(jobs(),cut,clocks,options('elastic'),policy,latency,BASE+' '+CLOCKS)

    def test_reset_sweep(self):
        for policy in ('drain','tagged'):
            latency = [9,1,2]
            baseline = self.fixed(policy,10000,latency)
            saw_flush = saw_two = False
            for t in range(len(baseline['trace'])+1):
                with self.subTest(policy=policy,cut=t):
                    link = self.fixed(policy,t,latency)['return_path']
                    saw_flush |= bool(link['flushed'])
                    saw_two |= len(link['aborted']) == 2
            self.assertTrue(saw_flush and saw_two)

    def test_seeded(self):
        rng = random.Random(4301)
        for i in range(96):
            d,count = rng.randint(1,5),rng.randint(1,6)
            width,rate = rng.randint(1,count),rng.randint(1,count)
            shape = rng.randint(1,7),rng.randint(1,5),rng.randint(1,7)
            pair = [operands(*shape,rng) for _ in range(2)]
            space,hold = rng.randint(0,9),i%2
            mask = rng.choice(['1','001','01001','0001'])
            clocks = d,'snake',2,width,space,hold,'011','01','001'
            copy = rng.choice(['first','idle','defer'])
            latency = [rng.choice([1,1,2,3,16,40]) for _ in range(7)]
            skew = rng.randrange(count)
            local = dict(recycle=True,banks=count,split_words=True,copy_width=rate,
                         copy_order=copy,skew_a=skew,response='elastic',response_ready=mask)
            flags = (f'--resume 1 --order snake --recycle 1 --split-words 1 --size {d} '
                     f'--banks {count} --bandwidth {width} --stage {space} --copy-width {rate} '
                     f'--copy-order {copy} --skew-a {skew} --response-ready {mask} '
                     f'--read-ready 011 --write-ready 01 --stalls {hold}')
            with self.subTest(trial=i):
                self.replay(pair,rng.randrange(80),clocks,local,rng.choice(['drain','tagged']),latency,flags)

    def test_compatibility(self):
        raw = encode(*jobs()[0])
        args = BASE+' '+CLOCKS+' --response elastic --return-path tagged --latency 9,1,2'
        def run(extra):
            proc = invoke(raw,*(args+' '+extra).split())
            self.assertEqual(proc.returncode,0,proc.stderr)
            return json.loads(proc.stdout)
        self.assertEqual(run(CAPTURE),run(CAPTURE+' --credits 1'))
        plain, traced = run('--credits 2'),run(CAPTURE+' --credits 2')
        for k in ('return_path','responses','c','stats'):
            self.assertEqual(plain[k],traced[k])
        for invalid in [args+' --credits 0',args+' --credits 3',BASE+' --credits 2',
                        args.replace('elastic','serial')+' --credits 2']:
            proc = invoke(raw,*invalid.split())
            self.assertEqual((proc.returncode,proc.stdout),(2,''))

    def test_tamper(self):
        run = self.fixed('tagged',15,[9,1,2])
        for key in ('collect','response','stale','grants'):
            bad = deepcopy(run)
            row = next(e for e in bad['trace'] if key in e)
            if key == 'collect':
                row[key] += 1
            elif key == 'grants':
                row[key][0][3] += 1
            else:
                row[key]['lanes'][0][1] += 1
            for validate in (recycle.check,lambda x: residency.check(x,jobs())):
                with self.assertRaises(ValueError):
                    validate(bad)

    def test_joint_deadline_and_buffer_flush(self):
        latency = [1]*13+[64,63,1]
        for cut,tagged,discard in [(15,438,[78,79]),(20,198,[80,83])]:
            a,b = [self.fixed(policy,cut,latency) for policy in ('drain','tagged')]
            self.assertEqual(a['c'],b['c'])
            self.assertEqual([len(a['trace']),len(b['trace'])],[360,tagged])
            self.assertEqual(b['return_path']['peak'],4)
            self.assertEqual(b['return_path']['drops'],[[13,discard[0]],[14,discard[1]]])
        run = self.fixed('tagged',19,[1,36,2])
        self.assertEqual(run['return_path']['flushed'],[14])
        self.assertEqual(run['return_path']['drops'],[[13,49]])
        self.assertEqual(run['trace'][18]['response']['issued'],14)
        self.assertNotIn('collect',run['trace'][18])

    def test_commit_while_two_reads_are_stale(self):
        pair = [([[2,3]],[[4],[5]]),([[6,-7]],[[8],[9]])]
        flags = ('--resume 1 --order snake --size 1 --banks 4 --bandwidth 4 '
                 '--copy-width 1 --stage 0 --recycle 1 --split-words 1')
        local = dict(banks=4,copy_width=1,recycle=True,split_words=True,
                     response='elastic',response_ready='1')
        run = self.replay(pair,4,(1,'snake',2,4,0,0,'1','1','1'),local,
                          'tagged',[1,1,64,64]+[1]*60,flags)
        self.assertEqual(run['return_path']['outstanding'],[2,3])
        self.assertEqual(run['c'],[[-15]])

    def test_last_lane(self):
        rng = random.Random(4316)
        pair = [operands(2,2,16,rng) for _ in range(2)]
        flags = ('--resume 1 --order snake --size 16 --banks 1 --bandwidth 1 '
                 '--copy-width 1 --stage 0 --recycle 1 --split-words 1')
        local = dict(banks=1,copy_width=1,recycle=True,split_words=True,
                     response='elastic',response_ready='1')
        run = self.replay(pair,10000,(16,'snake',2,1,0,0,'1','1','1'),local,
                          'drain',[5,1],flags)
        self.assertEqual(sum(g[0]==31 for e in run['trace'] for g in e.get('grants',[])),2)
