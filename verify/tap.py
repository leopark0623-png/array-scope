"""Check boundary tokens independently of the values latched by the mesh."""
from .edges import require


def audit(run, replay):
    """Use a validated replay from pins.replay. Return violations and packed drive rows."""
    rows = run.get('boundary')
    frames = run['inspection']
    require(type(rows) is list and len(rows)==len(frames),'missing or extra tap samples')
    d = replay['case']['size']
    stream = replay['stream']
    summary = dict(lanes=0,valid=0,holds=0,input_errors=0,latch_errors=0,
                   first_input=None,first_latch=None)
    packed = [str(len(replay['frames']))]
    cursor = 0
    for clock,(epoch,control,count,_,_) in enumerate(replay['frames']):
        job = replay['case']['epochs'][epoch]
        tile = stream['tiles'][epoch]
        h,w,k = len(job['a']),len(job['b'][0]),len(job['b'])
        if control=='R':
            packed.append(f'1 0 {h} {w} 0 0 0 0')
            continue
        bus = stream['absolute'][clock]
        row,frame = rows[cursor],frames[cursor]
        cursor += 1
        require(type(row) is dict and set(row)=={'cycle','lanes'} and
                type(row['cycle']) is int and row['cycle']==bus==frame['cycle'] and
                type(row['lanes']) is list and len(row['lanes'])==2*d,'bad tap frame')
        valid = [0,0]
        data = [0,0]
        advance = control=='1'
        summary['holds'] += int(not advance)
        for pos,token in enumerate(row['lanes']):
            side,lane = divmod(pos,d)
            require(type(token) is list and len(token)==2 and all(type(x) is int for x in token)
                    and -1<=token[0]<k and -128<=token[1]<=127
                    and (token[0]>=0 or token[1]==0),'bad tap token')
            summary['lanes'] += 1
            tag,value = token
            if tag>=0:
                summary['valid'] += 1
                valid[side] |= 1<<lane
                data[side] |= (value & 255)<<(8*lane)
            q = count-1-lane
            expected = [-1,0]
            source = None
            if advance and lane<(h,w)[side] and 0<=q<k:
                offset = q*w+lane if side else lane*k+q
                source = tile['panels'][side][offset]
                require(source['accepted']<bus,'panel byte not available before use')
                expected = [q,source['byte']]
            if token!=expected:
                summary['input_errors'] += 1
                if summary['first_input'] is None:
                    summary['first_input'] = dict(cycle=bus,clock=clock,side=('west','north')[side],
                                                  lane=lane,expected=expected,observed=token,source=source)
            # The previous registers stay visible during a hold. No transfer occurs.
            if advance:
                cell = frame['cells'][lane if side else lane*d]
                latched = cell[2*side:2*side+2]
                presented = [int(tag>=0),value]
                if presented!=latched:
                    summary['latch_errors'] += 1
                    if summary['first_latch'] is None:
                        summary['first_latch'] = dict(cycle=bus,clock=clock,side=('west','north')[side],
                                                      lane=lane,presented=presented,latched=latched)
        packed.append(f'0 {int(advance)} {h} {w} {valid[0]:x} {valid[1]:x} {data[0]:x} {data[1]:x}')
    require(cursor==len(rows),'tap length mismatch')
    return summary,'\n'.join(packed)+'\n'
