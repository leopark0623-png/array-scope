'use strict';
(() => {
  const el=id=>document.getElementById(id);
  const scenario=el('scenario'), clock=el('clock'), file=el('file');
  const {fields,check,limit}=peerAudit;
  const display=(key,n)=>n===-1?'–':['peer_id','return_id','sink_id'].includes(key)?'P'+n:String(n);
  let version=0, report=null, source='';

  function timeline(t) {
    const ink='#153346', teal='#00685e', rust='#a53409';
    const start=Math.max(0,t-6), width=600/(t-start+1);
    let svg='<svg xmlns="http://www.w3.org/2000/svg" width="840" height="308" viewBox="0 0 840 308" role="img" aria-label="Peer return and consumer activity by edge">'+
      '<rect width="840" height="308" rx="12" fill="#f2f6f8"/><g font-family="DejaVu Sans,sans-serif">';
    function label(x,y,msg,color=ink,bold=false,anchor='start',size=15) {
      svg+=`<text x="${x}" y="${y}" font-size="${size}" font-weight="${bold?700:400}" fill="${color}" text-anchor="${anchor}">${msg}</text>`;
    }
    label(20,31,'ArrayScope   /   Shared read port',ink,true,'start',19);
    const failed=report.status==='mismatch' && t===report.edge;
    label(818,30,(failed?'First mismatch · edge ':'Selected edge ')+t,failed?rust:teal,true,'end');
    const lanes=['Edge','Return port','Expected offer','Observed offer','Return transfer','Consumer head','Consumer accepts'];
    lanes.forEach((name,i)=>label(20,66+i*32,name,ink,i===2||i===3));
    const mask=report.cfg.ports[1];
    for(let j=start;j<=t;j++){
      const x=222+(j-start)*width, mid=x+width/2;
      svg+=`<rect x="${x+2}" y="44" width="${width-4}" height="224" rx="6" fill="${j===t?'#d7ecea':'#ffffff'}"/>`;
      const {expected,observed}=report.history[j];
      label(mid,66,j,teal,true,'middle');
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
    label(20,294,'Transfer and consumer rows show recorded values. The table compares all 16 signals.',ink,false,'start',14);
    return svg+'</g></svg>';
  }

  function show(t) {
    if(!report) return;
    const {issue,tag,observed,expected}=report.history[t];
    clock.value=String(t);
    el('position').textContent='Edge '+t+' of '+report.edge;
    el('prev').disabled=t===0;
    el('next').disabled=el('end').disabled=t===report.edge;
    el('inputs').textContent=issue<0?'No new trace request.':'Trace issue T'+issue+' on tag '+tag+'.';
    el('chart').innerHTML=timeline(t);
    el('rows').innerHTML=fields.map((key,i)=>{
      const ok=observed[i]===expected[i];
      return `<tr${ok?'':' class="bad"'}><th scope="row">${key}</th><td>${display(key,expected[i])}</td><td>${display(key,observed[i])}</td><td>${ok?'OK':'Mismatch'}</td></tr>`;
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
    el('summary').textContent=failed?'First mismatch at edge '+edge:
      status==='prefix'?'Matching prefix · incomplete':'All recorded port signals match';
    el('diff').textContent=failed?Object.entries(changes).map(([key,[a,b]])=>
      key+' expected '+display(key,a)+', observed '+display(key,b)).join(' · '):
      'All '+length+' edges agree for the supplied issue stream.';
    el('params').textContent=`${edge+1} of ${length} edges checked · ${cfg.policy} / ${cfg.order} · depth ${cfg.depth} · delays ${cfg.pattern.join('/')} · return mask ${cfg.ports[1]}`;
    el('diff').style.borderColor=failed?'#b04114':'#00685e';
    el('info').hidden=el('result').hidden=el('save').disabled=false;
    el('trim').disabled=!prefix;
    el('trim').textContent=failed?'Save '+(edge+1)+'-edge prefix':'No mismatch to save';
    el('end').textContent=failed?'First mismatch':'Last edge';
    clock.max=String(edge);
    show(edge);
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
  scenario.onchange();
})();
