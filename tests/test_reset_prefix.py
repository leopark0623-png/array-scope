import unittest
from examples.reset_prefix import positions, predict_pairs


class PrefixTest(unittest.TestCase):
    def test_prefix_reuse(self):
        calls = []
        def clean(edges):
            calls.append(edges)
            idle = [-1,0,0,0]
            return [idle if edges else [0,41,0,1], [0,41,0,1] if edges else [1,42,0,0], idle]
        self.assertEqual(list(predict_pairs(clean,3)), [(0,1,-1,0),(0,2,2,1),(1,2,1,1)])
        self.assertEqual(calls,[(),(0,)])

    def test_complete_word(self):
        self.assertEqual(positions([[i,0,int(i==3),1] for i in range(4)]+[[-1,0,0,0]],5),
                         [0,1,2,3,0])

    def test_invalid(self):
        for n in (0,1,True,2.0):
            with self.assertRaises(ValueError):
                list(predict_pairs(lambda _: [],n))
        with self.assertRaisesRegex(ValueError, 'short'):
            positions([],2)
        with self.assertRaisesRegex(ValueError, 'order'):
            positions([[1,0,0,1]],1)
