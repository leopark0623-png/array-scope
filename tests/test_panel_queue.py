import subprocess
import unittest

from examples.queue_design import audited, lower, matrices, search
from verify.split_k import BINARY, compare, expected


class QueueTests(unittest.TestCase):
    def test_slot_lifetime(self):
        # A single reservation cannot be reused on the return or write edge.
        for delay in [1,2,8,64]:
            result = audited([[1]],[[2]],1,1,(delay,),budget=10)
            self.assertEqual(result['cycles'],2*(delay+2)+3)
            self.assertEqual([t for t,e in enumerate(result['events']) if e[0]=='Q' and e[5]],
                             [0,delay+2])

    def test_reorder_and_backpressure(self):
        a,b = [[2,3,4,5,6,7,8,9,10,11]],[[x] for x in range(1,11)]
        result = audited(a,b,9,4,(7,1,3,1),'001',reset=6,budget=64)
        e = result['events']
        self.assertEqual(result['c'],[440])
        self.assertEqual(e[2][6:8],[1,1])
        self.assertEqual(e[4][10],e[5][10])
        self.assertEqual(e[6][0],'X')
        self.assertEqual([r[6] for r in e if r[0]=='D' and r[7]],[2,0])
        self.assertTrue(all(r[0]=='D' and r[8]==-1 and r[4]==-1 for r in e[7:12]))
        self.assertEqual(e[12][4:6],[0,1])
        # An old beat marked as installed is a protocol failure even with correct output.
        e[8][8]=2
        ref = expected(a,b,9,64,reset=6,refill='dual',queue=(4,(7,1,3,1),'001'))
        with self.assertRaisesRegex(ValueError,'clock 8 '):
            compare(result,ref)

    def test_reset_each_edge(self):
        a,b = [[1,-2,3,4,5,6,7],[2,3,5,6,1,9,-1]], [[t,-t,10] for t in range(7)]
        for mode in ['dual','shared']:
            opts = dict(budget=47,masks=('101','10','001'),mode=mode)
            args = a,b,3,3,(4,1,2),'01'
            clean = audited(*args,**opts)
            self.assertGreater(clean['bytes']['W'],0)
            for t in range(clean['cycles']+1):
                replay = audited(*args,**opts,reset=t)
                self.assertEqual(replay['events'][:t],clean['events'][:t])
                self.assertEqual(replay['c'],clean['c'])
                self.assertEqual(replay['resets'],int(t<clean['cycles']))

    def test_clipped_and_extreme(self):
        for m,n,k,d in [(1,16,129,128),(16,1,255,128),(7,9,19,9),(16,16,129,127),(1,1,4096,128)]:
            a = [[-128]*k]*m
            b = [[-128]+[127]*(n-1)]*k
            for mode in ['shared','dual']:
                job = audited(a,b,d,8,(5,1,7,3),'1001',mode=mode,budget=d*(m+n)+64)
                self.assertEqual(job["c"],([16384*k]+[-16256*k]*(n-1))*m)
                self.assertEqual(job['bytes']['A']+job['bytes']['B'],k*(m+n))

    def test_search(self):
        stats, jobs = search(*matrices())
        self.assertEqual(stats,dict(feasible=3824,examined=10,best=1049,winners=[[106,11],[106,12]]))
        for point,cost in jobs.items():
            self.assertLessEqual(lower(*point),cost)
        self.assertGreater(min(lower(d,q) for q in range(1,33) for d in range(1,129)
                               if 2*d+q<=256 and (d,q) not in jobs),stats['best'])

    def test_reject(self):
        for mode,params in [('ping','1 1 1'),('dual','0 8 1'),('dual','33 1 1'),
                            ('dual','1 65 1'),('shared','1 3, 1'),('dual','1 0 1'),
                            ('dual','1 1,,2 1'),('dual','1 1 00'),('dual','1 1 10x'),
                            ('dual','1 1x 1'),('dual','1 '+'1,'*32+'1 1'),('dual','2 1 1')]:
            p = subprocess.run([BINARY,'--refill',mode,'--queue',*params.split()],
                               input='1 1 1 1 17 1 1 1 -1 0 1 2',text=True,capture_output=True)
            self.assertEqual((p.returncode,p.stdout),(2,''))
