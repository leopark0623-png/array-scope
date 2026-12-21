"""Compare shared bank returns against absolute service reservations."""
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


def predict(pair, cut, clocks, local, link):
    mask = local['response_ready']
    original,_,before = calendar(pair[0],0,0,*clocks,**local,
                                 link=reservation(link,mask,-1,0))
    if cut>=len(before):
        return original,before
    outstanding = -1
    for event in before[:cut]:
        if event.get('response',{}).get('ready'):
            outstanding = -1
        if event.get('grants'):
            outstanding = event['cycle']
    start = cut+1
    old = reservation(link,mask,outstanding,start,origin=start)
    result,_,after = calendar(pair[1],start,1,*clocks,**local,link=old)
    if outstanding>=0:
        lanes = [[g[0],g[3]] for g in before[outstanding]['grants']]
        for t,e in enumerate(after):
            if old['due']<=t<=old['release'] and 'response' not in e:
                e['stale'] = dict(issued=outstanding,ready=t==old['release'],lanes=lanes)
    reset = dict(sample(cut,'reset'),generation=0,pending=0,visible=-1)
    return result,before[:cut]+[reset]+after


class ReturnPathTests(unittest.TestCase):
    def replay(self, pair, cut, clocks, local, link, flags):
        data = ''.join(encode(*job) for job in pair)
        args = (f'{flags} {CAPTURE} --replace 1 --reset-at {cut} --audit-output 1 '
                f'--commit-ready {clocks[-1]} --response {local["response"]} '
                f'--return-path {link["policy"]} --latency '+','.join(map(str,link['latency'])))
        proc = invoke(data,*args.split())
        self.assertEqual(proc.returncode,0,proc.stderr)
        run = json.loads(proc.stdout)
        for key,value in link.items():
            self.assertEqual(run['return_path'][key],value)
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

    def fixed(self, policy, cut, latency, mode='elastic'):
        clocks = 3,'snake',2,3,3,0,'101','01','001'
        return self.replay(jobs(),cut,clocks,options(mode),
                           dict(policy=policy,latency=latency),BASE+' '+CLOCKS)

    def test_reset_sweep(self):
        for policy in ('drain','tagged'):
            baseline = self.fixed(policy,10000,[1,36,2])
            for t in range(len(baseline['trace'])+1):
                with self.subTest(policy=policy,cut=t):
                    self.fixed(policy,t,[1,36,2])

    def test_seeded(self):
        rng = random.Random(4119)
        for i in range(96):
            d,count = rng.randint(1,5),rng.randint(1,6)
            width,rate = rng.randint(1,count),rng.randint(1,count)
            shape = rng.randint(1,7),rng.randint(1,5),rng.randint(1,7)
            pair = [operands(*shape,rng) for _ in range(2)]
            space,hold = rng.randint(0,9),i%2
            mask = rng.choice(['1','001','01001','0001'])
            clocks = d,'snake',2,width,space,hold,'011','01','001'
            copy = rng.choice(['first','idle','defer'])
            mode = rng.choice(['serial','elastic'])
            latency = [rng.choice([1,1,2,3,16,40]) for _ in range(7)]
            link = dict(policy=rng.choice(['drain','tagged']),latency=latency)
            skew = rng.randrange(count)
            local = dict(recycle=True,banks=count,split_words=True,copy_width=rate,
                         copy_order=copy,skew_a=skew,response=mode,response_ready=mask)
            flags = (f'--resume 1 --order snake --recycle 1 --split-words 1 --size {d} '
                     f'--banks {count} --bandwidth {width} --stage {space} --copy-width {rate} '
                     f'--copy-order {copy} --skew-a {skew} --response-ready {mask} '
                     f'--read-ready 011 --write-ready 01 --stalls {hold}')
            cut = rng.randrange(80)
            with self.subTest(trial=i):
                self.replay(pair,cut,clocks,local,link,flags)

    def test_reject(self):
        raw = encode(*jobs()[0])
        for tail in ['--latency 1','--return-path drain','--latency 1 --return-path other',
                     '--return-path tagged --latency 0','--return-path tagged --latency 65',
                     '--return-path tagged --latency 2,','--return-path tagged --latency '+('1,'*64)+'1']:
            proc = invoke(raw,*f'{BASE} --response elastic {tail}'.split())
            self.assertEqual((proc.returncode,proc.stdout),(2,''))
        self.assertEqual(invoke(raw,*f'{BASE} --return-path tagged --latency 1'.split()).returncode,2)

    def test_reassigned_slot_and_corruption(self):
        pattern = [1]*16
        pattern[5] = 64
        run = self.fixed('tagged',175,pattern)
        self.assertEqual(run['return_path']['drop'],229)
        row = run['trace'][229]
        self.assertEqual((row['tile'],row['pending'],row['stale']['issued']),(1,36,165))
        for key in ('ready','issued','lanes','missing','double'):
            bad = deepcopy(run)
            e = bad['trace'][229]
            if key=='missing':
                del e['stale']
            elif key=='double':
                e['response'] = e['stale']
            elif key=='lanes':
                e['stale']['lanes'][0][1] += 1
            else:
                e['stale'][key] = 0
            for validate in (recycle.check,lambda x: residency.check(x,jobs())):
                with self.assertRaisesRegex(ValueError,'clock 229'):
                    validate(bad)
        held = self.fixed('tagged',65,pattern,'serial')
        self.assertEqual(held['return_path']['peak'],2)

    def test_early_commit_and_equal_deadlines(self):
        pair = [([[2]],[[3]]),([[5]],[[7]])]
        flags = ('--resume 1 --order snake --size 1 --banks 4 --bandwidth 4 '
                 '--copy-width 1 --stage 0 --recycle 1 --split-words 1')
        clocks = 1,'snake',2,4,0,0,'1','1','1'
        local = dict(banks=4,copy_width=1,recycle=True,split_words=True,
                     response='elastic',response_ready='1')
        for delay,drop,finish in [(64,-1,9),(5,7,10),(1,4,9)]:
            times = [1]*64
            times[2] = delay
            run = self.replay(pair,3,clocks,local,dict(policy='tagged',latency=times),flags)
            self.assertEqual(run['c'],[[35]])
            self.assertEqual(run['return_path']['outstanding'],2 if drop==-1 else -1)
            self.assertEqual(run['return_path']['drop'],drop)
            self.assertEqual(run['transaction']['commit_cycle'],finish)

    def test_both_directions(self):
        for cut,expected in [(128,[687,837]),(568,[1257,1107])]:
            runs = [self.fixed(mode,cut,[1,36,2]) for mode in ('drain','tagged')]
            self.assertEqual([r['stats']['cycles'] for r in runs],expected)
            self.assertEqual(runs[0]['c'],runs[1]['c'])
            self.assertEqual(runs[0]['return_path']['drop'],runs[1]['return_path']['drop'])
