import subprocess
import unittest

from examples.job_switch import ARGS, JOBS, READY, checked, options
from verify.publication import publication
from verify.split_k import BINARY, run, expected, compare


class JobSwitchTests(unittest.TestCase):
    def test_same_address_overlap(self):
        drain,overlap = [checked((15,),p) for p in ('drain','overlap')]
        self.assertEqual([j['cycles'] for j in (drain,overlap)],[136,120])
        for j in drain,overlap:
            self.assertEqual((j['stale'],j['scratch'],j['c']),(2,44,[-12,4,25]))
        self.assertEqual(overlap['returns'][0][:5],[45,0,'W',0,1])
        self.assertEqual(overlap['events'][46],['W',0,0,8,1,-16,2])
        self.assertEqual(overlap['returns'][1][0],47)
        self.assertEqual(drain['events'][46][0],'Z')

    def test_partial_stage_and_commit_collision(self):
        for edge,discarded,end in [(56,8,151),(87,12,175),(88,0,87)]:
            j = checked((edge,))
            self.assertEqual(j['commit'],[int(edge!=88),end])
            self.assertEqual(j['discarded_bytes'],discarded)
            self.assertEqual(j['events'][-1],['V',int(edge!=88),0,12,1,0,0])
            self.assertEqual(j['c'],[30,36,42] if edge==88 else [-12,4,25])

    def test_extra_work_can_cost_a_slot(self):
        for p,cost,discard in [('overlap',192,8),('drain',184,0)]:
            edges = (15,90,91)
            j = checked(edges,p)
            self.assertEqual(j['commit'],[3,cost-1])
            self.assertEqual(j['c'],[-32512,-1,-114])
            self.assertEqual(j['discarded_bytes'],discard)
            self.assertEqual(checked(edges,p,trace=False),dict(j,events=[],returns=[],lane=[]))

    def test_pulses_during_drain(self):
        for p in ('drain','overlap'):
            job = checked((15,45,46),p)
            self.assertEqual(job['commit'],[3,135])
            self.assertEqual(job['events'][45][0],'X')
            self.assertEqual(job['events'][46][0],'X')
            self.assertFalse(any(r[0] in (45,46) for r in job['returns']))

    def test_monitor_rejects_corruption(self):
        for t,row,reason in [(56,['V',0,0,12,1,0,0],'premature'),
                             (83,['V',1,0,12,0,0,0],'handshake'),
                             (84,['Z',0,0,0,0,0,0],'withdrawn'),
                             (55,['C',2,0,8,1,-12,4],'payload')]:
            job = checked()
            job['events'][t] = row
            with self.assertRaisesRegex(ValueError,reason):
                publication(job,JOBS,(),READY)

    def test_all_pulses_and_one_word(self):
        more = [([[i-128]], [[-128]]) for i in range(256)]
        args = ([[0]],[[0]],1,10)
        opts = dict(posted=('global',1,(1,),'1'),reset=range(256),
                    replace=('drain','1',more))
        job = run(*args,**opts)
        compare(job,expected(*args,**opts))
        self.assertEqual(job['commit'],[256,261])
        self.assertEqual(job['c'],[-16256])

    def test_invalid_records(self):
        valid = '--posted address 2 1 1 --replace overlap 1'
        for arg,tail in [(valid,'2'), (valid,'2 128'), (valid,'2 1 1'),
                         (valid[:-1]+'0','2 1'), (valid[:-1]+'1'*33,'2 1'),
                         (valid.replace('overlap','unknown'),'2 1'),
                         ('--replace overlap 1','2 1')]:
            # This pulse is beyond completion. Even unused jobs must be valid.
            result = subprocess.run([BINARY,*arg.split()],input='1 1 1 1 18 1 1 1 99 1 1 1 '+tail,
                                    text=True,timeout=5,capture_output=True)
            self.assertEqual((result.returncode,result.stdout),(2,''))
        for records in ([],[([[1]],[[2]])],[(JOBS[0][0],[[1,2,3]]*2)]):
            opts = options((1,))
            opts['replace'] = ('overlap',READY,records)
            with self.assertRaises(ValueError):
                run(*ARGS,**opts)
