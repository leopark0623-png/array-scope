"""Check the early exit against all skipped candidates and the live stream."""
from functools import lru_cache
import subprocess
import unittest

import batch_pair
from arm_history import cost
from bounded_search import PAGE
from retry import CONTEXT, MODES, drive, encode, experiment, fixture, sources
from test_batch_pair import fixed, model
from test_bounded_search import checker

# Reduced descriptors remain executable without regenerating the screen.
EDGE = '785345 532 3 2 2 1 10100000111 101001000 00010000000000000000001000 1 2 1 1 1 3 1 536 386 536'
STOP = '1 532 5 1 4 2 001000 001101010101101001 00000000010000000000000000 1 2 1 1 1 2 1 537 478 -1'


def validate(pairs,pause,releases,runs):
    base = batch_pair.capture(pairs,pause,-1,3,matrix=True,drain=True)
    check = checker(pairs,base,pause)
    one,full,pruned = runs
    check((1,0,2),one)
    check((5,0,2),full)
    right = {k[2:7]:b for k,(_,b) in pairs.items()}

    @lru_cache(None)
    def suffix(key,t):
        return model(right[key],t+pause+1,lambda i,x:fixed(x),allow_retired=True,drain=True)

    hint = -1
    for k in pairs:
        left,normal = base[k]
        for rows,logs,info in runs:
            a,b = rows[k]
            h,start,limit,ready,t,arm,used,probes,victim = info[k][12:21]
            if (h,start,arm,probes,victim)!=(hint,releases[k]+17,left[9]+2,1,-1):
                raise AssertionError(('history',k))
            work = cost(logs[k])
            if limit!=min(512,max(0,h-start-1)) or work>limit:
                raise AssertionError(('budget',k))
            if (t,ready)!=(-1,-1) and not (ready==start+work+1<=h<=t<fixed(h)):
                raise AssertionError(('ready',k))
            take = arm<=t<left[2]
            if used!=int(take) or a!=(*left[:2],t if take else left[2],*left[3:]):
                raise AssertionError(('launch',k))
            if b!=suffix(k[2:7],a[2]) or b[2]>normal[2] or b[3]>normal[3]:
                raise AssertionError(('successor',k))
        cut = pruned[1][k]
        ref = full[1][k]
        if cut!=ref[:len(cut)] or pruned[0][k][1][:4]!=full[0][k][1][:4]:
            raise AssertionError(('prefix or retirement',k))
        stop = len(ref)
        for i,(t,_,_,status) in enumerate(ref):
            if status!=0:
                break
            trial = suffix(k[2:7],t)
            original = suffix(k[2:7],fixed(hint))
            if original[0]-trial[0]!=8:
                continue
            stop = i+1
            # Exhaust every later edge, including those the full policy
            # would never reach after a successful retry.
            for late in range(t+1,fixed(hint)):
                alt = suffix(k[2:7],late)
                if alt[:4] not in (trial[:4],original[:4]):
                    raise AssertionError(('third outcome',k,t,late))
            break
        if len(cut)!=stop or pruned[2][k][16]!=(cut[-1][0] if cut and cut[-1][3]==1 else -1):
            raise AssertionError(('stop',k,cut,ref))
        hint = left[9]+2


class Retry(unittest.TestCase):
    def test_screen(self):
        report = experiment(validate)
        stats = report['stats']
        self.assertEqual(stats['retries'],1134)
        self.assertEqual(stats['wins'],[(785345,16),(956042,16)])
        self.assertEqual(stats['changed']+stats['slower'],0)
        self.assertIn('>'+encode(report)+'</script>',PAGE.read_text())

    def test_boundary(self):
        key,pair,pause,_,_ = fixture(EDGE)
        releases = {(*key,i):t for i,t in enumerate((0,147,148,532,999999))}
        pairs = dict.fromkeys(releases,pair)
        runs = [drive(pairs,pause,releases,*m) for m in MODES]
        validate(pairs,pause,releases,runs)
        info = runs[2][2]
        self.assertEqual(info[(*key,1)][15:19],(532,536,532,1))
        self.assertEqual(info[(*key,2)][15:19],(-1,-1,532,0))

    def test_pruning(self):
        key,pair,pause,_,_ = fixture(STOP)
        pairs = {(*key,i):pair for i in range(8)}
        releases = {k:k[-1] for k in pairs}
        runs = [drive(pairs,pause,releases,*m) for m in MODES]
        validate(pairs,pause,releases,runs)
        self.assertEqual([len(r[1][(*key,1)]) for r in runs],[1,3,1])
        self.assertEqual([r[0][(*key,1)][0][2] for r in runs],[538,537,538])

    def test_stale(self):
        # The forecast belongs to the previous pair. A different fixed
        # publication slot must prevent even a timely plan from firing.
        for line in (EDGE,STOP):
            key,pair,pause,release,_ = fixture(line)
            pairs = {}
            for i,context in enumerate(CONTEXT.values()):
                pairs[(*key,2*i)] = pair
                pairs[(*context,*key[2:],2*i+1)] = sources()[context],pair[1]
            releases = dict.fromkeys(pairs,release)
            runs = [drive(pairs,pause,releases,*m) for m in MODES]
            validate(pairs,pause,releases,runs)
            for k,meta in runs[1][2].items():
                if k[-1]%2:
                    self.assertGreaterEqual(meta[16],0)
                    self.assertEqual(meta[18],int(k[:2]==key[:2]))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            batch_pair.capture({},0,0,7,prune=True)
        k,(a,b),pause,_,_ = fixture(EDGE)
        for m,reverse in ((2,1),(3,0)):
            wire = f'1\n1 1\n5 {reverse} 2\n{pause} 0 7 {m} 2 1 1 1 1 1 2 1 1 1 3 512 2 16 57 8 1 1000 0 0\n'
            out = subprocess.run([batch_pair.EXE,'--pruned-pair'],text=True,capture_output=True,
                                 input=wire+batch_pair.request(a)+batch_pair.request(b))
            self.assertEqual(out.returncode,1)
            self.assertIn('pruning requires forward tile forecast',out.stderr)
