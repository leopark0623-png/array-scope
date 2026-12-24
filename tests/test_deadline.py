from itertools import product
import unittest

from examples.deadline import empty_queue
from examples.reshape import checked_bounds, witness
from verify.restart_bound import phase_bound


class DeadlineTests(unittest.TestCase):
    def test_two_empty_queues(self):
        rows = list(empty_queue())
        self.assertEqual(rows[5], (5,0,14,(13,14,272)))
        self.assertEqual(rows[6], (6,1,14,(76,78,272)))
        self.assertEqual(rows[7], (7,0,14,(76,77,272)))
        self.assertEqual(sum(naive < r.observed for _,_,naive,r in rows), 8)

    def test_absolute_ready_phase(self):
        args, opts = witness(2)
        for ready, observed, bound in [('01',43,49), ('10',44,48)]:
            opts['replace'] = ('overlap',ready,*opts['replace'][2:])
            self.assertEqual(checked_bounds(args,opts)[1], (observed,bound,89))

    def test_two_due_on_same_edge_across_resets(self):
        args, opts = witness(2)
        job = opts['replace'][2][0]
        opts.update(queue=(2,(6,5),'01'), refill='shared', lane='rr',
                    posted=('address',2,(13,1),'01'), reset=(2,7),
                    replace=('drain','1',[job,job],[1,1]))
        j, result = checked_bounds((*args[:3],35,args[4]),opts)
        self.assertEqual([t for t,e in enumerate(j['events']) if e[0]=='D' and e[7]], [9,11])
        self.assertEqual(result.phase, 59)

    def test_ordinal_branch_survives_bypass(self):
        bounds = [phase_bound((1,3,1,1), ('1','1','00100'), (policy,2,(1,6,2),'01'),
                              '1', scratch=18) for policy in ('address','forward','retain')]
        self.assertEqual(bounds, [33,35,35])

    def test_single_pass_no_contention(self):
        # A, B, T, M, C, V with a separate hand-counted grant calendar.
        for masks in product(('01','10','11'), repeat=4):
            t = 0
            for port in (0,0,2,None,1,3):
                if port is not None and masks[port][t%2]=='0':
                    t += 1
                t += 1
            result = phase_bound((1,1,1,1), masks[:3], ('address',1,(64,),'01'),
                                 masks[3], scratch=10)
            self.assertEqual(result,t)

    def test_last_partial_word_fits(self):
        def bound(size):
            return phase_bound((1,2,3,1), ('1',)*3, ('address',1,(5,),'1'), '1', scratch=size)
        self.assertEqual(bound(19),bound(12))
        self.assertEqual(bound(23)-bound(24),12)
        self.assertEqual(bound(20),bound(23))

    def test_bad_prefix_and_service(self):
        defaults = dict(shape=(1,1,1,1), masks=('1',)*3, posted=('address',1,(3,),'1'),
                        ready='1', scratch=18)
        for patch in [dict(events=[['M']]), dict(returns=[[0,0]]), dict(ready='0'),
                      dict(events=[['W',0,0,4,1],['M'],['X']], returns=[[1,0]]),
                      dict(queue=(1,(1,),'01'),refill='dual',lane='rr'),
                      dict(scratch=9),dict(posted=('address',1,(0,),'1')),
                      dict(shape=(1,4097,1,1)),dict(lane='rr'),dict(ready='1'*33)]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                phase_bound(**{**defaults,**patch})
