import unittest

from examples.commit_window import DEMO, READY, acceptance, audit_trace, example, replay
from verify.reset_graph import Port, explore


class PublicationTests(unittest.TestCase):
    def test_move_one_edge(self):
        a,b = example('1',15)
        self.assertEqual((a['commit'],b['commit']),([2,28],[2,28]))
        self.assertEqual((a['discarded'],b['discarded']),(4,0))
        a,b = example('1',16)
        self.assertEqual((a['commit'],b['commit']),([1,15],[2,33]))
        self.assertEqual((a['value'],b['value']),(-16256,16129))
        self.assertEqual(example('1',18)[1]['discarded'],4)
        self.assertEqual([j['commit'] for j in example('1',19)],[[1,15],[1,18]])

    def test_hold_then_reset(self):
        a,b = example('00001',16)
        self.assertEqual(a['line'][15:17],'wX')
        self.assertEqual((a['discarded'],b['discarded']),(4,0))
        self.assertEqual((a['commit'],b['commit']),([2,34],[2,34]))
        self.assertEqual([j['discarded'] for j in example('00001',19)],[4,4])
        self.assertEqual([j['commit'] for j in example('00001',20)],[[1,19],[1,19]])

    def test_all_second_edges_and_next_generation(self):
        for ready in READY:
            graph = explore(*DEMO,ready=ready)
            start = next(v for v in graph.values() if v.resets == (1,))
            self.assertEqual(len(start.children),min(start.spans))
            for second in range(2,22):
                jobs = example(ready,second)
                took = acceptance(start.spans,second-1)
                for i,j in enumerate(jobs):
                    self.assertEqual(j['commit'][0],1+int(took[i]))
                    if not took[i]:
                        self.assertEqual(j['commit'][1],1+start.spans[i])
                if all(took):
                    child = graph[start.children[second-2]]
                    self.assertEqual(tuple(j['commit'][1]-second for j in jobs),child.spans)

    def test_sink_phases_and_third_reset(self):
        for bits in range(1,32):
            ready = format(bits,'05b')
            graph = explore(*DEMO,ready=ready)
            first = next(v for v in graph.values() if v.resets == (1,))
            for side,initial in enumerate((15,18)):
                fire = next(t for t in range(initial,initial+5) if ready[t%5]=='1')
                self.assertEqual(first.spans[side],fire-1)
                second = min(first.spans)+1
                child = graph[first.children[-1]]
                third = second+min(child.spans)
                job = replay(DEMO,ready,(1,second,third),side)
                self.assertEqual(job['commit'],[3,third+graph[child.children[-1]].spans[side]])
                self.assertEqual(job['c'],[-16256])

    def test_monitor_corruption(self):
        events = replay(DEMO,'00001',(1,),0)['events']
        audit_trace(events,DEMO[0],'00001')
        with self.assertRaisesRegex(ValueError,'phase'):
            audit_trace(events,DEMO[0],'00001',(0,Port()))
        with self.assertRaisesRegex(ValueError,'handshake'):
            audit_trace(events[:-1],DEMO[0],'00001')
        events[15][4] = 1
        with self.assertRaisesRegex(ValueError,'handshake'):
            audit_trace(events,DEMO[0],'00001')

    def test_invalid_inputs(self):
        for r in ('','0','00000','11','0110x',1):
            with self.assertRaises(ValueError):
                explore(*DEMO,ready=r)
        for gap in (0,-1,1.25,True):
            with self.assertRaises(ValueError):
                acceptance((14,17),gap)
        for t in (1,22,2.5):
            with self.assertRaises(ValueError):
                example('1',t)
