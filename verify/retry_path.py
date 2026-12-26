"""Attribute timing shifts to successive guard decisions in chronological order."""
from dataclasses import replace

from verify.diagnose import require
from verify.reset_subset import clocks


def snapshot(job, run):
    """Gather final (delivered) attempts, excluding superseded replies."""
    trace = job['coupled']
    replies = {r[3]: t for t, r in enumerate(trace) if r[3] >= 0 and not r[5]}
    issued = run['useful']
    returned = [replies[i] for i in range(len(issued))]
    appended = [t for t, r in enumerate(trace) if r[12] >= 0]
    for a, i, r, d in zip(appended, issued, returned, run['delivered'], strict=True):
        require(a <= i < r < d, 'invalid useful attempt')
    return dict(clocks=clocks(run), append=appended, issue=issued,
                reply=returned, send=run['delivered'])


def differences(before, after):
    return [y - x for x, y in zip(before, after, strict=True)]


def attempt(trace, edge, useful):
    """Follow the request launched in the shorter prefix by physical ID."""
    seq, tag = trace[edge][1:3]
    for r in trace[edge+1:]:
        if r[4] == tag:
            require(r[3] == seq, 'incorrect reply ownership')
            if r[5]:
                return 'stale'
            return 'delivered' if useful[seq] == edge else 'discarded'
    raise ValueError('missing physical reply')


def profile(trial, simulate):
    """Walk just the distinct schedules among all guard cutoffs.

    simulate(trial, cutoff, allow=None) returns a verified C++ job and its retry record.
    None means guard throughout. A finite cutoff is exclusive.
    """
    trial.validate()
    full, target = simulate(trial, None)
    reference = full['coupled']
    job, run = simulate(trial, 0)
    initial = state = snapshot(job, run)
    states = [initial]
    steps = []
    cutoff = 0
    for index in range(target['waits']):
        trace = job['coupled']
        # The full guard and the current prefix agree up to the next
        # suppression. All intervening cutoffs therefore give the same trace.
        t = next((i for i in range(cutoff, min(len(trace), len(reference)))
                  if trace[i] != reference[i]), None)
        require(t is not None, 'missing guard decision')
        seq = trace[t][1]
        require(seq >= 0 and reference[t][1] == -1, 'unexpected first difference')
        fate = attempt(trace, t, state['issue'])
        cutoff = t + 1
        job, run = simulate(trial, cutoff)
        require(run['waits'] == index + 1 and job['coupled'][:cutoff] == reference[:cutoff],
                'guard prefix mismatch')
        updated = snapshot(job, run)
        delta = differences(state['clocks'], updated['clocks'])
        # Repeat the same decision with a guarded suffix. The first
        # divergence must still be at t, with the identical physical issue.
        released, alternate = simulate(trial, None, t)
        require(released['coupled'][:cutoff] == trace[:cutoff], 'override prefix mismatch')
        guarded_delta = differences(clocks(alternate), clocks(target))
        steps.append(dict(edge=t, record=seq, fate=fate, delta=delta, guarded=guarded_delta))
        states.append(updated)
        state = updated
    require(job['coupled'] == reference and state == snapshot(full, target),
            'guard path did not reach endpoint')
    total = [sum(s['delta'][i] for s in steps) for i in range(3)]
    require(total == differences(initial['clocks'], state['clocks']), 'unbalanced timing')
    return dict(edges=list(trial.resets), states=states, steps=steps, total=total)


def pattern(path):
    """Ignore absolute dates and sizes. Retain direction at each visible stage."""
    result = []
    for i, step in enumerate(path['steps']):
        if not any(step['delta'] + step['guarded']):
            continue
        a, b = path['states'][i:i+2]
        signs = [(v > 0) - (v < 0) for v in step['guarded']]
        for key in ('append', 'issue', 'reply', 'send', 'clocks'):
            signs.extend((v > 0) - (v < 0) for v in differences(a[key], b[key]))
        result.append((step['record'], step['fate'], signs))
    return result


def refine(trial, rows, simulate):
    """Filter the already ranked subsets without assuming monotone effects."""
    matches = [r for r in rows if r['match']]
    require(matches and matches[-1]['edges'] == list(trial.resets), 'missing seed')
    paths = []
    for row in matches:
        case = replace(trial, resets=tuple(row['edges']))
        path = profile(case, simulate)
        ends = [path['states'][0], path['states'][-1]]
        for field, key in [('clocks', 'clocks'), ('issues', 'issue'), ('deliveries', 'send')]:
            require([s[key] for s in ends] == row[field], 'endpoint mismatch')
        paths.append(path)
    target = pattern(paths[-1])
    for path in paths:
        path['same'] = pattern(path) == target
    return dict(shortest=next(p['edges'] for p in paths if p['same']), paths=paths)
