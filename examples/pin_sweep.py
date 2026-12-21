"""One rotating denial per starting phase, plus all clean controls."""
from itertools import product
from collections import Counter

from arbitration import MASKS
from pressure import transfers
from pin_study import record, JOBS, ROOT, pins, edges
from verify import replay


def sweep(binary):
    counts = Counter()
    targets = Counter()
    for pattern in MASKS:
        for key in product(range(len(pattern)),range(2),range(5)):
            clean = record(binary,pattern,key)
            reads = [(identity,e['cycle']) for identity,e in transfers(clean).items() if identity[0]==2]
            edges.require(len(reads)==17,'retry reads changed')
            identity,tick = reads[counts['clean']%17]
            targets[identity] += 1
            other = record(binary,pattern,key,tick)
            edges.require(transfers(other)[identity]['cycle']>tick,'denial missed')
            for kind,run in [('clean',clean),('denied',other)]:
                result,packed,csv = pins.replay(run,JOBS)
                case = replay.decode(run['size'],packed)
                edges.require(replay.drive(run['size'],packed)==csv and
                              edges.compare(case,csv)['first'] is None,'packed replay failed')
                edges.require(result['first'] is None,'unexpected divergence')
                tap = result['tap']
                edges.require(not tap['input_errors'] and not tap['latch_errors'],'unexpected tap mismatch')
                for name in ('lanes','valid','holds'):
                    counts[name] += tap[name]
                counts[kind] += 1
                counts['stream_clocks'] += len(run['trace'])
                counts['mesh_clocks'] += len(run['inspection'])
                counts['samples'] += len(run['inspection'])*run['size']**2
                counts['clears'] += len(result['case']['epochs'])
                counts['replay_clocks'] += len(result['frames'])
    edges.require(len(targets)==17 and min(targets.values())==51 and max(targets.values())==52,
                  'unbalanced target coverage')
    return dict(counts)


if __name__=='__main__':
    print(sweep(ROOT/'build/arrayscope'))
