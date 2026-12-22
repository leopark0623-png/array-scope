"""An independent joint search, boundary images and frozen phase regressions."""
from functools import lru_cache
import subprocess
import unittest

from examples.window_study import (ROOT,execute,family,fixture,predict,records,
                                   shifted,train,worlds)
from test_model import EXE
from verify.launch import initial,choices
from verify.preview import greedy,observe


def joint(jobs,cold):
    """Enumerate actions by simultaneous pin groups, independent of path joins."""
    start = jobs[0].begin
    base = tuple(greedy(j)+3 for j in jobs)

    @lru_cache(None)
    def finish(i,t,state):
        j = jobs[i]
        while state[0]<j.count or state[1]:
            state = choices(j,t,state)[0]
            t += 1
        return t+2

    def search(t,states,word):
        row = t-start-int(cold)
        if row==5:
            cycles = tuple(finish(i,t,state) for i,state in enumerate(states))
            if all(a<=b for a,b in zip(cycles,base)):
                yield sum(cycles),word.bit_count(),word,cycles
            return
        options = [choices(j,t,s) for j,s in zip(jobs,states)]
        if row<0:
            yield from search(t+1,[o[-1] for o in options],word)
            return
        signals = [observe(j,t,s) if len(o)>1 else None
                   for j,s,o in zip(jobs,states,options)]
        pins = sorted(set(signals)-{None})
        for mask in range(1<<len(pins)):
            wait = {pin for i,pin in enumerate(pins) if mask>>i & 1}
            nxt = [o[int(sig in wait)] for sig,o in zip(signals,options)]
            value = sum(1<<(6*row+2+slot*2+int(r)) for r,slot in wait)
            yield from search(t+1,nxt,word|value)

    best = min(search(start,list(map(initial,jobs)),0),default=None)
    return (None,base) if not best or best[0]>=sum(base) else best[2:]


class WindowTests(unittest.TestCase):
    def test_joint(self):
        for i in range(120):
            for cold in (False,True):
                self.assertEqual(train(worlds(i),cold),joint(worlds(i),cold))

    def test_bad_training(self):
        for jobs in ([],worlds(0)*2,[worlds(0)[0],worlds(30)[0]]):
            with self.assertRaises(ValueError):
                train(jobs)

    def test_no_overlap(self):
        self.assertEqual(sum(len(shifted(i)) for i in range(120)),384)
        for i in range(120):
            for j in shifted(i):
                self.assertNotIn(j.flight,{x.flight for x in worlds(i)})

    def test_high_bit_and_reset(self):
        cache = {}
        for i,cut in [(6,0),(103,6)]:
            j = worlds(i)[0]
            for word in (None,0,1,1<<29,(1<<30)-1):
                run = execute(EXE,j,cut,word,cache)
                self.assertEqual(run['log'][0][0],-2 if word is None else -1)
                if word==(1<<30)-1:
                    self.assertEqual(run['holds'],list(range(j.begin,j.begin+6)))
                    self.assertEqual(run['log'][6][0],-2)
        self.assertEqual(train(worlds(6))[0],0x20000300)

    def test_invalid_images(self):
        for flag,k,blob in [('--window',0,b'\x40'+bytes(3)),('--window',0,bytes(5)),
                            ('--window',1,bytes(4)),('--bypass',0,bytes(3)+b'\x01')]:
            proc = subprocess.run([EXE.with_name('preview'),flag],capture_output=True,
                                  input=fixture(worlds(6)[0],0,k,blob),text=True,timeout=10)
            self.assertEqual((proc.returncode,proc.stdout),(2,''))

    def test_phase_loss(self):
        rows = list(family(EXE,records((ROOT/'preview.html').read_text()),11))
        original,changed = rows[1],rows[5]
        self.assertEqual(original[0][8],changed[0][8])
        self.assertEqual(original[1]['cold']['holds'],[3])
        self.assertEqual(changed[1]['cold']['holds'],[3,5])
        self.assertEqual([e[-1][-1]+3 for e in changed[1]['events']],[18,18,27])
        self.assertEqual(changed[1]['events'][2][1],[6,12,14,14])

    def test_zero_is_a_load(self):
        self.assertEqual(train(worlds(14))[0],0)
        j = worlds(14)[0]
        self.assertEqual(predict(j,None)[1],[])
        self.assertEqual(predict(j,0)[1],[j.begin])
