"""Two simultaneous cancellations on the single-credit tagged port."""
from copy import deepcopy
import json
from random import Random
import subprocess
import unittest

from examples import double_reset as d
from examples.panel_restart import grant
from test_model import operands


class DoubleReset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['make','build/flight'],check=True,stdout=subprocess.PIPE)

    def test_reset_dominates_discard(self):
        pair = d.pair(d.SPARSE,13,24)
        self.assertEqual([p['grant'] for p in pair.values()],[88,152])
        for p in pair.values():
            self.assertEqual(p['drops'],[[11,88],[23,152]])
            self.assertEqual((p['value'],p['commit'],p['peak']),(-16256,219,2))
        later = d.pair(d.SPARSE,13,25)
        self.assertEqual(later['first']['drops'],[[11,24],[23,88]])
        self.assertEqual(later['first']['commit'],157)
        self.assertEqual(d.pair(d.SPARSE,14,24)['first']['drops'],[[23,88],[11,152]])

    def test_commit_keeps_first_discard(self):
        # A post-commit return must not erase the earlier discard timestamp.
        _,lat = d.pattern(4,'1',25,d.SIGNED)
        r = d.replay('1',lat,10,20,'first')
        self.assertEqual(r['return_path']['drop'],21)
        self.assertEqual(r['return_path']['drops'],[[19,21]])
        self.assertEqual(r['return_path']['outstanding'],9)
        self.assertEqual(r['retirement']['quiet_cycle'],34)
        self.assertEqual(r['transaction']['commit_cycle'],33)

    def test_phase_penalty(self):
        _,lat = d.pattern(4,'1',21,d.SIGNED)
        lat[29] = 64
        a,b = [d.record(d.replay('1',lat,10,20,k)) for k in ('first','all')]
        self.assertEqual((a['grant'],a['commit'],b['grant'],b['commit']),(29,97,30,33))
        self.assertEqual(a['drops'],b['drops'])
        self.assertEqual(a['value'],b['value'])

    def test_wrong_owner_or_lost_packet(self):
        _,lat = d.pattern(4,d.SPARSE,13,d.SIGNED)
        source = d.replay(d.SPARSE,lat,12,24,'first')
        for fault in ('age','duplicate','overwrite','release','capacity','cut','rule','lost','tail'):
            r = deepcopy(source)
            link = r['return_path']
            if fault=='age': r['trace'][88]['stale']['issued'] = 23
            if fault=='duplicate': link['drops'][1][0] = 11
            if fault=='overwrite': r['aborted_issues'][0] = 23
            if fault=='release': r['trace'][24]['stale'] = r['trace'][88]['stale']
            if fault=='capacity': link['peak'] = 1
            if fault=='cut': r['response_resets'][1] = 25
            if fault=='rule': r['refill_after'] = 'all'
            if fault=='lost': del r['trace'][89]['stale']
            if fault=='tail': del r['retirement']
            with self.assertRaises(ValueError,msg=fault):
                d.audit(r,r['responses'])

    def test_bad_cuts(self):
        _,lat = d.pattern(4,d.SPARSE,13,d.SIGNED)
        args = d.command(4,d.SPARSE,lat,12,24,'first')
        def reject(cmd):
            p = subprocess.run(cmd,input=d.encode(*d.SIGNED)*2,text=True,capture_output=True,timeout=10)
            self.assertEqual((p.returncode,p.stdout),(2,''))
            self.assertIn('Input error',p.stderr)
        for pair in ('12','12,12','24,12','12,23','12,89','12,24,25','12,','12,0'):
            reject(args[:-5]+[pair]+args[-4:])
        reject(args[:-4]+args[-2:])
        reject(args[:-2])
        reject(args+['--response-reset','12'])
        reject(args[:-6]+args[-4:])
        reject(['drain' if arg=='tagged' else arg for arg in args])

    def test_latched_latency(self):
        _,lat = d.pattern(4,'1',25,d.SIGNED)
        args = d.command(4,'1',lat,10,20,'first')+['--latency-step','20,1']
        r = json.loads(subprocess.check_output(args,input=d.encode(*d.SIGNED)*2,text=True))
        d.audit(r,r['responses'])
        self.assertEqual(d.record(r)['drops'],[[19,21],[9,34]])

    def test_signed_jobs(self):
        rng = Random(241)
        for _ in range(60):
            job = operands(rng.randint(1,4),rng.randint(1,4),rng.randint(1,5),rng)
            mask = ''.join(rng.choices('0001',k=rng.randint(0,20)))+'1'
            width = rng.choice((1,2,4))
            lat = [rng.randint(1,64) for _ in range(rng.randint(1,12))]
            i = grant(width,('10',mask),d.DEMO,job,0)
            first = rng.randint(i+1,i+lat[i%len(lat)])
            mode = rng.choice(('serial','elastic'))
            _,_,live,take = d.window(job,width,mask,lat,first,mode)
            second = rng.randint(live+1,take)
            for rule in ('first','all'):
                d.replay(mask,lat,first,second,rule,job,width,mode=mode)
