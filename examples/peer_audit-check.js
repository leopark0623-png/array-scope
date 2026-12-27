'use strict';
// Browser reference. Each outstanding transaction owns a record until consumed.
// Only issuance and the calendars drive the prediction.
const peerAudit = (() => {
  const fields = ['request_tag','request_id','trace_grant','queued','due',
    'peer_id','peer_grant','return_id','return_fire','trace_reply','reply_tag',
    'sink_id','word','accepted','live','buffered'];
  const storage=['released','output_id','output_word'];
  const header = ['edge','issue','tag',...fields].join(',');
  const limit=1048576;
  function requireThat(ok,msg) { if (!ok) throw new Error(msg); }
  function number(value,min=0,max=256) {
    requireThat(/^(?:-1|0|[1-9][0-9]{0,9})$/.test(value) && +value>=min && +value<=max,
                'Invalid integer or range');
    return +value;
  }
  function mask(value) {
    requireThat(/^[01]{1,32}$/.test(value) && value.includes('1'),'Invalid calendar');
    return value;
  }
  function readPlan(m) {
    const cycles=number(m[15],1,8192);
    function dates(token,limit,max) {
      const v=token.split('/').map(n=>number(n,0,max));
      requireThat(v.length<=limit && v.every((n,i)=>i===0 || n>v[i-1]),'Invalid plan dates');
      return new Set(v);
    }
    const bits=number(m[21]), keep=m[22];
    requireThat([8,16,32].includes(bits) && ['drop','head','all'].includes(keep),'Invalid sink plan');
    requireThat(['ports','reset'].includes(m[24]),'Invalid observation mode');
    return {record:m[24]==='reset',cycles,installs:dates(m[16],8192,cycles-1),words:number(m[17],1),stage:number(m[18],0,1),
      tags:number(m[19],2,4),ready:mask(m[20]),bits,keep,resets:m[23]==='-'?new Set():dates(m[23],256,8191)};
  }

  // Advance a local clock and an explicit staging register. Requests that
  // survive a reset on the physical port cannot fill a new reservation.
  function producer(plan,trace) {
    let local=0, staged=false, written=0, sent=0, bits=0;
    const slots=new Map();
    function step(t) {
      const reset=plan.resets.has(t);
      if(reset) {
        for(const r of trace) r.cancelled=true;
        for(const [id,valid] of slots) {
          if(!valid || plan.keep==='drop' || (plan.keep==='head' && id!==sent)) slots.delete(id);
        }
        if(plan.keep==='drop') bits=0;
      }
      if(slots.get(sent) && plan.ready[t%plan.ready.length]==='1') {
        bits+=plan.bits;
        if(bits===32) {
          slots.delete(sent++);
          bits=0;
        }
      }
      const offer=plan.installs.has(local);
      let pending=Number(staged)+Number(offer);
      if(pending && written-sent<plan.words) {
        written++;
        pending--;
      }
      if(pending<=plan.stage) {
        if(local<plan.cycles) local++;
        staged=pending>0;
      }
      let id=sent, tag=0;
      while(slots.has(id)) id++;
      while(trace.some(r=>r.tag===tag)) tag++;
      if(reset || id>=written || slots.size>=2 || tag>=plan.tags) return [-1,-1];
      slots.set(id,false);
      return [id,tag];
    }
    function retire(reply) {
      if(reply && !reply.cancelled) slots.set(reply.id,true);
    }
    return {step,retire,done:()=>local===plan.cycles && sent===plan.installs.size};
  }

  function parse(text) {
    requireThat(text.length<=limit && !/[^\x00-\x7f]/.test(text),'Expected up to 1 MiB of ASCII');
    const lines=text.replace(/\r\n/g,'\n').replace(/\n$/,'').split('\n');
    requireThat(lines.length>=3,'Missing columns or samples');
    const m=lines[0].split(',');
    requireThat(((m.length===15 && m[0]==='AS1') || (m.length===25 && m[0]==='AS2')) && ['full','prefix'].includes(m[1]) &&
      ['fixed','rr'].includes(m[3]) && ['ordered','tagged','oldest','buffered'].includes(m[9]),'Invalid capture header');
    requireThat(number(m[2],1,8192)===lines.length-2,'Capture length mismatch');
    const pattern=m[10].split('/').map(d=>number(d,1));
    requireThat(pattern.length<=32,'Too many delays');
    const cfg={policy:m[3],count:number(m[4],1,128),start:number(m[5],0,512),
      gap:number(m[6],0,128),depth:number(m[7],1,8),ready:mask(m[8]),order:m[9],
      pattern,ports:[mask(m[11]),mask(m[12])],first:number(m[13],1),retry:number(m[14],1)};
    if(m[0]==='AS2') cfg.plan=readPlan(m);
    const record=cfg.plan?.record;
    cfg.buffer=cfg.order==='buffered';
    cfg.fields=[...fields,...(cfg.buffer?storage:[]),...(record?['reset']:[])];
    requireThat(lines[1]===header+(cfg.buffer?','+storage.join(','):'')+(record?',reset':''),'Invalid columns');
    const rows=lines.slice(2).map((line,t)=>{
      const c=line.split(',');
      requireThat(c.length===3+cfg.fields.length && c[0]===String(t),'Missing or misaligned edge '+t);
      const issue=number(c[1],-1,8191), tag=number(c[2],-1,3);
      requireThat((issue<0)===(tag<0),'Invalid issue pair at '+t);
      if(record) number(c.at(-1),0,1);
      return {issue,tag,observed:c.slice(3).map(v=>number(v,-1,4294967295))};
    });
    return {m,cfg,rows,lines};
  }

  function check(text) {
    const {m,cfg,rows,lines}=parse(text);
    const trace=[], seen=new Set(), outstanding=[], released=[], turn=[0,0];
    let held=null, next=0, output=null;
    const word=id=>id<0?0:0xa50000ff+255*id;
    function open(t,pattern){ return pattern[t%pattern.length]==='1'; }
    function pick(t,ch,reader,peer) {
      if (!open(t,cfg.ports[ch])) return -1;
      const waiting=[reader,peer];
      const first=turn[ch], other=1-first;
      if (cfg.policy==='fixed') {
        turn[ch]=other;
        return waiting[first]?first:-1;
      }
      if (waiting[first]) {
        turn[ch]=other;
        return first;
      }
      return waiting[other]?other:-1;
    }
    const history=[];
    const reader=cfg.plan?producer(cfg.plan,trace):null;
    for (const [t,row] of rows.entries()) {
      const observed=row.observed;
      const [issue,tag]=reader?reader.step(t):[row.issue,row.tag];
      if (issue>=0) {
        requireThat(!trace.some(r=>r.tag===tag),'Busy trace tag at '+t);
        trace.push({tag,id:issue,due:null});
      }
      const queued=trace.filter(r=>r.due===null), front=queued[0];
      const due=trace.filter(r=>r.due!==null && r.due<=t)
        .sort((a,b)=>a.due-b.due || a.tag-b.tag);
      const credit=next<cfg.depth || t>released[next-cfg.depth]+cfg.gap;
      const offer=next<cfg.count && credit && t>=cfg.start ? next : -1;
      if (!held) {
        let pool=outstanding.filter(v=>!v.filled);
        if (cfg.buffer || cfg.order==='ordered') pool=pool.slice(0,1);
        if (cfg.order==='tagged') pool.sort((a,b)=>a.due-b.due || a.id-b.id);
        held=pool.find(v=>v.due<=t);
      }
      const back=held?.id??-1;
      const req=pick(t,0,!!front,offer>=0), ret=pick(t,1,!!due.length,!!held);
      const reply=ret===0?due[0]:null;
      if(reader) reader.retire(reply);
      if (reply) trace.splice(trace.indexOf(reply),1);
      if (req===0) {
        front.due=t+(seen.has(front.id)?cfg.retry:cfg.first);
        seen.add(front.id);
      }
      if (req===1) {
        outstanding.push({id:next,due:t+cfg.pattern[next%cfg.pattern.length],filled:false});
        next++;
      }
      if (ret===1) {
        held.filled=true;
        held=null;
      }
      // The output owns a separate record. Read it before replacing it.
      const frontReady=outstanding[0]?.filled;
      const head=output?.id??(frontReady?outstanding[0].id:-1);
      const fire=head>=0 && open(t,cfg.ready);
      const bypass=fire && !output;
      if (fire) output=null;
      if (frontReady && (bypass || (cfg.buffer && !output))) {
        const item=outstanding.shift();
        if (!bypass) output=item;
        released.push(t);
      }
      const full=Number(!!output);
      const expected=[front?.tag??-1,front?.id??-1,+(req===0),queued.length,due.length,
        offer,+(req===1),back,+(ret===1),reply?.id??-1,reply?.tag??-1,head,
        word(head),+fire,outstanding.length+full,outstanding.filter(v=>v.filled).length+full];
      if(cfg.buffer) expected.push(released.length,output?.id??-1,word(output?.id??-1));
      if(cfg.plan?.record) expected.push(+cfg.plan.resets.has(t));
      history.push({expected,observed,issue:row.issue,tag:row.tag,launch:[issue,tag]});
      const changes={};
      if(issue!==row.issue) changes.issue=[issue,row.issue];
      if(tag!==row.tag) changes.tag=[tag,row.tag];
      cfg.fields.forEach((field,i)=>{
        if (expected[i]!==observed[i]) changes[field]=[expected[i],observed[i]];
      });
      if (Object.keys(changes).length) {
        const prefix=[[m[0],'prefix',t+1,...m.slice(3)].join(','),...lines.slice(1,t+3)].join('\n')+'\n';
        return {status:'mismatch',edge:t,changes,prefix,history,cfg,length:rows.length};
      }
    }
    if (m[1]==='full') requireThat(!trace.length && !output && released.length===cfg.count && (!reader || reader.done()),'Unfinished full capture');
    return {status:m[1]==='full'?'match':'prefix',edge:rows.length-1,changes:{},prefix:'',
            history,cfg,length:rows.length};
  }
  return {fields,limit,check};
})();
if (typeof module!=='undefined') module.exports=peerAudit;
