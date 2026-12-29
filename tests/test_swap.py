import unittest
from verify.swap import predict, sites


class SwapTests(unittest.TestCase):
    def test_cross_term(self):
        # The crossing retains 2*5. The other two products change.
        job = ([[2],[3]],[[5,7]])
        self.assertEqual(predict(job,2,(0,0,0,2)),((2,5),{(0,1):21,(1,0):-9}))
        self.assertEqual(job,([[2],[3]],[[5,7]]))

    def test_distinct_terms(self):
        # A[0,1] and B[0,1] meet different partners in C[0,1].
        job = ([[2,3]],[[4,5],[6,7]])
        self.assertEqual(predict(job,2,(0,1,0,3)),((3,5),{(0,0):12,(0,1):10}))

    def test_single_output(self):
        for d in (1,2,16):
            job = ([[-128,127]],[[127],[-128]])
            self.assertEqual(list(sites(job,d)),[(0,0,0,d),(0,1,0,d)])
            self.assertEqual(predict(job,d,(0,0,0,d)),((-128,127),{}))

    def test_clipped_snake(self):
        job = ([[1],[2],[3]],[[-1,-2,-3]])
        self.assertEqual(predict(job,2,(2,0,0,2)),((3,-3),{}))
        self.assertEqual(predict(job,2,(3,0,0,2)),((3,-1),{(2,1):8}))

    def test_reject(self):
        job = ([[1],[2],[3]],[[-1,-2,-3]])
        for site in ((-1,0,0,2),(0,0,0,0),(2,0,0,3),(0,1,0,2),
                     (0,0,0,4),(0,0,1,2),(0,0,0,True),None):
            with self.assertRaises(ValueError):
                predict(job,2,site)
        with self.assertRaises(ValueError):
            list(sites(job,0))
        with self.assertRaises(ValueError):
            list(sites(([[1,2]],[[1]]),2))
