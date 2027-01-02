"""Check every candidate against the full byte reservation calendar."""
from functools import lru_cache
from itertools import product
import subprocess
import unittest

from batch_pair import EXE, capture, request
from drain_sweep import workloads
from tile_forecast import experiment, sync
from shape_sweep import matrix
from test_batch_pair import model, fixed
from test_lookahead import stress
from test_shape_sweep import choose


def validate(pairs,pause,delay,rows):
    left = {k[:2]:a for k,(a,b) in pairs.items()}
    right = {k[2:]:b for k,(a,b) in pairs.items()}

    @lru_cache(None)
    def prefix(key):
        return model(left[key],0,lambda i,t:fixed(t),drain=True)

    @lru_cache(None)
    def replay(key,end):
        return model(right[key],end+pause+1,lambda i,t:fixed(t),allow_retired=True,drain=True)

    for key,(a,b) in rows.items():
        base = prefix(key[:2])
        ref = replay(key[2:],base[2])
        start,_ = choose(base[9]+2,pause,delay,3,*key[2:5])
        for t in range(start,base[2]+1):
            trial = replay(key[2:],t)
            if trial[2]<=ref[2] and trial[3]<=ref[3]:
                break
        if (a,b)!=((*base[:2],t,*base[3:]),trial):
            raise AssertionError((key,pause,delay,a[2],t,b,trial))


def rectangles():
    shapes = list(product(range(1,5),range(1,6),range(1,6)))
    for i,(key,(a,b)) in enumerate(stress(400)):
        # Each shape occurs four times in each position, including
        # both a one-column turn and a clipped sixth tile.
        suffix = (shapes[i%100],shapes[(37*i+i//100)%100])
        yield (*key[:-1],suffix),(a,dict(b,update=matrix(*suffix[0]),replacement=matrix(*suffix[1])))


class Tiles(unittest.TestCase):
    def test_extents(self):
        pairs = dict(rectangles())
        self.assertEqual(len(pairs),400)
        for pause,delay in ((0,0),(1,1),(17,2),(64,8)):
            rows = capture(pairs,pause,delay,7,matrix=True,drain=True)
            validate(pairs,pause,delay,rows)

    def test_contract(self):
        a,b = next(workloads())[1]
        for suffix in ('1 1 1 1 1 1','1 1 1 3 2 6','0 1 1 3 2 3',''):
            data = f'1\n0 0 7 1 1 1 1 1 1 {suffix}\n'+request(a)+request(b)
            res = subprocess.run([EXE,'--drain-pair'],input=data,text=True,capture_output=True)
            self.assertEqual(res.returncode,1)
            self.assertRegex(res.stderr,'suffix mismatch|suffix descriptor')

    def test_choices(self):
        data = experiment(validate)
        sync(data)
        for g,wins,saved,joined in zip(data['groups'],(1204,1052,1560,494),
                                       (13975,11707,18330,9256),(0,0,0,60)):
            self.assertEqual(g['metrics'][3][1:7],[0,wins,0,0,0,saved])
            self.assertEqual(g['aligned'],joined)
        self.assertEqual(sum(g['changed'] for g in data['groups'][:3]),2938)
        gain,risk,debt,merge = [clip['rows'] for clip in data['clips']]
        self.assertEqual([x['end'] for x in gain],[436,386,436,386])
        self.assertEqual([x['end'] for x in risk],[419,460,419,419])
        self.assertEqual([e[3:] for e in debt[3]['trace'] if e[0] in (418,419)],
                         [[0,1,1,0],[1,1,0,1]])
        self.assertEqual([e for e in merge[0]['trace'] if e[0]>=303],
                         [e for e in merge[3]['trace'] if e[0]>=303])
