import subprocess
import unittest

from examples.reshape import BINARY, checked, expected, run, witness
from verify.restart_bound import gap
from verify.publication import publication


class ReshapeTests(unittest.TestCase):
    def test_width_change(self):
        for n in (1,2):
            j,span,limit = checked(*witness(n))
            self.assertEqual((span,limit),(43,92-2*n))
            self.assertEqual(j['c'],[10,28][:3-n])
            self.assertEqual(j['staging'],8)
            self.assertEqual((j['peak_scratch'],j['scratch']),(19,20-n))
            self.assertEqual(j['events'][22+n][0],'W')

    def test_tail_changes_width_at_word_two(self):
        for n in (3,4):
            args = ([[1,2]],[[3]*n,[4]*n],1,30,('1','1','1'))
            new = ([[4,-1]],[[2]*(7-n),[1]*(7-n)])
            opts = dict(posted=('address',3,(5,24,1),'1'),reset=(n+6,),
                        replace=('overlap','1',[new],[1]))
            j,_,_ = checked(args,opts)
            writes = [(t,e[3]) for t,e in enumerate(j['events']) if e[0]=='W' and e[2]==2]
            self.assertEqual(writes,[(n+5,4*(n-2)),(n+30,4*(5-n))])
            self.assertEqual(j['c'],[7]*(7-n))

    def test_unreached_job_counts_for_capacity_only(self):
        args,opts = witness(1)
        opts['reset'] = (999,)
        j,_,_ = checked(args,opts)
        self.assertEqual(j['commit'][0],0)
        self.assertEqual((j['scratch'],j['peak_scratch'],j['staging']),(18,19,8))
        self.assertEqual(j['c'],[31])

    def test_different_passes_and_staging(self):
        args = ([[2]],[[3]],1,46,('100','01','101'))
        jobs = [([[1,2,3],[4,5,6]],[[1,2,3]]*3),([[-128]*5],[[127]]*5)]
        opts = dict(posted=('retain',2,(19,2),'01'),queue=(2,(5,3),'01'),lane='rr',
                    refill='dual',reset=(0,500),replace=('overlap','001',jobs,[2,4]))
        first,_,_ = checked(args,opts)
        edge = next(i for i,e in enumerate(first['events']) if e[0]=='C' and e[4])+1
        opts['reset'] = (0,edge)
        j,_,_ = checked(args,opts)
        self.assertEqual(j['c'],[-81280])
        self.assertEqual((j['kept'],j['scratch'],j['staging'],j['discarded_bytes']),(1,44,24,8))
        self.assertEqual(run(*args,**opts,trace=False),dict(j,events=[],returns=[],lane=[]))
        j['events'][-1][3] = 24
        with self.assertRaisesRegex(ValueError,'handshake'):
            publication(j,[args[:2],*jobs],opts['reset'],'001')

    def test_maximum_tile_and_last_word(self):
        args,opts = witness(1)
        opts.update(reset=(0,),replace=('overlap','1',[([[-128]*2]*16,[[127]*16]*2)],[1]))
        j,_,_ = checked((*args[:3],48,args[4]),opts)
        self.assertEqual(j['c'],[-32512]*256)
        self.assertEqual(j['staging'],1024)
        self.assertEqual(max(r[3] for r in j['returns']),254)

    def test_bad_replacement_even_after_completion(self):
        cmd = [BINARY,'--posted','address','2','1','1','--reshape','overlap','1']
        for tail in ('','0 1 1 1 1 1','1 2 1 3 1 2 1 2','1 1 1 1 128 0',
                     '1 1 1 1 1','1 1 1 1 1 1 1','2 1 1 1 1 1 1'):
            result = subprocess.run(cmd,input='1 1 1 1 18 1 1 1 500 1 1 1 '+tail,
                                    capture_output=True,text=True,timeout=5)
            self.assertEqual((result.returncode,result.stdout),(2,''))
        args,opts = witness(2)
        for depths in ([],[0],[3],[1,1]):
            opts['replace'] = (*opts['replace'][:3],depths)
            with self.assertRaises(ValueError):
                expected(*args,**opts)

    def test_periodic_service(self):
        self.assertEqual([gap(s) for s in ('1','0100','101','0'*31+'1')],[1,4,2,32])
        for s in ('','00','12'):
            with self.assertRaises(ValueError):
                gap(s)
