"""Check a live stopping rule without selecting a different matrix."""
from itertools import combinations, product
import json
import subprocess
import unittest

from corner_plan import Profile
from examples.fixed_launch import bounds, grid, optimize, plan, profile, replay, sample
from examples.input_watch import EXE, encode, SMALL, DIFFERENT, matmul
from examples.plan_check import observe
from examples.latency_pair import options


def run(mask,ready='1000',*extra):
    args = ('--resume 1 --trace 1 --order snake --banks 2 --bandwidth 2 --copy-width 2 '
            '--size 2 --response elastic --reset-at 0 --return-path tagged --latency 1 '
            '--check-inputs 3 --replace 1 --decision-delay 1').split()
    return subprocess.run([EXE,*args,'--start-mask',str(mask),'--response-ready',ready,*extra],
                          input=encode(*SMALL)+encode(*DIFFERENT),text=True,
                          capture_output=True,timeout=10)


def trees(depth=0,node=0):
    # Each tree maps every history to a stopping depth.
    yield 0, [depth]*(1<<(3-depth))
    if depth<3:
        for a,x in trees(depth+1,2*node+1):
            for b,y in trees(depth+1,2*node+2):
                yield a+b+(1<<node),x+y


class FixedLaunchTest(unittest.TestCase):
    def test_live(self):
        valid = dict(trees())
        self.assertEqual(len(valid),26)
        for mask in range(128):
            if mask not in valid:
                result = run(mask)
                self.assertEqual((result.returncode,result.stdout),(2,''))
                with self.assertRaises(ValueError):
                    sample(mask,profile(0,0),'00')
                continue
            for index,depth in enumerate(valid[mask]):
                bits = format(index,'03b')
                result = run(mask,'1'+bits)
                self.assertEqual(result.returncode,0,result.stderr)
                out = json.loads(result.stdout)
                self.assertEqual(out['start_mask'],mask)
                self.assertNotIn('launch_choice',out)
                self.assertEqual(out['c'],matmul(*DIFFERENT))
                seen = ''.join(str(int(e['sample_ready'])) for e in out['trace'] if 'sample_ready' in e)
                self.assertEqual(seen,bits[:depth])

    def test_invalid(self):
        for m in (-1,128,'','1.5','xx'):
            self.assertEqual(run(m).returncode,2)
        for args in [('--valid-only','1'),('--sample-ready','0'),('--launch-dag','01'),
                     ('--launch-tree','C'),('--start-mask','1'),('--lookup-gaps','9,0')]:
            result = run(5,'1100',*args)
            self.assertEqual((result.returncode,result.stdout),(2,''))
        for b in (-1,True,3):
            with self.assertRaises(ValueError):
                optimize(b)

    def test_lookup_limits(self):
        for gaps in [(0,8),(8,0),(8,8)]:
            seen = []
            p = profile(1,3)
            observe(2,3,p,'column',gap=gaps,start_mask=127,samples=3,recorded=seen,
                    latency_step=(1,2),latency_step2=(5,1))
            self.assertEqual(seen,[p.response[t%5] for t in (1,2+gaps[0],3+sum(gaps))])

    def test_all_policies(self):
        # Exhaust all 26 prefix trees using explicit sample times.
        for b in range(3):
            fixed,best = optimize(b)
            choices = []
            for mask,depths in trees():
                for delay in (1,2,3):
                    times = []
                    for i,a,c in product(range(5),range(2),range(2)):
                        ticks = [0,1,2+a,3+a+c]
                        history = ''.join('10001'[(t+i)%5] for t in ticks[1:])
                        n = ticks[depths[int(history,2)]]+delay-1
                        times.extend(bounds(j,i,n)[b][0] for j in range(4))
                    choices.append((max(times),mask,delay))
            self.assertEqual(min(choices),best)
            self.assertEqual((min(fixed),best[0]),[(268,268),(278,278),(292,290)][b])
        self.assertEqual(best,(290,5,2))
        self.assertEqual([(m,d) for cost,m,d in choices if cost==290],[(5,2),(69,1),(69,2)])

    def test_clock_union(self):
        p = Profile('101',(1,3))
        # Compare the entire set of finish pairs, including simultaneous
        # rotations between grants and changes after either job has finished.
        def both(*cuts):
            return tuple(plan(p,n,cuts)[0] for n in (0,3))
        base = both()
        singles = {both((t,1)) for t in range(max(base)+1)}
        last = max(max(pair) for pair in singles)
        pairs = {both((a,1),(b,1)) for a,b in combinations(range(last+1),2)}
        self.assertEqual({v for v,_ in grid(p,(0,3))},pairs|singles|{base})

    def test_same_job_as_dag(self):
        for i,g in product(range(5),('00','01','10','11')):
            p = profile(3,i)
            bits,elapsed = sample(5,p,g)
            end,cuts = bounds(3,i,elapsed+1)[2]
            r = replay(3,i,g,5,2,cuts)
            log = []
            cost = observe(2,3,p,'column',gap=tuple(map(int,g)),samples=len(bits),
                           program='001001001011',rom='dag',decision_delay=2,packet_log=log,
                           **options(cuts))
            self.assertEqual((cost[0],log),(end,r['log']))

    def test_optimal_rules_share_a_loss(self):
        for mask,delay in [(5,2),(69,1),(69,2)]:
            for j,i,cuts,a,b in [(3,2,((27,2),(73,1)),206,280),
                                 (2,0,((44,3),(144,1)),292,218)]:
                for g in ('00','01','10','11'):
                    left = replay(j,i,g,0,1,cuts)
                    right = replay(j,i,g,mask,delay,cuts)
                    self.assertEqual((left['end'],right['end']),(a,b))
                    self.assertEqual(right['bits'],'0')
                    self.assertEqual(right['log'][0][0],15)
