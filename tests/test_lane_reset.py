import unittest
from examples.lane_reset import good, options
from verify.return_lane import audit


class LaneResetTests(unittest.TestCase):
    def check_trace(self, job, opts, reason):
        with self.assertRaisesRegex(ValueError, reason):
            audit(job, opts['queue'], opts['posted'], opts['lane'])

    def test_hold_until_transfer_or_reset(self):
        for reset, t, expected in [(-1,16,0),(15,16,1),(16,19,1),(17,16,0)]:
            job = good(options(reset=reset))
            self.assertIn([t,0,0,expected,1], job['lane'])
            self.assertEqual(job['c'], [-9])

    def test_wrong_owner_before_ready(self):
        opts = options(reset=16)
        job = good(opts)
        row = next(r for r in job['lane'] if r[0] == 17)
        self.assertEqual(row,[17,0,0,1,0])
        row[3] = 0
        self.check_trace(job, opts, 'clock 17 wrong round-robin selection')

    def test_consecutive_clears_do_not_discard_accepted_requests(self):
        opts = options(reset=(16,17,18,19))
        job = good(opts)
        self.assertEqual([e[0] for e in job['events'][16:20]], ['X']*4)
        self.assertIn([22,0,0,1,1], job['lane'])
        self.assertEqual(job['returns'][0][:5], [25,0,'W',0,1])
        self.assertEqual(job['resets'],4)

    def test_payload_mutation_while_stalled_or_transferring(self):
        opts = options(reset=16)
        for t in (18,19):
            job = good(opts)
            job['events'][t][10][0] += 1
            self.check_trace(job, opts, f'clock {t} panel changed before acceptance')

    def test_drain_and_reservation_invariants(self):
        opts = options(reset=16)
        for field, value, reason in [(0,'Q','wrong drain'),(3,1,'issue'),(4,0,'issue'),
                                     (5,1,'issue'),(8,0,'issue'),(9,1,'panel occupancy'),
                                     (10,[],'invalid panel payload')]:
            job = good(opts)
            job['events'][17][field] = value
            self.check_trace(job, opts, 'clock 17 '+reason)

    def test_buffered_beat_must_exist_before_installation(self):
        opts = options()
        job = good(opts)
        self.assertEqual(job['events'][0][0],'Q')
        job['events'][0][8] = 0
        self.check_trace(job, opts, 'clock 0 installation without buffered reply')

    def test_contested_transfer_rotates_preference(self):
        opts = options(reset=16)
        job = good(opts)
        row = next(r for r in job['lane'] if r[0] == 20)
        self.assertEqual(row, [20,1,0,0,0])
        row[3] = 1
        self.check_trace(job, opts, 'clock 20 wrong round-robin selection')
