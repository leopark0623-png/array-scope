from copy import deepcopy
from itertools import product
import random
import subprocess
import unittest

from examples.reshape import checked_bounds
from examples.setup_port import POLICIES, compare, fixture, monitor
from verify.descriptor import audit_setup
from verify.split_k import expected, run


class SetupPortTests(unittest.TestCase):
    def test_reversal(self):
        for config, spans in [(((3,1), (1,2), '01'), [14,18,20]),
                              (((8,1), (1,3), '1'), [21,17,18])]:
            rows = compare(*config)
            self.assertEqual([n for _, n in rows], spans)
            self.assertEqual(rows[0][0]['setup_port']['missed'], 0)
        self.assertEqual([j['stale_fetch'] for j, _ in rows], [2,1,1])
        self.assertEqual([j['fetch_peak'] for j, _ in rows], [2,2,2])

    def test_priority_survives_reset(self):
        args, opts = fixture((1,1), (1,), '1', 'rr')
        job, _ = checked_bounds(args, opts)
        # The last direction before X was a request. A stale reply wins
        # the first tie after X, even though the new job offers a read.
        self.assertEqual(job['events'][2][1:9], [1,0,1,0,0,1,0,0])
        self.assertEqual(job['events'][3][1:5], [1,0,1,1])
        for send, take in [(1,0),(1,1),(0,0)]:
            bad = deepcopy(job)
            bad['events'][2][4:7:2] = [send,take]
            with self.assertRaisesRegex(ValueError, 'clock 2'):
                audit_setup(bad, args, opts)
        self.assertEqual(job['setup_port']['contests'], 2)

    def test_starvation_monitor_and_counters(self):
        # Two successive opportunities go to requests while a reply waits.
        e = ['G',0,0,0,1,1,0,0,0,0,0]
        with self.assertRaisesRegex(ValueError, 'bypassed twice'):
            monitor({'events':[e,e]}, '1', 'rr')
        job,_ = checked_bounds(*fixture((1,1), (1,), '1', 'rr'))
        job['setup_port']['idle'] += 1
        with self.assertRaisesRegex(ValueError, 'accounting'):
            monitor(job, '1', 'rr')

    def test_maximum_gap_and_one_tag(self):
        for policy in POLICIES:
            mask = '0'*31+'1'
            args,opts = fixture((64,1), tuple(range(1,257)), mask, policy)
            opts['tags'] = (1,64,1)
            job, recovery = checked_bounds(args, opts)
            monitor(job, mask, policy)
            self.assertEqual(job['resets'], 256)
            self.assertEqual(job['fetch_peak'], 1)
            self.assertLessEqual(recovery.observed, recovery.phase)
            self.assertEqual(run(*args, **opts, trace=False), expected(*args, **opts, trace=False))

    def test_all_three_bit_periods(self):
        for value, policy, edges in product(range(1,8), POLICIES, [(), (0,1), (1,3), (4,7)]):
            mask = format(value, '03b')
            args,opts = fixture((3,1), edges, mask, policy, feedback=3)
            job,_ = checked_bounds(args, opts)
            monitor(job, mask, policy)
            self.assertEqual(job['c'], [-16256] if edges else [31,36])

    def test_drained_spill_and_non_scalar_jobs(self):
        rng = random.Random(1842)
        drained = 0
        for _ in range(64):
            policy = rng.choice(POLICIES)
            mask = rng.choice(['1','100','1011'])
            edges = (rng.randint(6,24), rng.randint(25,45))
            a, o = fixture((rng.randint(1,5),rng.randint(1,5)), edges, mask, policy)
            a = (*a[:4], ('110','10','101'))
            o['posted'] = ('address',2,(9,2),'01')
            o['replace'] = ('drain','011',[a[:2],a[:2]],[1,1])
            j,_ = checked_bounds(a, o)
            monitor(j, mask, policy)
            drained += any(e[0]=='Z' for e in j['events'])
            self.assertEqual(j['c'], [31,36])
        self.assertGreater(drained, 0)

    def test_reject_unsupported_mode(self):
        a,o = fixture((2,3), (1,), '1', 'rr')
        for extra in [dict(setup_port=('bad','1')), dict(setup_port=('rr','000')),
                      dict(setup_port=('rr','11x')), dict(setup_port=('rr','1'*33)),
                      dict(tags=None), dict(defer=True), dict(forecast='10'),
                      dict(replace=('overlap', *o['replace'][1:]))]:
            with self.assertRaises(ValueError):
                expected(*a, **dict(o, **extra))
            with self.assertRaises(subprocess.CalledProcessError) as exc:
                run(*a, **dict(o, **extra))
            self.assertEqual(exc.exception.returncode, 2)

    def test_replay_as_external_grants(self):
        # Feed the observed selections into the unchanged concurrent port.
        # Keep operand grants open after setup and avoid a cyclic wrap.
        for policy, mask, delays in product(POLICIES, ('1','01','101'), ((1,1),(2,3),(5,1))):
            a,o = fixture(delays, (1,3), mask, policy)
            j,_ = checked_bounds(a, o)
            read, reply = list('1'*32), list('1'*32)
            for t,e in enumerate(j['events']):
                if e[0]=='G':
                    read[t], reply[t] = str(e[4]), str(e[6])
            self.assertLessEqual(j['cycles'], 32)
            del o['setup_port']
            del j['setup_port']
            o['posted'] = (*o['posted'][:3], ''.join(reply))
            actual,_ = checked_bounds((*a[:4], (''.join(read),'1','1')), o)
            self.assertEqual(j, actual)

    def test_default_still_allows_two_transfers(self):
        a,o = fixture((1,1), (), '1', 'rr')
        del o['setup_port']
        job,_ = checked_bounds(a, o)
        self.assertNotIn('setup_port', job)
        self.assertEqual(job['events'][1][4:7:2], [1,1])


if __name__ == '__main__':
    unittest.main()
