"""Free-slot feedback is distinct from actual grant timing."""
from copy import deepcopy
from random import Random
import subprocess
import unittest

from examples import double_reset as d
from examples import free_slot as f
from examples.panel_restart import grant
from test_model import operands


class FreeSlot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['make','build/flight'],check=True,stdout=subprocess.PIPE)

    def test_direct_compatibility_and_bad_options(self):
        args = d.command(4,'1',[1],10,20,'all')
        def run(cmd):
            return subprocess.run(cmd,input=d.encode(*d.SIGNED)*2,text=True,
                                  capture_output=True,timeout=10)
        ref = run(args)
        self.assertEqual(ref.returncode,0)
        self.assertEqual(run(args+['--register-free','0']).stdout,ref.stdout)
        for cmd in (args+['--register-free','2'],args+['--register-free','1']*2,
                    args[:-6]+['--response-reset','10','--register-free','1'],
                    args[:-6]+['--register-free','0']):
            p = run(cmd)
            self.assertEqual((p.returncode,p.stdout),(2,''))
            self.assertIn('Input error',p.stderr)

    def test_ready_phase_and_quiet(self):
        mask = '0'*8+'1'+'0'*55
        x,y = [f.check_trace(mask,63,'first',v,d.EXE) for v in (False,True)]
        self.assertEqual(x[1:5],(72,136,139,200))
        self.assertEqual(y[:5],(73,73,200,205,205))
        self.assertEqual(y[6:],(23,72,11,136))

    def test_same_duty_opposite_effect(self):
        for phase,expected in [(10,[(74,76,79),(75,138,141)]),
                               (11,[(75,139,141),(76,77,81)])]:
            mask = f.pulse_mask(range(phase,phase+3))
            self.assertEqual(f.launch(mask),(11,23,35))
            for registered in (False,True):
                row = f.check_trace(mask,60,'first',registered,d.EXE)
                self.assertEqual(row[1:4],expected[registered])
                self.assertEqual(row[6:],(23,64+phase,11,65+phase))

    def test_bad_batch(self):
        subprocess.run(['make','build/free-slot'],check=True,stdout=subprocess.PIPE)
        for line in ('0 1 9 19','1x 1 9 19','1 1 9','1 65 9 19','1 1 9 9',
                     '1'*65+' 1 9 19'):
            p = subprocess.run([f.BATCH],input=line+'\n',capture_output=True,text=True,timeout=5)
            self.assertEqual((p.returncode,p.stdout),(2,''))
            self.assertIn('expected READY',p.stderr)

    def test_delay_can_help_or_hurt(self):
        for mask,lag,expected in [('100',64,-64),('1',63,64)]:
            a,b = [f.check_trace(mask,lag,'all',v,d.EXE) for v in (False,True)]
            self.assertEqual(b[1]-a[1],1)
            self.assertEqual(b[3]-a[3],expected)

    def test_discard_and_grant_on_different_slots(self):
        # At 23 the old packet leaves as the next request issues.
        # Its discard at 36 still overlaps the retry issued at 35.
        mask = '0000000000100'
        r = f.check_trace(mask,1,'first',True,d.EXE)
        self.assertEqual((r[0],r[1],r[5]),(25,35,2))
        self.assertEqual(r[6:],(11,23,23,36))
        # No extra delay for a packet that was already gone at reset.
        self.assertEqual(f.check_trace('1',1,'first',True,d.EXE)[:2],(21,29))

    def test_reject_early_or_forged_permission(self):
        for rule,mask,lag in [('all','1',63),('first',d.SPARSE,13)]:
            a,b,_ = f.launch(mask)
            _,lat = d.pattern(4,mask,lag,d.SIGNED)
            args = mask,lat,a+1,b+1,rule
            direct = d.replay(*args)
            registered = d.replay(*args,registered=True)
            direct['registered_free'] = registered['registered_free']
            with self.assertRaisesRegex(ValueError,'before registered'):
                d.audit(direct,direct['responses'])
            for bad in (None,{'eligible':True},{'eligible':a},{'eligible':b,'extra':0}):
                forged = deepcopy(registered)
                forged['registered_free'] = bad
                with self.assertRaises(ValueError):
                    d.audit(forged,forged['responses'])

    def test_signed_multi_grant_jobs(self):
        rng = Random(242)
        for _ in range(80):
            job = operands(rng.randint(1,4),rng.randint(1,5),rng.randint(1,4),rng)
            mask = ''.join(rng.choices('0011',k=rng.randint(0,16)))+'1'
            width = rng.choice((1,2,4))
            lat = [rng.randint(1,64) for _ in range(rng.randint(1,12))]
            a = grant(width,('10',mask),d.DEMO,job,0)
            first = rng.randint(a+1,a+lat[a%len(lat)])
            mode = rng.choice(('serial','elastic'))
            _,_,live,take = d.window(job,width,mask,lat,first,mode)
            second = rng.randint(live+1,take)
            for rule in ('first','all'):
                d.replay(mask,lat,first,second,rule,job,width,mode=mode,registered=True)
