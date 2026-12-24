import copy
import subprocess
import unittest

from examples.descriptor import pair
from examples.reshape import BINARY, checked_bounds, witness
from verify.descriptor import audit_setup
from verify.split_k import expected, run


class DescriptorTests(unittest.TestCase):
    def test_phase_crossing(self):
        self.assertEqual(list(pair(0,0,'1')),
                         [['XABTMCvvV',8,0],['XLLIABTMCvvvvvvvV',16,0]])
        for phase in range(8):
            for edge in range(4):
                for read,step in [('1',1),('001',3)]:
                    for enabled,(codes,span,lost) in enumerate(pair(edge,phase,read)):
                        # A and B need two grants. Explicit setup adds two
                        # grants and one activation edge before A.
                        t = edge
                        for i in range(2+2*enabled):
                            if enabled and i==2:
                                t += 1
                            t += step-(t+1)%step
                        first = t+4  # T, M, C, V
                        self.assertEqual(span,first+(phase-first)%8-edge)
                        self.assertEqual(len(codes),edge+span+1)
                        self.assertEqual(lost,8*enabled*min(2,edge//step) if edge<2*step+1 else 0)

    def test_interrupt_every_edge(self):
        args,opts = witness(2)
        base = dict(opts,reset=(),replace=('overlap','1',[],[]),descriptor=True)
        complete,_ = checked_bounds(args,base)
        for edge in range(complete['cycles']+1):
            j,_ = checked_bounds(args,dict(opts,reset=(edge,),descriptor=True))
            switched = edge<complete['cycles']
            self.assertEqual(j['c'],[10] if switched else [31,36])
            self.assertEqual(j['aborted_bytes'],{1:8,2:16}.get(edge,0))
            self.assertEqual(j['activations'],1+int(switched and edge>2))

    def test_held_beat_and_multiple_resets(self):
        args,opts = witness(2)
        args = (*args[:4],('1000','1','1'))
        new = opts['replace'][2][0]
        opts.update(descriptor=True,reset=(4,5,13),replace=('overlap','1',[new]*3,[1]*3))
        job,_ = checked_bounds(args,opts)
        self.assertEqual((job['descriptor_bytes'],job['aborted_bytes'],job['activations']),(40,24,1))
        self.assertEqual(job['events'][21],['I',3,-1,0,1,0,18])
        compact = run(*args,**opts,trace=False)
        self.assertEqual(compact,expected(*args,**opts,trace=False))
        self.assertEqual(compact['c'],job['c'])
        # Clocks 1..3 all offer N and depth. Changing the depth during
        # backpressure must fail even though no beat was accepted.
        job['events'][2][6] += 1
        with self.assertRaisesRegex(ValueError,'clock 2 descriptor transfer'):
            audit_setup(job,args,opts)

    def test_old_return_during_setup(self):
        for policy in ('overlap','drain'):
            args,opts = witness(2,policy)
            opts.update(reset=(9,),descriptor=True,posted=('address',2,(3,1),'1'))
            job,_ = checked_bounds(args,opts)
            self.assertEqual(job['returns'][0][0],11)
            self.assertEqual(job['events'][11][0],'L' if policy=='overlap' else 'Z')
            self.assertEqual(job['c'],[10])

    def test_corrupted_trace(self):
        args,opts = witness(2)
        opts.update(descriptor=True,reset=(4,))
        job,_ = checked_bounds(args,opts)
        for t,i,value in [(0,5,99),(1,2,0),(2,0,'A'),(4,0,'I'),(5,1,0),(7,2,-1),(7,6,19)]:
            broken = copy.deepcopy(job)
            broken['events'][t][i] = value
            with self.assertRaisesRegex(ValueError,f'clock {t} '):
                audit_setup(broken,args,opts)
        job['aborted_bytes'] += 8
        with self.assertRaisesRegex(ValueError,'accounting'):
            audit_setup(job,args,opts)

    def test_invalid_mode_and_unreachable_record(self):
        args,opts = witness(2)
        with self.assertRaisesRegex(ValueError,'descriptor'):
            expected(*args,descriptor=True)
        r = subprocess.run([BINARY,'--descriptor'],capture_output=True,text=True)
        self.assertEqual(r.returncode,2)
        self.assertIn('requires --reshape',r.stderr)
        # Unreachable 16x1 job needs 25 bytes, budget is 10.
        r = subprocess.run([BINARY,'--posted','global','1','1','1','--reshape','drain','1',
                            '--descriptor'],input='1 1 1 1 10 1 1 1 99 1 2 3 16 1 1 1',
                           capture_output=True,text=True)
        self.assertEqual((r.returncode,r.stdout),(2,''))
        self.assertIn('insufficient scratch',r.stderr)
