"""Independent publication-slot search and three-job transfer calendars."""
import subprocess
import unittest

from tail_policy import EXE, grid, optimum, request, study, summary, update
from test_slot_rom import BASE, absolute_events
from commit_sweep import fixtures


class Gate(unittest.TestCase):
    def test_continuations(self):
        fixed = '00100000'*20
        rolling = set()
        for index,s in enumerate(grid()):
            d,phase = divmod(index,32)
            delay = d-1
            arm = 32+phase
            self.assertEqual(len(s),160)
            self.assertEqual(set(s),set('01'))
            self.assertEqual(s[:arm+max(delay,0)],fixed[:arm+max(delay,0)])
            self.assertEqual(s[128:],fixed[128:])
            self.assertNotIn('0'*9,s)
            for t in range(0,len(s),32):
                self.assertEqual(s[t:t+32].count('1'),4)
            rolling.update(s[t:t+32].count('1') for t in range(129))
            self.assertEqual(s.index('1',arm),32+optimum(phase,delay),(delay,phase))
            if delay in (-1,7,8):
                self.assertEqual(s,fixed)
        self.assertEqual(rolling,{3,4,5})

    def test_next_request(self):
        # A separate client observes this schedule until recovery completes.
        # Keep its eligibility fixed, strictly after both first publications.
        traces = grid()
        base = traces[0]
        changes = []
        for arm,trace in enumerate(traces[32:64],32):
            for t in range(base.index('1',arm)+1,128):
                changes.append(trace.index('1',t)-base.index('1',t))
        self.assertEqual((len(changes),sum(d>0 for d in changes),max(changes)),
                         (2432,90,8))
        self.assertEqual((base.index('1',42),traces[32].index('1',42)),(42,50))

    def test_bad_request(self):
        body = request(next(fixtures())[1])
        for b,d,m,word in [(0,1,'1',body),(3,0,'1',body),(1,-2,'1',body),
                           (1,9,'1',body),(2,0,'0',body),(1,0,'1x',body),
                           (1,1,'1',body.replace('00100000','01000000'))]:
            run = subprocess.run([EXE,'--tail'],text=True,capture_output=True,
                                 input=f'1\n{b} {d}\n{word}{m}\n')
            self.assertEqual((run.returncode,run.stdout),(1,''))

    def test_demo(self):
        update()


class Batch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = list(study())

    def test_calendars(self):
        for cases,baseline,_ in self.data:
            for k,j in cases.items():
                job = j if k[0]==1 else dict(j,later=j['read'],last_read=j['later'])
                self.assertEqual(baseline[k],absolute_events(job,BASE,0),k)

    def test_witness(self):
        key = (1,1,6,6,1)
        _,base,rows = self.data[1]
        self.assertEqual(base[key][:3],(146,506,610))
        self.assertEqual([r[key][2] for r in rows],[608,609,610])
        self.assertEqual(base[key][9:],(511,606))

    def test_cost(self):
        self.assertEqual([len(c) for c,_,_ in self.data],[2240,624,624,624])
        expected = [([3902,3155,2333],1342),([1290,1055,779],427),
                    ([1264,1028,757],425),([1248,1023,764],417)]
        for (_,base,rows),(saved,wins) in zip(self.data,expected):
            stats = list(summary([base]+rows))
            self.assertEqual([-s[0] for s in stats],saved)
            self.assertEqual(stats[0][3],wins)
            for s in stats:
                self.assertEqual((s[1],s[2],s[-1]),(-5,0,0))
