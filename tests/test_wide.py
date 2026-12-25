import unittest

from examples.wide import replay, TRAP, WIDTH_POLICIES, checked, explain, workload
from verify.posted import LogicalDelays
from verify.split_k import run


class WideTests(unittest.TestCase):
    def test_same_completion_different_decisions(self):
        for ds,mask,expected in [
                (TRAP,'00011',[(16,94),(4,86),(4,86)]),
                ((6,),'0001',[(20,102),(24,114),(20,102)])]:
            for p,cost in zip(WIDTH_POLICIES[2:],expected):
                j,u,c = replay(p,mask,ds)
                self.assertEqual((j['bytes']['R'],j['cycles']),cost)
                self.assertEqual(next(r[1] for r in j['returns'] if r[0]==63),3)
                if p=='wide' or (p=='guarded' and ds==TRAP):
                    self.assertIn((63,2,'upgrade',3),c)
                    self.assertEqual(u[2].source,'R')
                elif p=='guarded':
                    self.assertIn((63,3,'read-wait',2),c)
                    self.assertEqual(u[2].source,'K')
                    with self.assertRaisesRegex(ValueError,'clock 70 expected R'):
                        explain(j,'wide',10)

    def test_counterexamples_on_new_shapes(self):
        for cols,n,m,ds,logical,clocks in [
                (7,6,'01110',(9,14,7,16,16,22,1),True,(141,89)),
                (9,10,'11011',(20,3,6,6,13,22,23),True,(319,357)),
                (9,8,'01011',(1,3,24,24,17,5,24),False,(334,267)),
                (7,10,'00110',(10,9,20,5,9,12,14),False,(230,295))]:
            for p,t in zip(('wide','guarded'),clocks):
                self.assertEqual(replay(p,m,ds,logical,cols,n)[0]['cycles'],t)

    def test_read_issue_does_not_block_same_edge_upgrade(self):
        j,_,c = replay('guarded','00011',(2,12,20,8,24,13,1),True,9,5)
        self.assertEqual(j['events'][98][:5],['R',4,0,8,1])
        self.assertIn((98,11,'upgrade',10),c)

    def test_cancel_during_blocking_read(self):
        args = ('guarded','00001',(12,5,1,21,16,14,11),True,5,5)
        self.assertEqual(replay(*args)[0]['events'][65][0],'J')
        j,_,c = replay(*args,reset=65)
        self.assertEqual((j['cycles'],j['stale']),(207,3))
        self.assertIn((129,8,'upgrade',7),c)
        for t in (62,63,64,(63,64),70,75,99):
            for p in ('guarded','wide'):
                replay(p,'0001',(6,),reset=t)

    def test_no_wider_candidate(self):
        for cols in (1,2,3,4,6,16):
            for logical in (False,True):
                jobs = [replay(p,'01',(64,1,5),logical,cols,5)[0]
                        for p in WIDTH_POLICIES[2:]]
                if cols!=3:
                    self.assertEqual(jobs[0],jobs[1])
                    self.assertEqual(jobs[1],jobs[2])

    def test_width_is_independent_of_payload(self):
        args = ([[0]*4],[[0]*5]*4,2,140)
        for p in ('wide','guarded'):
            opts = dict(refill='dual',queue=(6,(1,),'1'),lane='rr',
                        posted=(p,10,LogicalDelays((7,7,1,1,1,1)),'1'))
            j = checked(args,**opts)
            u,c = explain(j,p,10)
            self.assertIn((20,2,'upgrade',0),c)
            self.assertIn((22,1,'bypassed',0),c)
            self.assertEqual(u[0].source,'K')
            self.assertEqual(run(*args,**opts,trace=False),dict(j,events=[],returns=[],lane=[]))

    def test_malformed_width_wait_and_parameters(self):
        j,_,_ = replay('guarded','0001',(6,))
        j['events'][63][5] += 1
        with self.assertRaisesRegex(ValueError,'blocking read'):
            explain(j,'guarded',10)
        j,_,_ = replay('wide','00011',TRAP)
        j['events'][66][3] = 8
        with self.assertRaisesRegex(ValueError,'writer width'):
            explain(j,'wide',10)
        for cols,n in [(0,6),(17,4),(3,1),(5,11)]:
            with self.assertRaises(ValueError):
                workload(cols,n)
        with self.assertRaises(ValueError):
            replay('wider','1',(1,))

    def test_one_slot_pressure(self):
        a,b,d,_ = workload(5,6)
        for p in ('wide','guarded'):
            j = checked((a,b,d,68),refill='dual',queue=(6,(1,),'1'),lane='rr',
                        posted=(p,1,(2,),'1'))
            _,changes = explain(j,p,1)
            self.assertTrue(any(c.reason=='capacity' for c in changes))
