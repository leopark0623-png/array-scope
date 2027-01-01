"""First-opportunity bounds for a two-client shared bus."""
import random
import subprocess
import unittest

from fair_sweep import audit, check, compare, chain, shared, decisions
from guarded import capture
from test_model import operands


def run(job):
    result = capture(**job)
    audit(job, result)
    check(job, result)
    return result


def fair(case=chain, **kwargs):
    return dict(dict(case(), pack_ahead='guarded', bus='fair'), **kwargs)


class FairBus(unittest.TestCase):
    def test_held_offers(self):
        j = fair()
        r = run(j)
        self.assertEqual(list(decisions(j, r)), [(55,'output',2,0,0), (62,'input',2,0,6)])
        self.assertEqual(len(r['trace']), 105)
        trace = r['trace']
        self.assertEqual([trace[t]['input']['owed'] for t in range(55,64)],
                         [False]+[True]*7+[False])
        self.assertEqual([(e['offset'],e['ready']) for e in trace[61:64]],
                         [(6,False),(6,False),(6,True)])
        self.assertEqual([trace[t]['input']['ready'] for t in (55,62,69)], [False,True,True])
        self.assertEqual(trace[76]['target'], 3)
        for phase, mask, totals in [(0,'01010',[113,115]), (0,'10110',[132,104])]:
            pair = compare(chain,mask,phase)
            self.assertEqual([len(v['trace']) for _,v in pair],totals)
            for job, result in pair:
                check(job,result)
                audit(job,result)

    def test_drain(self):
        j = fair(lambda: chain('01110',0))
        r = run(j)['trace']
        self.assertTrue(r[42]['input']['contended'])
        self.assertEqual([(x['phase'],x['ready']) for x in r[43:50]],
                         [('drain',False)]*6+[('drain',True)])

    def test_cancel_and_restart(self):
        for j in (fair(), fair(lambda: chain('01110',0)), fair(shared,read='1',write='1')):
            base = run(j)
            for cut in range(len(base['trace'])+1):
                retry = dict(j, reset=cut, replacement=(j['a'], j['b']))
                r = run(retry)
                self.assertEqual(r['trace'][:cut],base['trace'][:cut])
                if cut < len(base['trace']):
                    self.assertEqual(r['trace'][cut]['phase'],'reset')
                    first = next((e['input'] for e in r['trace'][cut+1:] if 'input' in e),None)
                    if first:
                        self.assertFalse(first['owed'])
                self.assertEqual(base['c'], r['c'])

    def test_randomized(self):
        rng = random.Random(290)
        def data():
            return operands(rng.randint(1,7),rng.randint(1,9),rng.randint(1,10),rng)
        def mask():
            return ''.join(rng.choices('001', k=rng.randrange(10)))+'1'
        seen = set()
        for i in range(480):
            a,b = data()
            j = fair(a=a,b=b,replacement=data(),reset=rng.choice([0,9999,rng.randrange(120)]),
                     read=mask(),write=mask(),commit=mask(),holds=i%2,
                     size=rng.randint(1,6),space=rng.choice([0,4,9,64,128]),cache=rng.randint(2,6),
                     width=rng.choice([1,2,3,5,7,8,11,16,24,64]),order=rng.choice(['snake','row','col']),
                     mode=rng.choice(['carry','clear']),ports=rng.choice(['reuse','reread']),
                     pack_banks=rng.choice(['linear','stripe','xor']))
            if i%6==0:
                j.update(pack_ahead=None, bank_timing=None, pack_banks=None, ports=None)
            elif i%6==1:
                j.update(pack_ahead=None,bank_timing='serial')
            elif i%6==2:
                j.update(pack_ahead=1)
            r = run(j)
            for t,winner,*_ in decisions(j,r):
                seen.add((r['trace'][t]['generation'],winner))
        self.assertEqual(seen,{(g,w) for g in (0,1) for w in ('input','output')})

    def test_rejections(self):
        j = fair()
        r = run(j)
        r['trace'][58]['input']['owed'] = False
        with self.assertRaisesRegex(AssertionError,'clock 58 expected'):
            check(j,r)
        _,priority = compare()[0]
        with self.assertRaisesRegex(AssertionError,'clock 62 repeated denial'):
            audit(j,priority)
        for bad in (dict(bus='fairer'),dict(replacement=None,pack_ahead=None,ports=None,
                                           pack_banks=None,bank_timing=None)):
            with self.assertRaises(subprocess.CalledProcessError):
                capture(**dict(j, **bad))
