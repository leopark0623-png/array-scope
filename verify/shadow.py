"""Replay setup from an independent plan and check the tagged shadow gate."""
from verify.descriptor import audit_setup
from verify.posted import JobDelays, LogicalDelays
from verify.setup_port import validate_port
from verify.tagged import validate, validate_policy


def setup_plan(args, opts):
    _,_,latency,ack = opts['posted']
    if isinstance(latency,JobDelays):
        index,values = 'jobs',[list(pair) for pair in latency.rows]
    elif isinstance(latency,LogicalDelays):
        index,values = 'logical',list(latency.values)
    else:
        index,values = 'serial',list(latency)
    tags,port = opts.get('tags'),opts.get('setup_port')
    extra = {'dedicated':True} if opts.get('dedicated') else {}
    if opts.get('reply_burst') is not None:
        extra['reply_burst'] = opts['reply_burst']
    return dict(**extra,read=args[4][0] if len(args)>4 else '1', ack=ack, index=index, delays=values,
                tags=list(tags) if tags is not None else None, fetch=opts.get('fetch'),
                defer=opts.get('defer',False), forecast=opts.get('forecast'),
                feedback=opts.get('feedback'), setup_port=list(port) if port is not None else None)


def decode(cfg, replace):
    if not isinstance(cfg,dict) or set(cfg)-{'dedicated','reply_burst'}!={
            'read','ack','index','delays','tags','fetch','defer','forecast','feedback','setup_port'}:
        raise ValueError('incomplete descriptor plan')
    for mask in (cfg['read'],cfg['ack']):
        if not isinstance(mask,str) or len(mask)>32 or '1' not in mask or set(mask)-set('01'):
            raise ValueError('invalid descriptor mask')
    index,values = cfg['index'],cfg['delays']
    if not isinstance(values,list) or index not in ('jobs','serial','logical'):
        raise ValueError('invalid delay sequence')
    if index=='jobs':
        if len(values)!=len(replace[2])+1 or not all(isinstance(v,list) for v in values):
            raise ValueError('expected per-job delays')
        delays = JobDelays(tuple(tuple(v) for v in values))
    else:
        pattern = LogicalDelays(tuple(values))
        delays = pattern if index=='logical' else pattern.values
    tags,fetch,port = cfg['tags'],cfg['fetch'],cfg['setup_port']
    if 'reply_burst' in cfg and (type(cfg['reply_burst']) is not int or cfg['reply_burst'] not in (1,2)
                                 or tags is None
                                 or port is not None or 'dedicated' in cfg):
        raise ValueError('invalid burst plan')
    if 'dedicated' in cfg and (cfg['dedicated'] is not True or tags is None or port is not None):
        raise ValueError('invalid dedicated reply plan')
    if fetch is not None and (type(fetch) is not int or not 1<=fetch<=64):
        raise ValueError('invalid fetch latency')
    if type(cfg['defer']) is not bool or (tags is not None and not isinstance(tags,list)):
        raise ValueError('invalid tag configuration')
    if tags is not None:
        validate(tags,True,fetch)
    validate_policy(tags,cfg['defer'],cfg['forecast'],cfg['feedback'])
    if port is not None:
        if not isinstance(port,list):
            raise ValueError('expected shared setup policy')
        validate_port(port,tags,replace,cfg['defer'],cfg['forecast'])
    return delays


def service_counts(events,mask):
    counts = dict(closed=0,idle=0,missed=0,requests=0,replies=0,contests=0)
    for t,e in enumerate(events):
        if e[0]!='G':
            continue
        if mask[t%len(mask)]=='0':
            counts['closed'] += 1
        elif e[3]<0 and e[5]<0:
            counts['idle'] += 1
        else:
            counts['contests'] += e[3]>=0 and e[5]>=0
            counts['requests'] += e[4]
            counts['replies'] += e[6]
            counts['missed'] += not (e[4] or e[6])
    return counts


def check_setup(job,plan,slots,operands,depths):
    cfg = plan['descriptor']
    replace = (plan['mode'],plan['ready'],operands[1:],depths[1:])
    delays = decode(cfg,replace)
    args = (*operands[0],depths[0],plan['budget'],(cfg['read'],'1','1'))
    opts = dict(posted=('guarded',slots,delays,cfg['ack']),reset=plan['edges'],replace=replace,
                queue=(plan['panel_slots'],(1,),cfg['ack']) if plan['panel_slots'] else None,
                refill='ping' if plan['ping'] else None,**cfg)
    tagged = cfg['tags'] is not None
    for name,needed in [('descriptor_bytes',True),('aborted_bytes',True),('activations',True),
                        ('fetch_peak',tagged),('stale_fetch',tagged or cfg['fetch'] is not None)]:
        if (name in job)!=needed or (needed and type(job[name]) is not int):
            raise ValueError('invalid descriptor counter '+name)
    audit_setup(job,args,opts)
    port = cfg['setup_port']
    if port is not None:
        stats = job.get('setup_port')
        if (not isinstance(stats,dict) or any(type(v) is not int for v in stats.values())
                or stats!=service_counts(job['events'],port[1])):
            raise ValueError('shared setup accounting')
    elif 'setup_port' in job:
        raise ValueError('unexpected shared setup accounting')

    # audit_setup has already reconstructed both owners from requests and resets.
    # Compare every accepted response, including writes that will be overwritten.
    if 'descriptor_state' in job:
        if not tagged or 'shadow_writes' not in job:
            raise ValueError('data samples require tagged shadow probes')
        from verify.payload import check_data
        check_data(job,operands,depths)
    if 'shadow_writes' not in job:
        return
    rows = job['shadow_writes']
    if not tagged or not isinstance(rows,list):
        raise ValueError('unexpected shadow probe')
    i = 0
    for t,e in enumerate(job['events']):
        if e[0]=='G' and e[6]:
            if (i>=len(rows) or not isinstance(rows[i],list) or len(rows[i])!=2
                    or any(type(x) is not int for x in rows[i]) or rows[i][0]!=t):
                raise ValueError(f'clock {t} missing or malformed shadow probe')
            enable = int(e[7]==e[1])
            if rows[i][1]!=enable:
                raise ValueError(f'clock {t} tag {e[5]} owner {e[7]} active {e[1]} '
                                 f'shadow enable {rows[i][1]} expected {enable}')
            i += 1
    if i!=len(rows):
        raise ValueError('unexpected extra shadow probe')
