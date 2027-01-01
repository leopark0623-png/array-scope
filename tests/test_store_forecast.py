"""Reachability from reset, followed by independent C++ capture checks."""
from collections import Counter
from itertools import product
import random
import unittest

from pin_reference import calendar
from test_model import operands
from test_output_port import check_port
from store_bound import audit, trial, witness
from store_forecast import Calendar, replay


def latest_by_enumeration(masks, horizon):
    # Explore possible histories, representing each read by whether it is
    # owed service. Unprotected clients can always be introduced on demand.
    # Keep a pending C distinct so a *new* offer cannot replace an old one.
    states = {(False, False, False)}
    slots = [tuple(m[k % len(m)] == '1' for m in masks)
             for k in range(horizon+3*len(masks[2]))]
    for t in range(horizon):
        grants = set()
        following = set()
        x, y, z = slots[t]
        for i, r, held in states:
            # Force C from t onward. A new competitor cannot gain priority
            # before C grants, so let the two owed clients drain.
            if not held:
                a, b = i, r
                for k in range(t, len(slots)):
                    u, v, w = slots[k]
                    if w and not (a and u or b and v):
                        grants.add(k)
                        break
                    a, b = a and not u, b and not v
                else:
                    raise AssertionError('service horizon exhausted')
            for iv, rv, cv in product((False, True), repeat=3):
                if (i and not iv) or (r and not rv) or (held and not cv):
                    continue
                win = cv and z and not (x and i or y and r)
                following.add((iv and win if x else i, rv and win if y else r, cv and not win))
        yield max(grants)
        states = following


def triples():
    for i, r, w in product(range(1,8), repeat=3):
        cfg = dict(trial('fair',3,0,format(r,'03b')), read=format(i,'03b'),
                   write=format(w,'03b'), width=1, a=[[1]*2]*3, b=[[1]*4]*2,
                   update=([[2]*4]*2,[[1]*4]*4))
        first = len(calendar(cfg,0)[3])
        middle = calendar(dict(cfg,replacement=cfg['update']),first)
        cfg['reader_start'] = next(e['cycle'] for e in middle[3] if e['panel']=='C')
        yield cfg


def measure(cases):
    counts = Counter()
    for cfg in cases:
        run = check_port(cfg)
        stores, _ = audit(cfg,run)
        predictions = replay(cfg,run)
        cal = Calendar(cfg['read'],cfg['reader_ready'],cfg['write'])
        if len(stores) != len(predictions):
            raise AssertionError('store count')
        for (a,b,n),(t,cap,exact) in zip(stores,predictions):
            if (a,b,n) != (t,exact.clock,len(exact.blocked)):
                raise AssertionError('forecast mismatch')
            if not b <= cap.clock <= t+cal.limit:
                raise AssertionError('unsafe deadline')
            counts['offers'] += 1
            counts['gap_slack'] += t+cal.limit-b
            counts['phase_slack'] += cap.clock-b
            counts['tight'] += cap.clock == b
            counts['tighter'] += cap.clock < t+cal.limit
    return dict(counts)


class ForecastTests(unittest.TestCase):
    def test_latest(self):
        choices = [format(i, f'0{n}b') for n in range(1,4) for i in range(1,2**n)]
        for masks in product(choices, repeat=3):
            cal = Calendar(*masks)
            for t,latest in enumerate(latest_by_enumeration(masks,12)):
                self.assertEqual(cal.forecast(t).clock,latest,(t,masks))

    def test_long_periods(self):
        masks = ('1'+'0'*63, '0'*62+'1', '1'+'0'*60)
        cal = Calendar(*masks)
        for t,latest in enumerate(latest_by_enumeration(masks,260)):
            self.assertEqual(cal.forecast(t).clock,latest,t)

    def test_observations(self):
        # A read-only slot yesterday makes a carried priority impossible.
        cal = Calendar('1','1','01')
        self.assertEqual(cal.forecast(1).clock,1)
        self.assertEqual(cal.forecast(0).clock,1)
        seen = []
        def callback(k,p):
            seen.append((k,p))
            return True
        c = Calendar('1'+'0'*63,'1'+'0'*62,'1')
        self.assertEqual(c.forecast(64,callback).clock,65)
        self.assertEqual(seen,[('I',0),('R',63)])
        self.assertEqual(Calendar('1','1','1').forecast(1).blocked,(1,))

    def test_invalid(self):
        for bad in ('1'*65,'','000','2',None):
            with self.assertRaises(ValueError):
                Calendar('1',bad,'1')
        c = Calendar('1','1','1')
        for bad in (True, -1, .5):
            with self.assertRaises(ValueError):
                c.forecast(bad)
        with self.assertRaises(ValueError):
            c.forecast(1,lambda *_:None)
        cfg = witness(4)
        for delta in (dict(reset=3),dict(bus='parallel'),dict(output_port='write')):
            with self.assertRaises(ValueError):
                replay(dict(cfg,**delta),{})
        run = check_port(cfg)
        run['trace'][194]['valid'] = False
        with self.assertRaisesRegex(AssertionError,'withdrawn'):
            replay(cfg,run)

    def test_seeded(self):
        rng = random.Random(300)
        def mask(n):
            return ''.join(rng.choices('001',k=n-1))+'1'
        def pair():
            return operands(rng.randint(1,4),rng.randint(1,6),rng.randint(1,5),rng)
        def cases():
            for j in range(100):
                u,v,w = rng.sample(range(1,65),3) if j else (64,63,61)
                cfg = dict(trial('fair',2+j%2,0,mask(v),rng.choice([1,2,4])),
                           read=mask(u),write=mask(w),width=rng.choice([1,2,3,7,16]),
                           update=pair(),replacement=pair(),size=1+j%4,space=rng.choice([0,8,128]))
                cfg['a'],cfg['b'] = pair()
                if j%3:
                    cfg.update(ports='reuse',pack_banks='xor',bank_timing='pipeline',pack_ahead='guarded')
                yield cfg
        print('seed 300',measure(cases()))

    def test_short(self):
        result = measure(triples())
        print('343 triples',result)
        self.assertEqual(result['offers'],31556)
        self.assertEqual(result['gap_slack'],84200)
        self.assertEqual(result['phase_slack'],26400)
        self.assertEqual(result['tighter'],25879)
        self.assertEqual(result['tight'],18242)
