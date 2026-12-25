import subprocess
import unittest

from examples.return_lane import checked
from examples.tail_order import TRAP, matrices, replay, inspect
from verify.clean_pair import POLICIES, explain
from verify.posted import LogicalDelays, spill_delay
from verify.return_lane import audit
from verify.split_k import BINARY, run


class TailOrderTests(unittest.TestCase):
    def test_tail_blocks_full_pair(self):
        for p,cost in zip(POLICIES,[(16,96),(4,86),(16,94)]):
            row,changes = replay(p,TRAP,'00011')
            self.assertEqual((row['reads'],row['clocks']),cost)
            if p=='unused':
                self.assertIn((38,0,'forwarded',-1),changes)
                self.assertIn((63,3,'bypassed',2),changes)
                self.assertEqual(row['steps'][7],['K',2,4,66,None,None,None,2])
                self.assertEqual([s[2] for s in row['steps'] if s[0]=='R'],[0,2])
            if p=='first':
                self.assertIn((63,3,'saved',-1),changes)
                self.assertEqual(row['steps'][10][0],'Y')

    def test_only_write_order_changes_before_merge(self):
        for p in POLICIES:
            for ds,ids in [((5,5,5),(0,1,2)),((7,7,1),(2,0,1))]:
                row,_ = replay(p,ds+(1,1,1),'1',4)
                writes = row['steps'][:3]
                self.assertEqual([s[3] for s in writes],[13,15,17])
                self.assertEqual(sorted((s[6],s[4]) for s in writes),list(zip([18,20,22],ids)))
                self.assertEqual(row['clocks'],35)
                self.assertEqual(row['reads'],16 if (p=='retain')==(ids[0]==0) else 12)

    def test_strict_reversal(self):
        for logical,ref in [(True,(28,83)),(False,(12,61))]:
            for p in POLICIES:
                row,_ = replay(p,(1,11),'1',logical=logical)
                self.assertEqual((row['reads'],row['clocks']),ref if p=='retain' else (16,72))

    def test_project_onto_existing_physical_interface(self):
        for p in POLICIES:
            row,_ = replay(p,TRAP,'00011')
            ds = tuple(s[5] for s in row['steps'] if s[4] is not None)
            other,_ = replay(p,ds,'00011',logical=False)
            self.assertEqual(row,other)

    def test_reset_wrap_clipping_and_stalls(self):
        args = matrices(6)
        for p in (*POLICIES,'alternate','address','global','forward'):
            for edges in [(22,23,24),(39,66),(65,67,95)]:
                opts = dict(reset=edges,queue=(6,(1,),'00011'),refill='dual',lane='rr-all',
                            posted=(p,10,LogicalDelays((64,1,5)),'00011'),masks=('01','10','1'))
                job = checked(args,**opts)
                self.assertEqual(job['resets'],len(edges))
                self.assertEqual(run(*args,**opts,trace=False),dict(job,events=[],lane=[],returns=[]))

    def test_kept_prefix_and_partial_final_pass(self):
        a,b,d,budget = matrices(6)
        for room in (0,8,16,20):
            opts = dict(posted=('unused',10,LogicalDelays(tuple(range(1,33))),'1'),
                        queue=(6,(1,),'1'),lane='rr',refill='dual')
            j = checked(([a[0][:5]],b[:5],d,budget+room),**opts)
            self.assertEqual(j['bytes']['W'],2*(20-room))

    def test_reject_wrong_assignment_and_corruption(self):
        q = (6,(1,),'1')
        p = ('retain',10,LogicalDelays((1,11)),'1')
        j = checked(matrices(6),queue=q,posted=p,lane='rr',refill='dual')
        uses,_ = explain(j,'retain',10)
        with self.assertRaises(ValueError):
            audit(j,q,('retain',10,(1,11),'1'),'rr')
        with self.assertRaisesRegex(ValueError,'incorrect receipt'):
            inspect(j,6,(64,),True,uses)
        tail = next(e for e in j['events'] if e[:3]==['W',0,4])
        tail[3] = 8
        with self.assertRaisesRegex(ValueError,'width'):
            inspect(j,6,(1,11),True,uses)

    def test_invalid_specs(self):
        for ds in ((),(0,),(65,),(-1,),(1,)*33,(True,),[1]):
            with self.assertRaises(ValueError):
                LogicalDelays(ds)
        with self.assertRaises(ValueError):
            spill_delay(LogicalDelays((1,)),0,0,'W')
        for raw in ('','0','65','2,','jobs:1,2','1,'*32+'1'):
            result = subprocess.run([BINARY,'--posted','unused','10','logical:'+raw,'1'],
                                    input='1 2 1 1 82 1 1 1 -1 1 1 2 3 4',text=True,
                                    capture_output=True,timeout=5)
            self.assertNotEqual(result.returncode,0)
            self.assertIn('queue parameter' if raw.count(',')<32 else 'too many delays',result.stderr)

    def test_phase_after_bypass_and_restart(self):
        from examples.reshape import checked_bounds, witness
        from verify.restart_bound import phase_bound

        for policy in ('address','forward',*POLICIES):
            bound = phase_bound((1,3,1,1),('1','1','00100'),
                                (policy,2,LogicalDelays((1,6,2)),'01'),'1',scratch=18)
            self.assertEqual(bound,33)
        args,opts = witness(2)
        job = opts['replace'][2][0]
        opts.update(queue=(2,(6,5),'01'),refill='shared',lane='rr',
                    posted=('unused',2,LogicalDelays((13,1)),'01'),reset=(2,7),
                    replace=('drain','1',[job,job],[1,1]))
        _,result = checked_bounds((*args[:3],35,args[4]),opts)
        self.assertEqual(result,(41,59,124))
