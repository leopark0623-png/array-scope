"""Cut two independent schedules at the reset clock and audit every byte."""
from copy import deepcopy
import json
import random
import unittest

from test_model import encode, invoke, operands
from test_replace import calendar
from test_stream import oracle, sample
from verify import recycle, residency, stores

BASE = '--resume 1 --order snake --size 3 --banks 4 --bandwidth 3 --copy-width 1 --stage 3 --recycle 1 --split-words 1'
CLOCKS = '--read-ready 101 --write-ready 01 --response-ready 10011'
CAPTURE = '--trace 1 --inspect 1 --tap 1'


def jobs():
    rng = random.Random(3901)
    return [operands(4,3,5,rng) for _ in range(2)]


def options(mode):
    return dict(banks=4,copy_width=1,recycle=True,split_words=True,
                response=mode,response_ready='10011')


class BankResetTests(unittest.TestCase):
    def capture(self,mode,cut,pair):
        args = (f'{BASE} {CLOCKS} {CAPTURE} --response {mode} --reset-at {cut} '
                '--replace 1 --commit-ready 001 --audit-output 1')
        proc = invoke(''.join(encode(*job) for job in pair),*args.split())
        self.assertEqual(proc.returncode,0,proc.stderr)
        run = json.loads(proc.stdout)
        self.assertFalse(residency.check(run,pair)['mismatches'])
        recycle.check(run)
        audit = stores.audit(run,pair)
        self.assertIsNone(audit['first_store'])
        self.assertFalse(audit['visible_errors'] or audit['snapshot_drift'])
        return run

    def test_every_edge(self):
        pair = jobs()
        clocks = 3,'snake',2,3,3,0,'101','01','001'
        for mode in ('serial','elastic'):
            local = options(mode)
            original,_,before = calendar(pair[0],0,0,*clocks,**local)
            for cut in range(len(before)+1):
                with self.subTest(mode=mode,cut=cut):
                    run = self.capture(mode,cut,pair)
                    if cut==len(before):
                        result,expected = original,before
                    else:
                        result,_,after = calendar(pair[1],cut+1,1,*clocks,**local)
                        reset = dict(sample(cut,'reset'),generation=0,pending=0,visible=-1)
                        expected = before[:cut]+[reset]+after
                    self.assertEqual(len(run['trace']),len(expected))
                    for e,want in zip(run['trace'],expected):
                        self.assertEqual(e,want)
                    self.assertEqual(run['c'],result)

    def test_retry_and_service_phase(self):
        rng = random.Random(3917)
        for i in range(96):
            d,f = rng.randint(1,7),rng.randint(1,9)
            job = operands(rng.randint(1,9),rng.randint(1,9),rng.randint(1,10),rng)
            w,rate,stage = rng.randint(1,f),rng.randint(1,f),rng.randint(0,18)
            a,b = rng.randrange(f),rng.randrange(f)
            align,reuse,hold = i%2,(i//2)%2,(i//4)%2
            policy = rng.choice(['first','idle','defer'])
            mode = rng.choice(['serial','elastic'])
            mask = rng.choice(['0101011','100','1','00001'])
            flags = (f'--resume 1 --order snake --size {d} --banks {f} --bandwidth {w} '
                     f'--copy-width {rate} --copy-order {policy} --stage {stage} --recycle {reuse} '
                     f'--skew-a {a} --skew-b {b} --stalls {hold} --split-words 1 --align-reads {align} '
                     f'--response {mode} --response-ready {mask} --read-ready 0101 --write-ready 001')
            args = (*job,d,'snake',2,w,stage,hold,'0101','001')
            cfg = dict(recycle=reuse,copy_width=rate,copy_order=policy,banks=f,skew_a=a,skew_b=b,
                       split_words=True,align_reads=align,response=mode,response_ready=mask)
            before = oracle(*args,-1,**cfg)[2]
            cut = rng.randrange(len(before)+1)
            expected,_,trace,stats = oracle(*args,cut,**cfg)
            with self.subTest(seed=i,cut=cut):
                p = invoke(encode(*job),*f'{flags} {CAPTURE} --reset-at {cut}'.split())
                self.assertEqual(p.returncode,0,p.stderr)
                run = json.loads(p.stdout)
                self.assertEqual(run['stats'],stats)
                self.assertEqual(len(trace),len(run['trace']))
                for got,want in zip(run['trace'],trace):
                    self.assertEqual(got,want)
                self.assertEqual(run['c'],expected)
                recycle.check(run)
                self.assertFalse(residency.check(run,[job])['mismatches'])

    def test_combined_cancellation(self):
        job = operands(12,6,7,random.Random(38))
        flags = ('--resume 1 --order snake --size 6 --banks 4 --bandwidth 3 --copy-width 2 '
                 '--copy-order idle --recycle 1 --split-words 1 --stage 0 --response elastic '
                 '--response-ready 001 --reset-at 229')
        raw = encode(*job)
        run = json.loads(invoke(raw,*f'{flags} {CAPTURE}'.split()).stdout)
        self.assertEqual(run['cancelled'],dict(issued=227,prefix=0,suffix=1))
        recycle.check(run)
        self.assertFalse(residency.check(run,[job])['mismatches'])
        plain = json.loads(invoke(raw,*flags.split()).stdout)
        for key in plain.keys()-{'trace'}:
            self.assertEqual(run[key],plain[key])
        for key in run['cancelled']:
            bad = deepcopy(run)
            bad['cancelled'][key] += 1
            with self.assertRaises(ValueError):
                recycle.check(bad)

    def test_reject_bad_modes(self):
        job = encode(*jobs()[0])
        for tail,extra in [('--replace 1 --reset-at 1',encode([[1]],[[1]])),
                           ('--replace 1 --reset-at 2 --retain 1',job+job),
                           ('--delays 1 --reset-at 1','')]:
            p = invoke(job+extra,*f'{BASE} --response serial {tail}'.split())
            self.assertEqual((p.returncode,p.stdout),(2,''))

    def test_old_generation_must_not_leak(self):
        pair = jobs()
        run = self.capture('elastic',18,pair)
        self.assertEqual(run['cancelled'],dict(issued=15,prefix=3,suffix=0))
        self.assertEqual([run['trace'][t]['response']['issued'] for t in (16,17)],[15,15])
        for clock in (18,19):
            bad = deepcopy(run)
            bad['trace'][clock]['response'] = run['trace'][17]['response']
            with self.assertRaises(ValueError):
                recycle.check(bad)
            with self.assertRaises(ValueError):
                residency.check(bad,pair)
        bad = deepcopy(run)
        issue = next(e for e in bad['trace'][19:] if 'grants' in e)
        issue['grants'][0][-1] = run['trace'][13]['grants'][0][-1]
        with self.assertRaises(ValueError):
            recycle.check(bad)
        with self.assertRaises(ValueError):
            residency.check(bad,pair)
        # Reset on the very edge on which K would have committed all 80 bytes.
        run = self.capture('elastic',113,pair)
        self.assertEqual(run['transaction']['discarded_bytes'],80)
        self.assertEqual(run['trace'][112]['visible'],-1)
        self.assertEqual(run['trace'][113]['pending'],0)
        self.assertEqual(run['trace'][-1]['visible'],1)
        bad = deepcopy(run)
        bad['trace'][113]['visible'] = 0
        with self.assertRaises(ValueError):
            stores.audit(bad,pair)
        bad = deepcopy(run)
        bad['stores'][80][2] = bad['stores'][0][2]
        self.assertEqual(stores.audit(bad,pair)['first_store']['generation'],1)
