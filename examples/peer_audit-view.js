'use strict';
(() => {
  const el=id=>document.getElementById(id);
  const scenario=el('scenario'), clock=el('clock'), file=el('file');
  const {fields,check,limit}=peerAudit;
  const display=(key,n)=>n===-1?'–':['peer_id','return_id','sink_id','output_id'].includes(key)?'P'+n:key==='issue'?'T'+n:String(n);
  let version=0, report=null, source='';

  function timeline(t) {
    const ink='#153346', teal='#00685e', rust='#a53409';
    const start=Math.max(0,t-6), width=600/(t-start+1);
    let svg='<svg xmlns="http://www.w3.org/2000/svg" width="840" height="308" viewBox="0 0 840 308" role="img" aria-label="Peer return and consumer activity by edge">'+
      '<rect width="840" height="308" rx="12" fill="#f2f6f8"/><g font-family="DejaVu Sans,sans-serif">';
    function label(x,y,msg,color=ink,bold=false,anchor='start',size=15) {
      svg+=`<text x="${x}" y="${y}" font-size="${size}" font-weight="${bold?700:400}" fill="${color}" text-anchor="${anchor}">${msg}</text>`;
    }
    const plan=report.cfg.plan;
    const buffer=report.cfg.buffer;
    if(buffer) svg=svg.replace('Peer return and consumer activity','Register contents and slot release');
    else if(plan) svg=svg.replace('Peer return and consumer activity','Trace issue and planned reset');
    label(20,31,buffer?'ArrayScope   /   Output storage':plan?'ArrayScope   /   Trace requests':'ArrayScope   /   Shared read port',ink,true,'start',19);
    const failed=report.status==='mismatch' && t===report.edge;
    label(818,30,(failed?'First mismatch · edge ':'Selected edge ')+t,failed?rust:teal,true,'end');
    const lanes=buffer?['Edge','Consumer head','Accepted','Total releases','Output owner','Expected word','Observed word']:plan?['Edge','Planned reset','Expected request','Observed request','Expected tag','Observed tag',plan.record?'Recorded reset':'Trace grant (log)']:
      ['Edge','Return port','Expected offer','Observed offer','Return transfer','Consumer head','Consumer accepts'];
    lanes.forEach((name,i)=>label(20,66+i*32,name,ink,i===2||i===3));
    const mask=report.cfg.ports[1];
    for(let j=start;j<=t;j++){
      const x=222+(j-start)*width, mid=x+width/2;
      svg+=`<rect x="${x+2}" y="44" width="${width-4}" height="224" rx="6" fill="${j===t?'#d7ecea':'#ffffff'}"/>`;
      const {expected,observed}=report.history[j];
      label(mid,66,j,teal,true,'middle');
      if(buffer) {
        const hex=n=>n<0?'invalid':n.toString(16).toUpperCase().padStart(8,'0');
        [11,13,16,17,18,18].forEach((k,i)=>{
          const n=i===4?expected[k]:observed[k];
          const bad=n!==expected[k];
          const v=k===18?hex(n):display(report.cfg.fields[k],n);
          label(mid,98+i*32,v.length>8?'see table':v,bad?rust:ink,bad||k===18,'middle',v.length>6?13:15);
        });
        continue;
      }
      if(plan) {
        const {issue,tag,launch}=report.history[j];
        const reset=plan.resets.has(j);
        label(mid,98,reset?'RESET':'–',reset?teal:ink,reset,'middle');
        [launch[0],issue,launch[1],tag,observed[plan.record?16:2]].forEach((n,i)=>{
          const bad=(i===1 && n!==launch[0]) || (i===3 && n!==launch[1]) ||
                    (i===4 && n!==expected[plan.record?16:2]);
          const value=display(i<2?'issue':'tag',n);
          label(mid,130+i*32,value.length>8?'see table':value,bad?rust:ink,bad||i<2,'middle',value.length>6?12:15);
        });
        continue;
      }
      label(mid,98,mask[j%mask.length]==='1'?'open':'closed',ink,false,'middle');
      [7,7,8,11,13].forEach((k,i)=>{
        const y=130+i*32, diff=observed[k]!==expected[k], bad=diff && i!==0;
        if(bad) svg+=`<rect x="${x+3}" y="${y-21}" width="${width-6}" height="29" rx="4" fill="#ffe0c9"/>`;
        const n=i===0?expected[k]:observed[k];
        let value=k===8||k===13?(n===1?'yes':n===0?'no':String(n)):display(fields[k],n);
        if(value.length>8) value='see table';
        label(mid,y,value,bad?rust:ink,i<2||bad,'middle',value.length>6?12:15);
      });
    }
    label(20,294,buffer?'Head and acceptance describe the transfer. Released is cumulative. Output words are post-edge hex values.':plan?.record?'Compare the planned and recorded reset bits. A dash means idle. The table compares 19 signals.':plan?'The plan supplies reset dates. A dash means idle. The table compares 18 signals.':'Transfer and consumer rows show recorded values. The table compares all 16 signals.',ink,false,'start',14);
    return svg+'</g></svg>';
  }

  function show(t) {
    if(!report) return;
    const {issue,tag,observed,expected,launch}=report.history[t];
    const plan=report.cfg.plan;
    clock.value=String(t);
    el('position').textContent='Edge '+t+' of '+report.edge;
    el('prev').disabled=t===0;
    el('next').disabled=el('end').disabled=t===report.edge;
    el('inputs').textContent=issue<0?'No new trace request.':'Trace issue T'+issue+' on tag '+tag+'.';
    el('chart').innerHTML=timeline(t);
    const names=plan?['issue','tag',...report.cfg.fields]:report.cfg.fields;
    const want=plan?[...launch,...expected]:expected;
    const got=plan?[issue,tag,...observed]:observed;
    el('rows').innerHTML=names.map((key,i)=>{
      const ok=got[i]===want[i];
      return `<tr${ok?'':' class="bad"'}><th scope="row">${key}</th><td>${display(key,want[i])}</td><td>${display(key,got[i])}</td><td>${ok?'OK':'Mismatch'}</td></tr>`;
    }).join('');
  }
  function clear(msg) {
    report=null;
    source='';
    el('info').hidden=el('result').hidden=el('save').disabled=el('trim').disabled=true;
    el('summary').textContent=msg;
  }
  function load(text) {
    try { report=check(text); }
    catch(error) { clear('Cannot check capture · '+error.message); return; }
    source=text;
    const {cfg,edge,length,status,changes,prefix}=report;
    const failed=status==='mismatch';
    el('title').textContent=cfg.buffer?'Output register history':cfg.plan?'Trace request history':'Port history';
    el('summary').textContent=failed?'First mismatch at edge '+edge:
      status==='prefix'?'Matching prefix · incomplete':cfg.plan?'Requests and port signals match the plan':'All recorded port signals match';
    el('diff').textContent=failed?Object.entries(changes).map(([key,[a,b]])=>
      key+' expected '+display(key,a)+', observed '+display(key,b)).join(' · '):
      'All '+length+' edges agree '+(cfg.plan?.record?'with the supplied plan and reset samples.':cfg.plan?'with the supplied plan. Identical requests can hide a reset.':'for the supplied issue stream.');
    el('params').textContent=`${edge+1} of ${length} edges checked · ${cfg.policy} / ${cfg.order} · depth ${cfg.depth} · delays ${cfg.pattern.join('/')} · return mask ${cfg.ports[1]}`;
    if(cfg.plan) {
      const resets=Array.from(cfg.plan.resets);
      el('params').textContent+=(cfg.plan.record?' · AS2 with reset probe':' · AS2 ports only')+' · planned resets '+(resets.join(', ')||'none');
    }
    el('diff').style.borderColor=failed?'#b04114':'#00685e';
    el('info').hidden=el('result').hidden=el('save').disabled=false;
    el('trim').disabled=!prefix;
    el('trim').textContent=failed?'Save '+(edge+1)+'-edge prefix':'No mismatch to save';
    el('end').textContent=failed?'First mismatch':'Last edge';
    clock.max=String(edge);
    show(scenario.value==='silent'?27:edge);
  }
  scenario.onchange=()=>{
    version++;
    file.value='';
    load(peerAuditData[scenario.value]);
  };
  file.onchange=async()=>{
    const f=file.files[0];
    if(!f) return;
    const token=++version;
    scenario.value='';
    clear('Reading file…');
    if(f.size>limit) return clear('File exceeds 1 MiB.');
    try {
      const bytes=await f.arrayBuffer();
      if(token===version) load(new TextDecoder('utf-8',{ignoreBOM:true}).decode(bytes));
    } catch(error) {
      if(token===version) clear('Cannot read file.');
    }
  };
  function save(text,name) {
    if(!text) return;
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([text],{type:'text/csv'}));
    a.download=name;
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  }
  el('save').onclick=()=>save(source,'capture.csv');
  el('trim').onclick=()=>save(report?.prefix,'prefix.csv');
  clock.oninput=()=>show(+clock.value);
  el('prev').onclick=()=>show(+clock.value-1);
  el('next').onclick=()=>show(+clock.value+1);
  el('end').onclick=()=>show(report.edge);
  if(globalThis.location?.hash==='#refillFault') scenario.value='refillFault';
  scenario.onchange();
})();
