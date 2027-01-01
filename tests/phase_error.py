"""Select one table for a bounded error in the operand phase estimate."""
from phase_profile import (records, choose, mask, pack, policies, positions,
                           run, summary, verify)


def rotate(key, error):
    gap,phase = key
    return gap,(phase+error)%min(2*gap,64)


def neighborhood(jobs, baseline, exact):
    pool = list(policies())
    table = {}
    profiles = records(jobs,baseline)
    for key in exact:
        # At period two both nonzero errors point to the same actual phase.
        possible = {rotate(key,d) for d in (-1,0,1)}
        group = [profiles[(*pair,s)] for pair in sorted(possible) for s in (0,1)]
        table[key] = positions(choose(group,pool))
    return profiles, table


def stress(jobs, rows, exact):
    base = rows[0]
    profiles,table = neighborhood(jobs,base,exact)
    stats = []
    for error in (-1,0,1):
        # Only the index changes. The actual operand and reader masks stay put.
        plain = rows[3] if not error else run(jobs,{k:exact[rotate(k[:2],error)] for k in jobs})
        shifted = {key:table[rotate(key,error)] for key in table}
        safe = verify(jobs,profiles,shifted,2)
        stats.append(tuple(summary((base,plain,safe))))
    return table,stats


if __name__=='__main__':
    from phase_profile import experiment
    jobs,tables,rows = experiment()
    table,stats = stress(jobs,rows,tables[2])
    print(len(set(table.values())), 'distinct masks,', len(pack(map(mask,table.values()))), 'bytes')
    print('Index error, exact and neighborhood (total, min, max, faster, tied, slower)')
    for error,result in zip((-1,0,1),stats):
        print(error,result)
