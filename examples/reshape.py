"""Reproduce a width-dependent spill conflict and check recovery budgets."""
from pathlib import Path
from typing import NamedTuple
import json
import os
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verify.split_k import BINARY, compare, expected, run
from verify.publication import publication
from verify.recovery_history import history
from verify.restart_bound import phase_bound, restart_bound
from verify.return_lane import audit


class Recovery(NamedTuple):
    observed: int
    phase: int
    coarse: int


def checked_bounds(args, opts, binary=BINARY, *, observe=False):
    job = run(*args,**opts,binary=binary,observe=observe)
    compare(job,expected(*args,**opts))
    history(job)
    edges = opts['reset']
    _,ready,rest,depths = opts['replace']
    jobs = [args[:2],*rest]
    generation,t = publication(job,jobs,edges,ready)
    if opts.get('lane'):
        audit(job,opts['queue'],opts['posted'],opts['lane'])
    a,b = jobs[generation]
    shape = len(a),len(b),len(b[0]),[args[2],*depths][generation]
    descriptor = opts.get('descriptor',False)
    if descriptor:
        from verify.descriptor import audit_setup
        audit_setup(job,args,opts)
    budget = restart_bound(shape,args[4],opts['posted'],ready,opts.get('queue'),
                           descriptor=descriptor,tags=opts.get('tags'),forecast=opts.get('forecast'),
                           setup_port=opts.get('setup_port'), feedback=opts.get('feedback'),fetch=opts.get('fetch'))
    span = t-(edges[generation-1] if generation else -1)
    start = t-span+1
    phase = phase_bound(shape,args[4],opts['posted'],ready,scratch=args[3],descriptor=descriptor,
                        tags=opts.get('tags'),forecast=opts.get('forecast'),
                        setup_port=opts.get('setup_port'), feedback=opts.get('feedback'),fetch=opts.get('fetch'),overlap=opts['replace'][0]=='overlap',
                        refill=opts.get('refill'),queue=opts.get('queue'),lane=opts.get('lane'),
                        events=job['events'][:start],returns=[r for r in job['returns'] if r[0]<start])
    result = Recovery(span, phase, sum(budget.values()))
    if not span <= phase <= result.coarse:
        raise ValueError((result,budget,shape,edges))
    return job,result


def checked(args, opts, binary=BINARY):
    job,result = checked_bounds(args, opts, binary)
    return job,result.observed,result.coarse


def witness(n, policy='overlap'):
    old = ([[2,3]],[[5,6][:n],[7,8][:n]])
    new = ([[4,-1]],[[3,8][:3-n],[2,4][:3-n]])
    return (*old,1,20,('1','1','1')), dict(
        reset=(6,),posted=('address',2,(18,1),'1'),replace=(policy,'1',[new],[1]))


def mutation():
    # In a temporary copy, make stores compare (position,width) for equality.
    captures = {}
    with TemporaryDirectory() as tmp:
        src = Path(tmp)/'src'
        shutil.copytree(ROOT/'src',src)
        header = src/'posted.hpp'
        s = header.read_text()
        for old,new in [
            ('int hazard(char op, int pos, int local)', 'int hazard(char op, int pos, int local, int lanes)'),
            ('hazard(op,pos,clk.cycle)', 'hazard(op,pos,clk.cycle,lanes)'),
            ('if (e.pos==pos) return 2;', "if (e.pos==pos && (op=='R' || e.lanes==lanes)) return 2;")]:
            if s.count(old)!=1:
                raise ValueError('review mutation site')
            s = s.replace(old,new)
        header.write_text(s)
        exe = Path(tmp)/'wrong'
        subprocess.run([*shlex.split(os.environ.get('CXX','c++')),'-std=c++17',
                        '-DARRAYSCOPE_RESIDUE22',src/'split_k.cpp','-o',exe],check=True)
        for n in (2,1):
            args,opts = witness(n)
            good,span,limit = checked(args,opts)
            bad = run(*args,**opts,binary=exe)
            captures[n] = [{k:j[k] for k in ('events','returns','commit','c')} for j in (good,bad)]
            if good['c']!=[10,28][:3-n] or bad['c']!=[8,28][:3-n]:
                raise ValueError('changed numeric witness')
            try:
                history(bad)
            except ValueError as error:
                if str(error)!=f'clock {13-n} address 0 still owned by store 0':
                    raise
                print(error, 'correct',good['c'],'mutant',bad['c'],'recovery',span,'bound',limit)
            else:
                raise ValueError('missed overlapping write')
            # Waiting for every response masks the bug.
            args,opts = witness(n,'drain')
            checked(args,opts,exe)
    return json.dumps(captures,separators=(',',':'))


if __name__=='__main__':
    page = ROOT/'reshape.html'
    start = '<script id="captures" type="application/json">'
    before,old = page.read_text(encoding='utf-8').split(start)
    payload,after = old.split('</script>',1)
    fresh = mutation()
    if sys.argv[1:]==['--refresh']:
        page.write_text(before+start+fresh+'</script>'+after,encoding='utf-8')
    elif payload!=fresh:
        raise ValueError('replay differs from C++ traces')
