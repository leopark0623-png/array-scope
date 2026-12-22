"""Cross-check physical replies and deliberately corrupt individual bus events."""
import json
import unittest
from copy import deepcopy
from test_model import invoke
from examples.series_study import flags, INPUT
from verify import wire, recycle


class WireTests(unittest.TestCase):
    def run_case(self, *args):
        p = invoke(INPUT,*args)
        self.assertEqual(p.returncode,0,p.stderr)
        return json.loads(p.stdout)

    def test_equivalence(self):
        for tags in range(1,5):
            for delay in range(2,65):
                args = flags(tags,delay)
                r = self.run_case(*args,'--wire','1')
                wire.check(r)
                self.assertEqual({k:v for k,v in r.items() if k!='wire'},self.run_case(*args))

    def test_corrupt_trace(self):
        r = self.run_case(*flags(2,9),'--wire','1')
        recycle.check(r)
        for bad in ('slot','byte','bool','float','order','hold','tail','extra'):
            clone = deepcopy(r)
            events = clone['wire']
            idx = next(i for i,e in enumerate(events) if e[0]==16)
            if bad=='slot':
                events[idx][3] ^= 1
            if bad=='byte':
                events[idx][4][0][1] += 1
            if bad=='bool':
                events[idx][3] = False
            if bad=='float':
                events[idx][4][0][1] = -128.0
            if bad=='order':
                events[idx+1],events[idx+2] = events[idx+2],events[idx+1]
            if bad=='hold':
                events.pop(next(i for i,e in enumerate(events) if e[1]=='hold-old'))
            if bad=='tail':
                events.pop()
            if bad=='extra':
                events.append(events[-1])
            with self.assertRaisesRegex(ValueError,'wire'):
                recycle.check(clone)

    def test_cli(self):
        for v in ('1','2','-1'):
            self.assertEqual(invoke(INPUT,'--wire',v).returncode,2)
        args = flags(2,9)
        for key in ('--trace','--inspect','--tap','--audit-output'):
            args[args.index(key)+1] = '0'
        run = self.run_case(*args,'--wire','1')
        self.assertNotIn('wire',run)
        self.assertEqual(run,self.run_case(*args))
