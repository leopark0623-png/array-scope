"""Verify every visible word across two publications and one optional reset."""
import random
import subprocess
import unittest

from pin_reference import check, calendar
from retained_pins import capture, job, cold_update
from test_model import operands


class RetainedPins(unittest.TestCase):
    def checked(self,cfg):
        result = capture(**cfg)
        check(cfg,result)
        return result

    def test_every_update_edge(self):
        old = [[-11,-22],[33,22]]
        retry = [[-16256,0,16384]]
        for t in range(27,68):
            with self.subTest(reset=t):
                r = self.checked(job(t))
                self.assertEqual(r['snapshots'][:2],[[0,-1,[]],[26,0,old]])
                self.assertEqual(len(r['snapshots']),3)
                if t<=66:
                    self.assertEqual(r['snapshots'][-1][1:],[2,retry])
                    self.assertEqual(r['trace'][t]['visible'],0)
                    self.assertFalse(r['trace'][t]['commit_fire'])
                else:
                    self.assertEqual(r['snapshots'][-1],[66,1,[[-4,4,22],[-9,6,33]]])
                if t==66:
                    self.assertEqual(r['sink']['discarded'],24)
                    self.assertEqual(r['snapshots'][-1][0],82)
                    self.assertTrue(r['trace'][t]['commit_armed'] and r['trace'][t]['commit_slot'])

    def test_same_value_different_owner(self):
        base = job()
        pair = (base['a'],base['b'])
        for cut in (27,9999):
            r = self.checked(dict(base,update=pair,replacement=pair,reset=cut))
            a,b = r['snapshots'][1:]
            self.assertEqual(a[2],b[2])
            self.assertNotEqual(a[1],b[1])

    def test_mixed_shapes(self):
        rng = random.Random(295)
        def pair():
            return operands(rng.randint(1,6),rng.randint(1,7),rng.randint(1,6),rng)
        def bits():
            return ''.join(rng.choices('01',k=rng.randrange(8)))+'1'
        for i in range(160):
            cfg = dict(job(),read=bits(),write=bits(),commit=bits(),
                       size=rng.randint(1,4),width=rng.choice([1,2,3,7,16]),
                       cache=rng.randint(2,5),space=rng.choice([0,1,8,128]),
                       order=rng.choice(['row','col','snake']),holds=i%2,
                       mode=rng.choice(['carry','clear']),tap=bool(i%3),
                       bus=rng.choice(['parallel','priority','fair']),
                       commit_mode=rng.choice(['immediate','observed',None]),
                       update=pair(),replacement=pair())
            cfg['a'],cfg['b'] = pair()
            if i%2:
                cfg.update(ports='reuse',pack_banks=rng.choice(['linear','stripe','xor']),
                           bank_timing='pipeline',pack_ahead=rng.choice([1,'guarded']))
            start = len(calendar(cfg,0)[3])
            frames = calendar(dict(cfg,replacement=cfg['update']),start)[3]
            cfg['reset'] = start+rng.choice([0,len(frames),len(frames)-1,rng.randrange(len(frames))])
            with self.subTest(case=i):
                self.checked(cfg)

    def test_invalid(self):
        for cfg in (job(0),job(26),dict(job(),replacement=None)):
            with self.assertRaises(subprocess.CalledProcessError):
                capture(**cfg)

    def test_corrupt_observation(self):
        cfg = job(66)
        for field in ('live','cache_bytes','visible_bytes','reserved_bytes','visible'):
            run = capture(**cfg)
            run['trace'][66][field] += 1
            with self.assertRaisesRegex(AssertionError,'clock 66 expected'):
                check(cfg,run)
        run = capture(**cfg)
        run['snapshots'][1][2][0][0] += 1
        with self.assertRaisesRegex(AssertionError,'clock 26 consumer'):
            check(cfg,run)

    def test_sample_budget(self):
        # The same 4096 visible words would be scanned for over 976 clocks.
        from stream_pins import EXE
        from test_model import encode
        args = [EXE,*('--resume 1 --trace 1 --size 4 --cache 2 --order snake '
                       '--bandwidth 4 --stage 0 --stalls 0 --read-ready 1 '
                       '--write-ready 1 --reset-at 99000 --stream-pins carry '
                       '--pin-bus fair --retain 1 --replace 1 --commit-ready 1 '
                       '--commit-mode observed').split()]
        inputs = (encode([[1]]*64,[[2]*64])+encode([[1]*128],[[1]*32]*128)
                  +encode(*job()['replacement']))
        result = subprocess.run(args,input=inputs,text=True,capture_output=True,timeout=20)
        self.assertEqual(result.returncode,2)
        self.assertIn('4000000 word samples',result.stderr)

    def test_aligned_control(self):
        # Compare each external offer on an aligned cold run. Internal PE
        # carry and visible bank identity intentionally differ at handoff.
        retained_sizes = []
        for t in range(27,68):
            cfg = job(t)
            a = self.checked(cfg)
            start = a['snapshots'][1][0]+1
            b = self.checked(cold_update(cfg,start))
            self.assertEqual(a['c'],b['c'])
            self.assertEqual(len(a['trace'])-start,len(b['trace']))
            for event,control in zip(a['trace'][start:],b['trace']):
                row = dict(event)
                for name in ('cache_bytes','visible_bytes','reserved_bytes','live','visible'):
                    del row[name]
                row['cycle'] -= start
                row['generation'] -= 1
                self.assertEqual(row,{k:v for k,v in control.items() if k!='visible'})
            retained_sizes.extend(row['visible_bytes'] for row in a['trace'][start:-1])
        self.assertEqual(set(retained_sizes),{16})
