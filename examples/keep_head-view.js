'use strict';
(() => {
  const get = key => document.getElementById('keep'+key);
  const mode = get('Case'), time = get('Time');
  const names = ['Shared', 'Reader only'];
  const notes = {
    last: 'At 55 the live sink takes the final byte. Shared reset discards three bytes and the first word completes at 151.',
    stall: 'The reader holds byte 82 in hex across four resets. The sink first accepts it at 31. Neither run duplicates a byte.',
    return: 'At 23 the reply is still arriving. No registered head exists to protect. Both paths retry the read.',
    burst: 'The live link issues read 3 at 86. At 134 the reader discards that younger response. Read 3 retries at 215 and the live link finishes 36 clocks later than shared replay.'
  };
  const hex = n=>n.toString(16).padStart(2,'0');
  let events, sample;

  function plot(t) {
    const ink='#133448', green='#00766a', brown='#a54a26';
    const x = i=>144+650*i/Number(time.max);
    const out=['<svg xmlns="http://www.w3.org/2000/svg" width="840" height="394" viewBox="0 0 840 394" role="img">',
      '<title>Accepted bytes and elapsed clocks by reset contract</title>',
      '<rect width="840" height="394" rx="12" fill="#f0f5f6"/>',
      '<g font-family="DejaVu Sans, sans-serif">'];
    function label(px,py,value,size=14,color=ink,weight=500,anchor='start') {
      out.push('<text x="'+px+'" y="'+py+'" font-size="'+size+'" fill="'+color+
        '" font-weight="'+weight+'" text-anchor="'+anchor+'">'+value+'</text>');
    }
    label(24,33,'Does the receiver keep its partial word?',23,ink,700);
    label(24,60,'8-bit link   /   Ready every '+sample.period+' clocks   /   Reset at '+sample.resets.join(', '));
    for (const edge of sample.resets)
      out.push('<path d="M'+x(edge)+' 86v113" stroke="#df9958" stroke-width="4"/>');
    sample.runs.forEach((r,i)=>{
      const y=111+i*66, color=i?green:brown;
      label(24,y,names[i],15,color,700);
      label(24,y+20,r.joint+' clocks',14);
      out.push('<path d="M144 '+y+'H'+x(r.joint-1)+'" stroke="#c6d5dc" stroke-width="18"/>');
      for (const [,end,fire,,part] of r.spans) if (fire)
        out.push('<path d="M'+x(end)+' '+(y-12)+'v24" stroke="'+color+'" stroke-width="'+(part===3?5:2)+'"/>');
      label(24,293+40*i,names[i],14,color,700);
      r.raw.split(' ').forEach((b,k)=>{
        const px=144+k*34;
        out.push('<rect x="'+px+'" y="'+(273+40*i)+'" width="31" height="28" rx="4" fill="'+color+'"/>');
        label(px+15.5,292+40*i,b,14,'white',600,'middle');
      });
    });
    out.push('<path d="M'+x(t)+' 82v117" stroke="'+ink+'" stroke-width="2" stroke-dasharray="5 3"/>');
    for (let i=0;i<=Number(time.max);i+=40) label(x(i),218,i,13,ink,500,'middle');
    label(24,218,'Clock');
    label(24,257,'All accepted bytes in transfer order (hex)',17,ink,700);
    label(24,374,'Wide ticks finish a word. Orange lines mark resets. Both runs deliver four complete words.');
    return out.join('')+'</g></svg>';
  }

  function render() {
    const t=Number(time.value);
    get('Chart').innerHTML=plot(t);
    get('Edge').textContent=t+' · '+(sample.resets.includes(t)?'reset · ':'')+
      ((t+1)%sample.period===0?'ready':'waiting');
    get('Rows').innerHTML=sample.runs.map((r,i)=>{
      const span=r.spans.find(([a,b])=>a<=t && t<=b);
      const offer=span ? hex(span[5])+(span[2] && t===span[1]?' accepted':' held') :
        (t>=r.joint?'finished':'idle');
      const issue=r.issues.find(a=>a[0]===t);
      const sent=r.spans.filter(a=>a[2] && a[1]<=t).length;
      const complete=r.delivered.filter(n=>n<=t).length;
      return '<tr><th scope="row">'+names[i]+'</th><td>'+offer+'</td><td>'+
        (issue?'word '+issue[1]+' / ID '+issue[2]:'—')+'</td><td>'+sent+'</td><td>'+complete+'</td></tr>';
    }).join('');
    get('Back').disabled=t===0;
    get('Next').disabled=t===Number(time.max);
  }
  function loadCase() {
    sample=keepHeadStudy.cases[mode.value];
    time.max=String(Math.max(...sample.runs.map(r=>r.joint))-1);
    time.value=String(sample.resets[0]);
    events=[0,Number(time.max),...sample.resets];
    for (const r of sample.runs) {
      events.push(...r.issues.map(a=>a[0]),...r.spans.flatMap(a=>a.slice(0,2)),r.joint-1);
    }
    events.sort((a,b)=>a-b);
    get('Note').textContent=notes[mode.value];
    render();
  }
  function jump(next) {
    const t=Number(time.value);
    const edge=next?events.find(n=>n>t):events.filter(n=>n<t).pop();
    if (edge!==undefined) time.value=String(edge);
    render();
  }
  get('Back').onclick=()=>jump(false);
  get('Next').onclick=()=>jump(true);
  time.oninput=render;
  mode.onchange=loadCase;
  loadCase();
})();
