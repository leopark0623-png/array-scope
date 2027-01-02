"""Independent absolute-time calendar and recovery checks for two batches."""
from functools import lru_cache
import subprocess
import unittest

from batch_pair import EXE, cases, capture, compare, differences, request
from pin_reference import calendar, OutputCalendar
from tail_policy import optimum


def fixed(t):
    return t+(2-t)%8


def shifted(arm,pause,delay,spacing):
    # Search from the earliest feasible publication. For each candidate
    # enumerate the displaced fixed opportunities instead of using the cap.
    original = fixed(arm)
    earliest = arm//32*32+optimum(arm%32,delay)
    for t in range(earliest,original+1):
        changes = {normal:t+9*i for i,normal in
                   enumerate(range(original,original+8*(original-t),8))}
        if not spacing or all(x<t+pause+8+spacing for x in changes):
            return t,changes
    raise AssertionError('fixed schedule should be feasible')


def model(job,start,select,*,allow_retired=False,drain=False):
    # Request the first eligible edge. The selected service time becomes
    # the new absolute origin for the next job and the eager reader.
    cfg = dict(job,commit='1')
    reader = None
    events,publications = [],[]
    for i,inputs in enumerate(((job['a'],job['b']),job['update'],job['replacement'])):
        seg = calendar(dict(cfg,replacement=inputs),start,reader if i==1 or allow_retired else None)
        edges = seg[3]
        events.append(next(x['cycle'] for x in edges if x['panel'] in ('A','B') and x['ready']))
        events.append(max(x['cycle'] for x in edges if x['panel']=='C' and x['ready']))
        arm = edges[-1]['cycle']
        if arm!=events[-1]+2:
            raise AssertionError('observed handshake')
        pub = select(i,arm)
        publications.append(pub)
        start = pub+1
        if i==0:
            reader = OutputCalendar(dict(cfg,reader_start=pub),seg)
        if i==1 and not allow_retired and reader.release()>=pub:
            raise AssertionError('late reader')
    row = (*publications,reader.release(),*events)
    if drain:
        denied = {clock for clock,write_won in reader.conflicts if write_won}
        bits = job['reader_ready']
        row += (tuple((t,int(t not in denied)) for t in range(publications[0],reader.release()+1)
                      if bits[t%len(bits)]=='1'),)
    return row


def validate(pairs,pause,delay,results):
    left = {k[:2]:v[0] for k,v in pairs.items()}
    right = {k[2:]:v[1] for k,v in pairs.items()}

    @lru_cache(None)
    def first(gap,phase):
        return model(left[gap,phase],0,lambda i,t:fixed(t))

    @lru_cache(None)
    def second(period,offset,start,changes):
        def select(i,arm):
            return next(t for t in (dict(changes).get(x,x) for x in
                                    range(fixed(arm),arm+24,8)) if t>=arm)
        return model(right[period,offset],start,select)

    for k in pairs:
        g,p,n,o = k
        base = first(g,p)
        for rows,(d,spacing) in zip(results,[(-1,0),(delay,0),(delay,1),(delay,n)]):
            end,changes = shifted(base[-1]+2,pause,d,spacing)
            b = second(n,o,end+pause+1,tuple(changes.items()))
            expected = ((*base[:2],end,*base[3:]),b)
            if rows[k]!=expected:
                raise AssertionError((k,d,spacing,rows[k],expected))


class Pairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = dict(cases())
        cls.data = {p:compare(cls.pairs,p) for p in (0,1,2,10,11,20,29)}

    def test_captures(self):
        from batch_recovery_page import check
        check(self.data)

    def test_calendar(self):
        self.assertEqual(len(self.pairs),1512)
        for p,rows in self.data.items():
            validate(self.pairs,p,0,rows)
            for policy in rows[2:]:
                self.assertTrue(all(policy[k][1][i]<=rows[0][k][1][i]
                                    for k in policy for i in range(3)))

    def test_aggregate(self):
        for i,expected in enumerate([(1470,111,16,-15296),(1047,0,0,-11784),
                                     (1150,0,0,-12920)],1):
            stats = [differences(row[0],row[i]) for row in self.data.values()]
            self.assertEqual((sum(r[2] for r in stats),sum(r[4] for r in stats),
                              max(r[5] for r in stats),sum(r[6] for r in stats)),expected)
        base,early,idle,period = self.data[0]
        self.assertEqual(differences(base,early),(2478,25,197,1290,25,8,-2096))
        self.assertEqual(differences(base,idle),(882,0,84,1428,0,0,-672))
        self.assertEqual(differences(base,period),(1584,0,123,1389,0,0,-1296))
        base,early,idle,period = self.data[2]
        self.assertEqual(differences(base,early),(2478,50,213,1262,37,16,-2080))
        self.assertEqual(differences(base,idle),(1701,0,126,1386,0,0,-1680))
        self.assertEqual(period,idle)

    def test_two_missed_grants(self):
        k = (2,2,5,0)
        base,early,_,period = self.data[2]
        self.assertEqual([r[k][0][2] for r in (base,early,period)],[242,238,240])
        self.assertEqual(base[k][1][:3],(258,378,410))
        self.assertEqual(early[k][1][:3],(265,394,426))
        self.assertEqual(period[k][1],base[k][1])

    def test_boundaries(self):
        # Exercise the thresholds for the guard and both delay endpoints.
        keys = [(2,2,5,0),(2,2,6,4),(1,0,1,0),(8,15,3,1)]
        small = {k:self.pairs[k] for k in keys}
        for pause in (0,1,2,10,11,19,20,28,29,64):
            for delay in (0,1,8):
                results = compare(small,pause,delay)
                validate(small,pause,delay,results)
                for k in small:
                    for rows in results[2:]:
                        self.assertLessEqual(rows[k][1][2],results[0][k][1][2])
                if delay==8:
                    self.assertTrue(all(r==results[0] for r in results))

    def test_contract(self):
        a,b = self.pairs[1,0,3,1]
        for policy,job in [('0 0 4',b),('0 0 2',dict(b,read='101')),
                           ('-1 0 1',b),('65 0 1',b),('0 9 1',b),
                           ('0 0 -1',b),('0 0 1',a),('0 0 1',dict(b,reader_start=1))]:
            data = '1\n'+policy+'\n'+request(a)+request(job)
            result = subprocess.run([EXE,'--pair'],text=True,input=data,capture_output=True)
            self.assertEqual(result.returncode,1,(policy,job))
