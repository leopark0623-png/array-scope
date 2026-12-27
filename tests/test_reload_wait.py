"""Read wait partitioning and victim selection at the same storage budget."""
from copy import deepcopy
from random import Random
import unittest

from examples.reload_wait import MAIN, MASKS, OLD, explain, measure, reverse
from examples.spare import inputs, execute, audit, experiment, SHAPES
from verify.posted import LogicalDelays


class ReadWait(unittest.TestCase):
    def test_seven_losses_and_even_spacing(self):
        for old in OLD:
            for mask,alignment in (('101000',12),('100100',0)):
                runs,_ = measure(mask,old)
                base,control,two,recent = runs
                self.assertEqual(base,control)
                self.assertEqual([x-y for x,y in zip(two[:4],base[:4])],
                                 [alignment-6,-6,alignment,0])
                self.assertGreater(recent[0],two[0])
        self.assertEqual(measure('110000',64)[0][2][:4],[214,27,24,4])

    def test_same_edge_and_first_victim(self):
        args,opts = inputs(4,4,'spare','101000',MAIN)
        original,_ = execute(args,opts)
        opts['posted'] = ('recent',*opts['posted'][1:])
        other,_ = execute(args,opts)
        self.assertEqual(original['events'][:54],other['events'][:54])
        for job,tag,wrong in ((original,4,'older'),(other,5,'younger')):
            self.assertIn([50,1,4,5,3],job['occupancy_log'])
            self.assertIn([53,2,tag,-1,3],job['occupancy_log'])
            with self.assertRaisesRegex(ValueError,'wrong occupancy at edge 53'):
                audit(job,3,wrong)
        even,_ = execute(*inputs(4,4,'spare','100100',MAIN))
        self.assertIn([54,1,4,5,3],even['occupancy_log'])

    def test_missing_opportunity(self):
        args,opts = inputs(4,4,'spare','101000',MAIN)
        j,_ = execute(args,opts)
        delays,mask = opts['posted'][2:]
        entries = explain(j,delays,mask)
        self.assertEqual(entries[:3],[[7,53,56,56,56],[9,59,62,62,66],[12,72,75,78,80]])
        self.assertEqual(entries[-1],[26,168,171,174,174])
        # Invent an extra open edge at 63. Nothing used it before reply 66.
        with self.assertRaisesRegex(ValueError,'unexplained return slot at 63'):
            explain(j,delays,'101100')
        for bad in ('','0','1x'):
            with self.assertRaises(ValueError):
                explain(j,delays,bad)
        for col,value in ((0,'T'),(2,3),(4,False),(5,8)):
            altered = deepcopy(j)
            altered['events'][65][col] = value
            with self.assertRaisesRegex(ValueError,'bad read wait at 65'):
                explain(altered,delays,mask)
        with self.assertRaises(ValueError):
            measure('111111',4)

    def test_logical_schedule(self):
        runs,rows = measure(MASKS[1],6,MAIN,LogicalDelays((6,5,8,1,4)))
        for run,reads in zip(runs,rows,strict=True):
            self.assertEqual(run[1],sum(r[2]-r[1] for r in reads))
        with self.assertRaisesRegex(ValueError,'handoff changed'):
            measure(MASKS[0],6,(2,6,4,2))

    def test_directed_reversal(self):
        runs,details = reverse()
        self.assertEqual(runs[2][:4],[277,96,14,20])
        self.assertEqual(runs[3][:4],[271,91,17,16])
        self.assertEqual([len(x) for x in details[2:]],[11,12])

    def test_recent_under_pressure(self):
        rng = Random(170)
        for slots in range(1,6):
            for _ in range(20):
                shapes = [rng.choice(SHAPES) for _ in range(3)]
                args,opts = experiment(shapes,(17,47),tags=(2,4,1))
                opts['posted'] = ('recent',slots,tuple(rng.randint(1,24) for _ in range(7)),
                                  rng.choice(MASKS))
                opts['masks'] = ('101','011','110')
                budget = slots*8+max((m+n)*d for m,k,n,d in shapes)
                execute((*args[:3],budget),opts)
