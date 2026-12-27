'use strict';
(()=>{
  const el = name => document.getElementById('gen'+name);
  const ink='#123746', teal='#00665d', rust='#a0381c', muted='#435f6b';
  function draw(){
    const paced=el('Speed').value==='paced', rows=generationData[el('Speed').value];
    const slider=el('Cut'), last=rows.at(-1).cut;
    slider.max=String(last);
    const r=rows[Math.min(last,+slider.value)-6];
    const fault=el('Fault').value==='fault', lost=el('Loss').value==='gap';
    const different=el('Match').value==='different';
    const owner=fault?r.owner:1, got=fault?(different?r.different:r.value):r.expected;
    const source=owner?r.fresh:r.old, wrong=got!==r.expected;
    const limit=Math.max(r.publish,r.record), x=t=>180+646*t/limit;
    const label=(a,b,s,size=15,color=ink,weight=500,align='start')=>
      `<text x="${a}" y="${b}" font-size="${size}" fill="${color}" font-weight="${weight}" text-anchor="${align}">${s}</text>`;
    let svg=`<svg xmlns="http://www.w3.org/2000/svg" width="880" height="370" viewBox="0 0 880 370" role="img" aria-label="C[0,0] is ${got} from Job ${owner}, staged at ${source}" font-family="DejaVu Sans, sans-serif"><rect width="880" height="370" rx="14" fill="#f2f6f6"/>`;
    svg+=label(24,35,'C[0,0]  /  '+(fault?'Reuse first word':'Normal staging'),21,ink,700)
      +label(854,34,(paced?'Paced':'Full rate')+'   ·   Replace at '+r.cut,16,muted,600,'end');
    for(let t=0;t<=limit;t+=limit>110?30:20){
      const a=x(t);
      svg+=`<path d="M${a},75 V215" stroke="#cedbdd" stroke-dasharray="3 4"/>`+
        label(a,68,t,13,muted,500,'middle');
    }
    svg+=label(24,68,'WALL CLOCK',12,muted,700);
    function lane(id,y,start,end,stage,color,detail){
      svg+=label(24,y-2,'Job '+id,18,color,700)+label(24,y+18,id?'Published':'Cancelled',14,muted);
      svg+=`<path d="M${x(start)},${y} H${x(end)}" stroke="${color}" stroke-width="8"/><path d="M${x(end)},${y-10} v20" stroke="${color}" stroke-width="3"/>`;
      if(stage!==null){
        svg+=`<circle cx="${x(stage)}" cy="${y}" r="7" fill="#fff" stroke="${color}" stroke-width="3"/>`;
        if(owner===id) svg+=`<circle cx="${x(stage)}" cy="${y}" r="12" stroke="${ink}" stroke-width="2" fill="none"/>`;
      }
      svg+=label(180,y+29,detail,15,ink);
    }
    lane(0,98,5,r.cut,r.old,'#815024',`5–${r.cut}   ·   ${r.products} products   ·   ${r.merges} merges   ·   ${r.staged} of 6 words staged`);
    lane(1,169,r.install,r.publish,r.fresh,teal,`${r.install}–${r.publish}   ·   C[0,0] staged at ${r.fresh}   ·   Result published at ${r.publish}`);
    function card(a,title,status,detail,fail){
      const color=fail?rust:teal;
      svg+=`<rect x="${a}" y="226" width="270" height="122" rx="9" fill="${fail?'#ffe5da':'#ddf0eb'}"/>`+
        label(a+16,253,title,13,color,700)+label(a+16,290,status,22,color,700)+label(a+16,324,detail,15);
    }
    card(23,'VALUE',wrong?'Mismatch':'Match',`Got ${got}   ·   Expected ${r.expected}`,wrong);
    card(305,'SOURCE',owner?'Current job':'Stale word',`Job ${owner}   ·   Staged at ${source}`,!owner);
    card(587,'DESCRIPTOR',lost?'Missing byte':'Complete',(lost?'Gap at ':'Last byte at ')+r.record,lost);
    el('Chart').innerHTML=svg+'</svg>';
    el('Time').textContent=String(r.cut);
    el('Reason').textContent=(!owner?(wrong?'Both checks catch the stale output.':'The values agree, but the word came from the cancelled job.'):
      r.old===null?'Job 0 never staged this word.':'The replacement supplied its own word.')+
      (lost?' The recorder lost a byte after transfer.':'')+
      ' The ring delayed installation by '+(r.install-r.cut-6)+' clocks.';
    el('CLI').textContent='python3 -B examples/generations.py --cut '+r.cut+(paced?' --paced':'')+(different?' --different':'');
  }
  const select=t=>{el('Cut').value=String(t);draw();};
  const rows=()=>generationData[el('Speed').value];
  el('Cut').oninput=draw;
  el('Mid').onclick=()=>select(25);
  el('First').onclick=()=>{el('Fault').value='fault';select(rows().find(r=>!r.owner).cut);};
  el('Last').onclick=()=>select(rows().at(-1).cut);
  el('Speed').onchange=()=>select(rows().at(-1).cut);
  for(const name of ['Loss','Fault','Match']) el(name).onchange=draw;
  draw();
})();
