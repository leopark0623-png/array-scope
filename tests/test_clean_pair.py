import unittest

from examples.clean_pair import CASE, replay
from verify.clean_pair import POLICIES, explain
from verify.split_k import run


class CleanPairTests(unittest.TestCase):
    def test_forward_on_retirement_edge(self):
        for p,time,reads in zip(POLICIES,(84,84,69),(16,16,8)):
            j,u,c = replay(p,9)
            self.assertEqual((j['cycles'],j['bytes']['R']),(time,reads))
            self.assertEqual(j['returns'][1][:3],[38,1,'W'])
            self.assertEqual(u[1],(38,2,1,'Y','pending',23))
            if p=='unused':
                self.assertIn((38,1,'forwarded',-1),c)
                self.assertEqual(u[2],(41,4,2,'K','saved',39))
            if p=='first':
                self.assertIn((39,2,'bypassed',1),c)
                self.assertIn((40,1,'same-address',4),c)
                self.assertEqual(u[2],(41,4,2,'R','bypassed',39))

    def test_replacement_is_distinct_from_capacity(self):
        _,uses,changes = replay('retain',8)
        self.assertIn((49,3,'replaced',4),changes)
        self.assertIn((52,0,3,'R','replaced',49),uses)
        for p in POLICIES:
            _,u,c = replay(p,10,slots=1)
            self.assertIn((34,0,'capacity',1),c)
            self.assertEqual([x.reason for x in u],['capacity']*6)

    def test_both_extremes(self):
        for mask,delay,lane,ref,alt in [('00001',3,'rr',(120,40),(122,32)),
                                        ('11100',11,'rr-all',(102,32),(76,16))]:
            for p,cost in [('retain',ref),('unused',alt)]:
                job,_,_ = replay(p,delay,mask,lane)
                self.assertEqual((job['cycles'],job['bytes']['R']),cost)

    def test_trace_suppression_and_resets(self):
        for p in POLICIES:
            for edge in (35,38,39,(38,39,40),51):
                j,_,_ = replay(p,9,reset=edge)
                short = run(*CASE,refill='dual',queue=(5,(1,),'00011'),
                            posted=(p,10,(9,),'00011'),reset=edge,lane='rr',trace=False)
                self.assertEqual(short,dict(j,events=[],lane=[],returns=[]))

    def test_reject_wrong_policy_even_if_data_is_correct(self):
        j,_,_ = replay('unused',9)
        with self.assertRaisesRegex(ValueError,'clock 41 expected R from write 2'):
            explain(j,'first',10)
        with self.assertRaisesRegex(ValueError,'clock 51 expected R from write 3'):
            explain(j,'retain',10)

    def test_malformed_capture(self):
        j,_,_ = replay('unused',9)
        for policy,slots in [('unused',0),('unused',33),('other',10)]:
            with self.assertRaises(ValueError):
                explain(j,policy,slots)
        with self.assertRaisesRegex(ValueError,'full queue'):
            explain(j,'unused',1)
        j['returns'][0][5] += 1
        with self.assertRaisesRegex(ValueError,'wrong response'):
            explain(j,'unused',10)

    def test_equal_payload_odd_tail(self):
        from examples.return_lane import checked
        for p in POLICIES:
            args = ([[0,0,0]],[[0,0,0]]*3,1,20)
            j = checked(args,posted=(p,2,(3,1),'1'))
            uses,_ = explain(j,p,2)
            self.assertEqual([u.address for u in uses],[0,2,0,2])
            self.assertEqual(len(set(u.writer for u in uses)),4)
            self.assertEqual(j['c'],[0,0,0])
