"""Independent cycle scans, phase envelopes and schedule-table replay."""
from dataclasses import replace
from itertools import combinations
import unittest

from phase_profile import (BASE, FIXED, experiment, mask, page, payload, summary)
from phase_guard import Profile, choose, jump_range, lookup, pack, policies
from test_output_port import check_port
from phase_error import stress, rotate


def scan(bits, t):
    while bits[t%len(bits)]!='1':
        t += 1
    return t


class Limits(unittest.TestCase):
    def test_envelope(self):
        for n in range(1,9):
            for v in range(1,1<<n):
                bits = format(v, f'0{n}b')
                for shift in range(-2*n,2*n+1):
                    d = [scan(bits,i+shift)-scan(bits,i) for i in range(2*n,3*n)]
                    self.assertEqual(jump_range(bits,shift),(min(d),max(d)))
        self.assertEqual(jump_range('1'+'0'*63,65),(64,128))
        for bits in ('', '00', '110x', '1'*65):
            with self.assertRaises(ValueError):
                jump_range(bits,1)

    def test_profile_boundaries(self):
        p = Profile('0001'+'0'*60,1536,1760,(3,643,2499),(640,2496,3008),(642,2498,3010))
        self.assertIsNone(p.project(mask(FIXED)))
        self.assertEqual(p.project(mask(BASE)),p.pubs)
        for patch in (dict(request=641),dict(release=2498),dict(first=(3,642,2499)),
                      dict(stores=(640,2496)),dict(pubs=(642,2498,3011))):
            with self.assertRaises(ValueError):
                replace(p,**patch)
        with self.assertRaises(ValueError):
            choose([p], ['1111'+'0'*28])
        with self.assertRaises(ValueError):
            choose([],[])

    def test_dictionary(self):
        pool = list(policies())
        self.assertEqual(len(pool),280)
        for n in (1,2,3,5,47,128,129,255):
            masks = pool[:n]*3
            data = pack(masks)
            self.assertEqual([lookup(data,len(masks),k) for k in range(len(masks))],masks)
            for bad in (b'',data[:-1],data+b'0'):
                with self.assertRaises(ValueError):
                    lookup(bad,len(masks),0)
        with self.assertRaises(ValueError):
            pack(pool)
        data = pack(pool[:3])
        with self.assertRaises(ValueError):
            lookup(data[:-1]+b'\xff',3,1)


class Replays(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs, cls.tables, cls.rows = experiment()

    def test_stats(self):
        self.assertEqual(len(self.jobs),2240)
        self.assertEqual(sum(r[2] for r in self.rows[0].values()),5073312)
        self.assertEqual(list(summary(self.rows)),[(4651,-55,129,124,387,1729),
                                                  (-215,-2,0,210,2030,0),
                                                  (-5061,-7,0,1337,903,0)])
        self.assertEqual([len(pack(map(mask,t.values()))) for t in self.tables],[5,34,1029])
        page(payload(self.jobs,self.tables,self.rows))

    def test_independent_selection(self):
        # Direct scan of legal publication windows. For a single-slot
        # operand stream, the previous slot must be at or before commit.
        legal = []
        for s in combinations(range(32),4):
            bits = mask(s)
            if '0'*9 not in bits*2:
                legal.append([scan(bits,i)-i for i in range(32)])
        self.assertEqual(len(legal),280)
        costs = {}
        for (g,k,shift),x in self.rows[0].items():
            period = len(self.jobs[g,k,shift]['read'])
            start = self.jobs[g,k,shift]['reader_start']
            a,b,c = x[6]+2,x[8]+2,x[10]+2
            group = costs.setdefault((g,k), [0]*len(legal))
            for i,d in enumerate(legal):
                p,q,r = a+d[a%32],b+d[b%32],c+d[c%32]
                if (p<=start and q>x[3] and r<=x[2] and
                        x[7]-period<=p<x[7] and x[9]-period<=q<x[9]):
                    group[i] += r-x[2]
                else:
                    group[i] = 100
        for n in (0,1,2):
            for key in self.tables[n]:
                parts = [v for k,v in costs.items() if k[:n]==key]
                optimum = min(map(sum,zip(*parts)))
                observed = sum(self.rows[n+1][k][2]-r[2] for k,r in self.rows[0].items()
                               if k[:n]==key) if n else 0
                self.assertEqual(observed,optimum,key)

    def test_phase_error(self):
        exact = self.tables[2]
        table,stats = stress(self.jobs,self.rows,exact)
        self.assertEqual(len(pack(map(mask,table.values()))),1345)
        self.assertEqual(stats, [
            ((-3127,-116,108,1057,908,275), (-3981,-7,0,1207,1033,0)),
            ((-5061,-7,0,1337,903,0), (-4017,-7,0,1213,1027,0)),
            ((-5941,-116,60,1110,904,226), (-4011,-7,0,1219,1021,0))])
        self.assertEqual(rotate((1,0),-1),(1,1))
        self.assertEqual(rotate((64,63),1),(64,0))
        for key,error,loss in [((28,35,0),-1,108),((30,6,0),1,60)]:
            at = rotate(key[:2],error)
            for which in (exact,table):
                run = check_port(dict(self.jobs[key],commit=mask(which[at])))
                diff = run['snapshots'][-1][0]-self.rows[0][key][2]
                if which is exact:
                    self.assertEqual(diff,loss)
                else:
                    self.assertLessEqual(diff,0)

    def test_full_traces(self):
        a,b,c,d = self.rows
        worst = [k for k in a if b[k][2]-a[k][2]==129]
        self.assertEqual(len(worst),6)
        for k in worst+[(1,0,0),(3,0,1),(17,33,1),(64,63,0)]:
            for slots,rows in [(BASE,a),(FIXED,b),(self.tables[1][k[:1]],c),
                               (self.tables[2][k[:2]],d)]:
                r = check_port(dict(self.jobs[k], commit=mask(slots)))
                edges = []
                for g in range(3):
                    ready = [e for e in r['trace'] if e['generation']==g and e['ready']]
                    edges += [next(e['cycle'] for e in ready if e['panel'] in ('A','B')),
                              max(e['cycle'] for e in ready if e['panel']=='C')]
                self.assertEqual(rows[k],(*[s[0] for s in r['snapshots'][1:]],
                                          r['reader']['beats'][-1][0],r['reader']['owner'],*edges))
