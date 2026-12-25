import unittest

from examples.reset_graph import observe, replay
from examples.setup_port import fixture
from verify.reset_graph import Port, Pair, explore, interval
from verify.split_k import expected


class ResetGraphTests(unittest.TestCase):
    def test_unmerged_prefixes(self):
        # Enumerate real absolute clocks directly. Do not prune repeated states.
        delays, mask = (2,2), '10111'
        graph = explore(delays,mask,2)
        todo = [(i,) for i in range(1,5)]
        reached = set()
        count = 0
        while todo:
            x = todo.pop()
            args, opts = fixture(delays,x,mask,'rr')
            jobs = [expected(*args,**opts,feedback=k) for k in (None,2)]
            start = x[-1]+1
            key = Pair(start%5,*(observe(j['events'],delays,start) for j in jobs))
            reached.add(key)
            visit = graph[key]
            self.assertLessEqual(len(visit.resets),len(x))
            self.assertEqual(visit.spans,tuple(j['cycles']-start for j in jobs))
            for i,child in enumerate(visit.children):
                end = start+i+1
                actual = Pair(end%5,*(observe(j['events'][:end-1]+[['X']],delays,end)
                                      for j in jobs))
                self.assertEqual(child,actual)
            if len(x)<4:
                todo.extend(x+(x[-1]+gap,) for gap in range(1,6))
            count += 1
        self.assertEqual(count,624)
        self.assertEqual(reached,{s for s,v in graph.items() if len(v.resets)<=4})

    def test_first_failure(self):
        for d,m,h,path,spans in [
            ((2,2),'10111',2,(4,6,11),(11,15)),
            ((8,8),'01001',4,(1,2,7,9,11,12,17,20),(21,26))]:
            graph = explore(d,m,h)
            s = next(s for s,v in graph.items() if v.penalty > 3)
            self.assertEqual(graph[s].resets,path)
            self.assertEqual(graph[s].spans,spans)
            replay(d,m,h,s,graph[s])
            self.assertTrue(all(v.penalty<=3 for v in graph.values()
                                if len(v.resets)<len(path)))

    def test_closure_and_identical_controllers(self):
        graph = explore((4,8),'01101',1)
        for s,v in graph.items():
            self.assertEqual(s.eager,s.candidate)
            self.assertEqual(v.penalty,0)
            self.assertEqual(len(v.children),5)
            self.assertTrue(set(v.children)<=graph.keys())

    def test_order_survives_clamping(self):
        # An older tag 1 must win over tag 0 even if both are overdue.
        _,cuts = interval(Port(True,((0,1),(0,0))),0,(2,2),'10000',2)
        self.assertEqual(cuts[0],Port(True,((0,1),(0,0))))
        self.assertEqual(cuts[1],Port(False,((0,0),)))
        # Two new reads issued at 0,1 are due together at 2.
        _,cuts = interval(Port(),0,(2,1),'11110',1)
        self.assertEqual(cuts[2].pending,((0,0),(0,1)))
        self.assertEqual(cuts[3].pending,((0,1),))

    def test_detect_corrupt_successor(self):
        d, m, h = (2,2), '10111', 2
        graph = explore(d,m,h)
        key = next(iter(graph))
        visit = graph[key]
        child = visit.children[0]
        bad = child._replace(eager=child.eager._replace(reply_first=not child.eager.reply_first))
        altered = visit._replace(children=(bad, *visit.children[1:]))
        with self.assertRaisesRegex(ValueError, 'transition mismatch'):
            replay(d,m,h,key,altered)

    def test_maximum_cli_burst(self):
        d, m, h = (8,8),'01001',4
        graph = explore(d,m,h)
        x = tuple(range(1,257))
        key = next(s for s,v in graph.items() if v.resets == (1,))
        for _ in x[1:]:
            key = graph[key].children[0]
        replay(d,m,h,key,graph[key]._replace(resets=x))

    def test_bad_configuration(self):
        for d,m,h in [((2,3),'11000',1), ((1,1),'11111',1), ((2,2),'1010',2),
                      ((2,2),'10x01',1), ((8,4),'00101',9), ((2,2),'11000',False)]:
            with self.assertRaises(ValueError):
                explore(d,m,h)
