"""Recover the expected origin of an operand at the first bad mesh edge."""
from collections import OrderedDict
from .edges import require
from .residency import check, handoff, slots


class WrongRead(ValueError):
    """Observed input differs before the panel reaches the mesh."""
    def __init__(self,source):
        self.source = source
        super().__init__(f"wrong accepted panel {source['panel']} at clock {source['accepted']}, "
                         f"lane {source['lane']}")


def locate(run, jobs, path=None, *, operands=None):
    """Audit reads and return the first register error with its expected sources.

    A source is a logical dependency. An equal byte elsewhere in the trace
    does not establish which wire or cache line actually caused an error.
    """
    report = check(run,jobs,path)
    first = next(iter(report['mismatches']),None)
    frames = iter(run['inspection'])
    d = run['size']
    lines = OrderedDict()
    pending = {}
    held = None
    generation = 0
    current = None
    answer = None
    accepted = 0
    scripts = 'read_waits' in run
    delays = {'read':[],'write':[]}
    blocked = 0
    for e in run['trace']:
        clock = e['cycle']
        require(e.get('generation',generation)==generation,'wrong transaction')
        if e['phase']=='reset':
            require(clock==run['reset_at'] and not e['valid'] and not e['ready'],'bad reset')
            generation += 1
            lines.clear()
            pending.clear()
            held = current = None
            continue
        require(clock!=run['reset_at'],'missing reset')
        if handoff(run,e):
            require(e['valid'] and e['panel']=='K' and not pending and held is None,
                    'invalid retained handoff')
            generation += 1
            lines.clear()
            current = None
            continue
        # A store can carry a second, independently held input offer.
        concurrent = 'input' in e
        if concurrent:
            beat = e['input']
            keys = {'panel','target','offset','ready','data'}
            if run.get('write_priority'):
                keys.add('contended')
            require(set(beat)==keys and type(beat['ready']) is bool,'invalid input fields')
            require(generation==2 and run.get('retry_ports')==2 and e['phase']=='store'
                    and e['panel']=='C' and e['valid'] and beat['panel'] in ('A','B'),
                    'unexpected concurrent read')
            eligible = run['read_ready'][clock%len(run['read_ready'])]=='1'
            busy = run.get('write_priority',False) and e['ready']
            require(beat.get('contended',False)==(eligible and busy)
                    and beat['ready']==(eligible and not busy and clock!=run.get('denied_read_at')),
                    'invalid concurrent grant')
            e = dict(e,early=True,**{k:beat[k] for k in ('panel','target','offset','ready','data')})
        a,b = jobs[min(generation,len(jobs)-1)]
        tile = e['tile']
        panel = e['panel']
        read = panel in ('A','B')
        require(e['valid']==(panel!='-') and (e['valid'] or not e['ready']),'invalid handshake')
        if scripts and e['valid']:
            if e['ready']:
                delays['read' if read else 'write'].append(blocked)
                blocked = 0
            else:
                blocked += 1
        if held is not None:
            require(read,'read withdrawn')
        if read:
            early = e['early']
            target = e['target']
            require(target==tile+int(early) and tile>=0 and
                    (concurrent or e['phase'] in ('mac','stall','drain') if early else e['phase']=='load'),
                    'wrong read destination')
            offer = panel,target,e['offset'],early,e['data']
            if held is None:
                begin = clock
                held = offer
            require(held==offer,'read changed during backpressure')
            if e['ready']:
                held = None
                raw = bytes.fromhex(e['data'])
                require(0<len(raw)<=run['bandwidth'] and raw.hex()==e['data'],'bad payload')
                key = target,panel
                buf = pending.setdefault(key,[])
                require(e['offset']==len(buf),'missing or repeated byte')
                accepted += len(raw)
                for lane,value in enumerate(raw):
                    buf.append(dict(offer=begin,accepted=clock,early=early,lane=lane,
                                    fill_tile=target,byte=value if value<128 else value-256))
        if e['phase'] not in ('mac','stall'):
            continue
        frame = next(frames)
        i,j = frame['origin']
        tags = [('A',i),('B',j)]
        h,w,k = min(d,len(a)-i),min(d,len(b[0])-j),len(b)
        if tile!=current:
            current = tile
            for tag,hit in zip(tags,frame['hits']):
                side = tag[0]
                data = pending.pop((tile,side),[])
                if hit:
                    require(not data and tag in lines,'unexpected read on hit')
                    lines.move_to_end(tag)
                    continue
                expected = ([x for row in a[i:i+h] for x in row] if side=='A' else
                            [x for row in b for x in row[j:j+w]])
                require(len(data)==len(expected),'incomplete accepted panel')
                width = run['bandwidth']
                require(all(v['lane']==idx%width for idx,v in enumerate(data)),'bad beat width')
                for offset,(item,want) in enumerate(zip(data,expected)):
                    if item['byte']!=want:
                        coord = ([i+offset//k,offset%k] if side=='A' else
                                 [offset//w,j+offset%w])
                        raise WrongRead(dict(item,generation=generation,panel=side,
                                             coord=coord,offset=offset,expected=want))
                lines[tag] = data
            while len(lines)>slots(run,generation):
                lines.popitem(last=False)
        if operands is not None:
            # Keep the two packed panels once per tile for interactive lookup.
            operands.setdefault((generation,tile), (lines[tags[0]],lines[tags[1]]))
        if first and first['cycle']==clock:
            r,c = first['row'],first['col']
            q = e['step']-int(e['phase']=='stall')-r-c
            sources = {}
            if 0<=q<k and r<h and c<w:
                for tag,offset,coord,idx in zip(tags,(r*k+q,q*w+c),([i+r,q],[q,j+c]),(1,3)):
                    item = lines[tag][offset]
                    require(item['byte']==first['expected'][idx],'operand mapping error')
                    sources[tag[0]] = dict(item,coord=coord,offset=offset,
                                            hit=item['fill_tile']!=tile,observed=first['observed'][idx])
            answer = dict(first,generation=generation,origin=[i,j],sources=sources)
    require(not pending and held is None and accepted==run['stats']['read_bytes'],'incomplete input trace')
    if scripts:
        require(not blocked and delays['read']==run['read_waits']
                and delays['write']==run['write_waits'],'wait script mismatch')
    return answer
