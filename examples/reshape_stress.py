"""Seeded, mixed-shape schedules. Each run checks a fresh C++ process."""
from argparse import ArgumentParser
from pathlib import Path
from random import Random
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from examples.reshape import BINARY, checked_bounds


def stress(binary, seed, descriptor=False, fetch=None, tags=None, defer=False, forecast=None, feedback=None, all_turns=False, reuse=False, logical=False, wide=False, handoff=False, receiver=False, payload=False):
    stale_fetch = conflicts = 0
    loaded = aborted = activated = 0
    rng = Random(seed)
    count = clocks = switches = old = staged = collisions = 0
    longest = (0,0,0)
    tight = phase_sum = coarse_sum = 0

    def workload():
        m,n,d = rng.randint(1,5),rng.randint(1,6),rng.randint(1,8)
        k = rng.randint(d,4*d)
        def matrix(rows,cols):
            return [[rng.randint(-128,127) for _ in range(cols)] for _ in range(rows)]
        return (matrix(m,k),matrix(k,n)),d

    if payload:
        receiver = True
    if receiver:
        if not descriptor or not tags:
            raise ValueError('receiver replay requires tagged descriptors')
        from verify.receiver import check, replay, vectors
        handoff = True
    if handoff:
        if reuse or wide:
            raise ValueError('handoff checks use guarded jobs')
        from verify.diagnose import diagnose
        from verify.handoff import make_plan
        policies = ('guarded',)
    elif reuse or wide:
        from verify.clean_pair import POLICIES, explain
        policies = POLICIES if reuse else ()
        if wide:
            policies += ('wide','guarded')
    else:
        policies = ('address','global','forward','retain')
    for case in range(256):
        jobs,depths = zip(*(workload() for _ in range(5)))
        masks = tuple('0'*rng.randrange(4)+'1'+'0'*rng.randrange(3) for _ in range(5))
        delays = tuple(rng.randint(1,64) for _ in range(9))
        if logical:
            from verify.posted import LogicalDelays
            spill_delays = LogicalDelays(delays)
        else:
            spill_delays = delays
        q,s = rng.randint(1,6),rng.randint(1,6)
        queued = case%4!=0
        refill = rng.choice(('dual','shared') if queued else ('ping',None,'a-first','dual'))
        queue = (q,delays,masks[3]) if queued else None
        lane = ('rr-all' if all_turns else rng.choice(('rr','spill','panel',None))) if queued else None
        panels = max(d*(len(a)+len(b[0]))*(2 if refill=='ping' and len(b)>d else 1)
                     for (a,b),d in zip(jobs,depths))
        budget = panels+8*(s+(q if queued else 0))+rng.randrange(8)
        args = (*jobs[0],depths[0],budget,masks[:3])
        t = rng.randint(0,55)
        u = t+rng.randint(2,160)
        edges = (t,t+1,u,u+rng.randint(1,100))
        for policy in policies:
            for mode in ('drain','overlap'):
                opts = dict(descriptor=descriptor,fetch=fetch,tags=tags,defer=defer,forecast=forecast,feedback=feedback,
                            reset=edges,posted=(policy,s,spill_delays,masks[3]),lane=lane,
                            queue=queue,refill=refill,replace=(mode,masks[4],jobs[1:],depths[1:]))
                try:
                    if handoff:
                        plan = make_plan(args,opts)
                        j,result = checked_bounds(args,opts,binary,observe='data' if payload else True)
                        if diagnose(j,s,'both',plan,require_shadow=bool(tags),require_data=payload)['candidates']!=['healthy']:
                            raise ValueError('unexpected handoff diagnosis')
                        if receiver:
                            pins = list(vectors(j))
                            check(pins,replay(pins))
                    else:
                        j,result = checked_bounds(args,opts,binary)
                    if reuse or wide:
                        explain(j,policy,s)
                except Exception:
                    print('seed, case, arguments, options',seed,case,args,opts)
                    raise
                if tags:
                    stale_fetch += j['stale_fetch']
                    conflicts += sum(j['events'][r[0]][0]=='G' and
                                     j['events'][r[0]][5]>=0 for r in j['returns'])
                if fetch:
                    stale_fetch += j['stale_fetch']
                    conflicts += sum(j['events'][r[0]][0] in ('U','O') and
                                     j['events'][r[0]][5]>0 for r in j['returns'])
                loaded += j.get('descriptor_bytes',0)
                aborted += j.get('aborted_bytes',0)
                activated += j.get('activations',0)
                count += 1
                switches += j['resets']
                clocks += j['cycles']
                old += j['stale']
                staged += j['discarded_bytes']
                collisions += j.get('contests',0)
                longest = max(longest,result)
                tight += result.observed == result.phase
                phase_sum += result.phase
                coarse_sum += result.coarse
    if fetch or tags:
        print(stale_fetch,'discarded responses',conflicts,'spill wins against valid descriptors')
    if descriptor:
        print(loaded,'descriptor bytes',aborted,'aborted bytes',activated,'activations')
    print(count,'runs',clocks,'clocks',switches,'switches',old,'stale returns',
          staged,'discarded bytes',collisions,'contests, longest',longest)
    print('exact',tight,'sum of phase bounds',phase_sum,'sum of coarse bounds',coarse_sum)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--binary',type=Path,default=BINARY)
    parser.add_argument('--seed',type=int,default=109)
    parser.add_argument("--descriptor",action="store_true")
    parser.add_argument('--forecast')
    parser.add_argument('--feedback',type=int)
    parser.add_argument('--defer',action='store_true')
    parser.add_argument('--tags',type=int,nargs=3,metavar=('COUNT','FIRST','SECOND'))
    parser.add_argument('--fetch',type=int,choices=range(1,65))
    parser.add_argument('--all-turns',action='store_true',help='use rr-all in every queued case')
    parser.add_argument('--reuse',action='store_true',help='compare all three retention rules and audit writer identity')
    parser.add_argument('--logical',action='store_true',help='advance spill phase on a local hit and rewind at reset')
    parser.add_argument('--wide',action='store_true',help='exercise both width-aware rules')
    parser.add_argument('--handoff',action='store_true',help='audit guarded arithmetic and publication')
    parser.add_argument('--receiver',action='store_true',help='also replay each tagged receiver clock')
    parser.add_argument('--payload',action='store_true',help='also check shadow and active fields')
    stress(**vars(parser.parse_args()))
