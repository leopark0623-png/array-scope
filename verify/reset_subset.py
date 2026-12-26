"""Find the shortest subset preserving a reader policy regression."""
from dataclasses import dataclass
from itertools import combinations

from verify.split_k import schedule


@dataclass(frozen=True)
class Trial:
    first: int
    retry: int
    ready: str
    resets: tuple
    ids: int
    policy: str

    def validate(self):
        if any(type(t) is not int or not 1 <= t <= 256 for t in (self.first, self.retry)):
            raise ValueError("expected latencies in 1..256")
        if (not isinstance(self.ready, str) or len(self.ready) > 32
                or '1' not in self.ready or set(self.ready) - set('01')):
            raise ValueError("expected a live binary readiness period of length 1..32")
        if type(self.ids) is not int or self.ids not in (2, 3, 4):
            raise ValueError("expected 2..4 reader IDs")
        if self.policy not in ('head', 'spare', 'cooldown'):
            raise ValueError("select head, spare or cooldown")
        if not isinstance(self.resets, tuple) or not 1 <= len(self.resets) <= 8:
            raise ValueError("expected 1..8 reset edges")
        schedule(self.resets)


def clocks(run):
    # Convert the zero-based final handshake edge to elapsed clocks.
    return [run['publish'], run['delivered'][-1] + 1, run['joint']]


def signature(pair):
    def order(x, y):
        return (x > y) - (x < y)

    eager, guarded = pair
    # Preserve each cross-policy ranking, then which output finishes
    # last in each run and whether late physical returns extend its drain.
    ranks = [order(y, x) for x, y in zip(eager, guarded, strict=True)]
    for matrix, delivery, joint in pair:
        ranks.extend([order(delivery, matrix), order(joint, max(matrix, delivery))])
    return ranks


def deletions(edges):
    for i in range(len(edges)):
        yield edges[:i] + edges[i+1:]


def reduce_trial(trial, replay):
    """Replay every subset once. Any simulator or reference error aborts the search."""
    trial.validate()
    edges = trial.resets
    def evaluate(kept):
        case = (trial.first, trial.retry, trial.ready, kept)
        if trial.policy == 'cooldown':
            pair = replay(case, trial.ids, policies=('eager', 'cooldown'))
        else:
            # Preserve the original three-policy replay and callback interface.
            runs = replay(case, trial.ids)
            pair = [runs[0], runs[1 if trial.policy == 'head' else 2]]
        return dict(clocks=[clocks(r) for r in pair],
                    issues=[r['useful'] for r in pair],
                    deliveries=[r['delivered'] for r in pair])

    seed = evaluate(edges)
    target = signature(seed['clocks'])
    if target[2] != 1:
        raise ValueError("selected policy must finish later than eager")

    rows = []
    matches = set()
    shortest = None
    for size in range(len(edges) + 1):
        for kept in combinations(edges, size):
            timing = seed if kept == edges else evaluate(kept)
            if signature(timing['clocks']) == target:
                matches.add(kept)
                if shortest is None:
                    shortest = kept
            rows.append(dict(edges=list(kept), match=kept in matches, **timing))

    # Contrast the exact result with repeated earliest-successful deletion.
    greedy = edges
    while True:
        child = next((s for s in deletions(greedy) if s in matches), None)
        if child is None:
            break
        greedy = child
    return dict(signature=target, shortest=list(shortest), greedy=list(greedy),
                matches=len(matches), rows=rows)
